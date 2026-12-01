<!-- Versie: fix-1 -->
# DigiVoice – Schermontwerp

| Versie | Basis | Datum |
|---|---|---|
| fix-1 | `docs/ontwerp.md` fix-1 (F1–F13, besluiten 1–17) | 2026-12-01 |

Doel: schermen die je tijdens een echt gesprek zonder nadenken bedient. Eén hoofdactie per scherm, status altijd zichtbaar, privacy zichtbaar. Mobiel = Samsung Galaxy A54 in Chrome (360–420 px), laptop = EliteBook (~1366 px). Breekpunt tweekoloms: 1024 px (NFR Laptop).

---

## 1. Schermflow

1. **S0 Start** – kies Demo of Schoon; lijst gesprekken in deze sessie; Wis alles.
2. **S1 Nieuw gesprek** – snel starten: type (laatst gebruikt) -> vinkje "Iedereen is akkoord met opname" -> Start; rest onder "Meer opties"; eventueel **vertrouwelijk-melding**.
3. **S2 Opnemen** – grote Start/Stop, timer, live transcript, markeerknoppen, onderbreking/Hervat.
4. **S3 Gesprek-werkruimte** – tabs **Transcript · Verslag · Vragen · Export** (laptop: Transcript links, rechts Verslag/Vragen/Export).
5. **S4 Privacy & instellingen** – pseudonimiseren, AI-bevestiging, wissen. Bereikbaar via schildje in de header.
6. **S5 Terugval** – geen live spraak: open in Chrome / toetsenbord-dicteren / transcript plakken of uploaden.
7. **Dialogen (in de pagina)** – AI-bevestiging, wissen, onbenoemde sprekers, vertrouwelijk, checklist.

```
            +-----------+
            | S0 Start  |<-----------------------------+
            +-----------+                              |
     Demo /  |       | Nieuw gesprek     open gesprek  |
     Schoon  |       v                       |         |
             |  +----------------+           |         |
             |  | S1 Nieuw       |--Plak/upload-->+    |
             |  +----------------+           |    |    |
             |    | Start opname             |    |    |
             |    v  [vertrouwelijk, indien aan]  |    |
             |  +----------------+  geen spraak   |    |
             |  | S2 Opnemen     |----------> S5 Terugval
             |  +----------------+                |    |
             |    | Stop                          v    |
             |    v                        +-------------------+
             +---------------------------->| S3 Werkruimte     |
                                           | Transcript|Verslag|
                                           | Vragen    |Export |
                                           +-------------------+
                                             | Wis gesprek -> S0
   Header overal: [schild] -> S4 Privacy & instellingen  -> Wis alles -> S0
```

Terug-navigatie: de Android-terugknop gaat één niveau terug (S3 -> S0). Tijdens opname vangt de app "terug" af met de dialoog "Opname loopt. Stoppen?" (niet stil weg).

## 2. Vaste header (alle schermen)

Sticky, 56 px hoog op mobiel, altijd zichtbaar ook tijdens scrollen (US13.6).

```
Mobiel 360 px
+------------------------------------+
| DigiVoice  fix-1  [DEMO]   [schild]|   <- buiten gesprek
+------------------------------------+
| (o) NEEMT OP  12:34        [schild]|   <- tijdens gesprek: status vervangt titel
+------------------------------------+
```

- Status = icoon + woord + tijd, nooit alleen kleur: `(o) NEEMT OP 12:34` (rood), `|| GEPAUZEERD 12:34` (oranje), `! ONDERBROKEN 12:34` (rood, pulseert 5 s, daarna vast), `[] GESTOPT 47:10` (grijs).
- `fix-1` grijs, klein. Tijdens opname op 360 px verhuist `fix-1` naar S4 en de voettekst; `DEMO` blijft altijd staan (zie §6, punt T4).
- Schild-icoon = Privacy & instellingen; toont stip als er niet-geëxporteerde data is.
- Onder de header op S2/S3 een dunne privacyregel: `Alleen in dit tabblad · niets in de cloud bewaard · Wis`.

## 3. Schermen

### S0 Start
- **Doel:** snel beginnen of een gesprek uit deze sessie heropenen. **Hoofdactie:** `Nieuw gesprek`.
- **Inhoud:** keuze Demo/Schoon (eerste keer verplicht, daarna schakelaar), lijst gesprekken (titel, type, duur, badge `Niet geëxporteerd`), secundair `Transcript plakken of uploaden`, `Wis alles` onderaan.
- **States:** leeg ("Nog geen gesprekken in deze sessie"), demo (4 voorbeeldgesprekken, één per type, één Engelstalig), fout (n.v.t.).

