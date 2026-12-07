# Demo: Ein Agent baut sich seinen Schichtenstapel (Lernort-Analyse Erfurt)

Die Demo zeigt, wie ein KI-Agent über den GeoQB-MCP-Server selbst einen Stapel von
Schichten zusammenstellt, ihn aus OpenStreetMap aufbauen lässt und dann befragt. Szenario:
Ein Team baut eine Lernwelt für Lernreisen auf und will wissen, wo es in Erfurt mit
Menschen und Einrichtungen in Kontakt kommen kann.

| Datei | Inhalt |
|---|---|
| `lernort_walkthrough.py` | Drehbuch: spielt die Analyse Schritt für Schritt über MCP durch |
| `sample-run.md` | Aufzeichnung eines echten Laufs, zum Ansehen ohne etwas zu starten |
| `zielgruppen.py` | Neun weitere Drehbücher, je eines pro Zielgruppe (siehe [unten](#eine-demo-je-zielgruppe)) |
| `runs/` | Aufzeichnungen echter Läufe dieser neun Drehbücher |
| `geoqb_demo.py` | Gemeinsame Hilfsfunktionen der neun Drehbücher |

Die Aufzeichnungen stammen von einer etwas älteren Fassung der Drehbücher; die in `runs/`
liefen gegen eine API auf Port 8071 statt 8000. Einige erklärende Sätze lauten dort noch
anders:

- „bis 2 km über das Gebiet hinaus“ und „einen Rand von 2 km“, wo die Drehbücher heute
  „mindestens 2 km (in den Ecken mehr)“ sagen;
- in `sample-run.md` „Ich lasse alle Zellen bewerten“ und ein Rand, der „für korrekte Werte am
  Rand“ mitgeladen wird; das Drehbuch lässt heute die Zellen um die Einrichtungen bewerten und
  sagt, dass Orte am Rand so auch Einrichtungen knapp außerhalb sehen;
- in Demo 02 sollen alle drei Schichten „gleich zählen“, obwohl die Apotheken das halbe
  Gewicht bekommen; das Drehbuch sagt heute „nach denselben Regeln“;
- in 07 bis 09 lädt man eigene Zahlen „mit `geoqb_upload_layer`“ hoch; das Drehbuch nennt
  heute dafür wenige hundert Punkte und für größere Daten wie ein Zensus-Gitter die API.

## 1. Starten

Voraussetzungen wie in der [Demo-Anleitung](../README.md#starten): Python 3.10 bis 3.12 mit
dem Modul `venv`, `curl` und Internetzugang. Im Wurzelverzeichnis des Repositorys:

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

## Eine Demo je Zielgruppe

Zehn Fragen an dieselbe Stadt. Nummer 1 ist die Lernort-Analyse oben. Die anderen neun
startet man mit ihrem Namen aus der Spalte „Nr.“, zum Beispiel:

```bash
geoqb-mcp/.venv/bin/python demo/mcp/zielgruppen.py 07-einzelhandel
```

`list` statt des Namens zeigt alle neun. Ohne `--cleanup` bleibt der Stapel einer Demo im
Demo-Konto stehen, für Anschlussfragen. `all --save --cleanup` nimmt alle neun neu auf,
überschreibt die Dateien in `runs/` und löscht die Stapel danach; so sind die Aufzeichnungen
entstanden.

| Nr. | Zielgruppe | Frage | Ergebnis im aufgezeichneten Lauf | Der Moment, der überzeugt | Wichtigste Einschränkung |
|---|---|---|---|---|---|
| 01 | Programmleitung Bildung | Wo treffen wir Lernpartner? | Altstadt 0,875, dann Gegend um die Fachhochschule 0,712 | Vom Score zu Einrichtungen mit Namen und Link | Orte, nicht Bereitschaft |
| `02-vertrieb` | Vertriebsleitung | Wo lohnt ein Besuchstag bei Praxen? | 4 Gebiete; am Anger 28 Praxen, 5 Zahnärzte, 7 Apotheken in 500 m | Agent nimmt Ärzte und Apotheken aus dem Katalog und definiert Zahnärzte selbst | Adressen, keine Ansprechpartner; Gebiet A hat den höchsten Score, aber nur 7 Praxen |
| `03-inserate` | Produktleitung Immobilienportal | Umgebungstext je Inserat? | Lage-Score 0,761 / 0,677 / 0,579 für drei Inserate, je ein Text aus Zahlen | Text besteht nur aus Abfrageergebnissen | Zählt OSM-Einträge, sagt nichts über Qualität |
| `04-kaeuferprofile` | Marketing Immobilien | Passt die Wohnung zu wem? | Brühl gewinnt für Familie und Studierende, Rieth für Senioren (0,704) | Dieselbe Schicht zieht ein Profil an und stößt ein anderes ab | Profile sind Annahmen |
| `05-veranstaltung` | Operations, HR | Welcher Tagungsort? | Kaisersaal 0,897, alle anderen unter 0,37 | „Was, wenn der Reisebus kommt?“ ändert Gewichte für eine Abfrage | Keine Raumgrößen, Preise, Verfügbarkeit |
| `06-buero` | Geschäftsführung, HR | Welche von vier Adressen? | Pendler: Hbf 0,944; Eltern: Hanseviertel 0,817 | Agent prüft die Vorauswahl: Die beste Zelle der Stadt (0,872) liegt über allen vier Adressen (beste 0,739) | Keine Mieten, keine Wohnorte des Teams |
| `07-einzelhandel` | Expansionsleitung | Was gewinnt ein neuer Markt? | 8,5 % der Nachfrage ohne Supermarkt in 1000 m; Kandidaten in den beiden Lücken am Stadtrand gewinnen 1,1 bis 1,3 %, ein Markt am Anger 1,5 % | Wem ein neuer Markt Kunden abnimmt und wie sehr das an Annahmen hängt: beta von 1,5 bis 3 verschiebt den Rang des Vergleichsstandorts am Anger von 19 auf 42 | Nachfrage nur genähert über Wohngebäude; am Rand fehlt die Nachfrage jenseits des Gebiets, was Kandidaten dort gewinnen, ist unterschätzt |
| `08-kita` | Stadtverwaltung, Träger | Wo ist das Angebot knapp? | 3,2 % der Nachfrage ohne Kita in 1000 m, bei 500 m sind es 18,6 % | Ergebnis hängt sichtbar am Einzugsbereich | `capacity` ist kaum gepflegt: zählt Einrichtungen, nicht Plätze; die gut versorgten Zellen liegen alle am Rand |
| `09-paketstationen` | Logistik | Wo fehlt eine Station? | 42,5 % der Nachfrage ohne Station in 500 m; bester neuer Standort versorgt 5,2 % neu | Vom Befund direkt zu drei bewerteten Kandidaten | Alle Betreiber in einer Schicht, Nachfrage genähert |
| `10-marketing` | Marketingleitung | Wo häufen sich Orte, die die Zielgruppe aufsucht? | Je drei Lagen für Studierende und Familien; Karten korrelieren mit 0,68 | Zwei Zielgruppen, zwei Karten aus einem Stapel | Einrichtungen, keine Passantenzahlen |

Wie die zehn im Vergleich dastehen:

- **Am belastbarsten** sind 01 bis 06: Sie fragen nur, was wo liegt. Das kann OpenStreetMap.
- **Am eindrucksvollsten, aber am stärksten von Annahmen abhängig** sind 07 bis 09. Sie
  nutzen anerkannte Modelle (Huff, 2SFCA), doch die Nachfrage ist hier nur genähert. Mit
  echten Zahlen des Kunden wären sie die stärksten. Das Hochladen kommt in keinem der
  Drehbücher vor. `geoqb_upload_layer` nimmt die Punkte im Werkzeugaufruf selbst, das passt
  für einige hundert Punkte; größere Daten wie ein Zensus-Gitter über die API hochladen
  (`POST …/layers/upload`, siehe [Getting started](../../docs/GETTING_STARTED.md#4-supply-demand-and-competition))
  und dem Agenten die Schicht-ID geben.
- **Am leichtesten zu überschätzen** ist 10. Nur zeigen, wenn die Einschränkung mitgesagt wird.
- **Die Innenstadt gewinnt** überall dort, wo nur Dichte zählt (01, 05, 06, 10 für
  Studierende). Unterschiede zeigen erst Profile (04, 06) und die Modelle (07 bis 09).
- In 03 bis 06 liegen die Kandidaten auf Haltestellen, bis auf den Zughafen Kulturbahnhof in
  05. Auf einer Haltestelle ist das ÖPNV-Potenzial nahe 1 und sagt nichts; beim Zughafen
  liegt es bei 0,34.

Kalt dauert ein Drehbuch 1 bis 3 Minuten, mit warmem Cache wenige Sekunden (in den
Aufzeichnungen 1 bis 8).

## Worauf das Publikum achten sollte (Lernort-Analyse)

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
- **Rand des Gebiets** (07 bis 09). Angebot wird mindestens 2 km über das Gebiet hinaus
  geladen (in den Ecken des geladenen Quadrats mehr), Nachfrage zählt nur innerhalb der 6 km
  um das Zentrum. Einrichtungen und Kandidaten am Rand bekommen deshalb zu wenig Nachfrage
  zugerechnet, und Zellen am Rand wirken besser versorgt, als sie sind. In der Aufzeichnung
  von 07 liegen beide Lücken am Rand (5,4 und 5,9 km vom Zentrum), in 08 alle drei gut
  versorgten Zellen; die Läufe weisen jeweils darauf hin. Mehr dazu unter „Edge of the data“
  in [Methods](../../docs/METHODS.md#7-limitations) (englisch).
- **Nachfrage im Einzugsbereich ist gewichtet** (08). Die Spalte „Nachfrage, nach
  Entfernung gewichtet“ der Kita-Tabelle ist der Wert `demand_in_catchment` der API: nach
  Entfernung gewichtet (Gauß, 1000 m) und damit deutlich kleiner als die Nachfrage, die
  tatsächlich im Umkreis liegt; der Lauf sagt das unter der Tabelle
  ([Methods](../../docs/METHODS.md#5-supply-and-demand-two-step-floating-catchment-area)).
- Die Koordinaten der Treffpunkte im Drehbuch sind von Hand gesetzt und ungefähr.
- Lokale Demo: SQLite, ein Demo-Zugang, API nur auf 127.0.0.1. Nicht für geteilten Betrieb.
- **Quelle nennen.** Alle Schichten stammen aus OpenStreetMap: © OpenStreetMap-Mitwirkende,
  Open Database License (ODbL). Das gilt auch für die Aufzeichnungen; wie Score und Modelle
  rechnen, steht in [Methods](../../docs/METHODS.md) (englisch).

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
sein, die API übernimmt sie). Baut die alte API nach `stop` noch Schichten, macht sie das mit
der alten Serverliste zu Ende. Bis dahin melden `stop` und der neue Start das und brechen ab,
damit keine zweite API dieselbe Datenbank nutzt; beide später wiederholen
([`../README.md`](../README.md#starten)):

```bash
demo/start.sh stop
OVERPASS_URLS='["https://maps.mail.ru/osm/tools/overpass/api/interpreter"]' demo/start.sh
```

**Einzelne Schicht scheitert** (z. B. „status 504“): Das Drehbuch versucht es einmal
erneut und arbeitet sonst ohne die Schicht weiter; das Protokoll nennt sie dann bei jedem
Ergebnis und in der Zusammenfassung. Ein erneuter Lauf holt nur die fehlenden Daten, der
Rest kommt aus dem Cache.

**Gar nichts geht:** `sample-run.md` zeigen. Mit warmem Cache (ein erfolgreicher Lauf in
den letzten 24 Stunden auf demselben Rechner) funktioniert das Drehbuch auch ganz ohne
Overpass-Server. Der Cache liegt in `demo/.data/`; wer den Ordner löscht, fängt kalt an.

Weitere Hinweise: Fehlermeldungen der API stehen in `demo/.data/api.log`.
