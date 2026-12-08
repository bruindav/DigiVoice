<!-- Versie: fix-5 -->
# DigiVoice fix-5: notities van de bouw-agent

| Versie | Basis | Datum |
|---|---|---|
| fix-5 | fix-4 (`index.html`) + verzoek Dave: help-, privacy- en disclaimerpagina | 2026-12-08 |

## 1. Wat is gebouwd
- **Drie schermen** in `index.html`: Help, Privacy en Disclaimer. Ze zijn bereikbaar via de hash-routes `#help`, `#privacy` en `#disclaimer`. Alleen platte `#naam` wordt gebruikt, zodat het in een artifact werkt.
  - Bij het laden leest de app `location.hash`.
  - De app reageert op `hashchange` en `popstate`.
  - Bij navigeren via een link wordt de hash gezet (nieuwe geschiedenis-stap). De browser-terugknop werkt dus tussen de pagina's en terug naar de app.
  - De "Terug"-knop in de header (en "Terug naar de app") gaat naar het scherm waar je vandaan kwam. Die haalt de hash weg met `replaceState`. **Geen `history.back()`**, zodat de ouderpagina van de iframe nooit terug navigeert.
  - Een nieuw app-scherm haalt een paginahash ook weg.
- **Bereikbaar via:**
  - de knop **"?"** in de header (44 px, naast Aa en het schildje);
  - links onderaan elke pagina naar de andere twee plus "Terug naar de app";
  - links Help · Privacy · Disclaimer in de footer;
  - knoppen in Instellingen.
  - **Keuze:** de "?"-knop en de footerlinks ontbreken tijdens een opname (S2), en in de werkruimte op smalle schermen. Zo verlaat je de opname niet per ongeluk en past de header op 360 px. Op die smalle werkruimte blijven de footerlinks wel staan.
- **Help** heeft een inhoudsopgave met ankerknoppen (`scrollIntoView`, geen `#`-ankers, want de hash is de route). Er zijn 14 secties met koppen die hun punt noemen:
  - wat DigiVoice is
  - snel starten
  - opnemen en onderbrekingen, met tips
  - transcript
  - sprekers
  - verslag en vertalen
  - vragen
  - exporteren
  - memo's
  - activiteitenlog
  - back-up
  - tekstgrootte en kleuren
  - telefoon: open in Chrome
  - veelgestelde problemen

  De inhoud is gecontroleerd tegen de code van fix-4: knopnamen, gedrag en grenzen (2 MB, ±3 s stilte, 07:00–23:00).
- **Privacy:**
  - in het kort;
  - waar je gegevens staan: gesprekken in het geheugen, memo's en log in de browser, voorkeuren in de browser, nooit audio;
  - wat er naar Claude gaat: alleen tekst, na een actie van jou, standaard gepseudonimiseerd, de log nooit;
  - de spraakdienst van de browser;
  - toestemming en AVG;
  - wissen en exporteren;
  - geen tracking;
  - contact via DigidaveStore (`https://bruindav.github.io/DigidaveStore/`, `target="_blank" rel="noopener noreferrer"`).
- **Disclaimer:**
  - prototype en persoonlijk project van DigiDave, gebruik op eigen risico;
  - AI kan fouten maken, dus altijd controleren;
  - geen garantie op beschikbaarheid of het bewaren van gegevens;
  - geen medisch hulpmiddel;
  - controleer of je opdrachtgever AI toestaat;
  - geen aansprakelijkheid;
  - "laatst gewijzigd 8 december 2026".
- **Instellingen:** de lange privacylijst is vervangen door een korte samenvatting ("Je gegevens in het kort") met knoppen naar de privacyverklaring, de disclaimer en Help.

## 2. Security
- Alle pagina-inhoud is vaste tekst en wordt via `textContent` opgebouwd met de `h()`-helper. Er is geen `innerHTML`.
- De enige externe link is een vaste `https://`-URL met `rel="noopener noreferrer"`.
- De hash wordt alleen vergeleken met een vaste lijst (`help`, `privacy`, `disclaimer`) en nooit in de pagina gezet.

## 3. Gewijzigde bestanden
- `index.html`: fix-5, met de nieuwe sectie "22c. Help, privacy en disclaimer", routering in `go`/`popstate`/`onBack`, header, footer, Instellingen en CSS.
- `tests/test_fix5.py`: nieuw.
- `tests/test_digivoice.py` en `tests/test_fix4.py`: alleen de versie-asserties aangepast.
- `docs/fix-5-notities.md`: dit bestand.

## 4. Testresultaten (Playwright, Chrome for Testing 158, headless)

| Suite | Uitkomst |
|---|---|
| `tests/test_fix5.py` | **54/54** |
| `test_digivoice.py` | 76/76 |
| `test_fix3.py` | 41/41 |
| `test_fix4.py` | 50/50 |

`tests/test_fix5.py` controleert op 412 en 1366 px:
- laden met `#help`, `#privacy` en `#disclaimer` opent het juiste scherm, zonder horizontaal scrollen;
- de "?"-knop zet `#help`;
- de inhoudsopgave scrolt naar de sectie en de hash blijft `#help`;
- de links tussen de pagina's werken;
- de contactlink is `https` met `noopener`;
- de disclaimerdatum klopt;
- de browser-terugknop werkt drie stappen (Disclaimer → Privacy → Help → start);
- de footerlinks werken;
- de header-Terug gaat naar de app en maakt de hash leeg;
- Instellingen toont de korte tekst met link, en Terug gaat naar Instellingen;
- een `hashchange` van buitenaf werkt;
- geen console-errors.

## 5. Open punten
1. In de artifact-iframe van claude.ai is nog niet geverifieerd dat het openen met `…#help` de hash doorgeeft aan de iframe. Gebeurt dat niet, dan werkt de route alleen binnen de app (via de knoppen); dat werkt altijd.
2. De Android-terugknop gaat via de geschiedenis van de iframe. Daarom is dit getest met de browser-terug in Chrome, niet op de A54 zelf.
3. Contact gaat via DigidaveStore. Of daar een contact- of reactiemogelijkheid staat, valt buiten deze repo.
