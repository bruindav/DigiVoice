<!-- Versie: fix-11 -->
# DigiVoice – Plan overstap naar route 2 (PWA op GitHub Pages)

| Versie | Status | Product owner | Datum |
|---|---|---|---|
| fix-8 | Concept, ter beslissing | Dave | 2026-12-09 |

Basis: `docs/ontwerp.md` (besluiten t/m 30), fix-notities 2–7, `docs/standaard-help-privacy-disclaimer.md`. **[A]** = aanname, nog te verifiëren (meestal in een spike in fix-9/fix-10).

## 1. Doel

Nieuwe projectinstructie (alle apps van Dave): *elke app is installeerbaar met een icoon, toont na installatie geen URL-balk en sluit niet bij één keer de terugknop indrukken.* Een Claude-artifact kan dat niet: het draait in een iframe op claude.ai, zonder eigen manifest of service worker. Daarom komt DigiVoice als **PWA op `https://bruindav.github.io/DigiVoice/`**, net als Daves andere apps (bv. QR Lezer). Als bijkomend voordeel kan route 2 echte audio opnemen en lokaal transcriberen.

| Functie | Route 1 (artifact, nu) | Route 2 (PWA) | Verandering |
|---|---|---|---|
| Opnemen | Alleen tekst via `dictation`, geen audiobestand | MediaRecorder (audio, Opus/WebM) **en/of** live spraakherkenning | Audio kan nu; opslag alleen lokaal en optioneel |
| Transcriptie | `dictation` (live, waarschijnlijk spraakdienst van de browser, A1) | Per gesprek kiezen: live Web Speech **of** opnemen + lokaal Whisper (§2) | Privé-optie zonder dat audio het toestel verlaat |
| Sprekers | Schatting door Claude op tekst | Idem; lokale diarisatie op audio later (ontwerp A8) | Eerst gelijk |
| Verslag, vragen, vertalen, netjes maken, sprekerschatting | `sample` onder Claude-abonnement | Claude API met Daves eigen sleutel (§3) | Kost geld; prompts en adapter blijven hetzelfde |
| Opslag | Gesprekken in geheugen; memo's/log in IndexedDB van het artifact-domein | IndexedDB op `bruindav.github.io`; gesprekken standaard nog in geheugen (besluit 3, zie vraag 5) | Ander domein → data migreren via back-up |
| Export | `downloads` + klembord | Gewone browserdownload + klembord (`ClipboardItem` werkt op https) | Geen sandbox-beperkingen meer |
| Installeren | Niet mogelijk | Manifest + service worker → "Installeren"/"Toevoegen aan startscherm" | Nieuw, eis Dave |
| Terugknop | Ouderpagina claude.ai bepaalt | Eigen bescherming (§4) | Nieuw, eis Dave |
| Offline | Nee (claude.ai nodig) | App-shell, memo's, log, transcript lezen en (met Whisper) transcriberen offline; AI-functies niet | Nieuw |
| Mobiel | Artifact-link in Chrome openen, zoom-trucs (fix-3) | Eigen viewport; automatische schaal uit fix-3 niet meer nodig [A] | Opschonen in fix-12 |

## 2. Transcriptie: opties en voorstel

| | (a) Web Speech API (Chrome) | (b) Whisper lokaal in browser | (c) Betaalde transcriptie-API |
|---|---|---|---|
| Hoe | `SpeechRecognition`, live, partial + final | transformers.js (Whisper) op WASM of WebGPU, na de opname of in blokken van ~30 s | Audio uploaden naar bv. OpenAI-transcriptie |
| Kosten | Gratis | Gratis | Ongeveer $0,003–0,006 per minuut [A, prijs te verifiëren] |
| Privacy | Audio gaat naar de spraakdienst van Google (zelfde als A1) | **Audio verlaat het toestel niet**; alleen het model wordt eenmalig gedownload | Audio verlaat het toestel → botst met uitgangspunt "nooit audio naar buiten" |
| Live | Ja | Nee: achteraf, of met vertraging per blok | Nee (of bijna) |
| Snelheid | Direct | Laptop redelijk; A54 traag [A: schatting 1–3× realtime met base op WASM, meten] | Snel |
| Kwaliteit NL/EN | Goed | tiny (~40 MB) matig in NL; base (~80–150 MB) redelijk; small (~250 MB+) goed maar zwaar voor telefoon [A, groottes afhankelijk van quantisatie] | Goed |
| Scherm uit / andere app | Stopt (zoals nu, F13) | MediaRecorder loopt soms door als de tab op de achtergrond staat; niet gegarandeerd [A, testen op A54] | Idem (b) |
| Offline | Nee | Ja, na het downloaden van het model | Nee |

