<!-- Versie: fix-9 -->
# DigiVoice

Gesprekken opnemen, live transcriberen en uitwerken. Gesprekken, memo's en de activiteitenlog blijven op je eigen toestel. Een privéproject van digidave.

## Twee versies in deze repo

| Map | Wat | Status |
|---|---|---|
| `/` (root) | **Route 2: webapp (PWA)** op GitHub Pages: https://bruindav.github.io/digivoice/ . Installeerbaar, werkt offline, eigen terugknop-bescherming. Live opnemen via de spraakherkenning van de browser (Web Speech API). AI-functies volgen in fix-11. | In ontwikkeling (vanaf fix-9) |
| `artifact/` | **Route 1: Claude-artifact** (één bestand `artifact/index.html`). Gebruikt de Claude-capabilities `dictation`, `sample` (AI) en `downloads`. | Bevroren op fix-8; alleen bugfixes |

## Opbouw route 2

- `index.html`: app-schil met strikte Content-Security-Policy (geen inline scripts of stijlen).
- `app.js`: de app (schermen, gesprekken, memo's, log, export). In fix-9 eenmalig afgeleid van `artifact/index.html`.
- `platform.js`: adapters voor spraak (Web Speech), service worker, installeren en blijvende opslag.
- `styles.css`: opmaak, inclusief de kleurpaletten.
- `manifest.webmanifest` en `sw.js` (app-shell offline, cachenaam per fix).
- `icons/`: iconen. Dit zijn tijdelijke placeholders; de varianten staan in `icons/varianten/`.
- `help.html`, `privacy.html`, `disclaimer.html` en `info.css`: infopagina's volgens `docs/standaard-help-privacy-disclaimer.md`.

## Ontwikkelen en testen

```
python3 -m http.server 8000      # open http://localhost:8000/
python3 tests/test_fix9.py       # PWA-tests (start zelf een lokale server)
python3 tests/test_digivoice.py  # route-1-tests (draaien op artifact/index.html)
```

De tests gebruiken Playwright met Chrome (`CHROME=/pad/naar/chrome` om een andere browser te kiezen). Ontwerp en besluiten staan in `docs/`.
