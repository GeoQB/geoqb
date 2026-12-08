# Demo: Standortmodelle

Zeigt die drei Modelle von GeoQB an echten Daten aus OpenStreetMap für Erfurt. Wie die
Modelle rechnen, steht in [Methods](../../docs/METHODS.md) (englisch).

1. **Potential nach Profil:** Wo ist es für wen gut? Drei Profile (Familie, Studierende,
   Lernreise) bewerten dieselben Schichten unterschiedlich.
2. **Angebot und Nachfrage (2SFCA):** Wo fehlen Apotheken, gemessen an der Wohnbebauung?
3. **Wettbewerb (Huff):** Welche Supermärkte gewinnen welchen Anteil, und was würde ein
   neuer Standort gewinnen?

Ein fertiger Lauf steht in [`sample-report.md`](sample-report.md).

## Ausführen

Zuerst die API starten (siehe [`../README.md`](../README.md)), dann:

```bash
geoqb-api/.venv/bin/python demo/analysis/run_demo.py > demo/analysis/report.md
```

Der erste Lauf baut zehn Schichten aus OpenStreetMap auf und dauert einige Minuten (bei der
letzten Prüfung gut fünf Minuten). Der Fortschritt erscheint im Terminal, der Bericht landet
in der Datei. Das Skript legt den Stapel „Demo Erfurt“ im Demo-Konto an und verwendet ihn
bei jedem weiteren Lauf wieder, mit den Daten seines ersten Aufbaus. Wann sie abgerufen
wurden, steht im Kopf des Berichts. Neuere Daten gibt es erst, wenn der letzte Abruf mehr als
24 Stunden zurückliegt: dann den Stapel löschen, etwa im Dashboard auf der Seite „Stacks“, und
das Skript erneut starten. Vorher baut der nächste Lauf ihn mit denselben Daten aus dem Cache
der API auf. Scheitert eine Schicht, weil kein
Overpass-Server antwortet, versucht das Skript sie bis zu zweimal erneut; danach hilft der
Abschnitt zu Overpass in [`../README.md`](../README.md#wenn-der-aufbau-von-schichten-scheitert).

Das Skript spricht die API unter `http://127.0.0.1` auf dem Port aus `GEOQB_DEMO_PORT` an
(Standard 8000), wie `demo/start.sh`. Läuft die Demo auf einem anderen Port, die Variable auch
dem Skript mitgeben, etwa `GEOQB_DEMO_PORT=8001 geoqb-api/.venv/bin/python
demo/analysis/run_demo.py > demo/analysis/report.md`. Eine andere Adresse lässt sich als
erstes Argument übergeben.

`report.md` ist der eigene Bericht dieses Laufs und wird von git ignoriert; `sample-report.md` ist
der aufgezeichnete Lauf.

## Mit dem Agenten weiterfragen

Nach `demo/start.sh` hat ein im Hauptverzeichnis gestarteter Agent Zugriff auf den Stapel.
Ohne Profil zählt jede Schicht mit ihrem eigenen Gewicht; die Schicht der Wohngebäude, die
Näherung für die Nachfrage, hat Gewicht 0 und zählt dann nicht mit. Das Skript setzt das bei
jedem Lauf, auch in einem Stapel aus einem früheren Lauf. Fragen, die sich für eine Vorführung
eignen:

- „Welche Stapel gibt es in GeoQB? Zeig mir die Schichten und Profile von Demo Erfurt.“
- „Wo in Erfurt ist es für das Profil lernreise am besten, und welche Einrichtungen liegen
  dort?“
- „Lege ein Profil für Seniorinnen und Senioren an und vergleiche es mit dem Profil
  studierende.“
- „Vergleiche Domplatz, Hauptbahnhof und Rieth für das Profil familie.“
- „Wo ist die Versorgung mit Apotheken am schlechtesten? Was ändert sich bei einem
  Einzugsbereich von 1.500 m?“
- „Was würde ein neuer Supermarkt am Ringelberg gewinnen, und wem nimmt er Kundschaft ab?“

## Was die Demo nicht zeigt

- **Keine Einwohnerzahlen.** Die Nachfrage ist eine Näherung aus Wohngebäuden und ihrer
  Geschosszahl. Für belastbare Aussagen braucht es Bevölkerungsdaten, etwa das
  Zensus-Gitter, die sich als eigene Schicht hochladen lassen.
- **Keine Wege.** Entfernungen sind Luftlinien. Flüsse, Bahntrassen und Höhenunterschiede
  bleiben unberücksichtigt.
- **Keine kalibrierten Gewichte.** Profilgewichte und Huff-Exponenten sind Annahmen. Die
  Ergebnisse zeigen, wie die Methode arbeitet, und sind keine Prognose.
- **Lücken in OpenStreetMap.** Fehlt eine Einrichtung in den Daten, fehlt sie im Ergebnis.
- **Flächen als Punkte.** Parks, Gewerbegebiete und Straßenabschnitte zählen als ein Punkt in
  ihrer Mitte.
- **Nachfrage im Einzugsbereich ist gewichtet.** Die Spalte „Wohngeschosse, nach Entfernung
  gewichtet“ der Apotheken-Tabelle ist der Wert `demand_in_catchment` der API: die Nachfrage
  nach Entfernung gewichtet wie im Modell (Gauß, 1.000 m); der Bericht sagt das unter der
  Tabelle. Der Wert ist deutlich kleiner als die Zahl der Wohngeschosse, die tatsächlich im
  Umkreis von 1.000 m liegen; für die Apotheken im aufgezeichneten Bericht ist er um den Faktor
  2,8 bis 4,2 kleiner.
  Die Tabelle ordnet nach diesem Wert; nach den Wohngeschossen im Umkreis stünden andere
  Apotheken vorn
  ([Methods](../../docs/METHODS.md#5-supply-and-demand-two-step-floating-catchment-area)).
- **Rand des Gebiets.** Die Daten reichen mindestens 2 km über das Gebiet hinaus (in den Ecken
  des geladenen Quadrats mehr). Apotheken und Supermärkte in diesem Rand zählen als Angebot,
  Wohngebäude dort aber nicht als Nachfrage: Ihre eigene Versorgung weiter außen ist nicht
  geladen. Einrichtungen am Rand tragen deshalb weniger Nachfrage, als sie tatsächlich
  bedienen. Zellen am Rand wirken dadurch besser versorgt und neue Standorte am Rand
  schwächer, als sie sind. Der neue Supermarkt im aufgezeichneten Bericht liegt 5,4 km vom
  Zentrum und damit nahe am Rand; der Bericht weist darauf hin. Der aufgezeichnete Bericht
  stammt von einer älteren Fassung des Skripts und spricht noch vom „2 km breiten Rand“ und
  von „bis 2 km“, wo das Skript heute „mindestens 2 km“ sagt.

## Daten und Lizenz

Alle Schichten stammen aus OpenStreetMap: © OpenStreetMap-Mitwirkende, Open Database License
(ODbL), siehe [openstreetmap.org/copyright](https://www.openstreetmap.org/copyright). Das gilt
auch für `sample-report.md` und jeden neuen Bericht.