**Voorstel:** per gesprek kiezen, met een standaard die volgt uit "Vertrouwelijk":
- **Niet vertrouwelijk → (a) Live** (zoals nu; snel, live meelezen). Optioneel tegelijk audio opnemen [A: Web Speech en MediaRecorder tegelijk op de microfoon geeft op Android soms conflicten; testen. Lukt het niet, dan in live-modus geen audio].
- **Vertrouwelijk → (b) Opnemen + lokaal transcriberen.** Tijdens de opname zie je een niveaumeter en tijd, geen live tekst. Na Stop (of per blok) transcribeert Whisper lokaal met voortgangsbalk. Markeringen en notities werken wel live (op tijdstempel).
- **(c) niet in v2**: botst met het uitgangspunt. Alleen heroverwegen als bewuste keuze per gesprek.
- **Modelkeuze:** standaard `base` op laptop en telefoon, instelbaar (tiny/base/small). Het model wordt pas gedownload na bevestiging ("± 100 MB, alleen via wifi aanbevolen") en in de browsercache bewaard.
- **Audio:** MediaRecorder in blokken van 10 s, direct naar IndexedDB (zodat bij onderbreking niets verloren gaat, F13). Na transcriptie wordt de audio **standaard gewist**; optie "Audio bewaren op dit toestel" (zie vraag 4). Audio gaat nooit naar Claude.
- **Bronnen van derden:** transformers.js en het model standaard **zelf hosten** in de repo (geen CDN, geen Hugging Face-verbinding) [A: GitHub Pages staat bestanden tot 100 MB toe; base-model past, small mogelijk niet → dan eenmalig van Hugging Face met melding in Privacy].

## 3. AI via de Claude API met Daves eigen sleutel

**Aanroep:**
- **Direct vanuit de browser** (voorstel), met de header `anthropic-dangerous-direct-browser-access: true`. Eenvoudig, geen server, past bij GitHub Pages. Risico: de sleutel staat in de browser en een XSS-lek kan hem stelen.
- **Eigen kleine proxy** (bv. Cloudflare Worker): de sleutel staat op de server, maar dan moet de proxy zelf beveiligd worden (anders kan iedereen op Daves kosten Claude gebruiken). Extra onderhoud en een extra dienst die de tekst ziet. Niet voor v2; wel optie als de app voor anderen wordt.

**Sleutelbeheer:**
- Invoerscherm in Instellingen ("Claude API-sleutel"), veld als wachtwoord, knop **Testen** (kleine aanroep) en **Wis sleutel**.
- Alleen lokaal (IndexedDB), nooit in repo, export, back-up-.json of logs. Getoond als `sk-ant-…abcd`.
- Waarschuwing bij invoer: "Iedereen met toegang tot dit ontgrendelde toestel kan je sleutel gebruiken. Stel een bestedingslimiet in bij Anthropic." Advies: aparte sleutel "digivoice" met een laag maandbudget.
- Zonder sleutel: AI-functies uit met uitleg; opnemen, transcriberen, memo's, log en export werken gewoon.
- **Bescherming tegen XSS/sleuteldiefstal:** strikte CSP via `<meta http-equiv="Content-Security-Policy">` (GitHub Pages kan geen headers zetten): `default-src 'self'; connect-src 'self' https://api.anthropic.com; script-src 'self' 'wasm-unsafe-eval'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'`. Geen inline scripts meer (JS in eigen bestanden), geen externe scripts, bestaande regels behouden (geen `innerHTML`/`eval`, eigen Markdown-renderer). [A: `wasm-unsafe-eval` nodig voor Whisper; `frame-ancestors` werkt niet via meta.]

**Modelkeuze (voorstel, instelbaar):**

| Taak | Model |
|---|---|
| Verslag, vertalen | Actueel Sonnet-model (kwaliteit) |
| Vragen over het gesprek | Sonnet |
| Sprekerschatting, memo netjes maken, taaldetectie | Actueel Haiku-model (snel, goedkoop) |

**Kosten-indicatie [A, prijzen te verifiëren op de Anthropic-prijspagina]:** 1 uur gesprek ≈ 10.000 woorden ≈ 15.000 tokens. Verslag met Sonnet ≈ 15k in + 2k uit ≈ $0,05–0,10; sprekerschatting met Haiku een paar cent; vragen ≈ $0,05 per vraag bij lang transcript. Reken op **€0,10–0,25 per uur gesprek** inclusief een paar vragen; bij 20 gesprekken per maand ruim onder €10.