```
Mobiel                                 Laptop (gecentreerd, max 720 px)
+------------------------------------+ +------------------------------------------------+
| DigiVoice  fix-1           [schild]| | DigiVoice  fix-1                       [schild]|
+------------------------------------+ +------------------------------------------------+
| Hoe wil je beginnen?               | | Hoe wil je beginnen?                           |
| +--------------+ +--------------+  | | ( ) Demo – voorbeeldgesprekken, geen echte data|
| |    Demo      | |   Schoon     |  | | (o) Schoon – geen voorbeeldgegevens            |
| | voorbeelden  | | eigen gesprek|  | |                                                |
| +--------------+ +--------------+  | | [ + Nieuw gesprek ]  Transcript plakken/upload |
|                                    | |                                                |
| Gesprekken in deze sessie          | | Gesprekken in deze sessie                      |
| > Overleg planning   Verg. 47 min  | | Overleg planning  Vergadering  47 min  [!Niet  |
|   [! Niet geëxporteerd]            | |                                    geëxporteerd]
|                                    | |                                                |
| Niets wordt in de cloud bewaard.   | | Niets wordt in de cloud bewaard. Sluit je dit  |
| Sluit je dit tabblad, dan is alles | | tabblad, dan is alles weg.       [ Wis alles ] |
| weg.                               | +------------------------------------------------+
|                                    |
| +--------------------------------+ |
| |      + Nieuw gesprek           | |  <- duimzone, 56 px hoog
| +--------------------------------+ |
| Transcript plakken     Wis alles   |
+------------------------------------+
```

### S1 Nieuw gesprek ("Snel starten", besluit Dave 2026-12-01)
- **Doel:** binnen 2–3 tikken opnemen; alles behalve toestemming kan achteraf. **Hoofdactie:** grote `Start opname` (uit tot het vinkje staat). Secundair: `Ik heb al een transcript` (naar S5-plakken).
- **Snelle route:** (1) type staat al op het **laatst gebruikte type** (eerste keer: Vergadering) -> eventueel één tik om te wisselen; (2) vinkje `Iedereen is akkoord met opname`; (3) `Start opname`. Dave vraagt de toestemming mondeling; het tijdstip van het vinkje wordt vastgelegd en komt in het verslag.
- **Zichtbaar:** Type (4 compacte tegels, gekozen tegel met vinkje + rand), toestemmingsvinkje, Start, één regel tip (zie checklist).
- **"Meer opties" (ingeklapt, onthoudt niet open/dicht):** Titel (placeholder toont de automatische titel), Taal (NL / EN / Automatisch, standaard laatst gebruikt), `Vertrouwelijk gesprek`, Deelnemers (naam + optioneel rol), Doel/agenda, Datum/tijd. Staat er iets ingevuld, dan toont de kop een samenvatting: `Meer opties · EN · vertrouwelijk · 3 deelnemers`.
- **Automatische titel:** zonder titel `Vergadering 1 dec 14:05` (type + datum + tijd); in S3 bewerkbaar.
- **Contextregels:** bij Vergadering/Interview één grijze regel onder de tegels "Controleer of de opdrachtgever AI-tools toestaat" (besluit 11), geen extra tik. Bij Automatisch (in Meer opties): "Live herkenning start in het Nederlands; de app stelt de taal voor na de eerste zinnen" (A10).
- **States:** knop uit met uitleg eronder "Vink eerst aan dat iedereen akkoord is"; er zijn geen andere verplichte velden, dus geen veldfouten.
- **Na Start:** (1) alleen als Vertrouwelijk aan: dialoog (US1.3) `Toch opnemen` / `Transcript plakken`; (2) microfoonvraag van de browser (alleen eerste keer); (3) S2. Geen verplichte checklist-stap.

```
Mobiel (in 3 tikken: [Vergadering] -> [v] -> Start)
+------------------------------------+
| <  Nieuw gesprek     fix-1 [schild]|
+------------------------------------+
| Soort gesprek                      |
| [Interview  ] [Vergadering v]      |  <- laatst gebruikt staat aan
| [Workshop   ] [1-op-1/tel ]        |
| i Mag dit van de opdrachtgever     |
|   (AI-tools)?                      |
|                                    |
| > Meer opties                      |
|   titel, taal, deelnemers,         |
|   vertrouwelijk                    |
|                                    |
| Tip: zet Niet storen aan en blijf  |
| in deze app.            [Meer tips]|
|------------------------------------|
| [ ] Iedereen is akkoord met        |
|     opname                     *   |  <- 48 px, hele regel tikbaar
| +--------------------------------+ |
| |       (o)  Start opname        | |  <- sticky onderaan, 64 px
| +--------------------------------+ |
|  Ik heb al een transcript          |
+------------------------------------+

Mobiel – "Meer opties" open
| v Meer opties                      |
| Titel   [Vergadering 1 dec 14:05_] |  <- placeholder = automatische titel
| Taal    [ NL | EN | Auto ]        |
| [ ] Vertrouwelijk gesprek          |
| Deelnemers (kan ook achteraf)      |
|  [Naam_______] [Rol (optioneel)_]  |
|  + Deelnemer                       |
| Doel/agenda [__________________]   |
| Datum   [01-12-2026 14:05]         |
```

