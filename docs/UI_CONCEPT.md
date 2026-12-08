# GeoQB: Oberfläche und Schicht-Editor

Stand: Dezember 2026. Dieses Dokument beschreibt, wie man mit GeoQB arbeitet, welche Rolle
die Schicht als eigenständiges Gut ("Asset") spielt und was davon gebaut ist. Die Oberfläche
selbst ist englisch wie die übrige Web-App und die API; hier stehen die deutschen Begriffe
aus [`AGENT_OPERATIONS.md`](AGENT_OPERATIONS.md) mit dem Namen in der Oberfläche in Klammern.

**Gebaut** sind Schichtbibliothek, Schicht-Editor mit Vorschau, Stapel-Ansicht, Stapel-Anlage
und der Beispielstapel (Abschnitt 4.5). **Nur entworfen** sind Profile, Analysen und
Agenten-Aktivität (Abschnitt 5).

## 1. Wer damit arbeitet

| Rolle | Will | Braucht vor allem |
|---|---|---|
| **Analystin** baut Stapel | zu einer Frage die passenden Kontextschichten zusammenstellen und prüfen, ob sie taugen | Bibliothek, Editor, Vorschau, Statistik |
| **Leser** nutzt Ergebnisse | wissen, wo es gut ist und warum, ohne OSM-Tags zu kennen | Analysen mit Karte, Aufschlüsselung, Herkunft der Daten |
| **Aufsicht** über Agenten | sehen, was ein Agent gebaut und gefragt hat, und Brauchbares übernehmen | Aktivität, "Schicht in Bibliothek übernehmen" |

Die erste Fassung ist für die Analystin gebaut. Sie ist die Engstelle: Ohne gute Schichten
sind Scores und Analysen wertlos, und bisher konnte nur gute Schichten bauen, wer das
OSM-Tagging kannte und wusste, was `reach_m` im Score bewirkt.

## 2. Die Schicht als Asset

**Position:** Eine Schicht besteht aus zwei Dingen, die bisher eins waren, und nur eines
davon ist ein Asset.

- Die **Definition** sagt, *was* geladen wird (OSM-Tags, Größen-Tag) und *wie es zählt*
  (Richtung, Gewicht, Reichweite, Anzahl der nächsten Orte). Sie hat kein Gebiet. Sie ist das
  Asset: benannt, beschrieben, einem Thema zugeordnet, versioniert, mit Quelle und Lizenz,
  in beliebig vielen Stapeln verwendbar. Sie liegt in der Schichtbibliothek des Nutzers.
- Die **gebaute Schicht** ist die Definition, angewendet auf das Gebiet eines Stapels: die
  Daten in H3-Zellen mit Bau-Status, Statistik und Abrufdatum. Sie gehört dem Stapel.

Das Gebiet gehört damit zum Stapel und nicht zur Schicht. Deshalb fragt der Editor kein
Gebiet ab, und die Grenze von 25 km Radius prüft die Stapel-Anlage.

```
 Katalog (mitgeliefert, fest)          Bibliothek (pro Nutzer)            Stapel (Gebiet + Raster)
 ┌─────────────────────┐  anpassen   ┌──────────────────────────┐  bauen  ┌───────────────────────┐
 │ Libraries           │ ──────────▶ │ Definition  "Lernorte"   │ ──────▶ │ Schicht in "Erfurt"   │
 │ Public transport    │             │ Tags, Zählweise          │         │ 46 Objekte, 38 Zellen │
 │ …                   │             │ Name, Beschreibung, v3   │ ──────▶ │ Schicht in "Weimar"   │
 └─────────────────────┘             └──────────────────────────┘         │ 19 Objekte            │
                                          ▲   übernehmen                  └───────────────────────┘
                                          └──────────────── Schicht, die ein Agent gebaut hat
```

Was daraus folgt und gebaut ist:

- **Wiederverwenden.** Eine Definition wird in jedem Stapel mit einem Klick gebaut. Die
  Bibliothek zeigt, in welchen Stapeln sie liegt.
- **Version und Abweichung.** Jede Änderung an Tags, Größen-Tag oder Zählweise erhöht die
  Version, eine an Name, Beschreibung oder Thema nicht. Bereits gebaute Schichten ändern sich
  dadurch **nicht** von selbst; der Editor sagt das vor dem Speichern einer solchen Änderung.
  Bibliothek, Editor und Stapel-Ansicht markieren danach jede Schicht, die von der neuen
  Definition abweicht, als "out of date", und sie wird einzeln mit "update" nachgezogen.
  Unterscheiden sich Tags oder Größen-Tag, wird dabei neu gebaut, ebenso wenn die Schicht noch
  auf einen Neuaufbau wartet; sonst nicht.
  Stillschweigendes Ändern aller Stapel würde Ergebnisse ändern, die jemand schon verwendet
  hat.
- **Lokale Abweichung ist erlaubt.** Eine Schicht darf im Stapel anders eingestellt werden
  als ihre Definition (etwa kürzere Reichweite in einer dichten Innenstadt). Ist die
  Definition seit dem Bau oder dem letzten "update" unverändert, zeigt die Oberfläche dann
  "differs from library" mit "reset". "Update" und "reset" übernehmen die ganze Definition
  und verwerfen damit auch lokale Einstellungen; beide fragen vorher nach. Wurden Definition
  und Schicht beide geändert, steht nur "out of date": Die API speichert je Schicht nur die
  Version, aus der sie stammt, und keinen Verlauf, mit dem sich beides trennen ließe.
- **Übernehmen.** Eine Schicht ohne Definition, zum Beispiel von einem Agenten über die API
  gebaut, wird mit "keep" zur Definition in der Bibliothek.
- **Der Katalog bleibt, was er ist:** eine mitgelieferte Liste von Vorlagen. "Adapt" kopiert
  einen Eintrag in den Editor. "Build as is" baut ihn unverändert: Liegt in der Bibliothek
  schon eine unveränderte Kopie, wird diese gebaut, sonst wird eine angelegt. Eine angepasste
  Kopie nimmt "Build as is" nie, auch wenn sie aus demselben Eintrag stammt.

Bewusst **nicht** in dieser Fassung:

