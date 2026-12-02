<!-- Versie: fix-3 -->
# DigiVoice fix-3: notities van de bouw-agent

| Versie | Basis | Datum |
|---|---|---|
| fix-3 | fix-2 (`index.html`) + feedback Dave (Samsung Galaxy A54, Chrome, artifact-link) | 2026-12-02 |

## 1. Probleem
Op de A54 rendert de artifact in de iframe van claude.ai op een layout-viewport van ongeveer 980 CSS-px. De pagina van claude.ai bepaalt die viewport; daar hebben we geen controle over. Daardoor stond de `.narrow`-kolom (720 px) met marges in het midden en was alle tekst piepklein. Ook de breekpunten (`@media`) reageerden op 980 px en niet op de echte telefoonbreedte.

## 2. Wat is gebouwd

### 2.1 Automatische schaal
- **Detectie:** `matchMedia('(pointer:coarse)')` en `innerWidth > screen.width × 1.3`. `screen.width` is de CSS-breedte van het toestel, ongeveer 412 op de A54.
- **Schaal:** `zoom = clamp(innerWidth / screen.width, 1, 3)` als CSS-`zoom` op `<html>`. Op de A54 is dat ×2,38.
- **Robuust:** is `screen.width` 0, groter dan `innerWidth`, of geen getal, dan doet de app niets. Er is geen terugkoppeling, want `innerWidth` verandert niet door CSS-zoom.
- **Breekpunten op effectieve breedte** (`innerWidth / zoom`):
  - Alle `@media (min/max-width)`-regels zijn omgezet naar klassen op `<html>`: `lay-xs` (≤ 420), `lay-mid` (≥ 720) en `lay-wide` (≥ 1024).
  - `isWide()` en `isNarrow()` in JS gebruiken dezelfde effectieve breedte.
  - `prefers-reduced-motion` blijft een gewone media query.
- **Viewport-eenheden:** `100vh`/`40vh`/`100vw` zijn vervangen door `--vh100`/`--vw100`. Die worden in JS gezet op `innerHeight / zoom` en `innerWidth / zoom`, zodat hoogtes onder zoom niet dubbel geschaald worden.
- Wordt opnieuw berekend bij `resize` en `orientationchange`.

### 2.2 Tekstgrootte (Privacy & instellingen, en een "Aa"-knop in de header van het startscherm, 44 px)

| Stand | Werking |
|---|---|
| Auto (standaard) | Automatische schaal uit 2.1 |
| Normaal | **Geen** automatische schaal (×1). Bedoeld als uitweg als de detectie verkeerd uitpakt |
| Groot | Auto × 1,25 |
| Extra groot | Auto × 1,5 |

- De "Aa"-knop loopt door de standen Auto → Groot → Extra groot → Normaal → Auto, met een toast die de nieuwe stand noemt.
- **Keuze:** de opdracht zegt "bovenop/in plaats van auto". Groot en Extra groot werken bovenop auto, Normaal komt in plaats van auto. Zonder deze uitweg zou een foute detectie niet te herstellen zijn.
- In S4 staat de huidige automatische factor.

### 2.3 Kleurpalet (vervangt "Thema")
- Er zijn 7 knoppen met live swatches (achtergrond, vlak, accent, rood): **Systeem** (light-dark, volgt `data-theme` van Claude of het OS), **Licht**, **Nacht**, **Zee**, **Zand**, **Lavendel** en **Hoog contrast**.
- **Techniek:**
  - De paletten staan als vaste waarden in JS (`PALETTES`) en worden als één `<style>` met `:root[data-palette="…"]`-regels toegevoegd.
  - Bij Systeem verdwijnt `data-palette`, zodat `data-theme` van de host gewoon werkt. DigiVoice zet `data-theme` niet meer zelf; de MutationObserver uit fix-2 is vervallen.
- **Variabelen per palet:** bg, surface, surface2, text, muted, border, accent, on-accent, accent-soft, danger, on-danger, danger-soft, warn, warn-bg, ok en focus.
- **Tinten aangepast voor AA:**
  - Zand: accent #A54A22 (in plaats van #B4532A, voor wit op accent en accent op bg).
  - Zee: muted #A9C6D4 en rood #FF8F87.
  - Hoog contrast: accent #FFD400 met zwarte tekst, rood #FF6E6E, waarschuwing oranje #FFA94D (te onderscheiden van het gele accent) en focus cyaan #00E5FF.
