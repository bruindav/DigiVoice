<!-- Versie: fix-12 -->
# Externe onderdelen (zelf gehost)

Deze bestanden komen ongewijzigd uit npm. Ze worden zelf gehost, zodat de app geen scripts van een CDN laadt (CSP `script-src 'self'`).

| Map | Pakket | Versie | Licentie | Bestanden |
|---|---|---|---|---|
| `transformers/` | `@huggingface/transformers` | 4.3.2 | Apache-2.0 | `dist/transformers.min.js` (ESM-bundel, inclusief de JavaScript van onnxruntime-web) |
| `ort/` | `onnxruntime-web` | 1.31.0-dev.20260914-8d85527a0 (de versie die transformers 4.3.2 meelevert) | MIT | `dist/ort-wasm-simd-threaded.mjs/.wasm` (CPU, meerdere threads als de app cross-origin-geïsoleerd is) en `dist/ort-wasm-simd-threaded.asyncify.mjs/.wasm` (nodig voor WebGPU, fix-12) |

Bijwerken gaat via `npm install @huggingface/transformers@<versie>` en daarna dezelfde bestanden kopiëren. Neem de onnxruntime-web-versie die transformers zelf meebrengt; andere versies passen niet bij de gebundelde JavaScript.

Het spraakmodel (Whisper) zit hier niet in. De app downloadt het bij het eerste gebruik van huggingface.co, na toestemming, en bewaart het in de browsercache (`transformers-cache`).