```
Laptop (gecentreerd, max 720 px; Meer opties open in 2 kolommen)
+------------------------------------------------------------------+
| < Nieuw gesprek                                    fix-1 [schild]|
+------------------------------------------------------------------+
| Soort gesprek  [Interview][Vergadering v][Workshop][1-op-1/tel]  |
| i Mag dit van de opdrachtgever (AI-tools)?                       |
| > Meer opties  (titel, taal, deelnemers, vertrouwelijk)          |
|   Titel [Vergadering 1 dec 14:05]   | Deelnemers (kan achteraf)  |
|   Taal  [NL][EN][Auto]              |  Jan    architect     [x]  |
|   [ ] Vertrouwelijk gesprek         |  + Deelnemer               |
|   Doel/agenda [________________]    | Datum [01-12-2026 14:05]   |
|------------------------------------------------------------------|
| [ ] Iedereen is akkoord met opname *                             |
|                       Ik heb al een transcript  [ (o) Start opname ]|
+------------------------------------------------------------------+
```

**Continuïteits-checklist (US13.1) – geen verplichte stap.** Op S1 staat één regel tip; `Meer tips` opent een bottom sheet (mobiel) of popover (laptop) met de vier punten. Eenmalig per tabblad, alleen op mobiel bij de eerste opname, verschijnt in S2 bovenaan een wegklikbare balk "Tip: Niet storen aan · blijf in deze app · scherm aan · aan de lader [x]" – de opname loopt dan al.

```
Sheet "Meer tips"
+------------------------------------+
| Zo loopt de opname niet vast       |
|  - Zet Niet storen aan             |
|  - Blijf in deze app               |
|  - Vergrendel het scherm niet      |
|  - Leg de telefoon aan de lader    |
|                        [ Sluiten ] |
+------------------------------------+
```

**Achteraf invullen in S3:** titel bewerkbaar in de header van de werkruimte (potlood-icoon, tik = inline bewerken); deelnemers toevoegen en koppelen aan `Spreker N` via de sprekerbalk in tab Transcript (zie hieronder). Bij `Maak verslag` zonder deelnemers geen blokkade, wel de bestaande melding over onbenoemde sprekers.

### S2 Opnemen
- **Doel:** opnemen zonder afleiding. **Hoofdactie:** één grote ronde knop (96 px) onderaan in de duimzone: `Stop` tijdens opname, `Hervat opname` na onderbreking/pauze.
- **Inhoud:** status + timer groot, live transcript (voorlopig grijs cursief, definitief normaal, `[mm:ss]` per fragment), markeerrij `Actie` `Besluit` `Belangrijk` (elk 48 px, met tekstlabel), secundair `Pauze` en `Notitie`. Wake-Lock-melding als niet beschikbaar (permanent geel, US13.2).
- **States:**
  - *Start:* "Luisteren… begin met praten". Na 10 s zonder tekst: "Nog geen tekst. Microfoon aan? [Hulp]" -> S5.
  - *Neemt op:* rood `(o)`, transcript scrollt automatisch mee; scrollt de gebruiker omhoog, dan stopt meescrollen en verschijnt `v Naar nu`.
  - *Gepauzeerd:* oranje `||`, regel `[pauze 14:12]` in transcript, grote knop wordt `Hervat`.
  - *Onderbroken:* zie hieronder.
  - *Taalvoorstel (Auto):* balk "Dit lijkt Engels. [Engels] [Nederlands houden]".
  - *Fout microfoon/geen spraak:* volledige melding met alternatieven (S5), reeds opgenomen tekst blijft.
- **Markering:** tik -> label `[12:31 Besluit]` in transcript + korte toast "Besluit gemarkeerd · Ongedaan maken" (5 s).
- **Stop:** één tik, geen bevestiging (stoppen is veilig, niets gaat verloren) -> S3 Transcript. Daarna start de sprekerschatting automatisch (besluit 15), via AI-bevestiging indien eerste aanroep.

