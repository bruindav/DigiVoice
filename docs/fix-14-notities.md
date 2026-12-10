<!-- Versie: fix-14 -->
# fix-14: scherm aan tijdens uitschrijven, AI via de Claude API met eigen sleutel

## Aanleiding
Dave testte fix-13 op de A54 met WebGPU, met een opname van 63 minuten. Tijdens de opname ging het goed: de achterstand was maximaal ~2 minuten en de wachtrij 2–5. Na Stop ging de telefoon in slaapstand terwijl het uitschrijven nog liep. Het scherm werd zwart, de pagina bevroor en het werk stopte. Daarnaast wil Dave nu verslagen maken met extra instructies.

## A. Scherm aan tijdens het uitschrijven
- `trPending()` is waar zolang er nog uitgeschreven wordt. Dat geldt bij:
  - de live-wachtrij (`LT.busy` of `LT.queue`);
  - uitschrijven achteraf (`ui.trBusy`);
  - het venster van 10 s na Stop;
  - gesprekken die nog moeten (`_postStopped`).
- `wakeOff()` laat de wake lock niet los zolang `trPending()` waar is. Stop laat hem niet meer direct los.
- De wake lock wordt opnieuw aangevraagd bij 'release' als er nog werk is. `wakeIfIdle()` laat hem los zodra alles klaar is, na `pumpLive` en na `transcribeConv`.
- Dit geldt ook bij "Uitschrijven hervatten" en bij automatisch afmaken na openen, omdat `transcribeConv` de wake lock aanvraagt.
- De statusregel toont "Scherm blijft aan tot het uitschrijven klaar is." Lukt de wake lock niet, dan staat er "Houd het scherm aan tot het uitschrijven klaar is."
- Gaat de app toch naar de achtergrond, dan regelt `resumeAfterHidden()` bij terugkomst het volgende:
  - de wake lock wordt opnieuw aangevraagd;
  - de wachtrij gaat verder, en gesprekken die nog moeten ook (zonder knop);
  - mislukte een opdracht terwijl de app verborgen was (bv. een GPU-fout), dan gaat die één keer automatisch verder (`_resumeOnShow`), dus nooit in een lus;
  - een waakhond controleert of er 90 s na terugkomst nog geen enkel antwoord is gekomen van een opdracht die al vóór het verbergen liep. Is dat zo, dan breekt hij die ene opdracht af en gaat het één keer automatisch verder.
- In de statusregel telt "gaat verder bij terugkomst" als bezig, dus er verschijnt geen hervat-knop.
- Opgelost terwijl ik bezig was: op 360 px liep de koptekst van Instellingen buiten beeld (ook al in fix-13). De titel krimpt nu met een beletselteken.

## B. AI via de Claude API (besluit 36)
- **platform.js** `makeClaudeApi()`: doet `POST https://api.anthropic.com/v1/messages`.
  - Headers: `x-api-key`, `anthropic-version: 2023-06-01`, `anthropic-dangerous-direct-browser-access: true` en `content-type`.
  - De fetch gebruikt `credentials: 'omit'`, `referrerPolicy: 'no-referrer'` en `cache: 'no-store'`.
  - Het antwoord komt binnen als stream (SSE via `ReadableStream`): de tekst bouwt zichtbaar op en het tokengebruik komt uit `message_start` en `message_delta`.
  - Annuleren gaat met `AbortController`.
  - Foutcodes:

    | Situatie | Code |
    |---|---|
    | 401 | `bad_key` |
    | 403 | `forbidden` |
    | 404 | `bad_model` |
    | 413 | `too_large` |
    | 429 | `rate_limited` |
    | 529 of 503 | `overloaded` |
    | 400 met credit/billing | `billing` |
    | 5xx | `server` |
    | netwerkfout | `offline` of `network` |
    | `error`-event in de stream | volgens het fouttype |

  - Elke fout krijgt een Nederlandse melding. Er wordt nooit automatisch herhaald.
- **Instellingen → AI (Claude)** (`#aisec`):
  - een sleutelveld (`type=password`, met label);
  - de knoppen Bewaar, Test (Haiku, `max_tokens` 16; toont "Werkt" met tokens, of de fout) en Wis sleutel;
  - uitleg in stappen: console.anthropic.com, tegoed, bestedingslimiet, sleutel maken;
  - modelkeuze. Voor verslag en vragen is de standaard `claude-sonnet-5-5`, met Opus en Haiku als alternatief. Voor kleine taken (sprekers, memo netjes maken, test) is de standaard `claude-haiku-5-5`.
- **Sleutel**:
  - wordt bewaard in localStorage onder een eigen naam (`digivoice.claude.sleutel`), met uitleg in de app;
  - gaat alleen naar de header van api.anthropic.com;
  - wordt na het bewaren nooit teruggezet in het veld en komt niet in de DOM;
  - zit niet in URL, console, technische details, export of back-up. Back-up en export gebruiken eigen snapshots zonder localStorage.
- **Zonder sleutel**:
  - in de werkruimte staat de melding "Stel eerst je Claude-sleutel in…" met de knop "Naar Instellingen";
  - de AI-knoppen tonen een toast met de actie "Naar Instellingen";
  - er wordt geen aanroep gedaan.
