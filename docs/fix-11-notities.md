<!-- Versie: fix-11 -->
# DigiVoice fix-11: notities van de bouw-agent (route 2: opnemen + lokaal uitschrijven)

| Versie | Basis | Datum |
|---|---|---|
| fix-11 | fix-10 (PWA + icoon C), `docs/route2-plan.md` §2, besluiten 32/33/35, test van Dave op de A54 | 2026-12-09 |

## 1. Aanleiding
Op de A54 piepte live opnemen via Web Speech continu. Android speelt bij elke start en stop van de spraakherkenning een systeempiep, en de app herstartte na stilte. Na 58 s stond er bovendien geen tekst. Een webapp kan die piep niet onderdrukken.

**Nieuwe standaard (besluit 37, toegevoegd in `docs/ontwerp.md`; besluit 32 bijgesteld):** opnemen met MediaRecorder en daarna lokaal uitschrijven met Whisper, ook als het gesprek niet vertrouwelijk is. Live meelezen blijft een keuze.

## 2. Wat is gebouwd

**Opnemen** (`platform.js` → `makeRecorder`, met dezelfde interface als de spraak-adapters):
- `getUserMedia` (echo- en ruisonderdrukking, AGC, mono) met MediaRecorder. Formaat: `audio/webm;codecs=opus` (32 kbit/s), met terugval naar `audio/webm`, `audio/mp4` of `audio/ogg`.
- Geen herstarts en geen piepjes.
- **Elke 10 s gaat een stukje direct naar IndexedDB** (`audio:<deel>:<nr>` in de bestaande store `kv`). Bij een crash of app-wissel gaat hooguit het laatste stukje van 10 s verloren.
- **Audiodelen:**
  - elke start (Start, Hervat na pauze of onderbreking, Verder opnemen) begint een nieuw, los afspeelbaar deel;
  - een lange opname wordt elke 5 minuten automatisch in een nieuw deel gesplitst. Dat houdt het ontsleutelen bij het uitschrijven op de telefoon klein (ca. 19 MB PCM per deel);
  - per deel bewaart het gesprek `{id, t (opnametijd bij de start), ms, mime, size, chunks, done}`.
- **Logica van fix-7/8 ongewijzigd:** één gesprek, de duur zonder gaten, naden en onderbrekingsregels. Bij verbergen of een beëindigd microfoonspoor volgt dezelfde onderbrekingslogica: het deel stopt netjes en bij terugkomst start een nieuw deel.
- **Opnamescherm:**
  - timer;
  - **niveaumeter** (AnalyserNode, wortelschaal);
  - de uitleg "De tekst komt na Stop…";
  - markeringen en notities met tijd werken gewoon;
  - na 10 s zonder geluid de melding "Geen geluid. Staat de microfoon aan?".

**Uitschrijven** (`transcribe-worker.js`, een module-worker):
- **transformers.js 4.3.2** (`@huggingface/transformers`), gekozen omdat 4.3.2 de laatste stabiele versie is en de bundel zonder problemen laadt. Zelf gehost in `vendor/transformers/`.
- **ONNX Runtime-WASM** (CPU, `ort-wasm-simd-threaded.mjs/.wasm`, 14 MB, de versie 1.31.0-dev die bij transformers 4.3.2 hoort) in `vendor/ort/`. Versies en licenties staan in `vendor/README.md`.
- 1 thread: GitHub Pages kan geen COOP/COEP-headers zetten, dus SharedArrayBuffer is niet beschikbaar. Geen WebGPU (keuze voor robuustheid).
- `useWasmCache=false`, zodat er geen `blob:`-import nodig is.
- **Model:** `onnx-community/whisper-base`, gequantiseerd (q8, encoder + decoder), standaard. `whisper-small` kan als optie in Instellingen ("alleen aanbevolen op laptop").
- **Taal:** NL = `dutch`, EN = `english`, Automatisch = Whisper herkent de taal zelf.
- **Verwerking:**
  - per audiodeel ontsleutelen naar 16 kHz mono (`OfflineAudioContext`) in de hoofdthread en overdragen aan de worker;
  - de worker knipt in vensters van 30 s, op het stilste punt in de laatste 3 s, zodat woorden zo min mogelijk worden afgebroken;
  - stille vensters worden overgeslagen, dat voorkomt verzonnen tekst;
  - `return_timestamps` geeft fragmenten met tijd.