```
Mobiel                                 Laptop
+------------------------------------+ +------------------------------------------------------------+
| (o) NEEMT OP  12:34        [schild]| | (o) NEEMT OP  12:34    Overleg planning   fix-1   [schild] |
| Alleen in dit tabblad · Wis        | +------------------------------------------------------------+
+------------------------------------+ | Live transcript                       | Markeren            |
| Overleg planning · Vergadering     | | [12:02] We moeten de release naar     | [ Actie     ] (A)   |
|                                    | |         januari schuiven.             | [ Besluit   ] (B)   |
| [12:02] We moeten de release naar  | | [12:31 Besluit]                       | [ Belangrijk] (I)   |
| januari schuiven.                  | | [12:33] Petra pakt de planning op…    |                     |
| [12:31 Besluit]                    | |         (grijs cursief = voorlopig)   | Notitie             |
| [12:33] petra pakt de planning op  | |                                       | [________________]  |
|                                    | |                                       | [Voeg toe] (Ctrl+N) |
|              v Naar nu             | |                                       |                     |
+------------------------------------+ |                                       | [ || Pauze ]        |
| [Actie] [Besluit] [Belangrijk]     | |                                       |                     |
|                                    | |                                       |    +---------+      |
|   [||Pauze]   ( STOP )   [Notitie] | |                                       |    |  STOP   |      |
|               96 px               | |                                       |    +---------+      |
+------------------------------------+ +------------------------------------------------------------+
```
Sneltoetsen laptop: `Spatie` werkt niet als stop (te riskant bij typen); wel `Ctrl+Shift+S` stop, `Alt+A/B/I` markeren.

**Onderbroken** (US13.3–13.5, besluit 17):
```
+------------------------------------+
| ! ONDERBROKEN  14:12       [schild]|   <- rood, pulseert 5 s, dan vast
+------------------------------------+
| De opname stopte om 17:42 omdat je |
| de app verliet.                    |
| Je tekst tot dat moment is bewaard.|
| ...                                |
| [onderbreking 17:42–17:44 –        |
|  niet opgenomen]                   |
| [17:41] en dan de kosten… (mogelijk|
|  onvolledig)                       |
| +--------------------------------+ |
| |      (o) Hervat opname         | |
| +--------------------------------+ |
|   Stop en ga naar transcript       |
+------------------------------------+
```
- Normaal gesprek: bij terugkeer automatisch hervatten; toast "Opname hervat · 2 min niet opgenomen" + trilling indien mogelijk (A12). Lukt hervatten niet -> bovenstaand scherm.
- Vertrouwelijk gesprek: nooit automatisch; altijd bovenstaand scherm met `Hervat opname`.

### S3 Gesprek-werkruimte
Mobiel: tabs onder de header `Transcript · Verslag · Vragen · Export` (sticky, 48 px). Laptop (>=1024 px): transcript links (55%), rechts tabs `Verslag · Vragen · Export`. Elke tab heeft één hoofdactie.

```
Laptop 1366 px
+--------------------------------------------------------------------------------------------+
| [] GESTOPT 47:10   Overleg planning · Vergadering · NL   fix-1   [Exporteer v]   [schild]  |
| Alleen in dit tabblad · niets in de cloud bewaard · Niet geëxporteerd               Wis   |
+-----------------------------------------------+--------------------------------------------+
| Transcript   [Zoek_______] 3/12 [^][v]        | [Verslag] Vragen  Export                   |
| Sprekers: ~Spr1=Jan  ~Spr2=?  Spr3=Petra [..] | Sjabloon: Vergadering v   [Maak verslag]   |
|-----------------------------------------------|--------------------------------------------|
| [12:02] ~Spreker 1 (schatting)                | # Overleg planning                         |
|   We moeten de release naar januari schuiven. | Toestemming opname: ja, 01-12 14:00        |
| [12:31 Besluit]                               | Gegenereerd met AI – controleer vóór ...   |
| [12:33] Petra   bewerkt                       | ## Besluiten                               |
|   Petra pakt de planning op.                  | 1. Release naar januari [12:31] ->         |
|   Notitie (aanvulling): budget nog onzeker    | ## Actiepunten                             |
| [onderbreking 17:42–17:44 – niet opgenomen]   | | Wie | Wat | Wanneer | Tijd |             |
+-----------------------------------------------+--------------------------------------------+
```

