<!-- Versie: fix-10 -->
# Fix-10 – app-icoon variant C

- Dave koos icoonvariant C (microfoon voor een verslag met regels; terracotta en donkerbruin op zand).
- `icons/icon.svg` is de bron; `icon-192.png`, `icon-512.png`, `icon-maskable-512.png` en `apple-touch-icon.png` zijn daaruit gerenderd met Chrome.
- `background_color` in het manifest is nu zand (#F7F1E8), zodat het opstartscherm bij het icoon past; `theme_color` blijft donker.
- Cachenaam service worker `digivoice-fix-10`, zodat geïnstalleerde apps de nieuwe iconen ophalen.
- Tests: test_fix9.py aangepast op versie en achtergrondkleur; 80/80.
- Let op: Android werkt het icoon van een al geïnstalleerde app soms pas na een tijdje bij. Verwijder en installeer de app opnieuw als het oude icoon blijft staan.
