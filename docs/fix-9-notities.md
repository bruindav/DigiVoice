<!-- Versie: fix-9 -->
# DigiVoice fix-9: notities van de bouw-agent (route 2, stap 1: PWA-schil)

| Versie | Basis | Datum |
|---|---|---|
| fix-9 | fix-8 + `docs/route2-plan.md` (rij fix-9, §3–5) + besluiten 29–36 + DigiDave-standaard infopagina's | 2026-12-09 |

## 1. Repo-indeling

| Pad | Inhoud |
|---|---|
| `artifact/index.html` | **Bevroren route-1-versie**: inhoud identiek aan `index.html` van fix-8. Alleen regel 1 (versie-commentaar) is aangepast. `VERSION` blijft bewust `'fix-8'`, omdat dit de fix-8-app is; deze publiceert de coördinator als artifact. |
| `index.html` | PWA-schil: CSP-meta, manifest, iconen, `styles.css`, `platform.js` en `app.js`. Geen inline script of stijl. |
| `app.js` | De app. Eenmalig afgeleid van het script in `artifact/index.html`, met gerichte, gecontroleerde vervangingen (zie §2). Vanaf nu is dit de bron voor route 2. |
| `platform.js` | Adapters: spraak (Web Speech), service worker en update, installeren (`beforeinstallprompt`), blijvende opslag (`navigator.storage.persist`). |
| `styles.css` | CSS uit het artifact. De paletregels staan er nu statisch in, omdat CSP `style-src 'self'` een `<style>`-element vanuit JS verbiedt. |
| `manifest.webmanifest`, `sw.js` | Zie §3. |
| `icons/` | `icon-192.png`, `icon-512.png`, `icon-maskable-512.png` en `apple-touch-icon.png` (180) zijn **tijdelijke placeholders**: een microfoon met tekstregels in Nacht-kleuren, gerenderd uit een SVG met Chrome. `logo-mark.png` (64×64) is gekopieerd uit DigidaveStore. `icons/varianten/` (UI-agent) is niet aangeraakt. |
| `help.html`, `privacy.html`, `disclaimer.html`, `info.css` | Infopagina's volgens de standaard (zie §6). |
| `README.md` | Uitleg over route 1 en route 2. |

De omzetscripts staan niet in de repo (`/home/claude/build/make_pwa.py`, `make_info.py`, `make_icons.py`). Een opnieuw bouwen is niet nodig: `app.js` en de HTML-pagina's zijn de bron.

## 2. Adapters en aanpassingen in `app.js`

- **Spraak** (`DVP.makeWebSpeech`, zelfde interface als de artifact-capability `dictation`):
  - `SpeechRecognition` of `webkitSpeechRecognition` met `continuous` en `interimResults`;
  - de taal volgt de taalkeuze van het gesprek: EN = `en-US`, NL en Auto = `nl-NL`; memo's en log gebruiken `nl-NL`;
  - stopt Chrome zelf (stilte of time-out) tijdens een opname, dan **herstart de adapter automatisch**. Dat gebeurt maximaal 5 keer per 10 s en niet als de pagina verborgen is. Daarna volgt de bestaande onderbreking-/hervat-logica (F13), ongewijzigd;
  - `not-allowed` geeft `not_granted`, met de bestaande terugval S5.
- **AI:**
  - `AI_PENDING = true`. Alle AI-knoppen blijven zichtbaar en tonen **"AI-functies volgen in een volgende versie van DigiVoice."** Het gaat om verslag, opnieuw maken, vertalen, vragen en voorbeeldvragen, sprekers inschatten en netjes maken.
  - Er is geen nep-antwoord en er gebeurt geen AI-aanroep.
  - De automatische sprekerschatting na Stop draait niet.
  - De werkruimte toont een korte melding over welke functies volgen.
- **Opslag** (besluit 34):
  - gesprekken staan in IndexedDB (dezelfde database `digivoice`, store `kv`, sleutel `convs`), met localStorage als terugval;
  - elke 3 s wordt opgeslagen bij een wijziging, en daarnaast bij verbergen, `pagehide` en `beforeunload`;
  - **bewaartermijn 30 dagen**, gerekend vanaf de gespreksdatum, of vanaf het importmoment bij een geïmporteerd gesprek. Bij het openen worden oudere gesprekken verwijderd, met een melding;
  - demogesprekken worden niet bewaard;
  - bij het laden worden de gegevens net zo streng gevalideerd als bij import;
  - een gesprek dat midden in een opname werd afgesloten, komt terug als "gestopt";
  - wissen gaat met de bestaande knoppen **Wis** (gesprek) en **Wis alles**.