- **Hergebruik uit het artifact**: de prompt- en verslaglogica, vaste regels, sjablonen per type, transcript afgebakend als `<transcript>` (gegevens), pseudonimiseren standaard aan, Engels en vertalen, vragen-chat en memo "Netjes maken".
- **Sprekers**:
  - na het uitschrijven worden de sprekers automatisch ingeschat, één keer per gesprek, alleen met sleutel (`autoSpeakers` in `finalizeProv`);
  - de bevestiging "Dit gaat naar Claude" verschijnt daarbij zoals ingesteld.
- **Extra instructies voor dit verslag**:
  - een veld met meerdere regels (max. 2000 tekens), onthouden per gesprek (`c.instruction`, ook in opslag en import);
  - meegestuurd binnen `<instructies>`, ná de vaste regels, met de tekst dat de vaste regels voorgaan (niets verzinnen, verplichte secties);
  - gepseudonimiseerd als dat aan staat, en tags in de instructie worden geneutraliseerd;
  - onder het verslag staat met welke instructies het is gemaakt;
  - de knop "Opnieuw maken met andere instructies" opent een dialoog.
- **Lange transcripten**:
  - keuze: tot 400.000 tekens (≈ 115k tokens) gaat het transcript in één aanroep; daarboven in delen van 250.000 tekens, die daarna worden samengevoegd;
  - een gesprek van 63 minuten is ongeveer 9–10k woorden (≈ 60–80k tekens, ≈ 20k tokens) en past dus ruim in één aanroep;
  - `max_tokens` is 16.000 voor verslag en vertaling, 4.000 voor vragen en 8.000 voor de JSON van de sprekers;
  - vragen werken over het transcript tot 400.000 tekens.
- **Tokengebruik en kosten**: na elke aanroep staat er een regel met tokens in en uit, het model en "ca. $…". Deze staat onder het verslag, onder de chat, bij de Test en in de toasts van sprekers en memo. Hij is gemarkeerd als schatting. De tarieven staan als constanten met datum in `AI_PRICES` (2026-12-10). **Dit zijn aannames die Dave moet controleren op anthropic.com/pricing.**
- Besluit 33 (audio weg na transcript plus verslag) werkt nu vanzelf: `reportMadeAt` wordt gezet na een volledig verslag.
- **CSP**: `connect-src 'self' https://api.anthropic.com`. Er is niets anders bijgekomen. De service worker onderschept geen verzoeken naar andere domeinen.
- De testhaak `window.__digivoice._reportMade()` is verwijderd. test_fix11 maakt nu een echt verslag via de gemockte API.
- Help, Privacy en Disclaimer zijn bijgewerkt:
  - Help: AI-instellingen, extra instructies, kosten, het scherm dat aan blijft;
  - Privacy: een AI-sectie en Anthropic bij Diensten van anderen, met een voorzichtige formulering over training en een verwijzing naar hun voorwaarden;
  - Disclaimer: "AI kan fouten maken" en dat de kosten voor jezelf zijn.

## Tests (headless Chrome, Playwright)
- `tests/test_fix14.py` 47/47. De API is gemockt met `route.fulfill` en een SSE-body. Getest wordt:
  - CSP: alleen api.anthropic.com extra, en andere domeinen worden geblokkeerd;
  - de testhaak is weg;
  - zonder sleutel: melding, link en geen aanroep;
  - de Test-knop: headers, Haiku en `max_tokens` 16;
  - de sleutel staat niet in DOM, localStorage (behalve onder de eigen naam), back-up, technische details of console;
  - het verslag bouwt op (MutationObserver), `<script>` wordt als tekst getoond, het model is Sonnet, er is één aanroep;
  - de extra instructies staan in de request body, binnen `<instructies>` en ná de vaste regels;
  - opnieuw maken met andere instructies;
  - 401, 429 en 529 geven een nette melding met precies één aanroep, en het vorige verslag blijft staan;
  - de vragen-chat werkt;
  - Wis sleutel werkt;
  - de breedte van 360 px;
  - de wake lock blijft na Stop vast tot de wachtrij leeg is, en de statusregel klopt;
  - achtergrond (hidden) met een fout, dan terug (visible): de wake lock wordt opnieuw aangevraagd, het werk gaat automatisch verder zonder knop en wordt afgemaakt.
- Bijgewerkt: test_fix9 80/80, test_fix11 37/37, test_fix12 27/27, test_fix13 28/28.
- Route 1: test_digivoice 77/77, fix3 41/41, fix4 50/50, fix5 56/56, fix6 79/79, fix7 30/30, fix8 14/14.

## Wat Dave kan testen
1. Een lange opname op de A54, daarna Stop en de telefoon laten liggen. Het scherm hoort aan te blijven tot de statusregel weg is.
2. Tijdens het uitschrijven even naar een andere app en weer terug: het werk hoort vanzelf verder te gaan.
3. Een sleutel maken op console.anthropic.com met een bestedingslimiet, invullen bij Instellingen → AI (Claude) en op Test tikken. Daarna een verslag maken van het gesprek van 63 minuten, met en zonder extra instructies, en de kostenindicatie vergelijken met de console.
4. Controleren of de modelnamen `claude-sonnet-5-5` en `claude-haiku-5-5` bij zijn account beschikbaar zijn. Geeft de Test een 404, dan meldt de app "model niet beschikbaar".