#### Tab Transcript
- **Doel:** letterlijk teruglezen en corrigeren. **Hoofdactie:** lezen; secundair zoeken.
- **Fragment-acties:** tik op fragment -> actiebalk eronder: `Bewerk` `Spreker` `Notitie` `Splits` `Voeg samen` (mobiel: icoon+tekst, laptop: hover + toetsenbord). Bewerken inline; `Opslaan`/`Annuleer`; kenmerk `bewerkt`.
- **Zoeken:** zoekveld in sticky balk, treffers geel gemarkeerd + onderstreept, teller `3/12`, pijlen vorige/volgende; `Vervang overal…` in menu `⋯`.
- **Titel en deelnemers achteraf:** titel bewerkbaar via potlood in de header. Sprekerbalk heeft `+ Deelnemer` (naam + optioneel rol); deelnemers die in S1 overgeslagen zijn, voeg je hier toe.
- **Sprekers:** balk met sprekerchips; tik op `Spreker 2` -> sheet met deelnemerslijst + `Nieuwe naam` (US11.2). Per fragment `Spreker` -> zelfde lijst, alleen dat fragment (US11.3). Meerdere selecteren via lang indrukken (S).
- **Schatting:** label `~Spreker 1` met stippelrand en tekst "(schatting)" bij het eerste voorkomen per blok; verdwijnt na bevestigen/wijzigen. Knop `Alles klopt` bevestigt per spreker.
- **Notitie:** ingesprongen blok met potlood-icoon, label "Aanvulling", lichte achtergrond, niet cursief (onderscheidbaar zonder kleur).
- **Vertaling (S):** schakelaar `Origineel | Nederlands (AI-vertaling)`; in vertaalweergave is bewerken uit, met uitleg.
- **States:** leeg ("Geen tekst opgenomen. [Plak transcript]"); bezig sprekerschatting (balk "Sprekers inschatten… [Annuleer]", transcript blijft bruikbaar); fout ("Sprekers inschatten lukte niet. [Opnieuw]"); onderbroken = regel `[onderbreking …]` en "mogelijk onvolledig" met waarschuwingsicoon.

```
Mobiel – Transcript
+------------------------------------+
| [] GESTOPT 47:10           [schild]|
+------------------------------------+
|[Transcript] Verslag  Vragen  Export|
| [Zoek in transcript___] 3/12 ^ v   |
| Sprekers: [~Spr 1] [~Spr 2] [+]    |
|------------------------------------|
| [12:02] ~Spreker 1 (schatting)     |
| We moeten de release naar januari  |
| schuiven.                          |
| [Bewerk][Spreker][Notitie][Splits] |
| [12:31 Besluit]                    |
| [12:33] Petra · bewerkt            |
| Petra pakt de planning op.         |
|   / Aanvulling: budget onzeker     |
+------------------------------------+
| [   Maak verslag  ->   ]           |  <- sticky, leidt naar tab Verslag
+------------------------------------+
```

#### Tab Verslag
- **Doel:** verslag volgens sjabloon (§4 ontwerp). **Hoofdactie:** `Maak verslag` (daarna `Opnieuw maken`).
- **Inhoud:** keuze sjabloon (type, vooringevuld), optioneel `Extra instructie` (C, ingeklapt), weergave `Namen | Rollen` (US9.1), verslag als opgemaakte tekst, `Bewerk` (S), tijdsmarkeringen klikbaar -> springt naar transcript (laptop: links scrollt mee + markeert 2 s). `[onzeker: …]` als gele markering met icoon `?`.
- **Engels gesprek:** tabs `Origineel | Nederlands`; knop `Vertaal naar Nederlands`; citaten "Original" *(vert.: …)*.
- **Vooraf:** onbenoemde sprekers -> dialoog "Er zijn nog onbenoemde sprekers. Eerst benoemen?" `[Benoem sprekers]` `[Toch doorgaan]`. Eerste AI-aanroep -> AI-bevestiging (§4).
- **States:** leeg ("Nog geen verslag. Maak een verslag op basis van het transcript."); bezig (tekst streamt binnen, voortgang "Deel 2 van 3" bij lange gesprekken, knop `Stop met maken`); fout ("Verslag maken lukte niet: geen verbinding. Je transcript is bewaard. [Opnieuw]"); geannuleerd (gedeeltelijk verslag blijft zichtbaar, gemarkeerd "Onvolledig").
- `Opnieuw maken` na handmatige bewerking -> dialoog "Je wijzigingen in het verslag gaan verloren."

```
Mobiel – Verslag
+------------------------------------+
| [] GESTOPT 47:10           [schild]|
|Transcript [Verslag] Vragen  Export |
| Sjabloon [Vergadering v]           |
| Toon  [ Namen | Rollen ]           |
|------------------------------------|
| Overleg planning                   |
| Toestemming opname: ja, 01-12 14:00|
| Opname onderbroken: 1x, 2 min      |
| Besluiten                          |
| 1. Release naar januari  [12:31]   |
| Actiepunten                        |
| Petra · planning · geen datum      |
|   genoemd · [12:33]                |
| [? onzeker: wie doet de test]      |
+------------------------------------+
| [Opnieuw maken]   [Exporteer ->]   |
+------------------------------------+
```