- **Downloads:** de bestaande terugval (Blob + `<a download>`). **Klembord:** `navigator.clipboard`, ongewijzigd.
- **Teksten:**
  - "Alleen in dit tabblad", "Sluit je dit tabblad…" en verwijzingen naar de Claude-app zijn vervangen door de werkelijkheid van route 2 ("Bewaard op dit toestel (30 dagen)", Chrome/Edge);
  - de lijst heet nu "Je gesprekken";
  - Instellingen tonen route 2, de installatiestatus of -uitleg, "Opslag blijvend: ja/nee", de bewaartermijn en de knop **Gesprek importeren (.json)**.
- **`beforeunload`** waarschuwt alleen nog tijdens een opname, want gesprekken staan nu op het toestel.

## 3. PWA
- **Manifest:**
  - `id`, `start_url` en `scope` zijn `./`; `display` is `standalone`; `lang` is `nl`;
  - theme/background `#121417` (Nacht);
  - iconen 192/512 (`any`) en 512 (`maskable`), plus `apple-touch-icon` via een link in `index.html`.
- **Service worker** (`sw.js`, cachenaam `digivoice-fix-9`):
  - precache van de app-shell, inclusief infopagina's en iconen;
  - **netwerk-eerst** voor navigaties en `index.html`/`app.js`/`platform.js`/`styles.css`, met de cache als terugval;
  - cache-eerst voor de rest;
  - alleen GET en alleen het eigen domein. Gebruikersdata wordt nooit gecachet.
- **Updates:**
  - een nieuwe service worker wacht. De app toont **"Nieuwe versie beschikbaar – Vernieuwen"**, maar nooit tijdens een opname: de melding verschijnt pas na Stop;
  - **Vernieuwen** slaat eerst op, stuurt `SKIP_WAITING` en laadt opnieuw na `controllerchange`;
  - er wordt elk uur op een update gecontroleerd.
- **Installeren:**
  - na `beforeinstallprompt` toont het startscherm een kaart met **Installeren**, en ook Instellingen;
  - komt het event niet, dan toont Instellingen de uitleg "Chrome-menu ⋮ → App installeren" (en het installatie-icoon op de laptop);
  - is de app al geïnstalleerd, dan staat er "geïnstalleerd als app".
- **Terugknop-bescherming:**
  - na de eerste tik of toets pusht de app één wachtstap in de geschiedenis. Schermwissels gebruiken nu `replaceState`, dus de geschiedenis groeit niet;
  - **op een sub-scherm** gaat terug naar het vorige scherm (Instellingen → vorig scherm, memo → memolijst, anders het startscherm) en wordt de wachtstap opnieuw gezet;
  - **op het startscherm** gaat het zo:
    - de eerste druk toont de toast **"Druk nogmaals op terug om te sluiten"** en zet de wachtstap bewust niet terug;
    - een tweede druk binnen 2 s verlaat de app via de browser zelf;
    - na 2 s, of bij de volgende tik, staat de wachtstap er weer;
  - **tijdens een opname** verschijnt altijd de eigen dialoog "Opname loopt. Stoppen?" en wordt de wachtstap teruggezet;
  - een open dialoog wordt met terug gesloten.
