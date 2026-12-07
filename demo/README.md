# GeoQB-Demos

Lokale Demos ohne Docker und ohne externe Datenbank. Die API läuft auf SQLite, die Daten
kommen live aus OpenStreetMap.

Diese Anleitung ist auf Deutsch, weil die Demos einem deutschsprachigen Team gezeigt werden.
Die englische Anleitung mit allen Abfragen per curl steht in
[Getting started](../docs/GETTING_STARTED.md).

## Starten

Voraussetzung ist Python 3.10 bis 3.12 (mit 3.13 lassen sich die festgelegten Pakete der API
nicht installieren, und der MCP-Server braucht mindestens 3.10) und ein Internetzugang. Im Hauptverzeichnis:

```bash
demo/start.sh
```

Das Skript installiert beim ersten Lauf API und MCP-Server in zwei getrennte virtuelle
Umgebungen (etwa eine Minute), startet die API auf `http://127.0.0.1:8000`, legt ein
Demo-Konto mit API-Key an und schreibt `.mcp.json` ins Hauptverzeichnis. Ein MCP-fähiger
Agent, der dort gestartet wird (zum Beispiel Claude Code), hat damit Zugriff auf die 17
GeoQB-Werkzeuge und auf alle Stapel des Demo-Kontos.

| | |
|---|---|
| API | `http://127.0.0.1:8000`, Schema unter `/openapi.json` |
| Demo-Konto für das Dashboard | `demo@geoqb.local.example.com`, Passwort `geoqb-local-demo` |
| Daten, API-Key, Protokoll | `demo/.data/` (`geoqb-demo.db`, `api-key`, `api.log`) |

`demo/.data/` und `.mcp.json` enthalten den API-Key und sind von git ausgenommen.

Die interaktive API-Dokumentation unter `/docs` ist in der Demo abgeschaltet. Wer sie
braucht, startet die Demo so (die API schreibt dann jede SQL-Anweisung ins Protokoll):

```bash
DEBUG=true demo/start.sh
```

Beenden:

```bash
demo/start.sh stop
```

Einstellungen wie `DEBUG` oder `OVERPASS_URLS` wirken nur beim Start der API. Läuft sie schon,
vorher `demo/start.sh stop` aufrufen.

Neu anfangen: API beenden und `demo/.data/` löschen. Der nächste Start legt ein neues
Demo-Konto mit neuem Key an.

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
| [`analysis/`](analysis/) | Potential nach Profilen, Angebot und Nachfrage (2SFCA), Wettbewerb (Huff) für Erfurt, mit aufgezeichnetem Bericht |
| [`mcp/`](mcp/README.md) | Ein Agent baut sich seinen Stapel: Lernort-Analyse für Erfurt und neun weitere Zielgruppen als Drehbücher über den MCP-Server, mit aufgezeichneten Läufen |

Das Dashboard zeigt die Stapel des Demo-Kontos; wie man es startet, steht in
[`geoqb-web/README.md`](../geoqb-web/README.md) (englisch).

## Wenn der Aufbau von Schichten scheitert

Die öffentlichen Overpass-Server sind zeitweise überlastet oder nicht erreichbar, und welcher
gerade antwortet, wechselt von Stunde zu Stunde. Die API probiert alle der Reihe nach, in drei
Runden mit Pause. Eine gescheiterte Schicht nennt in `error_message` jeden Server und den
Fehler; erneut hinzufügen hilft oft.

Welche Server gerade antworten, zeigt dieser Test:

```bash
for u in https://overpass-api.de/api/interpreter https://overpass.kumi.systems/api/interpreter \
         https://overpass.private.coffee/api/interpreter https://maps.mail.ru/osm/tools/overpass/api/interpreter; do
  printf '%s ' "$u"
  curl -s -m 30 --data-urlencode 'data=[out:json][timeout:25];node["amenity"="library"](50.97,11.02,50.99,11.04);out 1;' "$u" \
    | grep -q '"elements"' && echo OK || echo FAIL
done
```

Dann die Liste vor dem Start auf die Server einschränken, die antworten:

```bash
demo/start.sh stop
OVERPASS_URLS='["https://maps.mail.ru/osm/tools/overpass/api/interpreter"]' demo/start.sh
```

Antworten werden 24 Stunden in der Demo-Datenbank zwischengespeichert. Ein zweiter Lauf ist
deshalb schnell und unabhängig von den Servern.

## Daten und Lizenz

Alle Schichten aus OpenStreetMap: © OpenStreetMap-Mitwirkende, Open Database License (ODbL),
siehe [openstreetmap.org/copyright](https://www.openstreetmap.org/copyright). Ergebnisse, die
in einer Demo gezeigt werden, tragen diesen Hinweis.