- Het resultaat gaat in de bestaande transcriptstructuur, met de tijd gelijk aan de starttijd van het deel plus de tijdstempel. Transcript, zoeken, corrigeren, sprekers en export werken daardoor gewoon.
- Ruis-tokens zoals `[BLANK_AUDIO]` en "(muziek)" worden weggefilterd.
- **Start:** na Stop wacht de app 10 s, het venster voor "Verder opnemen". Verder opnemen annuleert de wachtende transcriptie.
- **Voortgangsbalk:**
  - eerst "Spraakmodel downloaden… 35% (28 MB)";
  - daarna "Uitschrijven… 35% · nog ca. 2 min" (schatting op basis van de verstreken tijd);
  - **Annuleer** stopt de worker; de knop **Uitschrijven** hervat later, alleen voor de delen die nog niet klaar zijn;
  - het scherm blijft aan (Wake Lock).
- **Spraakmodel:**
  - eenmalige toestemmingsdialoog: "Het spraakmodel (Whisper base, ca. 80 MB) wordt eenmalig gedownload van Hugging Face … Er gaat geen audio naartoe … Advies: gebruik wifi". De toestemming en de modelkeuze staan in `localStorage` (`digivoice.spraakmodel`);
  - transformers.js bewaart het model in de Cache API (`transformers-cache`), waarna uitschrijven offline werkt;
  - Instellingen tonen "Model: op dit toestel / nog niet gedownload".
- **Foutafhandeling:** lukt de download niet, dan verschijnt "Het spraakmodel kon niet worden gedownload. Controleer je internetverbinding … Je audio is bewaard." met **Opnieuw**. Er wordt niet automatisch opnieuw geprobeerd.

**Audio bewaren (besluit 33):**
- De regel `audioCleanup`: audio wordt automatisch verwijderd zodra **alle delen zijn uitgeschreven én er een verslag is gemaakt** (`reportMadeAt`), tenzij **Audio bewaren** (pin) aanstaat.
- `reportMadeAt` wordt al gezet in `makeReport` bij een volledig verslag. Zodra fix-12 de Claude API brengt, klopt de regel dus vanzelf. Tot die tijd blijft de audio staan tot Dave hem zelf verwijdert (of tot het gesprek na 30 dagen vervalt).
- **Audiokaart in de werkruimte:**
  - aantal delen en grootte;
  - een `<audio>`-speler (`blob:`, `media-src 'self' blob:`);
  - **Afspelen**, **Audio bewaren** / **Niet meer bewaren**, **Download audio** (het gekozen deel, .webm), en **Audio verwijderen** met bevestiging en een waarschuwing als er nog niet is uitgeschreven.
- **Afspelen vanaf een tijd:** in het transcript wordt de tijd een knop "▶ [mm:ss]" die het juiste deel op de juiste plek afspeelt.
- **Opruimen:**
  - bij wissen van een gesprek, en bij de 30-dagen-opruiming, wordt ook de audio verwijderd;
  - audio zonder gesprek (bijvoorbeeld na een crash vóór het opslaan) wordt bij het openen opgeruimd.
- **Opslagruimte** (`navigator.storage.estimate`) en de totale audiogrootte staan in Instellingen.

**Live meelezen** blijft als keuze onder **Meer opties → Manier van opnemen**: "Live meelezen – Kan piepen op Android; audio gaat naar de spraakdienst van Google". Memo's en log-updates gebruiken nog Web Speech (zie §5).

**Service worker** (`digivoice-fix-11`):
- `transcribe-worker.js` zit in de app-shell;
- `vendor/` gaat cache-eerst in een **aparte, blijvende cache** (`digivoice-vendor-tjs4.3.2-ort1.31`), zodat de 14 MB WASM niet bij elke fix opnieuw wordt gedownload. Ze worden pas bij het eerste uitschrijven opgehaald, niet bij de installatie.

