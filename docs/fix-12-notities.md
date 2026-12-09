<!-- Versie: fix-12 -->
# DigiVoice fix-12: notities van de bouw-agent (uitschrijven tijdens de opname en sneller rekenen)

| Versie | Basis | Datum |
|---|---|---|
| fix-12 | fix-11 + extra commit coördinator (ruimte-opname: `echoCancellation:false`, `noiseSuppression:false`, `autoGainControl:true`, **ongewijzigd behouden**) + test Dave op de A54 | 2026-12-09 |

## 1. Aanleiding en besluit
- Op de A54 duurde 2 minuten audio ongeveer 2 minuten om uit te schrijven (whisper-base, WASM, 1 thread). Dat was te traag; het artifact (server-side) deed hetzelfde in ongeveer 10 s.
- Besluit Dave: **(1) uitschrijven tijdens het opnemen** en **(2) sneller rekenen**.

## 2. Uitschrijven tijdens de opname

**PCM-tap** (`pcm-worklet.js` en `platform.js`):
- Naast MediaRecorder loopt een AudioWorklet die ruwe PCM uit dezelfde microfoonstroom haalt. Is AudioWorklet er niet, dan neemt een ScriptProcessor het over.
- In de hoofdthread gaat het naar 16 kHz mono, door per uitvoersample te middelen.
- **Waarom zo:** losse MediaRecorder-stukjes van 10 s zijn zonder WebM-header niet los te ontsleutelen. De PCM-tap geeft direct bruikbare audio, zonder te ontsleutelen.
- De AudioWorklet-module komt van de eigen server (CSP `script-src 'self'`).
- De opname-instellingen van de coördinator (geen ruis- en echo-onderdrukking) gelden voor beide paden.

**Vensters** (`app.js`, sectie 22f):
- Per audiodeel een buffer. Zodra er 30 s nieuwe audio is, knipt de app op het **stilste moment tussen 27 en 30 s** (RMS per 50 ms).
- Elk venster krijgt **1 s overlap** vooraan als context.
- **Ontdubbelen** gaat op tijd: een fragment waarvan de begintijd vóór het eigen begin van het venster valt (−0,2 s marge), wordt weggelaten. Een identieke zin direct over de knip heen ook.
- Na Pauze, Stop, onderbreking of de 5-minutensplitsing gaat het laatste stuk van dat deel als "slotvenster" mee (`pcmend`).
- De tijdlogica van fix-7/8 blijft gelijk: tijd = starttijd van het audiodeel plus de tijd in het deel, de duur zonder gaten, en naden en onderbrekingen als regels.

**Wachtrij:**
- Er is één wachtrij en één worker, die dezelfde is als voor uitschrijven na Stop. Die twee lopen nooit tegelijk.
- Fragmenten komen tijdens de opname in het transcript met de markering **"voorlopig"** (grijs op het opnamescherm, een gestippeld label in de werkruimte).
- Zijn alle delen klaar, dan vervalt "voorlopig" en volgt de toast "Uitgeschreven op dit toestel".
- **Achterstand:**
  - loopt de worker achter, dan groeit de wachtrij en wordt de rest na Stop afgemaakt; je ziet "Uitschrijven… nog N stukken";
  - boven 20 wachtende vensters (ca. 10 min) worden de nieuwe vensters van dat deel niet meer in het geheugen gehouden (`liveBroken`). Dat stuk wordt na Stop uit de opgeslagen audio uitgeschreven;
  - zo blijft het geheugengebruik begrensd (ca. 2 MB per venster).

**Bewaren en herstel:**
- Per audiodeel houdt `s.live` bij tot welke seconde er doorlopend is uitgeschreven; dat wordt samen met de fragmenten elke 3 s in IndexedDB opgeslagen.
- **Na een crash of herladen:**
  - de al uitgeschreven tekst blijft staan;
  - het aantal opgeslagen stukjes per deel wordt opnieuw geteld (`repairSegs`);
  - de rest wordt automatisch uit de opgeslagen audio uitgeschreven, alleen vanaf `s.live` en alleen als de toestemming voor het model er al is.
- **Toestemming voor het model:**
  - is er nog geen toestemming, dan wacht de wachtrij. Op het opnamescherm staat dan "Spraakmodel downloaden" (niet blokkerend);
  - zonder actie volgt na Stop (en het 10-s-venster) dezelfde toestemmingsdialoog als in fix-11;
  - weigeren betekent: na Stop handmatig via **Uitschrijven**.
