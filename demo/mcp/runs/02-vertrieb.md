# Vertriebsgebiete: Wo liegen die meisten Praxen und Apotheken?

**Zielgruppe:** Vertriebsleitung. **Frage:** Ein Anbieter von Praxissoftware plant Besuchstage. In welchen Gebieten erreicht der Außendienst die meisten Praxen auf engem Raum?

Lauf vom 2026-12-07 16:59 UTC gegen http://127.0.0.1:8071, Gebiet: Erfurt, 6 km um das Zentrum. Jeder Schritt ist ein echter Werkzeugaufruf über MCP (stdio); die Zahlen und Namen stammen aus den Antworten.

## 1. Katalog ansehen, Stapel zusammenstellen

**Agent:** Ich sehe zuerst nach, welche fertigen Schichtdefinitionen es gibt.

→ `geoqb_search_tags` `{}`

22 fertige Schichtdefinitionen in den Themen demand, environment, learning, leisure, meeting, services, transport.

→ `geoqb_create_stack` `{"name": "Vertriebsgebiet Praxen Erfurt", "center_lat": 50.9787, "center_lon": 11.0328, "radius_km": 6, "resolution": 9, "description": "Wo häufen sich Arztpraxen, Zahnärzte und Apotheken für Vertriebsbesuche?"}`

Stapel `61eb4910-509f-415d-a029-af29bc3fe6c9` angelegt: „Vertriebsgebiet Praxen Erfurt“.

**Agent:** Der Vertrieb will Praxen, Zahnärzte und Apotheken getrennt zählen. Der Katalog hat Ärzte (`doctors`) und Apotheken (`pharmacies`), aber keine Zahnärzte; die definiere ich selbst. Damit alle drei gleich zählen, setze ich für alle 800 m Reichweite und max_count 3.

| Schicht | Herkunft | Tags | Gewicht | Warum |
|---|---|---|---|---|
| Arztpraxen | Katalog `doctors` | `{"amenity": "doctors\|clinic"}` | 1 | Hauptzielgruppe |
| Zahnarztpraxen | eigene Tags | `{"amenity": "dentist"}` | 1 | zweite Zielgruppe |
| Apotheken | Katalog `pharmacies` | `{"amenity": "pharmacy"}` | 0.5 | liegen oft neben Praxen, kleineres Potenzial |
| ÖPNV-Haltestellen | Katalog `public_transport` | `{"public_transport": "station\|stop_position\|platform", "railway": "station\|halt\|tram_stop"}` | 0 | nur um Orte zu benennen, zählt nicht im Score |

→ `geoqb_add_layer` „Arztpraxen“ `{"name": "Arztpraxen", "polarity": "positive", "weight": 1, "reach_m": 800, "max_count": 3}`

→ `geoqb_add_layer` „Zahnarztpraxen“ `{"name": "Zahnarztpraxen", "polarity": "positive", "weight": 1, "reach_m": 800, "max_count": 3}`

→ `geoqb_add_layer` „Apotheken“ `{"name": "Apotheken", "polarity": "positive", "weight": 0.5, "reach_m": 800, "max_count": 3}`

→ `geoqb_add_layer` „ÖPNV-Haltestellen“ `{"name": "ÖPNV-Haltestellen", "polarity": "positive", "weight": 0, "reach_m": 600, "max_count": 2}`


## 2. Aufbau aus OpenStreetMap

→ `geoqb_get_stack` `{"wait_seconds": 120}`

Wartezeit: 0 s.

| Schicht | Status | Objekte | Fehlermeldung |
|---|---|---|---|
| Arztpraxen | completed | 158 | – |
| Zahnarztpraxen | completed | 53 | – |
| Apotheken | completed | 45 | – |
| ÖPNV-Haltestellen | completed | 1384 | – |


## 3. Sind die Schichten plausibel gefüllt?

→ `geoqb_layer_stats` `{"stack_id": "61eb4910-509f-415d-a029-af29bc3fe6c9"}`