**Overig:**
- **Pages-URL** met hoofdletters (`bruindav.github.io/DigiVoice`) in `docs/ontwerp.md`, `docs/route2-plan.md`, `app.js`, de Help-pagina en de README.
- **README.md** staat weer in de repo-root; in fix-9 was hij per ongeluk in `icons/varianten/README.md` terechtgekomen. Die kopie heb ik laten staan, want `icons/varianten/` is van de UI-agent.
- **Help, Privacy en Disclaimer** zijn bijgewerkt:
  - Help: nieuwe secties "Uitschrijven na de opname" en "Opname terugluisteren en bewaren", plus problemen met de geluidsmeter, het model en de snelheid;
  - Privacy: audio op het toestel, lokaal uitschrijven, en bij Diensten van anderen **Hugging Face (eenmalig het spraakmodel)** naast Google (alleen live meelezen en memo/log);
  - Disclaimer: uitschrijven kan traag zijn; open-source onderdelen en hun licenties.

## 3. CSP
- De pagina-CSP is ongewijzigd en strikt: `script-src 'self'`, `connect-src 'self'`, `media-src 'self' blob:`. De worker is een eigen bestand en valt onder `script-src 'self'`.
- **Over `connect-src` voor Hugging Face:**
  - Het model wordt **in de worker** gedownload.
  - Volgens de CSP-specificatie krijgt een worker zijn policy uit de **headers van zijn eigen script-response**, niet uit de `<meta>`-CSP van de pagina. GitHub Pages zet geen CSP-headers, dus de worker mag `huggingface.co` bereiken zonder de pagina-CSP te verruimen.
  - Ik heb de pagina-CSP daarom **niet** uitgebreid (minimale rechten).
  - transformers.js gebruikt `https://huggingface.co/{model}/resolve/main/…`. Dat stuurt door naar CDN-hosts (`*.hf.co`, bijvoorbeeld `cas-bridge.xethub.hf.co`, of `cdn-lfs*.huggingface.co`).
  - Krijgt route 2 later een CSP via headers (bijvoorbeeld bij een eigen host), dan moet de worker `connect-src 'self' https://huggingface.co https://*.huggingface.co https://*.hf.co` en `script-src 'self' 'wasm-unsafe-eval'` krijgen.
- De test controleert dat er bij opnemen, afspelen en de echte worker **geen CSP-schendingen** zijn.

## 4. Prestatie-spike
- **Niet uitvoerbaar in deze omgeving.** `huggingface.co` is geblokkeerd (proxy 403), dus het Whisper-model kan hier niet worden gedownload. Er is ook geen TTS beschikbaar (`espeak-ng` ontbreekt; gTTS zou een Google-verbinding vragen).
- **Wel getest met de echte bestanden:**
  - de module-worker laadt `vendor/transformers/transformers.min.js` en antwoordt correct ("model niet geladen");
  - bij het laden van het model faalt de download netjes met de bedoelde melding.
- Voor de opname-tests is een toon (WAV, 440 Hz, wisselende sterkte) als nep-microfoon gebruikt.
- **De echte snelheid moet op de A54 en de EliteBook gemeten worden** (zie §6). Verwachting volgens het plan [A]: base q8 op WASM met 1 thread ongeveer 1–3× realtime op de A54, sneller op de laptop.

## 5. Bekende beperkingen en keuzes
- **Memo's en de activiteitenlog** gebruiken nog Web Speech, en piepen dus op Android. Overzetten naar opnemen + Whisper is eenvoudig met dezelfde adapters; voorstel voor een volgende fix (wacht op Daves oordeel over de snelheid van Whisper).
- Download audio levert het gekozen of eerste deel. Meerdere delen samenvoegen tot één bestand kan niet zonder hercoderen; dat zit niet in deze fix.
- Op Android kan MediaRecorder op de achtergrond soms doorlopen. Bewust stopt de app bij verbergen toch, zodat tijden en gaten kloppen (F13).
- Het model wordt per browser gedownload, dus apart voor Chrome op de telefoon en op de laptop.
- **Testhaak:** `window.__digivoice._reportMade()` zet voor tests "verslag gemaakt". Die haak verdwijnt als fix-12 echte verslagen brengt.

