<!-- Versie: fix-14 -->
# DigiVoice

Gesprekken opnemen, uitschrijven op je eigen toestel en uitwerken. Gesprekken, audio, memo's en de activiteitenlog blijven op je toestel. Een privéproject van digidave.

## Twee versies in deze repo

| Map | Wat | Status |
|---|---|---|
| `/` (root) | **Route 2: webapp (PWA)** op GitHub Pages: https://bruindav.github.io/DigiVoice/ . Installeerbaar, werkt offline en heeft een eigen terugknop-bescherming. Standaard **opnemen** (MediaRecorder) en **lokaal uitschrijven** met Whisper (transformers.js in een Web Worker), al tijdens de opname in stukken van ~30 s; WebGPU of WASM met meerdere threads (cross-origin-isolatie via de service worker). Live meelezen via de spraakherkenning van de browser kan als keuze. AI-functies via de Claude API met een eigen sleutel van de gebruiker (sinds fix-14; sleutel alleen op het toestel). | In ontwikkeling |
| `artifact/` | **Route 1: Claude-artifact** (één bestand `artifact/index.html`), met de Claude-capabilities `dictation`, `sample` (AI) en `downloads`. | Bevroren op fix-8; alleen bugfixes |

## Opbouw route 2

| Bestand | Inhoud |
|---|---|
| `index.html` | App-schil met strikte Content-Security-Policy (geen inline scripts of stijlen) |
| `app.js` | De app: schermen, gesprekken, opname, uitschrijven, memo's, log en export |
| `platform.js` | Adapters: opnemen (MediaRecorder), live spraak (Web Speech), service worker, installeren en opslag |
| `transcribe-worker.js` | Whisper-transcriptie in een module-worker |
| `pcm-worklet.js` | AudioWorklet die tijdens de opname PCM aftapt voor uitschrijven tijdens de opname |
| `vendor/` | Zelf gehoste transformers.js en ONNX Runtime-WASM; versies staan in `vendor/README.md`. Het spraakmodel zelf komt na toestemming eenmalig van huggingface.co |
| `styles.css` | Opmaak |
| `manifest.webmanifest`, `sw.js` | Installeren en offline werken |
| `icons/` | Iconen; bron is `icons/icon.svg` |
| `help.html`, `privacy.html`, `disclaimer.html`, `info.css` | Infopagina's volgens `docs/standaard-help-privacy-disclaimer.md` |

## Ontwikkelen en testen

```
python3 -m http.server 8000      # open http://localhost:8000/
python3 tests/test_fix12.py      # uitschrijven tijdens de opname, isolatie, WebGPU-terugval (worker gemockt)
python3 tests/test_fix13.py      # wachtrij houdt de opname bij (nepklok, 6 min), statusregel, wake lock, speler, voorrang
python3 tests/test_fix14.py      # scherm aan tijdens uitschrijven na Stop, AI via Claude API (gemockt: SSE, instructies, foutcodes, sleutelveiligheid)
python3 tests/test_fix11.py      # opnemen en uitschrijven na Stop (start zelf een lokale server; worker gemockt)
python3 tests/test_fix9.py       # PWA-schil
python3 tests/test_digivoice.py  # route-1-tests (op artifact/index.html)
```

De tests gebruiken Playwright met Chrome (`CHROME=/pad/naar/chrome` om een andere browser te kiezen). Ontwerp en besluiten staan in `docs/`.
