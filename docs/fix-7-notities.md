<!-- Versie: fix-7 -->
# DigiVoice fix-7: notities van de bouw-agent

| Versie | Basis | Datum |
|---|---|---|
| fix-7 | fix-6 + feedback Dave (per ongeluk op Stop na Pauze) | 2026-12-09 |

## 1. Wat is gebouwd
1. **Verder opnemen in hetzelfde gesprek.** Bij een gestopt gesprek staat er een knop **Verder opnemen**:
   - bovenaan de werkruimte, naast de titel (primaire knop);
   - bij elk gesprek in de lijst op het startscherm.

   `dictation.start()` wordt synchroon vanuit de klik aangeroepen, net als bij Start en Hervat. Daarna gaat de app naar het opnamescherm. Nieuwe fragmenten komen achteraan in **hetzelfde** transcript. Er blijft dus één gesprek en één verslag.
2. **Naad in het transcript:**
   - De regel heet `[opname gestopt hh:mm – verder opgenomen hh:mm]` (item `seam`) en wordt getoond als een onderbreking (⚠, gele regel).
   - De naad gaat als gat mee in de invoer voor het verslag. AI-regel 10 noemt dit formaat nu expliciet.
   - De kop van het verslag telt naden mee in "Opname onderbroken: N keer, totaal X min".
3. **Akkoord:** dat wordt binnen hetzelfde gesprek niet opnieuw gevraagd. Het tijdstip van het oorspronkelijke akkoord blijft staan. Op het opnamescherm staat een wegklikbare hint: "Je neemt verder op in hetzelfde gesprek. Zijn er nieuwe deelnemers? Vraag ook hun toestemming." Taal, type, titel en pseudonimisering blijven ongewijzigd.
4. **Afgeleide resultaten:**
   - Een bestaand verslag (en de vertaling) krijgt `stale`. In het tabblad Verslag verschijnt dan **"Verouderd – het gesprek is aangevuld …"** met de knop **Maak opnieuw**; ook het tabblad Export toont een melding. Er wordt niets weggegooid, zodat handmatige bewerkingen blijven. **Maak opnieuw** gebruikt de bestaande flow, inclusief de waarschuwing als er handmatig is bewerkt.
   - Na verder opnemen staat "Geëxporteerd" weer op niet-geëxporteerd, want er is nieuwe inhoud.
   - **Sprekerschatting – keuze:**
     - Heeft het gesprek al sprekers, dan schat de app **alleen de fragmenten zonder spreker** in (de nieuwe). De laatste 12 fragmenten met een bekende spreker gaan als context mee, met de instructie om dezelfde nummers te gebruiken. Bestaande namen, koppelingen en correcties blijven onaangeroerd.
     - In de sprekerbalk staat dan de knop **"Nieuwe fragmenten inschatten (N)"**.
     - **Opnieuw inschatten** (alles) laat voortaan **handmatig gezette of bevestigde sprekers (`est=false`) staan** en vervangt alleen schattingen. Dat geldt ook buiten verder opnemen.
5. **Per ongeluk gestopt:**
   - Stop vraagt geen bevestiging.
   - Direct na Stop verschijnt 10 s lang de toast **"Opname gestopt · Verder opnemen"**; één tik start de opname weer vanuit die klik. Dit geldt alleen voor gesprekken, niet voor memo's.
   - **Keuze:** de automatische sprekerschatting na Stop start pas **na die 10 s**. De AI-bevestigingsdialoog (modaal) zou de toast anders onbereikbaar maken. Na verder opnemen wordt de wachtende schatting geannuleerd.