## 6. Testresultaten (Playwright, Chrome for Testing 158, headless; nep-microfoon via `--use-fake-device-for-media-stream` + `--use-file-for-fake-audio-capture`)

**`tests/test_fix11.py`: 37/37 geslaagd.** Getest is:
- standaard "Opnemen, daarna uitschrijven" met live als keuze;
- de niveaumeter beweegt;
- audio-stukjes in IndexedDB;
- de audiokaart;
- na 10 s de toestemming voor het model (Hugging Face, geen audio);
- voortgang van downloaden en uitschrijven (gemockte worker);
- de worker krijgt 16 kHz-audio van de opnameduur, taal automatisch;
- transcript met tijden, ruis-tokens weggefilterd, markering op de juiste plek;
- verder opnemen: duur zonder de gestopte tijd; tweede keer geen toestemmingsvraag; alleen het nieuwe deel uitgeschreven; deel 2 na de naad;
- afspelen vanaf een tijd (het juiste deel); download van de audio;
- pin houdt de audio; zonder pin wordt de audio automatisch verwijderd na transcript + verslag;
- onderbreking (app verborgen) geeft een nieuw deel en automatisch hervatten;
- persistentie na herladen;
- de knop Uitschrijven bij niet-uitgeschreven delen;
- handmatig audio verwijderen;
- Instellingen (model en opslag);
- offline opnemen en uitschrijven met een gemockte modelcache;
- de echte worker met vendor-import;
- een nette melding als het model niet te downloaden is;
- geen CSP-schendingen, geen console-errors.

**Bestaande suites:**

| Suite | Uitkomst |
|---|---|
| `test_fix9.py` | Bijgewerkt: versie, en de Web Speech-test kiest nu "Live meelezen" |
| Route-1-suites op `artifact/index.html` (`test_digivoice`, `test_fix3`–`test_fix8`) | Ongewijzigd |

Uitkomst: `test_fix9` 80/80; `test_digivoice` 77/77; `test_fix3` 41/41; `test_fix4` 50/50; `test_fix5` 56/56; `test_fix6` 79/79; `test_fix7` 30/30; `test_fix8` 14/14. Alles geslaagd.

## 7. Op de A54 (en de EliteBook) te testen
1. **Opnemen:** geen piepjes meer; de niveaumeter beweegt bij praten; 5+ minuten opnemen (deelsplitsing); pauze en verder opnemen.
2. **Spraakmodel:** de toestemmingsdialoog, de download (~80 MB) via wifi met voortgang, en daarna offline uitschrijven (vliegtuigmodus).
3. **Snelheid en kwaliteit:** hoe lang duurt 1 minuut en 10 minuten Nederlands op de A54 (base), en hoe goed is de NL-transcriptie? Op de laptop ook `small` proberen. Dit is de eigenlijke spike (normtijd vaststellen).
4. **App-wissel of scherm uit tijdens de opname:** de onderbreking en daarna hervatten; geen verlies van audio, op hooguit de laatste 10 s na.
5. **Afspelen:** ▶ bij een tijd, Download audio, Audio bewaren, Audio verwijderen; de opslagruimte in Instellingen.
6. **Live meelezen** (Meer opties) werkt nog. De piep is daar bekend en blijft.

## Aanvulling: ruimte-opname
Test Dave: telefoon naast de laptop bij een Teams-gesprek → de stem uit de laptopluidspreker kwam niet in de tekst. Oorzaak: ruis- en echo-onderdrukking van het toestel filteren stemmen op afstand weg. Opname nu met `echoCancellation: false`, `noiseSuppression: false`, `autoGainControl: true`. De app speelt tijdens de opname zelf geen geluid af, dus echo-onderdrukking is niet nodig; Whisper kan zelf goed met ruis om. Live meelezen (Web Speech) kan deze instelling niet gebruiken en blijft dus zwak voor stemmen op afstand.
