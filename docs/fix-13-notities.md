<!-- Versie: fix-13 -->
# fix-13: uitschrijven houdt de opname bij, één statusregel, technische details

## Aanleiding
Test van Dave op de A54 met fix-12: WebGPU werkt (1,8× realtime). Toch groeide de wachtrij tijdens een opname van 5 minuten met één venster per ~30 s, tot 9. Na Stop zag hij eerst "Uitschrijven… nog 6 stukken" en daarna "Audio voorbereiden…". Scherm aan houden stond op "nog niet geprobeerd".

## Gevonden oorzaak
1. **Hoofdoorzaak: een achtergrondtaak blokkeerde de wachtrij.** Bij het openen van de app schrijft `resumePending` oudere, nog niet afgemaakte gesprekken uit (`transcribeConv`, `ui.trBusy`). `pumpLive` deed niets zolang `ui.trBusy` gezet was. Startte je tijdens die taak een opname, dan stond de live-wachtrij de hele opname stil: precies +1 per ~30 s.
   - Na Stop werkte eerst de wachtrij af ("nog 6 stukken"), daarna de rest uit de opgeslagen audio ("Audio voorbereiden…").
   - De nieuwe test bootst dit na: zonder de fix loopt de wachtrij in 3 minuten op tot 6, met de fix blijft hij ≤ 1.
2. **Vensters van 31 s kostten soms twee Whisper-passes.** Het eigen deel was tot 30 s, plus 1 s overlap. De worker knipte alles boven 30 s af in 30 s plus een staartje, en elk staartje kost een volledige encoder-pass van 30 s.
   - Nu is het eigen deel ≤ 28 s, plus 1 s overlap, dus ≤ 30 s en één pass.
   - De worker verdeelt langere audio in gelijke vensters: 31 s wordt 13,8 + 17,2 en niet 30 + 1.
3. **De wake lock werd niet vanuit de klik aangevraagd**, en de status ging verloren na herladen. Een achtergrondtaak (`transcribeConv` → `wakeOff`) kon hem tijdens een opname ook loslaten.
   - Nu wordt hij aangevraagd in de klik op Start, Hervat en Verder opnemen.
   - Hij wordt opnieuw aangevraagd bij 'release' zolang er wordt opgenomen.
   - `wakeOff` doet niets zolang er wordt opgenomen.
   - De status wordt bewaard in de technische details.
4. Kleiner punt: de niveaumeter draaide met 60 fps en een CSS-transitie, wat concurreert met WebGPU. Nu ververst hij 10× per seconde zonder transitie.
5. Gevonden tijdens het testen: na een fout bij het uitschrijven achteraf startte `kickPending` het uitschrijven direct opnieuw, een lus. Nu gebeurt er na een fout niets automatisch; de gebruiker ziet de knop "Uitschrijven hervatten".

## Wat er veranderd is
- **Voorrang voor de opname** (`yieldTranscribe`): bij het starten van een opname stopt een lopende uitschrijving van een ander gesprek stil, zonder melding. Na de opname gaat die vanzelf verder (`kickPending`). In de technische details staat dan een regel "voorrang".
- **Eén statusregel met balk** (`#trstatus`) op het opnamescherm en in de werkruimte. De teksten:
  - tijdens de opname: "Tekst loopt ~40 s achter." of "Tekst is bijna bij.";
  - na Stop: "Uitschrijven: 3:30 van 6:09 klaar · ca. 1 min te gaan" (of "· begint zo"), met de knop Annuleer;
  - bij het downloaden van het model: "Spraakmodel downloaden: X% (MB)".
  - De knop "Uitschrijven hervatten" verschijnt alleen als het echt vastzit of bij een fout.
  - Er staat geen jargon meer in (stukken, audiodelen, wachtrij).
- **Opnamekaart**: "Opname · 6:09 · 1,4 MB", zonder aantal delen.
- **Eigen speler**: één tijdlijn over alle opnamestukken. Hij toont direct de echte duur ("0:00 / 6:09") en niet "0:00 / 0:00" zoals bij webm zonder duur. Tikken op een tijd springt naar het juiste stuk, en aan het eind van een stuk gaat hij door met het volgende. De download bevat alle stukken.
- **Instellingen → Technische details**:
  - Per venster staan er een tijdstip, fase (opname, na stop, achteraf, voorrang of fout), deel, starttijd, lengte, wachttijd, rekentijd, ×realtime, backend, het aantal wachtende vensters en een eventuele fout.
  - Bovenaan staan backend, isolatie, kernen, WebGPU, scherm aan houden en de grootste wachtrij van de laatste opname.
  - Met de knoppen Kopieer en Wis log.
  - Er staat geen gespreksinhoud in. Het wordt bewaard in localStorage (`digivoice.diagnose`, de laatste 80 regels).
- De wachtrijmaat telt alleen vensters die wachten, dus niet het venster dat in bewerking is.
- Help en Privacy zijn bijgewerkt: statusregel, voorrang, technische details en waar de meetgegevens staan.

## Tests (headless Chrome, Playwright)
- `tests/test_fix13.py`: 28/28. Het gebruikt een nepklok, een nep-AudioWorklet en een gemockte worker met 0,55 s rekentijd per 1 s audio (audio boven 30 s kost meer passes). Getest wordt:
  - een opname van 6 minuten met segmentrotatie na 5 minuten: de wachtrij blijft ≤ 1 en alle vensters zijn ≤ 30 s;
  - de teksten van de statusregel, en geen jargon;
  - de breedte van 360 px;
  - dat de wake lock bij Start wordt aangevraagd en na afloop losgelaten;
  - dat de speler de duur toont die gelijk is aan de opnameduur;
  - de kaart zonder aantal delen;
  - de technische details, zonder gesprekstekst;
  - dat "Uitschrijven hervatten" alleen verschijnt als het vastzit, en dat het daarna werkt;
  - het A54-scenario (oud gesprek op de achtergrond plus een nieuwe opname): voorrang, de wachtrij blijft ≤ 1 en het oude gesprek wordt daarna afgemaakt. Zonder de fix faalt deze test.
- Bijgewerkt voor de nieuwe UI: test_fix9 80/80, test_fix11 37/37, test_fix12 27/27.
- Route 1 (artifact): test_digivoice 77/77, fix3 41/41, fix4 50/50, fix5 56/56, fix6 79/79, fix7 30/30, fix8 14/14.

## Wat Dave kan testen
1. Op de A54 de app openen, wachten tot de update er is (versie fix-13 in de header) en een opname van 5–6 minuten maken. Tijdens de opname hoort "Tekst loopt ~30 s achter" te staan, of minder.
2. Daarna Instellingen → Technische details → Kopieer, en de tekst doorsturen. Daarin staan per venster de wachttijd en de rekentijd. De "grootste wachtrij" hoort 0 of 1 te zijn, en bij Scherm aan houden hoort "werkt" te staan.
3. De speler in de werkruimte hoort direct de duur te tonen.
