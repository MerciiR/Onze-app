# Onze-app — Gewoontes

Een simpele gewoontetracker voor iOS en Android (Expo / React Native).
Kies een paar kleine dagelijkse gewoontes, vink ze elke dag af en zie je reeks groeien.

<img src="docs/screenshot.png" width="300" alt="Screenshot van de app">

## Wat het doet

- **Afvinken voor vandaag**: tik op een gewoonte.
- **Vergeten af te vinken?** Tik op een bolletje in de weekbalk om een eerdere dag aan of uit te zetten.
- **Reeks en record**: het aantal dagen op rij, plus je langste reeks ooit. Zolang je vandaag nog niet hebt afgevinkt blijft de reeks van gisteren staan, en gaat hij niet om middernacht naar 0.
- **Verwijderen**: houd een gewoonte ingedrukt.
- Alles wordt **alleen lokaal** op je telefoon opgeslagen. Er zijn geen accounts en er is geen server.

## Proberen op je telefoon

1. Installeer **Expo Go** uit de App Store of de Play Store.
2. Op je computer (Node 20+):

```bash
npm install
```

```bash
npx expo start
```

3. Scan de QR-code met je camera (iOS) of met de Expo Go-app (Android).

## Ontwikkelen

```bash
npm test
```

```bash
npm run typecheck
```

De logica voor datums en reeksen staat in `src/dates.ts` en heeft eigen tests. De opslag staat in `src/storage.ts` en de UI in `App.tsx`.

## Webversie

`web/index.html` is een losse webversie van dezelfde app (één bestand, geen build). Die is als pagina op claude.ai gezet, zodat je de app meteen op je telefoon in de browser kunt gebruiken.