- **Wake Lock:** bestaande code (opnieuw aangevraagd bij `visibilitychange`); werkt nu op https zonder sandbox.
- **Blijvende opslag:** `navigator.storage.persist()` wordt bij de eerste tik aangevraagd; de status staat in Instellingen.
- **CSP** (meta, in de app en de infopagina's):

  ```
  default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:;
  connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'none'
  ```

  Inline `style`-attributen staan er niet in. Stijlen die de code dynamisch zet, gaan via de CSSOM (`el.style.cssText`); dat is toegestaan.

## 4. Import
- **Back-up van memo's en log** uit de artifact-versie (.json) terugzetten werkt via de bestaande functie (bij de log en in Instellingen).
- **Gesprek importeren (.json)**, nieuw, op het startscherm en in Instellingen:
  - leest de export-.json uit het tabblad Export (route 1 en 2) en ook het eigen opslagformaat;
  - strikte validatie: alleen bekende soorten items, types en lengtes, max. 20.000 items, max. 10 MB;
  - ongeldige items worden overgeslagen;
  - tekst blijft tekst (XSS-test);
  - een memo/log-back-up die per ongeluk hier wordt gekozen, gaat naar het terugzetten van memo's en log.

## 5. Help, Privacy en Disclaimer
- Losse pagina's volgens de standaard, met exact de QR Lezer-opbouw:
  - de link **"← Terug naar DigiVoice"** (naar `./`);
  - h1 en lead, en een kader;
  - secties met h2 in de accentkleur, zonder inhoudsopgave;
  - "Laatst bijgewerkt: 9 december 2026" bij Privacy en Disclaimer;
  - een voettekst met Help · Privacy · Disclaimer (`aria-current`) en "Meer apps van digidave" met `icons/logo-mark.png`.
- **Inhoud aangepast aan route 2:**
  - geen AI in deze versie;
  - opslag op het toestel (gesprekken 30 dagen);
  - Diensten van anderen: GitHub Pages en Google (spraakherkenning in Chrome);
  - Help-secties "Gesprekken bewaren en wissen", "Back-up en je gegevens uit de oude versie" en "Installeren als app" (inclusief terugknop en update), en als laatste "Lukt iets niet?".
- In de app opent de "?"-knop `help.html`; de voetlinks en Instellingen openen de losse pagina's. Oude links naar `#help`, `#privacy` en `#disclaimer` verwijzen door.
- Vóór het wegnavigeren slaat de app eerst op.

## 6. Testresultaten (Playwright, Chrome for Testing 158, headless; `tests/test_fix9.py` start zelf `python3 -m http.server`)

**`tests/test_fix9.py`: 80/80 geslaagd.**

| Onderdeel | Gecontroleerd |
|---|---|
| Manifest en bestanden | Manifest geldig; iconen bestaan en hebben de juiste maat; alle shell-bestanden bereikbaar |
| Laden, CSP en AI | De PWA laadt (fix-9, IndexedDB, AI pending); CSP-meta strikt, **geen CSP-schendingen** tijdens gebruik; **CSP blokkeert een ingevoegd inline script** |
| Web Speech (gemockt) | `continuous`, `interimResults`, `nl-NL`; live tekst in het transcript; automatische herstart na `no-speech` |
| AI-knoppen | Melding "AI-functies volgen…"; geen nep-antwoord |
| Opslag | IndexedDB-persistentie na herladen; 30-dagen-opruiming met melding, ook uit de opslag |
| Import | Gesprek-.json (ongeldige items overgeslagen, XSS als tekst); memo/log-back-up uit het artifact |
| Terugknop | Tijdens opname de dialoog; sub-scherm → startscherm; startscherm → toast; 2× binnen 2 s → app verlaten; na 2 s weer beschermd |
| Service worker | Actief en de pagina gecontroleerd; cachenaam bevat fix-9; **offline opent de app en `help.html`** |
| Installeren en navigatie | Installatiekaart na een gesimuleerd `beforeinstallprompt`; Instellingen tonen de uitleg en de opslagstatus; de "?"-knop opent `help.html`; `#privacy` verwijst door |
| Infopagina's (412 en 1366) | Structuur volgens de standaard, koppen in de accentkleur, logo geladen |
| Console | Geen console-errors op 412 en 1366 |

**Route-1-suites**, nu op `artifact/index.html` (alleen het pad en het versie-commentaar aangepast): `test_digivoice`, `test_fix3` t/m `test_fix8`. Uitkomst: 77/77, 41/41, 50/50, 56/56, 79/79, 30/30 en 14/14, alles geslaagd.

**Niet automatisch getest:**
- de update-melding (die vraagt een tweede service-worker-versie);
- Wake Lock;
- echte spraakherkenning;
- Lighthouse "installable".

## 7. Nog te testen op de echte A54 (Chrome) en EliteBook
1. **Installeren:**
   - komt `beforeinstallprompt` en werkt **Installeren**;
   - opent de app daarna zonder URL-balk;
   - is het icoon (de placeholder) goed zichtbaar, ook in de maskable-vorm.
2. **Terugknop in de geïnstalleerde app:**
   - toast bij de eerste druk;
   - sluiten bij de tweede druk binnen 2 s;
   - tijdens een opname de dialoog;
   - geen onverwacht sluiten vóór de eerste tik. Chrome negeert een wachtstap zonder gebruikersactie, daarom wordt die pas bij de eerste tik gezet.
3. **Web Speech op de A54:**
   - NL-kwaliteit;
   - gedrag van de automatische herstart bij stilte (soms hoor je een piepje per herstart);
   - onderbreking bij app-wissel of scherm uit, en daarna hervatten.
4. **Wake Lock** tijdens een opname (het scherm blijft aan) en **`storage.persist`** (status in Instellingen, vooral na installatie).
5. **Offline openen** na installatie; de update-melding na de volgende fix (fix-10).
6. **Migratie:** back-up maken in het artifact → terugzetten in de PWA; gesprek-.json uit het artifact importeren.