- **Instelling "Uitschrijven tijdens opname"** (standaard aan, met de uitleg dat het meer batterij kost). Uit = het gedrag van fix-11: alles na Stop, met een voortgangsbalk en Annuleer.
- Na Stop blijft het 10-s-venster voor **Verder opnemen** bestaan. De wachtrij loopt intussen gewoon door.

## 3. Sneller rekenen

**(a) WebGPU:**
- Als `navigator.gpu` een adapter geeft, laadt de worker Whisper met `device: 'webgpu'` en **dtype encoder fp32 / decoder q4**. Dat is de gebruikelijke combinatie voor Whisper op WebGPU in transformers.js: fp16 geeft op veel mobiele GPU's precisieproblemen, en q4 maakt de decoder klein en snel.
- Daarvoor is de asyncify-variant van ONNX Runtime nodig. Die staat nu ook in `vendor/ort/` (27 MB) en wordt alleen bij WebGPU geladen.
- **Automatische terugval:** mislukt WebGPU, dan meldt de worker `webgpu_failed`. De app start dan een nieuwe worker met WASM en onthoudt die keuze (`forceWasm`).
- Let op: het WebGPU-model gebruikt andere bestanden (fp32 encoder en q4 decoder) dan WASM (q8). Bij de eerste keer volgt een eigen download, die groter is dan bij WASM [A, controleren op de laptop].

**(b) WASM met meerdere threads:**
- De service worker voegt aan alle eigen responses `Cross-Origin-Opener-Policy: same-origin`, `Cross-Origin-Embedder-Policy: credentialless` en `Cross-Origin-Resource-Policy: same-origin` toe (coi-serviceworker-principe). GitHub Pages kan zelf geen headers zetten.
- Met `credentialless` blijft de CORS-download van het model van Hugging Face werken.
- De worker gebruikt `numThreads = min(4, hardwareConcurrency)` als de context `crossOriginIsolated` is, en anders 1.
- **Eerste bezoek:** pas na de activering van de service worker is de pagina geïsoleerd. De app herlaadt dan **één keer**, maar alleen als dat netjes kan: op het startscherm, zonder opname, zonder lopend uitschrijven en zonder open dialoog. Een `sessionStorage`-vlag voorkomt een herlaadlus.
- Kan het niet direct, dan wordt de app de volgende keer bij het openen geïsoleerd.
- Na **Vernieuwen** (update) herlaadt de app zoals voorheen.

**Instellingen** tonen:
- "Rekenen met: WebGPU (grafische chip) / 4 kernen / 1 kern", met een melding als de app nog niet geïsoleerd is;
- "Snelheid laatste uitschrijven: x× realtime (1 minuut audio in ca. y s)". De worker meet die per opdracht; de waarde staat in `localStorage` bij de modelkeuze.

**Gecontroleerd onder de isolatie-headers:** CSP, manifest, iconen, infopagina's en offline openen werken nog (test_fix9 groen). `Cross-Origin-Resource-Policy: same-origin` op eigen bestanden is geen probleem, omdat alles van hetzelfde domein komt.

## 4. Mini-benchmark
- **Niet mogelijk in deze omgeving.** `huggingface.co` is geblokkeerd, dus het model kan hier niet worden gedownload. Headless Chrome heeft hier bovendien geen WebGPU-adapter (getest: `requestAdapter()` geeft `null`).
- Wel getest:
  - de echte worker laadt `vendor/transformers.js` in de geïsoleerde context;
  - de pagina is `crossOriginIsolated`, met `SharedArrayBuffer` beschikbaar.
- **Dave moet de snelheid meten.** De app toont de gemeten snelheid in Instellingen.