#### Tab Vragen
- **Doel:** vragen over de inhoud. **Hoofdactie:** `Vraag` (verzendknop).
- **Inhoud:** chatgeschiedenis, voorgestelde vragen per type als chips ("Welke acties staan op mijn naam?"), antwoorden met klikbare `[mm:ss]`-bronnen. Antwoord "Dat komt in het gesprek niet aan bod" krijgt neutraal info-icoon.
- **States:** leeg (alleen voorbeeldvragen), bezig (typ-indicator + `Stop`), fout (inline bij de vraag, `[Opnieuw]`).
- Invoer onderaan, blijft boven toetsenbord (mobiel `visualViewport`).

```
Mobiel – Vragen                        
+------------------------------------+
|Transcript Verslag [Vragen]  Export |
| [Welke acties staan op mijn naam?] |
| [Wat is besloten?]                 |
|             Wat zei Jan over de   |
|             planning?          (jij)|
| Jan wil de release naar januari    |
| schuiven [12:02], omdat… [12:15]   |
+------------------------------------+
| [Stel een vraag over het gesprek_] |
|                          [ Vraag ] |
+------------------------------------+
```

#### Tab Export
- **Doel:** data veiligstellen vóór het tabblad sluit. **Hoofdactie:** `Download Word`.
- **Inhoud:** keuze versie `Origineel | Nederlands` (als vertaald), `Namen | Rollen`; knoppen in volgorde van gebruik:
  1. `Download Word (.docx)` – primair
  2. `Kopieer voor Confluence` – zet opgemaakt verslag op klembord; toast "Gekopieerd. Plak in Confluence met Ctrl+V". Terugval (A7): verslag verschijnt geselecteerd met "Druk op Ctrl+C".
  3. `Kopieer als tekst`
  4. `Download verslag (.md)` · `Download transcript (.txt)`
  5. In `⋯ Meer`: `Kopieer als wiki-markup` (zie T3).
- Bestandsnaam zichtbaar: `2026-12-01 Overleg planning – verslag.docx`.
- **States:** geen verslag (Word/Confluence/md uit, uitleg "Maak eerst een verslag"; transcript.txt kan wel); bezig ("Word-bestand maken…"); fout ("Downloaden lukte niet. [Kopieer als tekst] als alternatief"); klaar (badge `Niet geëxporteerd` verdwijnt, vinkje "Geëxporteerd 14:52").
- Onderaan: `Wis dit gesprek` (secundair, rode tekstknop).

```
Laptop rechterpaneel – Export
+--------------------------------------------+
| Verslag  Vragen [Export]                   |
| Versie [Origineel | Nederlands]            |
| Namen  [Namen | Rollen]                    |
| [  Download Word (.docx)  ]   <- primair   |
| [  Kopieer voor Confluence ]               |
| [  Kopieer als tekst       ]               |
| Download verslag (.md) · transcript (.txt) |
| ⋯ Meer                                     |
| ------------------------------------------ |
| Nog niet geëxporteerd. Sluit je dit tab-   |
| blad, dan is alles weg.                    |
|                          [Wis dit gesprek] |
+--------------------------------------------+
```

### S4 Privacy & instellingen
- **Doel:** zien wat er met data gebeurt en alles kunnen wissen. **Hoofdactie:** geen geforceerde; `Wis alles` is de enige rode knop.
- **Inhoud:**
  - Uitleg in 4 regels: waar staat je data (dit tabblad), wat gaat naar Claude (alleen tekst, gepseudonimiseerd), spraakdienst browser (route 1, A1), geen cloudopslag door DigiVoice.
  - `Namen vervangen door rollen` – schakelaar, standaard aan; toelichting "Namen die alleen in het gesprek vallen, worden niet herkend."
  - `Vraag bevestiging voor AI` – `Eerste keer per gesprek` (standaard) / `Elke keer`.
  - `Checklist vóór opname tonen` – aan/uit (alleen dit tabblad).
  - Thema: `Systeem | Licht | Donker`.
  - Versie `fix-1`, route (artifact/PWA).
  - `Wis dit gesprek` (alleen als gesprek open) · `Wis alles`.

### S5 Terugval (geen live spraak)
- **Doel:** toch een verslag maken. **Hoofdactie:** `Plak transcript`.
- **Inhoud:** reden in gewone taal ("Live opnemen werkt niet in de Claude-app op je telefoon" / "Geen toegang tot de microfoon"), drie opties als kaarten: `Open in Chrome` (link kopiëren), `Dicteer met je toetsenbord` (uitleg microfoon-icoon Gboard), `Plak of upload transcript` (.txt .md .vtt .srt, max 2 MB). Upload-fout: "Dit bestand kan niet: alleen tekstbestanden tot 2 MB."
- Ook bereikbaar via S1 `Ik heb al een transcript` (S6 achteraf verwerken); toestemmingsvinkje blijft verplicht.

