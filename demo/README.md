# GeoQB-Demos

Lokale Demos ohne externe Datenbank. Die API läuft auf SQLite, die Daten kommen live aus
OpenStreetMap. Es gibt zwei Wege: [mit Docker](#mit-docker), wofür nur Docker nötig ist,
oder [ohne Docker](#starten) mit Python 3.10 bis 3.12 auf dem eigenen Rechner.

Diese Anleitung ist auf Deutsch, weil die Demos einem deutschsprachigen Team gezeigt werden.
Die englische Anleitung mit allen Abfragen per curl steht in
[Getting started](../docs/GETTING_STARTED.md).

## Mit Docker

Voraussetzung ist Docker mit Compose, zum Beispiel Docker Desktop. Python und Node.js
werden nicht gebraucht. Im Hauptverzeichnis des Repositorys:

```bash
docker compose up -d --build
```

Die `compose.yaml` dort bindet [`demo/docker-compose.yml`](docker-compose.yml) ein; mit
`docker compose -f demo/docker-compose.yml …` geht es genauso.

Das baut zwei Images und startet zwei Container:

- `geoqb-demo`: API, MCP-Server und Demo-Skripte; die API auf `http://localhost:8000`.
- `geoqb-demo-web`: das Dashboard auf `http://localhost:3000`.

Der erste Build dauert ein bis zwei Minuten plus Downloads. Beim ersten Start legt der
Container das Demo-Konto und einen API-Key an. Adressen, Login und die Befehle für die Demos
zeigt:

```bash
docker logs geoqb-demo
```

Beide Ports sind nur auf dem eigenen Rechner erreichbar (`127.0.0.1`), weil das Passwort des
Demo-Kontos öffentlich ist. Datenbank, API-Key und der Schlüssel für Logins liegen im
Docker-Volume `geoqb-demo-data` und überstehen Neustarts. Eine Meldung
`(trapped) error reading bcrypt version` mit Traceback im Log ist harmlos.

### Demos im Container

Die Demos laufen im Container und sprechen dort mit der API. Berichte und Protokolle gehen
auf die Standardausgabe, deshalb leitet man sie in eine Datei um:

```bash
docker exec geoqb-demo geoqb-demo analysis > report.md
```

```bash
docker exec geoqb-demo geoqb-demo lernort > lernort.md
```

```bash
docker exec geoqb-demo geoqb-demo zielgruppen list
```

```bash
docker exec geoqb-demo geoqb-demo zielgruppen 07-einzelhandel > einzelhandel.md
```

Nur `analysis` meldet dazu den Fortschritt auf der Fehlerausgabe. `lernort` und
`zielgruppen` schreiben nur das Protokoll; wer es beim Entstehen mitlesen will, nimmt
`| tee lernort.md` statt `> lernort.md`. `zielgruppen --save` geht im Container nicht; die
Umleitung ersetzt es.

Was die Demos zeigen, steht unten bei [Demos](#demos). Alle Befehle zeigt
`docker exec geoqb-demo geoqb-demo help`; den API-Key für curl gibt
`docker exec geoqb-demo geoqb-demo key` aus.

### Agent verbinden

Der MCP-Server läuft im Container; ein Agent auf dem eigenen Rechner startet ihn über
`docker exec`. Diese Datei im Hauptverzeichnis anlegen (sie überschreibt eine `.mcp.json` aus
`demo/start.sh`) und dort Claude Code starten:

```bash
docker exec geoqb-demo geoqb-demo mcp-config > .mcp.json
```

Die Datei enthält keinen Schlüssel; der Container liest ihn aus seinem Volume.

### Beenden, zurücksetzen, aktualisieren

```bash
docker compose down
```

Mit `down -v` wird auch das Volume gelöscht: neues Konto, neuer Key, leere Datenbank. Nach
`git pull` mit `up -d --build` neu bauen.

Ports und Overpass-Server lassen sich vor `up` über Umgebungsvariablen ändern:
`GEOQB_API_PORT`, `GEOQB_WEB_PORT` und `OVERPASS_URLS`, zum Beispiel:

```bash
GEOQB_API_PORT=8001 docker compose up -d --build
```

Läuft schon eine Demo über `demo/start.sh`, vorher `demo/start.sh stop` aufrufen, denn beide
nutzen Port 8000.

### Hinter einem Tunnel oder Proxy erreichbar machen

**Einfachster Weg (GeoQB-Test-Relay) — ein Befehl, keine Variablen:** Nach `git pull` genügt

```bash
./demo/relay.sh
```

Das macht alles in einem Durchgang: Relay vorbereiten (GatewayPorts, Keepalive, VPC- & Host-Firewall),
Demo bauen und starten, etwaige **verwaiste Tunnel-Ports auf dem Relay freimachen**, den reverse
Tunnel öffnen und bei Abbruch **automatisch neu verbinden** (Ctrl-C beendet). Alles ist idempotent
und beliebig oft wiederholbar; es sind keine `RELAY_*`/`GEOQB_*`-Variablen nötig.

Danach ist die Demo unter `http://<relay-ip>:8080` erreichbar (Login vorausgefüllt). Relay-IP,
Zone, GCP-Projekt und Ports stehen als überschreibbare Defaults im Script (`RELAY_IP`,
`RELAY_ZONE`, `RELAY_PROJECT`, `RELAY_WEB_PORT`, …) — gebraucht werden sie im Normalfall nicht.
Das SSH zur Relay-VM läuft über **IAP** (`gcloud … --tunnel-through-iap`, Default), weil nur der
IAP-sshd (Port 22) den gcloud-Key akzeptiert; mit `RELAY_IAP=` erzwingt man direktes SSH auf
`RELAY_SSH_PORT` (Default `2222`).

Klemmt etwas, misst **`./demo/relay.sh doctor`** die ganze Kette (lokale Demo → Tunnel-Prozess →
VPC-Firewall + VM-Tag → Relay-sshd/GatewayPorts → Tunnel zurück zum Mac → öffentlicher Zugriff)
und sagt pro Schritt, wo es hakt. Wie die Verbindung im Ganzen läuft, steht in
[`ARCHITECTURE-relay.md`](ARCHITECTURE-relay.md).

Weitere Befehle, falls man die Schritte einzeln braucht: `setup-vm` (nur Relay-Prep), `build` (nur
bauen/starten), `tunnel` (einmaliger Tunnel, macht vorher Ports frei), `keep` (Tunnel mit
Auto-Reconnect, Demo muss laufen), `free` (nur verwaiste Relay-Ports freimachen), `doctor`
(Kette durchmessen), `autossh`, `status`, `logs`, `down`, `url`. Es braucht Docker und die
`gcloud`-CLI (angemeldet). Gegen wiederholte Passphrase-Abfragen einmal
`ssh-add --apple-use-keychain ~/.ssh/google_compute_engine`.

Von Hand macht das Script im Kern das Folgende:

Die Ports bleiben an `127.0.0.1` gebunden; um die Demo von aussen erreichbar zu machen (etwa
über einen reverse SSH-Tunnel zu einer VM), legt man **nicht** die Bindung um, sondern baut das
Dashboard mit der öffentlichen URL. Die API-Adresse ist ins Browser-Bundle eingebacken — zeigt
sie auf `127.0.0.1`, ruft der Browser des Gegenübers seinen eigenen localhost auf. Zwei Schalter
regeln das (Default bleibt das lokale Verhalten):

- `GEOQB_PUBLIC_API_URL` — die öffentliche API-URL, wie der Browser sie erreicht; wird als
  `NEXT_PUBLIC_API_URL` ins Dashboard gebacken.
- `GEOQB_PUBLIC_WEB_URL` — die öffentliche Dashboard-URL; wird in die CORS-Liste der API
  aufgenommen.

Mit nur einer VM-IP (ohne Domain) über `http://`, zwei Ports getrennt für Web und API:

```bash
GEOQB_PUBLIC_WEB_URL=http://203.0.113.5:8080 \
GEOQB_PUBLIC_API_URL=http://203.0.113.5:8081 \
docker compose up -d --build
```

Den Tunnel davor legt man selbst, z. B. von diesem Rechner aus:

```bash
ssh -N -R 8080:localhost:3000 -R 8081:localhost:8000 user@203.0.113.5
```

Auf der VM dafür `GatewayPorts yes` in `sshd_config` setzen und die Ports in der Firewall öffnen.
Über `http://` geht der Login im Klartext; das öffentliche Demo-Passwort ist dafür gedacht, für
dauerhaften Betrieb eine Domain mit TLS davorsetzen.

## Starten

Voraussetzung ist Python 3.10 bis 3.12 mit dem Modul `venv` (unter Debian und Ubuntu das Paket
`python3.12-venv` oder das zur eigenen Python-Version; mit 3.13 lassen sich die festgelegten
Pakete der API nicht installieren, und der MCP-Server braucht mindestens 3.10), `curl` und ein
Internetzugang. Im Hauptverzeichnis:

```bash
demo/start.sh
```

Das Skript installiert beim ersten Lauf API und MCP-Server in zwei getrennte virtuelle
Umgebungen (etwa eine Minute), startet die API auf `http://127.0.0.1:8000`, legt ein
Demo-Konto mit API-Key an und schreibt `.mcp.json` ins Hauptverzeichnis. Ein MCP-fähiger
Agent, der dort gestartet wird (zum Beispiel Claude Code), hat damit Zugriff auf die 19
GeoQB-Werkzeuge und auf alle Stapel des Demo-Kontos.

| | |
|---|---|
| API | `http://127.0.0.1:8000`, Schema unter `/openapi.json` |
| Demo-Konto für das Dashboard | `demo@geoqb.io`, Passwort `demodemo` |
| Daten, API-Key, Protokoll | `demo/.data/` (`geoqb-demo.db`, `api-key`, `api.log`) |

`demo/.data/` und `.mcp.json` enthalten den API-Key und sind von git ausgenommen.

Die interaktive API-Dokumentation unter `/docs` ist in der Demo abgeschaltet. Wer sie
braucht, startet die Demo so (die API schreibt dann jede SQL-Anweisung ins Protokoll, ohne
die Parameterwerte):

```bash
DEBUG=true demo/start.sh
```

Beenden:

```bash
demo/start.sh stop
```

Einstellungen wie `DEBUG` oder `OVERPASS_URLS` wirken nur beim Start der API. Läuft sie schon,
vorher `demo/start.sh stop` aufrufen.

`demo/start.sh stop` wartet bis zu 10 Sekunden, bis die API beendet ist. Baut sie noch
Schichten, läuft sie weiter, bis alle laufenden und wartenden Aufbauten fertig sind, mit den
alten Einstellungen; antworten die Overpass-Server nicht, dauert das viele Minuten. Nach den
10 Sekunden meldet das Skript, dass die API noch baut, nennt den Prozess und endet mit Status
1, und `demo/start.sh` startet keine zweite API, solange dieser Prozess läuft: Sonst teilten sich alte und neue API die Datenbank,
und die alte überschriebe später den Status der Schichten, die sie noch baut. Später
`demo/start.sh stop` noch einmal aufrufen; ist der Prozess beendet, meldet es „GeoQB API
stopped.“ oder „GeoQB API is not running.“. Sofort beenden lässt sie sich mit dem
`kill -9`-Befehl, den das Skript ausgibt; die Schichten, die sie gerade baute oder noch bauen
wollte, bleiben dann `processing` oder `pending`, bis man sie mit `reingest` neu aufbaut. Die
nächste API kennzeichnet sie mit `"build_stopped": true`, und das Dashboard zeigt sie als
„Build stopped“ mit **Rebuild**.

Neu anfangen: API beenden und `demo/.data/` löschen. Der nächste Start legt ein neues
Demo-Konto mit neuem Key an und schreibt ihn in `.mcp.json`. Einen laufenden Agenten danach neu
starten: Der MCP-Server liest den Key nur beim Start, mit dem alten antwortet jedes Werkzeug
mit Fehler 401. Dasselbe gilt nach einem Start mit anderem `GEOQB_DEMO_PORT`. Das Skript
erinnert daran, wenn es einen neuen Key oder eine neue Adresse in `.mcp.json` schreibt.

Nach `git pull` die Demo mit `demo/start.sh stop` und `demo/start.sh` neu starten: Das Skript
installiert die Pakete der API neu, wenn `geoqb-api/requirements.txt` neuer ist als die letzte
Installation, aber nur, solange keine API läuft; die des MCP-Servers, wenn
`geoqb-mcp/pyproject.toml` neuer ist. Einen laufenden Agenten danach neu starten, damit er den
neuen MCP-Server nutzt. Ob die Datenbank neu angelegt
werden muss, steht unter „Notes for upgrading“ im [CHANGELOG](../CHANGELOG.md) (englisch).

## Weboberfläche

Voraussetzung ist Node.js 22.13 oder neuer. Bei laufender API:

```bash
cd geoqb-web
npm ci
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000 npm run dev
```

`npm ci` installiert genau die Versionen aus `package-lock.json`. Danach unter
`http://localhost:3000` mit dem Login anmelden, den `demo/start.sh` ausgibt. Die Adresse mit
`localhost` öffnen, nicht mit `127.0.0.1`: Die API erlaubt Anfragen aus dem Browser nur von
`http://localhost:3000` (`CORS_ORIGINS`). Stapel, Schichtbibliothek und Schicht-Editor sind
in [`docs/UI_CONCEPT.md`](../docs/UI_CONCEPT.md) beschrieben.

Ein neues Konto ist leer. **Set up the example** auf der Übersicht legt den Beispielstapel
„Learning places in Erfurt“ an: einen Stapel für 2 km um die Altstadt mit vier Schichten aus
OpenStreetMap und dem Profil `lernreise`, also den Schichten und Gewichten des Bildes im README.
Die Stapel-Seite erklärt das Beispiel, zeigt den Aufbau und auf Wunsch die fünf besten Orte. Ein
Agent legt es auf Bitte an („Richte das GeoQB-Beispiel ein“), über die API geht es mit
`POST /api/v1/examples/learning-places-erfurt`. Angelegt wird es nur auf Wunsch, auch im
Demo-Konto.

Das Beispiel füllt sich auch ohne Overpass: Erreichen die Server es nicht oder antworten sie
leer, nehmen seine vier Schichten ein mitgeliefertes Abbild echter Erfurter Orte
(`geoqb-api/app/data/example_fixture.json`, gebaut mit `demo/build_example_fixture.py`). Solche
Schichten weisen in ihrer Herkunft `GeoQB bundled sample` aus; eigene Schichten holen weiter
live von Overpass. So ist das Beispiel nie leer.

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
Fehler. Die Schicht neu aufbauen (`POST …/layers/{layer_id}/reingest`) oder löschen und neu
hinzufügen hilft oft. Eine gescheiterte Schicht, die im Stapel bleibt, steht in jeder Antwort
unter `layers_not_ready` und zählt zum Schichtlimit.

Welche Server gerade antworten, zeigt dieser Test. Wie die API zählt er nur eine JSON-Antwort
ohne `remark` als Erfolg:

```bash
for u in https://overpass-api.de/api/interpreter https://overpass.kumi.systems/api/interpreter \
         https://overpass.private.coffee/api/interpreter https://maps.mail.ru/osm/tools/overpass/api/interpreter; do
  printf '%s ' "$u"
  curl -s -m 30 --data-urlencode 'data=[out:json][timeout:25];node["amenity"="library"](50.97,11.02,50.99,11.04);out 1;' "$u" \
    | python3 -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if "elements" in d and not d.get("remark") else 1)' 2>/dev/null \
    && echo OK || echo FAIL
done
```

Dann die Liste vor dem Start auf die Server einschränken, die antworten:

```bash
demo/start.sh stop
OVERPASS_URLS='["https://maps.mail.ru/osm/tools/overpass/api/interpreter"]' demo/start.sh
```

Die alte API baut die Schichten, deren Aufbau beim `stop` lief oder wartete, mit der alten
Liste zu Ende. Bis dahin melden `stop` und der neue Start das und brechen ab; beide später
wiederholen (siehe oben). Danach die gescheiterten Schichten mit `reingest` neu aufbauen.

Antworten werden 24 Stunden in der Demo-Datenbank zwischengespeichert. Ein zweiter Lauf ist
deshalb schnell und unabhängig von den Servern.

## Daten und Lizenz

Alle Schichten aus OpenStreetMap: © OpenStreetMap-Mitwirkende, Open Database License (ODbL),
siehe [openstreetmap.org/copyright](https://www.openstreetmap.org/copyright). Ergebnisse, die
in einer Demo gezeigt werden, tragen diesen Hinweis.