| Schicht | Objekte | Zellen mit Objekten | häufigste Werte |
|---|---|---|---|
| Arztpraxen | 158 | 66 | amenity=doctors (150), amenity=clinic (8) |
| Zahnarztpraxen | 53 | 41 | amenity=dentist (53) |
| Apotheken | 45 | 40 | amenity=pharmacy (45) |
| ÖPNV-Haltestellen | 1384 | 334 | public_transport=platform (778), public_transport=stop_position (593), railway=platform (192) |

> Die Objektzahlen umfassen einen Rand von 2 km um das Gebiet. Er wird mitgeladen, damit Orte am Rand auch Einrichtungen knapp außerhalb sehen.

**Agent:** Die Objektzahlen sind die Marktgröße, soweit OpenStreetMap sie kennt. Praxen sind dort erfahrungsgemäß unvollständig erfasst; die Zahl ist eine Untergrenze.


## 4. Wo lohnt sich ein Besuchstag?

**Agent:** Ich suche die Zellen mit der höchsten Dichte und fasse Nachbarzellen zu Gebieten zusammen (mindestens 1500 m Abstand).

→ `geoqb_top_cells` `{"stack_id": "61eb4910-509f-415d-a029-af29bc3fe6c9", "limit": 50}`

743 Zellen bewertet, 4 getrennte Gebiete unter den besten 50.


## 5. Wen trifft man dort an?

**Agent:** Je Gebiet: wie viele Adressen liegen in 500 m, und welche sind die nächsten?

### Gebiet A: nahe Haltestelle Wendenstraße (237 m), Score 0.892

→ `geoqb_describe_location` `{"lat": 50.996228, "lon": 11.02798, "radius_m": 500}`

