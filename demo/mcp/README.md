# Demo: Ein Agent baut sich seinen Schichtenstapel (Lernort-Analyse Erfurt)

Die Demo zeigt, wie ein KI-Agent über den GeoQB-MCP-Server selbst einen Stapel von
Schichten zusammenstellt, ihn aus OpenStreetMap aufbauen lässt und dann befragt. Szenario:
Ein Team baut eine Lernwelt für Lernreisen auf und will wissen, wo es in Erfurt mit
Menschen und Einrichtungen in Kontakt kommen kann.

| Datei | Inhalt |
|---|---|
| `lernort_walkthrough.py` | Drehbuch: spielt die Analyse Schritt für Schritt über MCP durch |
| `sample-run.md` | Aufzeichnung eines echten Laufs, zum Ansehen ohne etwas zu starten |

## 1. Starten

Voraussetzung: Python 3.9 bis 3.12 und Internetzugang. Im Wurzelverzeichnis des Repositories:

```bash
demo/start.sh
```

Das installiert beim ersten Mal API und MCP-Server (in zwei getrennte Umgebungen), startet
die API auf `http://127.0.0.1:8000` mit SQLite, legt einen Demo-Zugang an und schreibt
`.mcp.json`. Beenden mit `demo/start.sh stop`.

## 2. Drehbuch abspielen

```bash
geoqb-mcp/.venv/bin/python demo/mcp/lernort_walkthrough.py
```

Das Skript verbindet sich wie ein Agent-Host per stdio mit dem MCP-Server und gibt ein
kommentiertes Protokoll in Markdown aus: was der Agent wissen will, welches Werkzeug er mit
welchen Argumenten aufruft, und die Antwort in Kurzform. Es entscheidet nichts selbst; die
Auswahl der Schichten, Gewichte, Profile und Treffpunkte steht fest im Skript.

- Erster Lauf: 2 bis 5 Minuten, fast alles davon Warten auf OpenStreetMap-Daten.
- Weitere Läufe innerhalb von 24 Stunden: wenige Sekunden (Antworten liegen im Cache).
  **Vor einer Live-Demo deshalb einmal vorab laufen lassen.**
- Jeder Lauf legt einen neuen Stapel „Lernorte Erfurt“ an und lässt ihn stehen.
  Mit `--cleanup` wird er am Ende gelöscht.
- In eine Datei schreiben: `... lernort_walkthrough.py > mein-lauf.md`

## 3. Live mit einem echten Agenten

Nach `demo/start.sh` Claude Code im Wurzelverzeichnis des Repositories starten und den
GeoQB-Server bestätigen, wenn danach gefragt wird (`/mcp` zeigt, ob er verbunden ist).
Dann dem Agenten die Rolle und eine Frage geben:

> Lies `geoqb-mcp/agents/lernort-analyst.md` und arbeite in dieser Rolle. Wir planen
> Lernreisen nach Erfurt. Wo in der Stadt kommen wir am ehesten mit Hochschulen,
> Bibliotheken und Nachbarschaftsinitiativen in Kontakt?

Gute Anschlussfragen:

> Lege zwei Profile an: eines für ein Team, das akademische Partner sucht, und eines für
> ein Team, das Kontakte in der Nachbarschaft sucht. Wo sind sich die beiden uneinig?

> Wir überlegen, uns am Domplatz, am Hauptbahnhof oder auf dem Campus der Universität zu
> treffen. Vergleiche die drei für beide Profile und erkläre, woher die Unterschiede kommen.

Anders als das Drehbuch entscheidet der Agent hier selbst; Schichten, Gewichte und
Ergebnis können vom aufgezeichneten Lauf abweichen. Dieser Weg wurde für diese Anleitung
nicht automatisiert geprüft, nur das Drehbuch.

## Worauf das Publikum achten sollte

1. **Katalog statt Raten** (Schritt 2): Der Agent fragt nach fertigen Schichtdefinitionen
   und übernimmt Tags, Reichweite und `max_count`.
2. **Aufbau und Scheitern** (Schritt 5): Schichten werden im Hintergrund gebaut. Scheitert
   eine, steht der Grund in der Antwort, und der Agent versucht es genau einmal erneut. In
   `sample-run.md` ist das zu sehen.
3. **Prüfen vor dem Fragen** (Schritt 6): Wie viele Objekte hat jede Schicht? Die Schicht
   „Makerspaces und Coworking“ hatte in der Aufzeichnung nur 4.
