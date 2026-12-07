# GeoQB-Demos

Lokale Demos ohne Docker und ohne externe Datenbank. Die API läuft auf SQLite, die Daten
kommen live aus OpenStreetMap.

## Starten

```bash
demo/start.sh
```

Das Skript installiert beim ersten Lauf API und MCP-Server, startet die API auf
`http://127.0.0.1:8000`, legt ein Demo-Konto mit API-Key an und schreibt `.mcp.json` ins
Hauptverzeichnis. Ein MCP-fähiger Agent, der dort gestartet wird (zum Beispiel Claude Code),
hat damit Zugriff auf die GeoQB-Werkzeuge und auf alle Stapel des Demo-Kontos.

Beenden:

```bash
demo/start.sh stop
```

Voraussetzung ist Python 3.9 bis 3.12.

## Weboberfläche

```bash
cd geoqb-web && npm install && npm run dev
```

Danach unter `http://localhost:3000` mit dem Login anmelden, den `demo/start.sh` ausgibt.
Stapel, Schichtbibliothek und Schicht-Editor sind in [`docs/UI_CONCEPT.md`](../docs/UI_CONCEPT.md)
beschrieben. Voraussetzung ist Node.js 18 oder neuer.

## Demos

| Demo | Inhalt |
|---|---|
| [`analysis/`](analysis/) | Potential nach Profilen, Angebot und Nachfrage (2SFCA), Wettbewerb (Huff) für Erfurt |

## Wenn der Aufbau von Schichten scheitert

Die öffentlichen Overpass-Server sind zeitweise überlastet oder nicht erreichbar. Die API
probiert mehrere der Reihe nach. Dauert das zu lange, lässt sich die Liste vor dem Start
einschränken, zum Beispiel auf einen Server, der gerade antwortet:

```bash
OVERPASS_URLS='["https://maps.mail.ru/osm/tools/overpass/api/interpreter"]' demo/start.sh
```

Antworten werden 24 Stunden in der Demo-Datenbank zwischengespeichert. Ein zweiter Lauf ist
deshalb schnell und unabhängig von den Servern.