```
Mobiel
+------------------------------------+
| <  Geen live opname        [schild]|
| Live opnemen werkt niet in de      |
| Claude-app op je telefoon.         |
| +--------------------------------+ |
| | Plak of upload transcript      | |  <- primair
| +--------------------------------+ |
| | Open in Chrome  [Kopieer link] | |
| +--------------------------------+ |
| | Dicteer met je toetsenbord     | |
| +--------------------------------+ |
+------------------------------------+
```

## 4. Interactiedetails die vaak misgaan

| Situatie | Gedrag |
|---|---|
| **App-wissel / scherm uit / inkomend gesprek** | `visibilitychange` -> status direct `ONDERBROKEN`, tijdstip vastgelegd, voorlopig fragment bewaard als "mogelijk onvolledig". Bij terugkeer: Wake Lock opnieuw, automatisch hervatten (niet bij vertrouwelijk), toast met duur van het gat. Geen stille stop. |
| **Wake Lock niet beschikbaar** | Permanente gele balk op S2: "Scherm blijft niet vanzelf aan – zet de schermtime-out langer". |
| **Tab sluiten / verversen met niet-geëxporteerde data** | `beforeunload` -> browserwaarschuwing (tekst niet aanpasbaar, zie T2). Daarnaast in de pagina: badge `Niet geëxporteerd` in header-schild, op S0 en in Export. Na 30 min zonder export (en na Stop) eenmalige balk "Nog niet geëxporteerd. [Exporteer nu]". |
| **Android-terugknop tijdens opname** | Eigen dialoog "Opname loopt. Stoppen en naar het transcript?" `[Blijf opnemen]` (primair) `[Stop]`. |
| **Wissen** | Eigen dialoog in de pagina (`<dialog>`-stijl, focus gevangen, Esc = annuleren), nooit `confirm()`. Tekst noemt wat verdwijnt: "Wis 'Overleg planning'? Transcript, notities, sprekers, verslag en vragen worden verwijderd. Dit kun je niet ongedaan maken." Knoppen `[Annuleer]` (links, focus) `[Wis definitief]` (rood, rechts). Is er niet geëxporteerd: extra regel + knop `[Eerst exporteren]`. Na wissen: toast "Gewist" en naar S0. Bij `Wis alles`: typ geen woord in, maar wel een tweede regel "Alle N gesprekken". |
| **Eerste AI-aanroep per gesprek** (US9.2) | Dialoog "Dit gaat naar Claude": omvang ("ca. 6.200 woorden transcript + 2 notities"), `Namen vervangen door rollen: aan` (schakelbaar), regel "Geen audio. Niets wordt door DigiVoice bewaard." Knoppen `[Annuleer]` `[Verstuur]`. Vinkje `Niet meer vragen voor dit gesprek` staat standaard aan (besluit 10). Inklapbaar voorbeeld van de eerste 3 regels gepseudonimiseerde tekst. |
| **Sprekerschatting na Stop** (besluit 15) | Start na Stop; als dit de eerste AI-aanroep is komt eerst de AI-dialoog. Annuleren = transcript zonder sprekers, knop `Sprekers inschatten` blijft. |
| **Dubbel tikken op Stop/Start** | Knop 600 ms geblokkeerd na tik; status verandert direct visueel. |
| **Lange verwerking** | Streaming zichtbaar, altijd een `Stop`-knop; nooit een spinner zonder tekst. |

## 5. Visuele stijl

- **Karakter:** zakelijk en rustig. Veel wit/ruimte, één accentkleur, rood alleen voor opname en wissen.
- **Kleuren (licht / donker), getest op AA:**

| Rol | Licht | Donker | Gebruik |
|---|---|---|---|
| Achtergrond | #FFFFFF | #121417 | |
| Vlak | #F3F5F7 | #1E2227 | kaarten, notities |
| Tekst | #1B1F24 (16:1) | #E6E8EB (14:1) | |
| Tekst secundair | #5A6470 (5,9:1) | #A4ADB8 (7,8:1) | versie, tijden, voorlopige tekst |
| Accent (knoppen) | #0B5CAD (6,6:1 op wit) | #7DB3F0 (8:1) | primaire acties |
| Opname / gevaar | #C62828 (5,6:1) | #FF6B6B (6,4:1) | opname-indicator, wissen |
| Pauze/waarschuwing | #8A5300 (5,9:1) | #F0B35A | pauze, Wake Lock-balk |
| Onzeker-markering | achtergrond #FFF3C4 + `?` | #4A3F12 + `?` | `[onzeker]`, zoektreffers (+onderstreping) |

