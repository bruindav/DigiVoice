<!-- Versie: fix-6 -->
# DigiVoice fix-6: notities van de bouw-agent

| Versie | Basis | Datum |
|---|---|---|
| fix-6 | fix-5 + `docs/standaard-help-privacy-disclaimer.md` (standaard van de coördinator) + voorbeeld QR Lezer | 2026-12-08 |

## 1. Aanleiding (feedback Dave)
1. De infopagina's lazen lastig, omdat alles zwart-wit was. Koppen moeten een andere kleur hebben.
2. De inhoudsopgave week af van de helppagina's van zijn andere apps. De pagina's moeten herkenbaar gelijk zijn.

## 2. Wat is gebouwd
- **Help, Privacy en Disclaimer zijn opnieuw opgebouwd** volgens de standaard en het voorbeeld van QR Lezer (`help.html`, `privacy.html`, `disclaimer.html`, `info.css`). Elke pagina heeft deze vaste volgorde:
  1. de knop **"← Terug naar DigiVoice"** (link-stijl, accentkleur; doet `closePage`, zoals de header-Terug);
  2. **h1** met een **lead** in gedempte kleur;
  3. een optioneel kader: Help "Eerst rondkijken? … Demo", Privacy "**Kort gezegd:** …", Disclaimer een waarschuwingskader "**AI kan fouten maken.** …";
  4. **secties met een h2 die het punt noemt**, zonder inhoudsopgave en zonder nummering;
  5. **"Laatst bijgewerkt: 8 december 2026"** in de laatste sectie van Privacy en Disclaimer;
  6. een **voettekst**:
     - links **Help · Privacy · Disclaimer**: echte links (`#help` enz.), de huidige pagina met `aria-current="page"` en gemarkeerd;
     - rechts **"Meer apps van digidave"** met het logo, als PNG-data-URI van 64×64 getoond op 28×28, naar `https://bruindav.github.io/DigidaveStore/` (`target="_blank" rel="noopener noreferrer"`).
- **Opmaak** (zoals `info.css`, met de kleurtokens van DigiVoice):
  - leeskolom max. 620 px, 16 px met regelhoogte 1,6, ruimte van 22 px tussen blokken;
  - **h1 en h2 in de accentkleur** van het actieve palet, via `var(--heading, var(--accent))`. `--heading` bestaat nog niet; zie §3;
  - lead en meta in `var(--muted)`;
  - kader in `var(--accent-soft)`; waarschuwingskader op `var(--surface)` met een rand in `var(--warn)`;
  - voetlinks en het logoblok als klikdoel van minstens 44 px.
  - Het systeemfont blijft; de display-lettertypen van QR Lezer zijn niet geladen, omdat het ontwerp geen externe fonts toestaat.
- **Inhoud.** De bestaande, gecontroleerde inhoud is behouden en verdeeld over de vaste secties:
  - **Help:** Een opname starten · Tijdens de opname (inclusief onderbrekingen en tips) · Transcript teruglezen en verbeteren · Sprekers benoemen · Verslag maken · Vragen stellen · Exporteren · Memo’s · Activiteitenlog · Back-up · Tekstgrootte en kleuren · Op je telefoon · Lukt iets niet?
  - **Privacy:** lead volgens de opdracht · Kort gezegd · Waar je gegevens staan · Wat er naar Claude gaat · Microfoon en spraakherkenning · Opslag op je toestel · Toestemming van anderen (AVG) · Diensten van anderen (Claude/Anthropic, spraakherkenning van de browser, bijvoorbeeld Google bij Chrome; geen analytics of externe fonts) · Wissen en exporteren · Vragen (privéproject van digidave, link naar het overzicht van alle digidave-apps).
  - **Disclaimer:** lead volgens de opdracht · waarschuwingskader · Geen garantie · AI kan fouten maken · Geen medisch hulpmiddel · Opnames en je opdrachtgever · Aansprakelijkheid · Merken en onderdelen (Claude is van Anthropic; niet verbonden aan Anthropic, Google, Microsoft (Word), Atlassian (Confluence) of Fitbeat) · Wijzigingen.
  - Knopnamen staan **vet**, opgebouwd als `<strong>` via `textContent`.