| Später | Warum nicht jetzt |
|---|---|
| Teilen im Team, öffentliche Bibliothek | braucht Organisationen und Rechte; die API kennt nur einzelne Nutzer |
| Versionsverlauf mit Vergleich und Zurücksetzen | heute nur ein Zähler; ein Verlauf lohnt erst, wenn geteilt wird |
| Statistik einer Definition über alle Stapel, Aktualitätsregeln ("monatlich neu bauen") | braucht Hintergrundjobs |
| Hochgeladene Daten als Asset | sie haben keine Definition, die man woanders anwenden könnte |
| Agenten lesen und schreiben die Bibliothek über MCP | der MCP-Server hat dafür noch keine Werkzeuge (siehe [`AGENTS.md`](AGENTS.md#the-19-tools)); die API-Endpunkte stehen bereit |

## 3. Objekte und Wege

```
 Stapel (Stacks) ──────── Stapel-Ansicht ──┬── Schichten ──▶ Editor (Schicht im Stapel)
   Gebiet, Raster                          ├── Profile          [Entwurf]
                                           ├── Analysen         [Entwurf]
                                           └── Aktivität        [Entwurf]
 Schichtbibliothek (Layer library) ────────┬── Meine Schichten ──▶ Editor (Definition)
                                           └── Katalog ──────────▶ Editor (neu, aus Vorlage)
```

Zwei Einstiege in der Seitenleiste: **Stacks** für die Frage "wo und wofür", **Layer library**
für die Bausteine. "Add layer" im Stapel führt in die Bibliothek mit vorgewähltem Stapel; von
dort wird direkt gebaut oder erst im Editor angepasst. In der API heißt der Stapel weiterhin
`Workspace`.

## 4. Was gebaut ist

### 4.1 Schichtbibliothek (`/dashboard/layers`)

![Schichtbibliothek](images/ui/library.png)

Eine Suche über eigene Definitionen und Katalog (der Katalog versteht auch deutsche
Stichwörter wie "bibliothek" oder "lärm"), Filter nach Thema, Auswahl des Stapels, in dem
gebaut wird. Jede Karte zeigt Tags, Zählweise, Version und in welchen Stapeln die Definition
liegt.

### 4.2 Schicht-Editor (`/dashboard/layers/edit`)

![Editor mit Vorschau](images/ui/editor-preview.png)

Links die Definition in drei Schritten, rechts ausprobieren und speichern.

1. **Was es ist:** Name, Beschreibung, Thema.
2. **Was geladen wird:** OSM-Tags als Zeilen aus Schlüssel und Werten. Mehrere Werte und
   mehrere Zeilen bedeuten "oder"; "und" kann die API nicht, und der Editor sagt das.
   Gängige Schlüssel und Werte werden vorgeschlagen, ein Link führt zu allen Werten in
   OpenStreetMap, und unter den Zeilen steht die Definition als Satz ("Loads every place
   where amenity is library or public_bookcase"). "any value" warnt vor der Datenmenge.
   Optional ein Größen-Tag (`value_tag`) mit dem Hinweis, dass nur die Angebot-Nachfrage-
   und Huff-Analysen ihn nutzen.
3. **Wie es zählt:** Jede Einstellung ist dort erklärt, wo sie gesetzt wird.

![Zählweise mit Reichweiten-Kurve](images/ui/editor-scoring.png)

Die Reichweite ist die Einstellung, die am leichtesten falsche Ergebnisse macht. Deshalb
zeigt der Editor die tatsächliche Abklingkurve des Scores mit den Punkten "zählt halb" und
"zählt nicht mehr", die Gehzeit und Richtwerte. Bei der Anzahl der nächsten Orte steht, wie
viel Prozent des Schichtwerts der nächste, zweitnächste usw. beiträgt. Die Formeln dafür
spiegeln `services/potential.py` und dienen nur der Erklärung; gerechnet wird in der API.

Hat eine Schicht oder Definition keine eigene Reichweite (etwa von einem Agenten ohne
`reach_m` gebaut), gilt im Score die Reichweite der Abfrage, ohne Angabe 1000 m. Der Editor
sagt das am Feld und lässt die Reichweite leer, bis man eine setzt; "Use the reach given in
the query again" nimmt das vor dem Speichern zurück. Gespeichert werden nur die geänderten
Felder, eine geänderte Beschreibung erhöht also nicht die Version.

**Prüfung beim Tippen.** Der Editor wendet dieselben Regeln an wie die API
(`validate_tags`: nur Buchstaben, Ziffern, `_`, `:`, `-`) und die Grenzen für Reichweite,
Gewicht und Anzahl. Für einen Wert wie "Gemeindezentrum für alle" bietet er die bereinigte
Schreibweise an. Solange etwas falsch ist, sind Vorschau und Speichern gesperrt.

![Prüfung beim Tippen](images/ui/editor-validation.png)

**Vorschau.** Zählt, was die Tags um den gewählten Stapel finden: Anzahl der Objekte, belegte
H3-Zellen, Abdeckung (Anteil der Zellen mit mindestens einem Objekt), häufigste Tag-Werte,
Beispiele mit Link zu OpenStreetMap und eine Karte mit Gebiet (Kreis), geladenem Ausschnitt
(gestrichelt) und den Objekten als Punkte. Objekte, Zellen und Abdeckung zählen im ganzen
geladenen Ausschnitt, mindestens 2 km über den Kreis hinaus; das steht im ersten Satz der
Vorschau, bei der Abdeckung und unter der Karte. Bei einem kleinen Stapel in einer Innenstadt
liegt die Abdeckung darum deutlich unter der im Kreis allein. Dazu eine Lesehilfe, die Vorschau
und Zählweise verbindet: "An average spot has about 0.6 of these within 1 km; the nearest 3
count", mit Warnung, wenn die Schicht so dicht ist, dass sie überall fast voll zählt, wenn ein
Tag nichts findet oder wenn kaum ein Objekt den Größen-Tag trägt. Die Vorschau kostet kein
Kontingent, weder Schichten noch Abfragen, und nutzt dieselbe Overpass-Anfrage und denselben
Cache wie der Bau: Vorschau und anschließender Bau sind eine Anfrage. Ändert man danach die
Tags, wird die alte Vorschau als veraltet markiert.

**Speichern und bauen.** "Save to library" lädt nichts. "Save and build in …" baut die Schicht
im Stapel ("Build in …", wenn die gespeicherte Definition unverändert ist); der Editor verfolgt
den Bau und zeigt danach die Zahl der Objekte. Die Statistik aus `/query/stats` (Objekte,
Zellen, Abdeckung, häufigste Werte) mit Quelle, Lizenz und Abrufdatum lädt er nur auf
Anforderung ("Show statistics"), wie die Stapelseite (4.4); jedes Laden zählt als eine Abfrage,
und der Editor sagt das unter den Zahlen. Unter "Used in" stehen alle Schichten aus dieser
Definition mit Status.

### 4.3 Eine Schicht im Stapel bearbeiten

![Änderung, die einen Neuaufbau braucht](images/ui/layer-rebuild.png)

Bisher änderte ein `PATCH` mit neuen Tags nur die gespeicherte Definition; die Daten blieben
die alten, ohne Hinweis. Die Entscheidung dazu:

- Ändert man nur Name oder Zählweise, speichert der Editor sofort und sagt, dass nichts neu
  geladen wird. Das wirkt ab dem nächsten Score.
- Ändert man Tags oder Größen-Tag, kündigt der Editor **vor** dem Speichern den Neuaufbau an
  (Dauer, kein zusätzliches Kontingent, Schicht fehlt so lange in Scores) und der Knopf heißt
  "Save and rebuild". Speichern ohne Neuaufbau bietet er nicht an. Scheitert der Neuaufbau,
  etwa weil kein Overpass-Server antwortet, bleibt die Schicht mit Status `failed` aus allen
  Antworten draußen, bis ein späterer Neuaufbau gelingt; ihre alten Objekte zählen nicht mehr.
- Entsteht der Zustand trotzdem (über die API, durch einen Agenten, nach einem Abbruch),
  setzt die API `metadata.needs_rebuild`. Die Oberfläche zeigt dann "definition changed, data
  is old" mit "Rebuild now".
- Speichert man eine Schicht, deren Aufbau mit der API abgebrochen ist ("Build stopped", siehe
  4.4), baut der Editor sie gleich neu. Nach einer Änderung erkennt die API den Abbruch nicht
  mehr, und die Schicht bliebe sonst für immer beim Warten auf den Aufbau.

### 4.4 Stapel (`/dashboard/workspaces`)

![Stapel-Ansicht mit Statistik](images/ui/stack.png)

Die Stapel-Ansicht zeigt Gebiet und Raster, je Schicht Tags, Zählweise, Status, Objektzahl,
die Verbindung zur Bibliothek und auf Wunsch die Statistik, sobald eine Schicht gebaut ist
(sie zählt als eine Abfrage und wird deshalb nicht automatisch geladen, auch nicht im Editor,
siehe 4.2). Laufende Aufbauten aktualisieren sich von selbst. Ein Aufbau, der mit der API
abgebrochen ist (Absturz, `kill -9`, Neustart), läuft nie zu Ende; die API meldet ihn je
Schicht als `build_stopped`. Die Schicht heißt dann "Build stopped" statt "Building" und hat
wieder ihren Knopf "Rebuild", der sonst während eines Aufbaus fehlt.

![Stapel anlegen](images/ui/new-stack.png)

Beim Anlegen wird das Gebiet auf der Karte gewählt. Radius über 25 km wird mit Begründung
abgelehnt, bevor etwas gesendet wird. Gebiet und Raster sind danach fest, weil jede Schicht
dafür gebaut ist.

Karten: Leaflet mit OpenStreetMap-Kacheln, ohne Konto und ohne Token. Ein anderer
Kachel-Server lässt sich mit `NEXT_PUBLIC_TILE_URL` setzen; dann gehört die Namensnennung,
die dieser Anbieter verlangt, in `NEXT_PUBLIC_TILE_ATTRIBUTION`. Der voreingestellte Server
der OpenStreetMap Foundation ist nur für geringe Nutzung gedacht
([Tile Usage Policy](https://operations.osmfoundation.org/policies/tiles/)): für Demos
reicht er, für regelmäßige Arbeit im Team braucht es einen anderen Anbieter. Gebiet und
Punkte zeichnet die Karte selbst; sie bleiben sichtbar, wenn der Kachel-Server nicht
antwortet.

### 4.5 Beispielstapel

![Beispielstapel mit den besten Orten](images/ui/example.png)

Ein neues Konto ist leer, und ein leerer Stapel erklärt nichts. Deshalb legt jedes Konto auf
Wunsch einen vorbereiteten Stapel an: „Learning places in Erfurt“ (in der API
`learning-places-erfurt`), die vier Schichten und das Profil `lernreise` des Bildes im README,
für 2 km um die Altstadt. Der Knopf "Set up the example" steht auf der Übersicht als eigene
Kachel nach "Create a stack" und "View Documentation", in den leeren Zuständen und auf der
Stapel-Liste, solange das Konto keine Kopie hat. Die Kachel steht zuletzt, damit sich nichts
verschiebt, wenn sie nach dem Laden der Beispiele erscheint; unter 1280 px Breite hat sie eine
eigene Zeile. Danach heißt die Kachel "Open the example", und der Stapel trägt das Zeichen
"Example".

Die Stapel-Seite der Kopie erklärt sich selbst ("About this example"). Zuerst steht, wie weit
der Aufbau ist. Eine gescheiterte Schicht und ein mit der API abgebrochener Aufbau stehen dort
sofort, auch während die anderen noch laden, und "Try again" baut sie neu. Ändert sich während
eines laufenden Aufbaus fünf Minuten lang keine Schicht, sagt die Seite, dass die Server wohl
langsam sind und der Aufbau weiterläuft; einen Knopf gibt es dann nicht, er würde nichts neu
starten. Die fünf Minuten misst der Browser selbst, ab der letzten Änderung, die er gesehen
hat, damit eine falsch gehende Uhr nicht zählt. Darunter steht, was das Beispiel zeigt, was
das Profil tut und mit welchen Gewichten, und vier Fragen mit dem Weg zur Antwort. Zwei
beantwortet die Seite selbst, jede als eine Abfrage auf Knopfdruck, sobald eine Schicht gebaut
ist, auch während der Rest noch lädt (Schichten, die noch fehlen, lässt die Antwort aus und
nennt sie): "Show statistics" (die Zahlen erscheinen in den Schichten darunter) und "Show the
best places", die fünf besten Zellen für das Profil mit Score und Entfernung zum nächsten Ort
jeder Schicht, nummeriert auch auf der Karte oben, die dafür an die Zellen heranzoomt. Für die
anderen beiden sagt sie, dass die Oberfläche sie noch nicht stellt, nennt die Abfrage der API
und verweist auf "Getting started". Jede Schicht zeigt ihre Rolle im Beispiel und ihr Gewicht
im Profil, das die besten Orte statt ihres eigenen Gewichts nehmen, oder dass das Profil sie
auslässt. Fehlt der Kopie eine Schicht des Beispiels, oder hat sie andere Tags, sagt die Seite
das unter der Beschreibung und nennt den Weg zum Neuanfang. Am Ende schlägt sie eine Änderung
vor, die die Rangfolge bewegt (die Reichweite einer Schicht), sagt, dass eine neue Schicht
erst mit einem Gewicht im Profil zählt und die Oberfläche Profile noch nicht ändert, und zeigt
den Weg zu einem eigenen Stapel; dabei sagt sie, dass die Schichten des Beispiels gegen das
Schicht-Kontingent zählen.

Die besten Orte sind die erste, bewusst kleine Antwort in der Oberfläche. Sie stehen nur beim
Beispiel; die Analysen aus Abschnitt 5 kommen später und für jeden Stapel.

## 5. Entwurf: was als Nächstes kommt

Diese Bildschirme sind nicht gebaut. Die API dafür gibt es bereits, außer für die Aktivität
und das Speichern von Berichten.

**Profile** (Reiter im Stapel). Eine Tabelle, Schichten in Zeilen, Profile in Spalten, in
jeder Zelle ein Regler von −10 bis +10. Muss zeigen: was ein Profil ignoriert (Gewicht 0),
und sofort die Wirkung, etwa die zehn besten Zellen je Profil auf einer Karte nebeneinander.

```
 Schicht                 familie   studierende   lernreise
 Kindergärten             +9 ████       0           0
 Bars und Kneipen         −7 ███       +7 ███       0
 Bibliotheken             +5 ██        +8 ████     +8 ████
 [Karte: beste Zellen]   [Karte]      [Karte]      [Karte]
```

**Analysen** (Reiter im Stapel). Drei Fragen statt drei Modellnamen: "Wo ist es gut für …?"
(Potential mit Profil, Zellenkarte, Klick auf eine Zelle zeigt die Aufschlüsselung je
Schicht), "Reicht das Angebot?" (2SFCA: Angebots- und Nachfrageschicht wählen, unterversorgte
Zellen), "Wer gewinnt welchen Anteil, was brächte ein neuer Standort?" (Huff: Standort auf
die Karte setzen). Jede Antwort trägt Methode, Datenstand und Lizenz und lässt sich als
Bericht für den Leser speichern. Diese Seite ist der Einstieg für die Rolle "Leser". Einen
ersten, kleinen Teil gibt es beim Beispielstapel: die fünf besten Zellen für sein Profil als
Liste und auf der Karte (Abschnitt 4.5).

**Agenten-Aktivität** (Reiter im Stapel und global). Zeitleiste: welcher API-Key hat wann
welchen Stapel angelegt, welche Schicht gebaut, welche Abfrage gestellt. Bei jeder vom Agenten
gebauten Schicht "prüfen" (öffnet den Editor mit Statistik) und "in Bibliothek übernehmen".
Braucht in der API, dass Nutzungsereignisse den API-Key festhalten; heute tun sie das nicht.

**Weggelassen in der ersten Fassung**, neben dem oben Genannten: Hexagon-Darstellung auf den
Karten (die Vorschau zeigt Punkte), Gebiete als Polygon oder Gemeindegrenze, eigene Daten
hochladen in der Oberfläche (geht über die API), deutsche Sprachfassung der Oberfläche,
Tag-Vorschläge direkt aus taginfo. Abrechnung und Einstellungen gehören nicht zu dieser Fassung:
Beide Seiten sind Gestaltungsentwürfe ohne Funktion. Die Einstellungsseite zeigt Name, E-Mail
und Tarif; die Formulare für Passwort, Zwei-Faktor-Anmeldung und Benachrichtigungen sind
gesperrt. Nichts davon lässt sich dort oder über die API ändern.

## 6. Änderungen an der API

Neu, in eigenen Dateien (`api/v1/layer_assets.py`, `services/layer_preview.py`):

| Endpunkt | Zweck |
|---|---|
| `POST /layer-preview` | Vorschau für Tags in einem Stapel oder einer Bounding Box; baut nichts und speichert nur die Overpass-Antwort im Cache und ein Nutzungsereignis (`layer_previewed` mit Nutzer, Stapel und Tags), das nicht aufs Kontingent zählt; Antwort bleibt klein (höchstens 5000 Kartenpunkte, 100 Beispiele) |
| `GET/POST /layer-assets`, `GET/PATCH/DELETE /layer-assets/{id}` | Definitionen der Bibliothek. Felder: `name`, `description`, `topic`, `tags`, `polarity`, `weight`, `reach_m`, `max_count`, `value_tag`, beim Anlegen auch `catalog_id`. `PATCH` ändert nur die gesendeten Felder; `description`, `topic`, `reach_m` und `value_tag` lassen sich mit `null` leeren. Eine Änderung an Tags, Größen-Tag oder Zählweise erhöht `version`. Die Antwort listet unter `uses` die daraus gebauten Schichten, je mit `asset_version` (Version, aus der sie stammt) und `is_current` (stimmt in allen Feldern der Definition überein) |
| `POST /layer-assets/from-layer` | bestehende Schicht als Definition übernehmen; Felder `workspace_id`, `layer_id`, optional `name`, `description`, `topic` |
| `POST /layer-assets/{id}/layers` | Definition in einem Stapel bauen (zählt wie eine neue Schicht); Felder `workspace_id`, optional `name` |
| `POST /layer-assets/{id}/apply/{workspace_id}/{layer_id}` | Schicht auf den Stand der Definition bringen (alle Felder der Definition); baut neu, wenn Tags oder Größen-Tag abweichen oder die Schicht noch `metadata.needs_rebuild` trägt. Mit `?rebuild=false` behält die Schicht ihre Daten und bekommt `metadata.needs_rebuild`; ein späteres `apply` ohne den Parameter baut sie neu |

Neu in jeder Antwort mit Schichten: `build_stopped`, wahr für eine Schicht, die auf einen
Aufbau wartet, der mit dem API-Prozess abgebrochen ist. So unterscheidet die Oberfläche einen
abgebrochenen Aufbau von einem langsamen, ohne Uhrzeiten von Browser und Server zu vergleichen.
Es ist ein Feld der Antwort, nicht der Datenbank.

Geändert an `PATCH /workspaces/{id}/layers/{layer_id}`: Tags werden jetzt geprüft wie beim
Anlegen, `value_tag` ist änderbar, `reach_m` und `value_tag` lassen sich mit `null` leeren,
und eine Änderung an Tags, Gebiet, Auflösung oder `value_tag` setzt
`metadata.needs_rebuild`, bis neu gebaut ist.

Datenmodell: zwei **neue** Tabellen, `layer_assets` und `layer_asset_uses` (welche Schicht
aus welcher Version welcher Definition stammt). Bestehende Tabellen sind unverändert, damit
vorhandene Datenbanken ohne Migration weiterlaufen; die neuen Tabellen entstehen beim Start.
Die Berechnung der Scores ist nicht angefasst.

Für den Beispielstapel neu in `api/v1/examples.py` und `app/examples.py`: `GET /examples`
(Beispiele mit der eigenen Kopie) und `POST /examples/{id}` (anlegen über dieselben Wege wie
Stapel, Schichten und Profile von Hand; gibt es die Kopie schon, 200 ohne Neues, gescheiterte
und abgebrochene Schichten werden neu gebaut). Er braucht keine neue Tabelle: welcher Stapel die
Kopie ist, hält ein Nutzungsereignis `example_created` fest.