- **Typografie:** systeemfont (`system-ui`, Roboto op A54, Segoe UI op EliteBook) – geen externe fonts (§5.2). Basis 16 px / 1,5; transcript 17 px mobiel; timer 28 px tabulaire cijfers; tijdsmarkeringen monospace 14 px.
- **Iconen:** inline SVG (geen icon-font of CDN), altijd met tekstlabel bij hoofdacties; alleen-icoon knoppen krijgen `aria-label`.
- **Toegankelijkheid:** targets minimaal 44x44 px (opnameknop 96 px, markeerknoppen 48 px); focusring 3 px accent; status in `aria-live="polite"`, onderbreking `assertive`; geen pulseren langer dan 5 s en respecteer `prefers-reduced-motion`; schatting = `~` + stippelrand + tekst; zoom tot 200% zonder horizontaal scrollen; thema volgt `prefers-color-scheme`, overschrijfbaar in S4.
- **Één-hand:** primaire knop altijd onderaan (sticky) op mobiel; destructieve acties nooit in de duimzone naast de primaire knop.

## 6. Ontwerpkeuzes en signaleringen

**Keuzes**
1. *Status vervangt de titel in de header tijdens gesprek* – op 360 px is er geen ruimte voor beide; status is belangrijker (US13.6).
2. *Stop zonder bevestiging, Wis met bevestiging* – stoppen verliest niets; wissen is onomkeerbaar.
3. *Tabs op mobiel, panelen op laptop vanaf 1024 px* – één hoofdactie per tab; laptop laat verslag naast transcript zien (NFR).
4. *Word als primaire export* – besluit 4; Confluence direct eronder.
5. *Checklist als tip, niet als stap* – starten in 2–3 tikken (besluit "Snel starten"); het doel is herinneren, niet blokkeren.
6. *Markeerknoppen boven de stopknop, niet ernaast* – voorkomt per ongeluk stoppen bij markeren.

**Tegenstrijdigheden / open punten met `ontwerp.md` (niet stil opgelost)**
- **T1 Sprekerschatting:** US11.1 zegt "als ik 'Sprekers inschatten' kies (of automatisch bij het eerste verslag)", besluit 15 zegt "automatisch na afloop van de opname". Ontwerp volgt besluit 15; US11.1 moet worden bijgewerkt. Gevolg: direct na Stop verschijnt de AI-bevestiging, ook als je alleen wilt teruglezen.
- **T2 Waarschuwing bij sluiten:** de opdracht vraagt eigen dialogen i.p.v. browser-dialogs, maar bij tab sluiten/verversen is alleen de `beforeunload`-melding van de browser mogelijk (tekst niet aanpasbaar). Eigen in-page waarschuwingen vullen dit aan.
- **T3 Confluence wiki-markup:** US6.3 noemt wiki-markup als terugval voor Server/Data Center; besluit 14 kiest Confluence Cloud. Ontwerp verstopt wiki-markup onder `⋯ Meer`. Schrappen?
- **T4 Versienummer in header:** F10 wil `fix-N` altijd grijs in de header; op 360 px tijdens opname past dat niet naast status + timer + schild. Ontwerp toont het daar in S4 en de voettekst. Akkoord?
- **T5 "Knipperend" onderbroken-status (US13.3):** continu knipperen botst met WCAG 2.2.2. Ontwerp: 5 s pulseren, daarna vast + tekst.
- **T6 Privacymelding "niets wordt in de cloud bewaard":** klopt voor DigiVoice zelf, maar in route 1 kan audio via de spraakdienst van de browser gaan (A1) en gaat tekst naar Claude (A2). Ontwerp gebruikt "DigiVoice bewaart niets in de cloud" plus uitleg in S4; de kortere zin kan misleiden.
- **T8 Snel starten (besluit Dave 2026-12-01) vs `ontwerp.md`:** US1.1 noemt titel verplicht en een foutmelding bij lege velden; US1.2 en besluit 6 noemen de vaste tekst "Alle deelnemers zijn geïnformeerd en geven toestemming voor opname en AI-verwerking"; US13.1 toont de checklist verplicht bij Start. Schermontwerp volgt het nieuwe besluit (titel optioneel + automatische titel, vinkje "Iedereen is akkoord met opname", checklist als tip). `ontwerp.md` moet worden bijgewerkt. Let op: de nieuwe tekst noemt **AI-verwerking** niet meer. Dat is een inhoudelijke privacykeuze (AVG-grondslag); de AI-bevestigingsdialoog (US9.2) blijft daarom staan.
- **T7 Pauze:** US2.1 heeft Pauze, de UI-uitgangspunten noemen alleen start/stop. Pauze is opgenomen als secundaire knop.
