// Versie: fix-11
// DigiVoice – lokale transcriptie met Whisper (transformers.js, zelf gehost in vendor/).
// Draait als module-worker. Audio blijft op het toestel; alleen het model wordt eenmalig van huggingface.co gedownload.
import { pipeline, env } from './vendor/transformers/transformers.min.js';

env.allowLocalModels = false;          // geen /models/ op onze server
env.useBrowserCache = true;            // model in Cache API 'transformers-cache' → daarna offline
env.useWasmCache = false;              // geen blob:-import van de WASM-factory; laadt direct uit vendor/
env.backends.onnx.wasm.wasmPaths = {
  wasm: new URL('./vendor/ort/ort-wasm-simd-threaded.wasm', import.meta.url).href,
  mjs: new URL('./vendor/ort/ort-wasm-simd-threaded.mjs', import.meta.url).href,
};
env.backends.onnx.wasm.numThreads = 1; // GitHub Pages heeft geen cross-origin-isolatie → geen threads

const SR = 16000, WIN = 30 * SR, LOOK = 3 * SR;
let asr = null, loaded = null;

function rms(a, from = 0, to = a.length) { let s = 0; for (let i = from; i < to; i++) s += a[i] * a[i]; return Math.sqrt(s / Math.max(1, to - from)); }
// Knip een venster bij het stilste moment in de laatste 3 seconden, zodat woorden zo min mogelijk worden afgebroken
function quietCut(a, from, to) {
  const F = 800; let best = to, bestV = Infinity;
  for (let i = from; i + F <= to; i += F) { const v = rms(a, i, i + F); if (v < bestV) { bestV = v; best = i + F / 2; } }
  return Math.floor(best);
}

self.onmessage = async e => {
  const m = e.data || {};
  try {
    if (m.type === 'load') {
      if (loaded !== m.model) {
        asr = await pipeline('automatic-speech-recognition', m.model, {
          dtype: { encoder_model: 'q8', decoder_model_merged: 'q8' },
          device: 'wasm',
          progress_callback: p => { if (p && p.status === 'progress') self.postMessage({ type: 'dl', file: p.file, loaded: p.loaded || 0, total: p.total || 0 }); },
        });
        loaded = m.model;
      }
      self.postMessage({ type: 'ready' });
      return;
    }
    if (m.type === 'run') {
      if (!asr) throw new Error('model niet geladen');
      const audio = m.audio;
      const wins = []; let start = 0;
      while (start < audio.length) {
        let end = Math.min(audio.length, start + WIN);
        if (end < audio.length) end = quietCut(audio, end - LOOK, end);
        wins.push([start, end]); start = end;
      }
      const out = [];
      for (let i = 0; i < wins.length; i++) {
        const [a, b] = wins[i]; const seg = audio.subarray(a, b);
        if (rms(seg) >= 0.002) {   // stilte overslaan (voorkomt verzonnen tekst)
          const r = await asr(seg, { return_timestamps: true, task: 'transcribe', ...(m.lang ? { language: m.lang } : {}) });
          const chunks = r && r.chunks && r.chunks.length ? r.chunks : [{ timestamp: [0, (b - a) / SR], text: r && r.text }];
          for (const c of chunks) out.push({ start: a / SR + ((c.timestamp && c.timestamp[0]) || 0), text: String(c.text || '').trim() });
        }
        self.postMessage({ type: 'progress', done: i + 1, total: wins.length });
      }
      self.postMessage({ type: 'result', chunks: out });
    }
  } catch (err) {
    self.postMessage({ type: 'error', message: String((err && err.message) || err) });
  }
};
