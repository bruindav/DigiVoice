// Versie: fix-12
// AudioWorklet: tapt ruwe PCM uit de microfoonstroom (naast MediaRecorder), zodat er tijdens de opname
// al stukken van ~30 s naar de Whisper-worker kunnen. Stuurt blokken van ~4096 frames naar de hoofdthread.
class PcmTap extends AudioWorkletProcessor {
  constructor() { super(); this.parts = []; this.n = 0; }
  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (ch && ch.length) {
      this.parts.push(ch.slice(0)); this.n += ch.length;
      if (this.n >= 4096) {
        const out = new Float32Array(this.n); let o = 0;
        for (const p of this.parts) { out.set(p, o); o += p.length; }
        this.port.postMessage(out, [out.buffer]); this.parts = []; this.n = 0;
      }
    }
    return true;
  }
}
registerProcessor('pcm-tap', PcmTap);