6. **Opnamescherm opnieuw ingedeeld:**
   - de grote ronde knop is nu **Pauze** (neutraal: `surface2`, tekstkleur, rand), of **Hervat**/**Start** (accent);
   - **Stop** is een aparte, secundaire, **rood omrande** knop met een vierkantje en het label "Stop", rechts en op afstand;
   - **Notitie** staat links;
   - afstand tussen de knoppen minstens 16 px, alle labels zichtbaar, minstens 44 px; de kleuren komen uit de paletvariabelen;
   - Ctrl+Shift+S blijft Stop.
7. **Demo en plakken:**
   - In demomodus zonder `dictation` wordt verder opnemen een gesimuleerde opname.
   - Na een geplakt transcript werkt verder opnemen als `dictation` er is (of in demomodus). Dan schuift de tijdbasis op (`tShift`), zodat nieuwe tijden achter de geplakte tijden aansluiten.
8. **Tijd en duur:** de tijd loopt op de klok door vanaf de start, net als bij pauze en onderbreking. De timer en de duur lopen dus door en tellen de gestopte periode mee. De naad laat zien hoe lang er niet is opgenomen.
9. **Mislukt verder opnemen** (bijvoorbeeld microfoon geweigerd): het gesprek gaat terug naar "gestopt" en de open naad wordt weggehaald. Bij `not_granted` volgt de bestaande terugval S5.
10. **Help** (sectie "Tijdens de opname") is bijgewerkt volgens de standaard: Pauze en Stop, de toast, **Verder opnemen**, de naad, toestemming voor nieuwe deelnemers en het verouderde verslag.

## 2. Bijvangst (bugfix)
- Sinds fix-5 kwam tijdens een opname letterlijk de tekst "null" in de voettekst. Oorzaak: `replaceChildren(…, null)`. In de inspreekdialoog van memo/log kon hetzelfde gebeuren. Beide zijn opgelost met `filter(Boolean)`.

## 3. Gewijzigde bestanden
- `index.html`: fix-7.
- `tests/test_fix7.py`: nieuw.
- `tests/test_digivoice.py`:
  - versie;
  - de check op de automatische sprekerschatting wacht nu het toast-venster van 10 s af;
  - nieuwe check op de toast.
- `tests/test_fix4.py`, `test_fix5.py`, `test_fix6.py`: alleen de versie-asserties aangepast.
- `docs/fix-7-notities.md`: dit bestand.

## 4. Testresultaten (Playwright, Chrome for Testing 158, headless, gemockte `claude.use`)

| Suite | Uitkomst |
|---|---|
| **`tests/test_fix7.py`** | **30/30** |
| `test_digivoice.py` | 77/77 |
| `test_fix3.py` | 41/41 |
| `test_fix4.py` | 50/50 |
| `test_fix5.py` | 56/56 |
| `test_fix6.py` | 79/79 |

`tests/test_fix7.py` controleert:
- **knoppen op 412 px:** Notitie, Pauze en Stop minstens 44 px groot en minstens 8 px uit elkaar; Pauze is de grote knop en Stop rood omrand;
- **Stop → toast-knop:** de opname loopt weer zonder akkoord-vraag, de hint verschijnt en de timer loopt door;
- **Stop:** één transcript met naad, en de duur loopt door;
- **sprekers:** automatische schatting na 10 s; handmatig benoemen en corrigeren;
- **verslag:** de invoer bevat de naad;
- **verder opnemen via de werkruimte:** het verslag wordt "Verouderd" met **Maak opnieuw** (en blijft staan); de Export-melding verschijnt; de schatting gaat alleen over het nieuwe fragment, met context; handmatige namen en correcties blijven; **Maak opnieuw** haalt de melding weg;
- **startscherm:** knop bij het gesprek;
- **plakken:** verder opnemen na een geplakt transcript, met doorlopende tijden;
- **demomodus:** gesimuleerd verder opnemen;
- geen "null" in de voettekst en geen console-errors.

## 5. Open punten
- **Sprekernummering:** het taalmodel kan bij nieuwe fragmenten ondanks de context een ander nummer kiezen. Dat blijft zichtbaar als schatting (~) en is per fragment te corrigeren.
- **Vertaald verslag:** bij **Maak opnieuw** vervalt de oude vertaling, net als eerder bij Opnieuw maken. Daarna is opnieuw vertalen nodig.
