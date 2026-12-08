<!-- Versie: fix-6 -->
# Standaard voor Help, Privacy en Disclaimer (alle DigiDave-apps)

Elke app van DigiDave heeft dezelfde drie informatiepagina's met dezelfde opzet, zodat ze herkenbaar zijn. Voorbeeld: QR Lezer (`help.html`, `privacy.html`, `disclaimer.html` met gedeelde `info.css`).

## Bereikbaar
- Losse pagina's `help.html`, `privacy.html`, `disclaimer.html`, of in een app met één bestand de routes `#help`, `#privacy`, `#disclaimer`.
- Vanuit de app: een Help-knop (?) en links in de voettekst of in Instellingen.
- De DigidaveStore linkt met "Meer…" naar de helppagina.

## Opbouw van elke pagina (vaste volgorde)
1. Bovenaan de link **"← Terug naar ‹App›"**.
2. **Kop (h1)**: "Help", "Privacy" of "Disclaimer", met daaronder één **inleidende zin** (lead, gedempte kleur).
3. Optioneel één **kaderblok** met de kern ("Kort gezegd: …") of een waarschuwing (warn-kader).
4. **Secties**, elk met een **h2-kop die zegt waar het over gaat** (bv. "Een code scannen", "Geen code gevonden?"). Korte alinea's, lijsten (ul/ol) en **vet** voor knopnamen. Geen nummering en **geen inhoudsopgave**.
5. Onderaan in gedempte kleine tekst **"Laatst bijgewerkt: ‹datum›"** (bij Privacy en Disclaimer).
6. **Voettekst**: links **Help · Privacy · Disclaimer** (huidige pagina gemarkeerd met aria-current) en rechts **"Meer apps van digidave"** met het logo, naar https://bruindav.github.io/DigidaveStore/.

## Vaste secties
- **Help**: per taak een sectie (zo doe je X), daarna "Installeren als app" of "Op je telefoon" (indien van toepassing), en als laatste een sectie met problemen ("… lukt niet?").
- **Privacy**: lead "‹App› verzamelt …", kader "Kort gezegd", daarna: je gegevens / waar ze staan, toestemmingen (camera, microfoon), opslag op je toestel, **Diensten van anderen** (hosting, AI, lettertypes, bibliotheken), **Vragen** (privéproject van digidave, reacties via de DigidaveStore), "Laatst bijgewerkt".
- **Disclaimer**: lead "‹App› is een gratis privéproject … Gebruik is op eigen risico.", eventueel een waarschuwingskader, daarna **Geen garantie**, app-specifieke punten, **Aansprakelijkheid**, **Merken en onderdelen**, **Wijzigingen**, "Laatst bijgewerkt".

## Opmaak
- Rustige leeskolom, maximaal ~620 px breed, tekst 16 px met regelhoogte 1,6.
- Dezelfde kleurtokens als de app (licht en donker). **Koppen (h1 en h2) in de accentkleur** van de app, zodat de tekst minder zwart-wit leest; de lead en meta in de gedempte kleur.
- Kaderblok in een lichte tint van het accent; waarschuwingskader met een rand in de waarschuwingskleur.
- Taal: Nederlands, jip-en-janneke, "je/jij", geen jargon.
