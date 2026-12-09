<!-- Versie: fix-8 -->
# DigiVoice fix-8: notities van de bouw-agent

| Versie | Basis | Datum |
|---|---|---|
| fix-8 | fix-7 + besluit Dave: de opnameduur telt alleen de echt opgenomen tijd | 2026-12-09 |

## 1. Besluit en uitwerking
- **De duur telt alleen echt opgenomen tijd.** Pauzes, onderbrekingen en gestopte periodes (tussen Stop en Verder opnemen) tellen niet mee. Dat geldt voor:
  - de timer op het opnamescherm (die staat stil tijdens pauze, onderbreking en stop);
  - de statusregel in de header;
  - de duur in de gesprekkenlijst;
  - "Duur" in de kop van het verslag en dus ook in de exports (Word, Confluence, tekst, .md).
- **Tijdstempels: keuze.** Het voorstel van de opdracht is gevolgd: `[mm:ss]` is de **opnametijd** (zonder gaten).
  - De tijdstempels lopen daardoor gelijk met de getoonde duur.
  - Verwijzingen in verslagen en antwoorden (klik op een tijd → transcript) kloppen: het verslag krijgt dezelfde tijden als het transcript, en `jumpTo` zoekt het fragment met die tijd.
  - De regels voor onderbreking, pauze en naad tonen **kloktijden**:
    - `[onderbreking 10:03–10:05 – niet opgenomen]`
    - `[pauze 10:02–10:07]`
    - `[opname gestopt 10:08 – verder opgenomen 10:18]`

    Zo blijft zichtbaar hoe lang er niet is opgenomen.
- **Techniek:**
  - Per gesprek houdt de app `activeMs` bij (opgetelde opnametijd) en `activeSince` (kloktijd van het lopende opnamestuk, of `null`).
  - `relT(c) = activeMs + (now − activeSince)`.
  - `freezeTime()` wordt aangeroepen bij Pauze, Onderbreking en Stop.
  - `markListening()` zet `activeSince` weer, bij start, hervatten en verder opnemen.
  - `durationMs` = `relT` op het moment van Stop.
  - De `tShift` van fix-7 is vervallen. Na een geplakt transcript of bij een demo wordt `activeMs` zo nodig opgehoogd tot na de laatste tijdstempel, zodat nieuwe tijden aansluiten.
- **Bestaande gesprekken en demo's:**
  - Demo "Overleg planning release 3.2": de fragmenten na de onderbreking van 2 minuten schuiven 2 minuten naar voren (03:42 in plaats van 05:42). De onderbrekingsregel houdt de kloktijden 10:03–10:05. Duur: 5 min in plaats van 7.
  - De andere demo's hebben geen gaten en veranderen niet.
  - Gesprekken van vóór fix-8 zijn er niet, want gesprekken leven alleen in het geheugen van het tabblad.
- **Help** (sectie "Tijdens de opname") heeft een extra zin over wat de timer en de duur tellen.

## 2. Gewijzigde bestanden
- `index.html`: fix-8.
- `tests/test_fix8.py`: nieuw.
- `tests/test_digivoice.py`, `test_fix4.py` t/m `test_fix7.py`: alleen de versie-asserties aangepast.
- `docs/fix-8-notities.md`: dit bestand.
- `docs/route2-plan.md` en `docs/ontwerp.md` zijn niet aangeraakt.

## 3. Testresultaten (Playwright, Chrome for Testing 158, headless, nepklok `page.clock`)

| Suite | Uitkomst |
|---|---|
| **`tests/test_fix8.py`** | **14/14** |
| `test_digivoice.py` | 77/77 |
| `test_fix3.py` | 41/41 |
| `test_fix4.py` | 50/50 |
| `test_fix5.py` | 56/56 |
| `test_fix6.py` | 79/79 |
| `test_fix7.py` | 30/30 |

`tests/test_fix8.py` speelt dit scenario na: 2 min opnemen, 5 min pauze, 1 min opnemen, 3 min onderbreking, 30 s opnemen, Stop, 10 min wachten, Verder opnemen, 1 min, Stop. Gecontroleerd:
- duur na de eerste stop ≈ 3:30;
- na verder opnemen loopt de timer door vanaf 3:30;
- eindduur ≈ 4:30;
- tijdstempels oplopend en binnen de duur;
- naad, onderbreking en pauze met kloktijden;
- de lijst en de verslagkop tonen de duur zonder de gaten;
- klik op een tijd in het verslag springt naar het juiste fragment;
- de demo heeft de juiste tijden en duur;
- geen console-errors.

## 4. Open punt
- Het verschil tussen opnametijd (in `[mm:ss]`) en kloktijd (in de gat-regels) kan even wennen. Daarom noemt de Help-sectie het. Wil Dave in exports ook de kloktijd per fragment zien, dan is dat een uitbreiding voor later.