**Hergebruik:** de bestaande prompt-adapter (regels 1–11, `<transcript>`-tags, pseudonimiseren, delen van 40.000 tekens, streaming, Stop) blijft gelijk; alleen de transportlaag wisselt van `sample` naar `fetch` met SSE-streaming. Foutafhandeling: 401 (sleutel ongeldig), 429 (limiet, niet automatisch opnieuw), 529/overbelast, geen netwerk.

## 4. PWA-eisen

| Onderdeel | Eis |
|---|---|
| Manifest `manifest.webmanifest` | `name` "DigiVoice", `short_name` "DigiVoice", `start_url` en `scope` `/digivoice/`, `display: standalone`, `theme_color` en `background_color` uit het standaardpalet, `lang: nl`, iconen 192 en 512 px (PNG) **plus maskable**-variant, `apple-touch-icon` 180 px |
| Service worker `sw.js` | Cachet de app-shell (html, css, js, iconen, info-pagina's); netwerk-eerst voor `index.html`, cache-eerst voor de rest; nooit `api.anthropic.com` of gebruikersdata cachen. Nieuwe versie → melding "Nieuwe versie beschikbaar – Vernieuwen" (niet tijdens een opname). Cachenaam bevat fix-N |
| Installatie | Help-sectie "Installeren als app": Android Chrome ⋮ → *App installeren*; laptop Chrome/Edge installatie-icoon in de adresbalk. Eigen knop **Installeren** via `beforeinstallprompt` waar beschikbaar |
| Terugknop | Na de eerste tik in de app één `history.pushState` als "wacht"-stap [A: Chrome negeert stappen zonder gebruikersactie]. Bij `popstate` op het startscherm: toast **"Druk nogmaals op terug om te sluiten"**, stap opnieuw zetten; tweede keer binnen 2 s → sluiten toestaan. In andere schermen: terug = naar vorig scherm. **Tijdens opname nooit sluiten**: eigen dialoog "Opname loopt. Stoppen?" (bestaat al uit fix-2), stap blijft staan |
| Scherm aan | Wake Lock tijdens opname en transcriptie, opnieuw aanvragen bij `visibilitychange` (werkt in Chrome op https; geen sandbox-twijfel meer, ontwerp A11) |
| Opslag | `navigator.storage.persist()` aanvragen na installatie (ontwerp A14); status in Instellingen |
| Offline | Duidelijke melding "Offline – AI-functies niet beschikbaar"; de rest werkt |

## 5. Help, Privacy en Disclaimer

- Losse pagina's `help.html`, `privacy.html`, `disclaimer.html` met gedeelde `info.css`, exact volgens de standaard (zoals QR Lezer). De `#help`-routes uit fix-5/6 worden doorverwijzingen.
- **Help**: secties uitbreiden met *Installeren als app*, *Transcriptie kiezen (live of privé)*, *Claude-sleutel instellen*, *Je gegevens meenemen uit de oude versie*.
- **Privacy** herschrijven. Kort gezegd: "Audio en transcripten blijven op je toestel. Alleen tekst gaat, als je dat vraagt, naar Claude." Sectie **Diensten van anderen**:
  - **GitHub Pages** (hosting; GitHub ziet technische gegevens zoals IP-adres bij het laden) [A: volgens GitHub-privacyverklaring].
  - **Anthropic API** (tekst voor verslag/vragen; via jouw eigen sleutel; API-gegevens worden niet gebruikt voor training volgens de voorwaarden [A, te verifiëren]).
  - **Spraakherkenning van Google** alleen bij de live-modus; bij privé-modus wordt lokaal getranscribeerd.
  - **Hugging Face** alleen als het model niet zelf gehost kan worden (§2).
  - Geen analytics, cookies of externe fonts.
- **Disclaimer**: extra punten *Kosten van je API-sleutel zijn voor jezelf*, *Lokale transcriptie kan fouten maken en traag zijn*.

## 6. Migratiepad in fixes

| Fix | Inhoud | Acceptatiecriteria (kern) |
|---|---|---|
| **fix-9** PWA-schil | Repo-indeling (`index.html`, `app.js`/modules, `styles.css`, `info.css`, info-pagina's, `manifest.webmanifest`, `sw.js`, `icons/`), GitHub Pages aan. Alle route-1-functies via adapters: Spraak = Web Speech (a), AI = tijdelijk uit met melding "AI-functies volgen in de volgende versie" (route 1 blijft daarvoor beschikbaar), Opslag = IndexedDB. Icoon, terugknop, Wake Lock, CSP, Help/Privacy/Disclaimer als losse pagina's | Lighthouse "installable" groen; op A54 en EliteBook installeerbaar, geen URL-balk; terug op start → toast, 2× binnen 2 s sluit; tijdens opname altijd dialoog; offline opent de app; live opnemen werkt; memo's/log terugzetten uit artifact-back-up werkt; CSP blokkeert een test met inline script |
| **fix-10** Opname + Whisper | MediaRecorder in blokken naar IndexedDB, transcriptie-keuze per gesprek (standaard via Vertrouwelijk), Whisper lokaal (self-hosted, WebGPU indien beschikbaar, anders WASM), voortgang, annuleren, audio wissen/bewaren. Spike vooraf: snelheid en kwaliteit op A54 meten | 10 min NL-gesprek op A54 binnen afgesproken tijd getranscribeerd [norm na spike]; geen netwerkverkeer met audio (gecontroleerd in DevTools); bij onderbreking blijft opgenomen audio behouden; audio standaard gewist na transcriptie |
| **fix-11** Claude API | Sleutelscherm, test, wis; transport `fetch` + streaming; modelkeuze per taak; foutafhandeling; kostenindicatie per aanroep in de AI-dialoog | Verslag, vragen, vertalen, netjes maken en sprekerschatting werken zoals in route 1; sleutel nooit in export/back-up (test); 401/429 nette melding; zonder sleutel blijft de rest werken |
| **fix-12** Opruimen | Artifact-specifieke code weg (zoom-trucs fix-3 [A], `sample`/`dictation`/`downloads`, `beforeunload`-varianten), documentatie bijwerken, DigidaveStore-link naar de PWA | Geen verwijzingen meer naar artifact-capabilities; Help/Privacy kloppen met de code; DigidaveStore opent de PWA |

**Artifact-versie:** blijft bestaan (bevroren op fix-7/8, alleen bugfixes) tot route 2 alles kan (na fix-11). Daarna op de artifact-startpagina een melding "Nieuwe versie: bruindav.github.io/DigiVoice – neem je memo's en log mee via Back-up". DigidaveStore wisselt de link in fix-12.

**Data-migratie memo's/log:** het artifact en de PWA hebben een ander domein en dus aparte opslag. Werkwijze: in het artifact **Back-up maken** (.json, F16) → in de PWA **Terugzetten** (samenvoegen). Het back-upformaat krijgt een versieveld; de PWA accepteert de fix-4-indeling. Gesprekken worden niet gemigreerd (staan alleen in geheugen); wel kan een gesprek-.json uit Export worden ingelezen [A: importfunctie bestaat nog niet, voorstel fix-9].

## 7. Open vragen voor Dave

| # | Vraag | Voorstel |
|---|---|---|
| 1 | Icoonontwerp: welk beeld en welke kleur? | Microfoon met tekstregels in de accentkleur, eenvoudige vorm, past bij de andere digidave-iconen; ontwerp door de UI-agent, 3 varianten ter keuze |
| 2 | Standaard transcriptie | Volgt "Vertrouwelijk": niet vertrouwelijk = live (Google), vertrouwelijk = lokaal Whisper; per gesprek te wijzigen |
| 3 | API-sleutel en budget | Jij maakt in de Anthropic Console een aparte sleutel "digivoice" met een limiet van bv. €10 per maand; jij voert hem zelf in de app in (nooit via chat of repo) |
| 4 | Audio bewaren na transcriptie? | Standaard **nee** (wissen na transcriptie); instelling "Audio bewaren op dit toestel" voor wie wil terugluisteren |
| 5 | Gesprekken in route 2 bewaren op het toestel (IndexedDB) of alleen in geheugen zoals nu? | Bewaren op het toestel met wisknop en bewaartermijn 30 dagen; voorkomt verlies bij afsluiten, maar is een wijziging van besluit 3 |
| 6 | Artifact-versie houden? | Ja, bevroren tot fix-11 klaar is; daarna met verwijsmelding laten staan, niet meer onderhouden |
| 7 | Whisper-model | `base` als standaard, `small` alleen op laptop als optie |
| 8 | Direct vanuit browser naar de API (sleutel op toestel) akkoord, of toch een proxy? | Direct vanuit browser met strikte CSP en bestedingslimiet; proxy pas als anderen de app gaan gebruiken |
