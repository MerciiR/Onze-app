# Onze 🏡

**Samen het huishouden regelen** — een installeerbare web-app (PWA) voor stellen, gezinnen en huisgenoten.

## Wat kan het?

- 🛒 **Boodschappenlijst** — snel toevoegen (meerdere tegelijk met komma's), afvinken, mandje leegmaken en eerdere producten met één tik opnieuw toevoegen.
- ✅ **Taken** — toewijzen aan een huisgenoot, deadline, herhalen (dagelijks/wekelijks/maandelijks) en **om de beurt**: na afronden schuift de taak automatisch door naar de volgende.
- 💶 **Kosten splitten** — uitgaven invoeren, kiezen met wie je deelt, en de app rekent uit wie wie hoeveel moet betalen (met zo min mogelijk overboekingen).
- 🏆 **Toppers van de week** — wie heeft de meeste taken afgerond?
- 🌙 Donkere modus, werkt offline, installeerbaar op je beginscherm, back-up downloaden/terugzetten.

Alle gegevens blijven op het apparaat (localStorage). Geen account nodig.

## Starten

Geen build-stap nodig. Serveer de map met een willekeurige webserver:

```bash
python3 -m http.server 8000
```

Open daarna http://localhost:8000. Via GitHub Pages of Netlify kun je hem direct online zetten.

## Bestanden

| Bestand | Inhoud |
| --- | --- |
| `index.html` | Basisopbouw en tabbladen |
| `styles.css` | Vormgeving (licht + donker) |
| `app.js` | Alle logica: opslag, boodschappen, taken, kosten |
| `sw.js` | Service worker voor offline gebruik |
| `manifest.webmanifest`, `icon.svg` | Installeerbaar maken |