| Schicht | Anzahl in 500 m | die drei nächsten |
|---|---|---|
| Arztpraxen | 7 | [Kinderheilkunde und Jugendmedizin](https://www.openstreetmap.org/node/2471042338) 55 m; [Allgemeinmedizin](https://www.openstreetmap.org/node/1446295840) 58 m; [Innere Medizin](https://www.openstreetmap.org/node/8690403978) 62 m |
| Zahnarztpraxen | 3 | [Dr. med. Frank Limberger](https://www.openstreetmap.org/node/8690403977) 58 m; [Praxisgemeinschaft Rosenbaum & Schneidert](https://www.openstreetmap.org/node/2598641170) 219 m; [Ulrike Siering und Hartmut Geyer](https://www.openstreetmap.org/node/2598709847) 266 m |
| Apotheken | 2 | [Luther-Apotheke](https://www.openstreetmap.org/node/273432386) 84 m; [Adler-Apotheke](https://www.openstreetmap.org/node/273432330) 113 m |

### Gebiet B: nahe Haltestelle Anger (24 m), Score 0.857

→ `geoqb_describe_location` `{"lat": 50.976671, "lon": 11.034993, "radius_m": 500}`

| Schicht | Anzahl in 500 m | die drei nächsten |
|---|---|---|
| Arztpraxen | 28 | [Dermatologie](https://www.openstreetmap.org/node/3174926859) 36 m; [Augenmedizinisches Versorgungszentrum](https://www.openstreetmap.org/node/4616145090) 44 m; [HNO am Anger](https://www.openstreetmap.org/node/10732435514) 76 m |
| Zahnarztpraxen | 5 | [Zahnmedizin](https://www.openstreetmap.org/node/12512063611) 186 m; [Dr. med. dent. Matthias Müller](https://www.openstreetmap.org/node/516603784) 226 m; [Dr. med. dent. Manfred Wolf](https://www.openstreetmap.org/node/9796581258) 350 m |
| Apotheken | 7 | [Schwan-Apotheke](https://www.openstreetmap.org/node/669894046) 103 m; [Anger-Vital-Apotheke](https://www.openstreetmap.org/node/359870079) 148 m; [Pluspunktapotheke Apotheke A1](https://www.openstreetmap.org/node/358896551) 148 m |

### Gebiet C: nahe Haltestelle Straße der Nationen (100 m), Score 0.729

→ `geoqb_describe_location` `{"lat": 51.006496, "lon": 10.999779, "radius_m": 500}`

| Schicht | Anzahl in 500 m | die drei nächsten |
|---|---|---|
| Arztpraxen | 20 | [ohne Namen](https://www.openstreetmap.org/node/2784019003) 176 m; [Allgemeinmedizin](https://www.openstreetmap.org/node/2784019045) 177 m; [ohne Namen](https://www.openstreetmap.org/node/2784019092) 179 m |
| Zahnarztpraxen | 3 | [Gemeinschaftspraxis für KieferorthopädieDr. Simon Schmitt und MDDr. Anna Svoboda](https://www.openstreetmap.org/node/13507116829) 187 m; [Zahnmedizin](https://www.openstreetmap.org/node/2784019056) 194 m; [Dentalwerk Erfurt](https://www.openstreetmap.org/node/13507116827) 207 m |
| Apotheken | 2 | [Nord-Apotheke](https://www.openstreetmap.org/node/270614448) 194 m; [Park-Apotheke](https://www.openstreetmap.org/node/3472244166) 481 m |

### Gebiet D: nahe Haltestelle Windischholzhausen/X-FAB (5 m), Score 0.728

→ `geoqb_describe_location` `{"lat": 50.948407, "lon": 11.089713, "radius_m": 500}`

| Schicht | Anzahl in 500 m | die drei nächsten |
|---|---|---|
| Arztpraxen | 7 | [Praxisgemeinschaft für Anästhesie Erfurt](https://www.openstreetmap.org/node/9196064650) 35 m; [Anästhesie](https://www.openstreetmap.org/node/11500121539) 43 m; [sportklinik.EFURT](https://www.openstreetmap.org/way/239301462) 52 m |
| Zahnarztpraxen | 2 | [Zahnmedizin](https://www.openstreetmap.org/node/9196070392) 47 m; [ohne Namen](https://www.openstreetmap.org/way/187018299) 90 m |
| Apotheken | 0 | – |


## 6. Ergebnis: Besuchsgebiete im Vergleich

| Gebiet | Lage | Score | Arztpraxen in 500 m | Zahnarztpraxen in 500 m | Apotheken in 500 m |
|---|---|---|---|---|---|
| A | nahe Haltestelle Wendenstraße (237 m) | 0.892 | 7 | 3 | 2 |
| B | nahe Haltestelle Anger (24 m) | 0.857 | 28 | 5 | 7 |
| C | nahe Haltestelle Straße der Nationen (100 m) | 0.729 | 20 | 3 | 2 |
| D | nahe Haltestelle Windischholzhausen/X-FAB (5 m) | 0.728 | 7 | 2 | 0 |


## 7. Was diese Analyse nicht beurteilen kann

- GeoQB kennt Adressen, keine Ansprechpartner, keine Praxisgröße und keine vorhandene Software. Die Liste sagt, wohin man fährt, nicht, wer kauft.
- Je Abfrage nennt GeoQB pro Schicht nur die drei nächsten Einrichtungen mit Namen. Eine vollständige Besuchsliste braucht mehrere Abfragen.
- OpenStreetMap ist stellenweise lückenhaft und uneinheitlich getaggt. Eine fehlende Einrichtung heißt nicht, dass es sie nicht gibt.
- Entfernungen sind Luftlinie; Wege und Barrieren sind nicht berücksichtigt.
- Gewichte, Reichweiten und Modellparameter sind Annahmen dieses Drehbuchs, keine gemessenen Präferenzen.

**Quelle:** OpenStreetMap via Overpass API. **Lizenz:** Open Database License (ODbL), © OpenStreetMap contributors.

→ `geoqb_delete_stack` `{"stack_id": "61eb4910-509f-415d-a029-af29bc3fe6c9"}`

---

18 Werkzeugaufrufe in 2 s.