- **Ongewijzigd uit fix-5:** de "?"-knop, de routes `#help`/`#privacy`/`#disclaimer`, het terug-gedrag en het verbergen tijdens een opname.
- **De algemene app-voettekst** toont op de infopagina's geen eigen paginalinks meer, omdat die er anders dubbel zouden staan. De versietekst blijft.

## 3. Contrast
De accentkleur op de achtergrond haalt in alle paletten ≥ 4,5:1. Daarom is er geen aparte `--heading`-variabele per palet nodig. De CSS gebruikt wel `var(--heading, var(--accent))`, zodat er later per palet een kopkleur bij kan.

Gemeten in de test (h2 op achtergrond):

| Palet | Contrast |
|---|---|
| Systeem/Licht | 6,67 |
| Systeem-donker/Nacht | 8,42 |
| Zee | 7,15 |
| Zand | 5,19 |
| Lavendel | 6,80 |
| Hoog contrast | 14,67 |

De lead is in alle paletten ook ≥ 4,5:1.

## 4. Security
- Alle inhoud is vaste tekst, opgebouwd met `h()` en `textContent`; er is geen `innerHTML`.
- Het logo is een vaste data-URI (PNG), dus er wordt geen externe afbeelding geladen.
- De externe links zijn alleen de vaste `https://`-URL van DigidaveStore, met `rel="noopener noreferrer"`.

## 5. Gewijzigde bestanden
- `index.html`: fix-6. In sectie 22c zijn de inhoud en `viewPage` vervangen; de oude `pageLinks`/`pageBody` en de TOC-CSS zijn vervallen. Verder nieuwe infopagina-CSS en de app-voettekst.
- `tests/test_fix6.py`: nieuw.
- `tests/test_fix5.py`:
  - de TOC-checks zijn vervangen door "geen inhoudsopgave";
  - de links lopen nu via de infopagina-voettekst;
  - er is een check voor "← Terug naar DigiVoice".
- `tests/test_digivoice.py` en `tests/test_fix4.py`: alleen de versie-asserties aangepast.
- `docs/fix-6-notities.md`: dit bestand.
- `docs/standaard-help-privacy-disclaimer.md` is niet aangeraakt (geschreven door de coördinator).

## 6. Testresultaten (Playwright, Chrome for Testing 158, headless)

| Suite | Uitkomst |
|---|---|
| `tests/test_fix6.py` | **79/79** |
| `test_fix5.py` | 56/56 |
| `test_digivoice.py` | 76/76 |
| `test_fix3.py` | 41/41 |
| `test_fix4.py` | 50/50 |

`tests/test_fix6.py` controleert op 412 en 1366 px, per pagina:
- de back-link staat eerst;
- h1 met lead (letterlijk volgens de opdracht bij Privacy en Disclaimer);
- de h2-secties staan exact in de vaste volgorde, zonder inhoudsopgave of nummering;
- het kader Kort gezegd en het waarschuwingskader;
- "Laatst bijgewerkt" alleen bij Privacy en Disclaimer;
- de voettekst met 3 links en precies één `aria-current`;
- het logo-`img` met een `data:image/png`-bron (64 px breed, getoond op 28 px), met een DigidaveStore-link met `_blank` en `noopener`;
- de leeskolom is ≤ 620 px en de tekst 16px/1,6;
- geen horizontale scroll en geen console-errors.

Daarnaast controleert de test in alle 7 paletten (Systeem ook met host licht en donker): h1 en h2 in de accentkleur met ≥ 4,5:1 op de achtergrond, en de lead gedempt met ≥ 4,5:1.

## 7. Open punten
- Of de route `#help` vanuit DigidaveStore ("Meer…") direct in de artifact opent, hangt af van hoe claude.ai de hash doorgeeft. Dat staat al als open punt in fix-5.