- **Opname-status:** "NEEMT OP" en "ONDERBROKEN" gebruiken `--danger` (en `--danger-soft`). In elk palet halen die minstens 4,5:1 op de achtergrond, ook als wit of zwart op de rode stopknop.

### 2.4 Onthouden
- **Alleen** palet en tekstgrootte worden onthouden, in `localStorage` onder de sleutel `digivoice.voorkeuren`, met de vorm `{palette, textSize}`.
- Lezen en schrijven staan in try/catch. Weigert de sandbox localStorage, dan gelden de keuzes alleen voor deze sessie.
- **Geen gespreksdata.** Besluit 3 (alleen geheugen) gaat over gespreksdata en blijft volledig van kracht. Ook de tekst in S4 zegt dit: "Palet en tekstgrootte worden op dit toestel onthouden; gesprekken nooit."

## 3. Gewijzigde bestanden
- `index.html`: versie fix-3. De eerste regel is `<!DOCTYPE html><!-- Versie: fix-3 -->`, verder `// Versie: fix-3` en `VERSION = 'fix-3'`.
- `tests/test_digivoice.py`: de versie-asserties staan op fix-3.
- `tests/test_fix3.py`: nieuw.
- `docs/fix-3-notities.md`: dit bestand.

## 4. Testresultaten (Playwright, Chrome for Testing 158, headless)

`tests/test_fix3.py`: **41/41 geslaagd**.

| Onderdeel | Gecontroleerd |
|---|---|
| (a) A54-emulatie (layout-viewport 980, `screen.width` 412, touch / `pointer:coarse`) | Zoom 2,379; effectieve breedte ≈ 412; mobiele layout (geen `lay-mid`/`lay-wide`, typetegels in 2 kolommen, werkruimte met tabs); Start-knop groot; geen horizontale overloop; Aa-knop (Groot ×1,25, Extra groot ×1,5, Normaal ×1); tekstgrootte onthouden na herladen; geen console-errors |
| (b) Mobiel 360 px | Geen extra zoom, `lay-xs`, past in de breedte |
| (c) Laptop 1366 px (muis) | Geen zoom, `lay-wide`, twee kolommen |
| (d) Alle paletten (Systeem zonder, licht en donker host-thema, plus de 6 presets) | Berekende WCAG-contrasten ≥ 4,5:1 voor 15 tekstparen per palet (tekst/muted op bg en vlak, on-accent op accent, accent, rood, waarschuwing, ok, tekst op accent-soft en warn-bg). Laagste waarde: Zand 4,71; Licht/Systeem 4,92; Lavendel 5,44; Nacht 5,55; Zee 5,99; Hoog contrast 6,43. Achtergrond toegepast; palet onthouden na herladen; localStorage bevat alleen `digivoice.voorkeuren` met `palette` en `textSize`; opname-status in palet Zee in de danger-kleur; geen console-errors |
| (e) Bestaande suite `tests/test_digivoice.py` | **76/76 geslaagd**, ongewijzigd behalve de versie |

Uitvoeren:
```
CHROME=/usr/bin/google-chrome python3 tests/test_fix3.py
CHROME=/usr/bin/google-chrome python3 tests/test_digivoice.py
```

## 5. Aannames en open punten
1. **In de echte iframe van claude.ai op de A54 nog te verifiëren:**
   - geeft `screen.width` daar ~412 en `innerWidth` ~980;
   - is `pointer:coarse` waar;
   - werkt CSS-`zoom` op `<html>` daar zonder bijeffecten (tekstvak-focus, toetsenbord, `<dialog>`).

   Is de schaal verkeerd, dan kan Dave met "Aa" naar Normaal en meldt hij de factor die S4 toont.
2. **Mobiel landschap:** de factor wordt opnieuw berekend bij `orientationchange`, maar is niet op een echt toestel getest.
3. **localStorage in de artifact-sandbox:** niet geverifieerd. Zonder localStorage werkt alles, maar worden de keuzes niet onthouden.
4. **Hoog contrast:** focusring cyaan en waarschuwing oranje zijn eigen keuzes, omdat het accent al geel is.