## 5. Gewijzigde bestanden
| Bestand | Wijziging |
|---|---|
| `app.js` | fix-12. Sectie 22f (uitschrijven tijdens de opname) is nieuw. Aangepast: `loadModel` (WebGPU-terugval, backend), `transcribeConv` (begint bij `s.live`, exclusief met de wachtrij, meet de snelheid), het opnamescherm, de transcriptweergave (voorlopig), Instellingen, de opslagvalidatie (`live`, `liveBroken`, `prov`), het herstel bij openen en de isolatie-herlaad |
| `platform.js` | PCM-tap met 16 kHz-downsampling, `pcm`/`pcmend`-events, `setTap`; `registerSW(onUpdate, canReload)` herlaadt alleen na Vernieuwen of als de app het toestaat. De `getUserMedia`-instellingen van de coördinator staan ongewijzigd |
| `pcm-worklet.js` | Nieuw |
| `transcribe-worker.js` | WebGPU/WASM-keuze, threads, rekentijd en audioduur in het resultaat, `end` per fragment |
| `sw.js` | `digivoice-fix-12`, isolatie-headers, `pcm-worklet.js` in de app-shell |
| `vendor/ort/` | + `ort-wasm-simd-threaded.asyncify.mjs/.wasm`; `vendor/README.md` bijgewerkt |
| `styles.css`, `index.html`, `manifest.webmanifest` | Versie en "voorlopig"-stijl |
| `help.html`, `privacy.html`, `disclaimer.html` | Opnieuw gegenereerd. Help: "Tijdens de opname" en "Uitschrijven op dit toestel", plus "Lukt iets niet?". Privacy: beschrijving (geen nieuwe diensten). Disclaimer: alleen het versie-commentaar |
| `tests/test_fix12.py` | Nieuw |
| `tests/test_fix11.py` | Draait nu met de instelling uit, zodat het fix-11-pad getest blijft |
| `tests/test_fix9.py` | Versie |

## 6. Testresultaten (Playwright, Chrome for Testing 158, headless; nep-microfoon met een toon; gemockte worker met 1,5 s rekentijd per opdracht)

**`tests/test_fix12.py`: 27/27 geslaagd.**

| Onderdeel | Gecontroleerd |
|---|---|
| Isolatie | Cross-origin-isolatie via de service worker; COEP/COOP-headers op eigen responses |
| Tijdens de opname | Eerste venster (26–31,5 s) **tijdens de opname** uitgeschreven en zichtbaar als voorlopig |
| Pauze en Stop | Duur zonder pauze; na Stop alleen de rest, met "nog N stuk"; precies 3 opdrachten (geen volledige herhaling) |
| Ontdubbelen | De overlap van het tweede venster weggelaten; een nieuw deel begint vers |
| Afronding | Daarna niets meer voorlopig; geen extra ronde na het 10-s-venster; `s.live` en `done` per deel; volgorde van de fragmenten |
| Instellingen | Schakelaar aan, batterij-uitleg, "4 kernen", snelheid |
| Herladen | Midden in een opname: al uitgeschreven tekst bewaard; de rest (alleen na `s.live`) automatisch uit de opgeslagen audio; daarna niets meer voorlopig |
| Terugval | WebGPU faalt → WASM-worker, en die keuze wordt onthouden |
| Echte worker | Laadt in de geïsoleerde context |
| Algemeen | Geen CSP-schendingen, geen console-errors |

**Overige suites:**

| Suite | Uitkomst |
|---|---|
| `test_fix11` (met de instelling uit) | 37/37 |
| `test_fix9` | 80/80 |
| `test_digivoice` | 77/77 |
| `test_fix3` | 41/41 |
| `test_fix4` | 50/50 |
| `test_fix5` | 56/56 |
| `test_fix6` | 79/79 |
| `test_fix7` | 30/30 |
| `test_fix8` | 14/14 |

**Keuze:** automatisch verder uitschrijven na herladen gebeurt alleen als "Uitschrijven tijdens opname" aanstaat. Uit = exact het gedrag van fix-11 (handmatig via **Uitschrijven**).

## 7. Op de A54 en de laptop te testen
1. **Na het bijwerken:** sluit de app en open hem opnieuw (of hij herlaadt één keer vanzelf op het startscherm). Instellingen moeten dan "Rekenen met: … kernen" of "WebGPU" tonen, niet "1 kern".
2. **A54:** een gesprek van 2–5 minuten opnemen.
   - Verschijnt de tekst om de ~30 s (voorlopig)?
   - Hoe lang duurt het na Stop nog?
   - Welke snelheid toont Instellingen?
   - Loopt de wachtrij achter ("nog N stukken")?
   - Hoe is het met de warmte en de batterij?
3. **Laptop:** hetzelfde. Wordt WebGPU gebruikt, wat is de snelheid, en hoe groot is de extra download van het WebGPU-model?
4. **Robuustheid:**
   - midden in een opname de app sluiten of herladen: blijft de voorlopige tekst staan en volgt de rest automatisch?
   - pauze, verder opnemen en een onderbreking (app-wissel) tijdens het uitschrijven.
5. **"Uitschrijven tijdens opname" uit:** dan geldt het gedrag van fix-11 (alles na Stop).
6. **Na de isolatie:** werken modeldownload, infopagina's, installeren en offline openen nog?
