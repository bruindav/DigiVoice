// Versie: fix-13
// DigiVoice – lokale transcriptie met Whisper (transformers.js, zelf gehost in vendor/).
// Draait als module-worker. Audio blijft op het toestel; alleen het model wordt eenmalig van huggingface.co gedownload.
// fix-12: WebGPU als dat er is (encoder fp32, decoder q4), anders WASM met meerdere threads als de app
// cross-origin-geïsoleerd is (anders 1 thread). Meet de rekentijd per opdracht.
import { pipeline, env } from './vendor/transformers/transformers.min.js';

env.allowLocalModels = false;          // geen /models/ op onze server
env.useBrowserCache = true;            // model in Cache API 'transformers-cache' → daarna offline
env.useWasmCache = false;              // geen blob:-import van de WASM-factory; laadt direct uit vendor/

const SR = 16000, WIN = 30 * SR;
const THREADS = self.crossOriginIsolated ? Math.max(1, Math.min(4, (self.navigator && navigator.hardwareConcurrency) || 1)) : 1;
let asr = null, loaded = null, backend = null;

function rms(a, from = 0, to = a.length) { let s = 0; for (let i = from; i < to; i++) s += a[i] * a[i]; return Math.sqrt(s / Math.max(1, to - from)); }
// Knip een venster bij het stilste moment in de laatste 3 seconden, zodat woorden zo min mogelijk worden afgebroken
function quietCut(a, from, to) {
  const F = 800; let best = to, bestV = Infinity;
  for (let i = from; i + F <= to; i += F) { const v = rms(a, i, i + F); if (v < bestV) { bestV = v; best = i + F / 2; } }
  return Math.floor(best);
}
function useWasm(variant) {   // variant '' = CPU (met threads), '.asyncify' = nodig voor WebGPU
  env.backends.onnx.wasm.wasmPaths = {
    wasm: new URL(`./vendor/ort/ort-wasm-simd-threaded${variant}.wasm`, import.meta.url).href,
    mjs: new URL(`./vendor/ort/ort-wasm-simd-threaded${variant}.mjs`, import.meta.url).href,
  };
}
async function webgpuAvailable() {
  try { return !!(self.navigator && navigator.gpu && await navigator.gpu.requestAdapter()); } catch (e) { return false; }
}
async function load(model, device) {
  const progress_callback = p => { if (p && p.status === 'progress') self.postMessage({ type: 'dl', file: p.file, loaded: p.loaded || 0, total: p.total || 0 }); };
  if (device === 'webgpu') {
    useWasm('.asyncify'); env.backends.onnx.wasm.numThreads = 1;
    asr = await pipeline('automatic-speech-recognition', model, { device: 'webgpu', dtype: { encoder_model: 'fp32', decoder_model_merged: 'q4' }, progress_callback });
    backend = 'webgpu';
  } else {
    useWasm(''); env.backends.onnx.wasm.numThreads = THREADS;
    asr = await pipeline('automatic-speech-recognition', model, { device: 'wasm', dtype: { encoder_model: 'q8', decoder_model_merged: 'q8' }, progress_callback });
    backend = THREADS > 1 ? `wasm-${THREADS}` : 'wasm-1';
  }
  loaded = model;
}

self.onmessage = async e => {
  const m = e.data || {};
  try {
    if (m.type === 'load') {
      if (loaded !== m.model) {
        const gpu = m.device !== 'wasm' && await webgpuAvailable();
        if (gpu) {
          try { await load(m.model, 'webgpu'); }
          catch (err) { self.postMessage({ type: 'webgpu_failed', message: String((err && err.message) || err) }); return; }   // de app start een nieuwe worker met WASM
        } else await load(m.model, 'wasm');
      }
      self.postMessage({ type: 'ready', backend, threads: backend === 'webgpu' ? 0 : THREADS, isolated: !!self.crossOriginIsolated });
      return;
    }
    if (m.type === 'run') {
      if (!asr) throw new Error('model niet geladen');
      const t0 = performance.now();
      const audio = m.audio;
      // fix-13: Whisper rekent altijd een vol venster van 30 s door. Verdeel daarom gelijkmatig (≤ 30 s per venster,
      // geknipt op een stil moment) in plaats van 30 s + een klein restje dat een tweede volle rekenbeurt kost.
      const wins = []; let start = 0;
      const n = Math.max(1, Math.ceil(audio.length / (29 * SR)));
      for (let k = 0; k < n; k++) {
        if (k === n - 1) { wins.push([start, audio.length]); break; }
        const target = start + Math.round((audio.length - start) / (n - k));
        const end = quietCut(audio, Math.max(start + SR, target - 2 * SR), Math.min(audio.length, target + SR, start + WIN));
        wins.push([start, end]); start = end;
      }
      const out = [];
      for (let i = 0; i < wins.length; i++) {
        const [a, b] = wins[i]; const seg = audio.subarray(a, b);
        if (rms(seg) >= 0.002) {   // stilte overslaan (voorkomt verzonnen tekst)
          const r = await asr(seg, { return_timestamps: true, task: 'transcribe', ...(m.lang ? { language: m.lang } : {}) });
          const chunks = r && r.chunks && r.chunks.length ? r.chunks : [{ timestamp: [0, (b - a) / SR], text: r && r.text }];
          for (const c of chunks) {
            const ts = c.timestamp || [];
            out.push({ start: a / SR + (ts[0] || 0), end: a / SR + (ts[1] != null ? ts[1] : (b - a) / SR), text: String(c.text || '').trim() });
          }
        }
        self.postMessage({ type: 'progress', done: i + 1, total: wins.length });
      }
      self.postMessage({ type: 'result', chunks: out, ms: Math.round(performance.now() - t0), audioMs: Math.round(audio.length / SR * 1000), backend });
    }
  } catch (err) {
    self.postMessage({ type: 'error', message: String((err && err.message) || err) });
  }
};