4. **Vom Score zu Namen** (Schritte 7 und 8): erst die besten Zellen, dann die konkreten
   Einrichtungen mit OpenStreetMap-Link.
5. **Zwei Blickwinkel** (Schritte 9 und 10): dieselben Daten, zwei Profile. In der Innenstadt
   sind sie sich einig, am Campus und in Erfurt-Nord nicht.

## Grenzen, die man dazusagen muss

- **Orte, nicht Bereitschaft.** GeoQB weiß, wo Einrichtungen liegen, nicht, ob dort jemand
  mitmachen will. Das Ergebnis ist eine Liste von Ausgangspunkten für die Kontaktaufnahme.
- **OpenStreetMap ist lückenhaft und uneinheitlich getaggt.** Eine fehlende Einrichtung
  heißt nicht, dass es sie nicht gibt. Umgekehrt landet auch Unerwartetes in einer Schicht:
  In der Aufzeichnung steht ein Gymnasium unter „Hochschulen“ (in OSM als `college`
  getaggt) und ein Jugendzentrum unter „Nachbarschaftszentren“.
- **Der Score ist ein Potenzial zwischen -1 und 1,** kein Urteil. Je Schicht zählen die
  nächsten Einrichtungen (bis `max_count`, jede halb so viel wie die vorige), mit der
  Entfernung abklingend bis null bei `reach_m`. Eine einzelne Einrichtung direkt am Ort
  ergibt bei `max_count` 3 nur 0,571. Entfernungen sind Luftlinie.
- **Die Innenstadt gewinnt fast immer,** weil sich dort alles häuft. In der Aufzeichnung
  liegt der Domplatz bei allen drei Gewichtungen vorn. Die Profile unterscheiden sich
  erst außerhalb des Zentrums deutlich.
- **Gewichte sind Annahmen** des Drehbuchs bzw. des Agenten, keine gemessenen Präferenzen.
- Die Koordinaten der Treffpunkte im Drehbuch sind von Hand gesetzt und ungefähr.
- Lokale Demo: SQLite, ein Demo-Zugang, API nur auf 127.0.0.1. Nicht für geteilten Betrieb.

## Wenn die Datenquelle streikt

Die Daten kommen von öffentlichen Overpass-Servern. Die API probiert die Server aus
`OVERPASS_URLS` der Reihe nach, mit Wiederholungen. Sind die ersten nicht erreichbar,
dauert jede Schicht Minuten.

**Prüfen, welcher Server antwortet** (sollte in wenigen Sekunden JSON liefern):

```bash
curl -s -m 30 --data-urlencode 'data=[out:json][timeout:25];node["amenity"="library"](around:3000,50.9787,11.0328);out count;' https://overpass-api.de/api/interpreter
```

Die weiteren voreingestellten Server: `https://overpass.kumi.systems/api/interpreter`,
`https://overpass.private.coffee/api/interpreter`,
`https://maps.mail.ru/osm/tools/overpass/api/interpreter`.

**API nur mit funktionierenden Servern starten** (die Variable muss vor dem Start gesetzt
sein, die API übernimmt sie):

```bash
demo/start.sh stop
```

```bash
OVERPASS_URLS='["https://maps.mail.ru/osm/tools/overpass/api/interpreter"]' demo/start.sh
```

Zwischen `stop` und dem nächsten Start zwei, drei Sekunden warten. Unmittelbar
hintereinander hält `start.sh` die noch auslaufende API für laufend und bricht mit
„Connection refused“ ab; ein zweiter Aufruf von `demo/start.sh` behebt das.

**Einzelne Schicht scheitert** (z. B. „status 504“): Das Drehbuch versucht es einmal
erneut und arbeitet sonst ohne die Schicht weiter; das Protokoll nennt sie dann bei jedem
Ergebnis und in der Zusammenfassung. Ein erneuter Lauf holt nur die fehlenden Daten, der
Rest kommt aus dem Cache.

**Gar nichts geht:** `sample-run.md` zeigen. Mit warmem Cache (ein erfolgreicher Lauf in
den letzten 24 Stunden auf demselben Rechner) funktioniert das Drehbuch auch ganz ohne
Overpass-Server. Der Cache liegt in `demo/.data/`; wer den Ordner löscht, fängt kalt an.

Weitere Hinweise: Fehlermeldungen der API stehen in `demo/.data/api.log`.
