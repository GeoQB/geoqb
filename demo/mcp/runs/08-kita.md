# Kita-Versorgung: Wo ist das Angebot knapp?

**Zielgruppe:** Stadtverwaltung, Jugendamt, Träger. **Frage:** In welchen Wohnlagen ist das Kita-Angebot im Verhältnis zur Nachfrage knapp?

Lauf vom 2026-12-07 17:00 UTC gegen http://127.0.0.1:8071, Gebiet: Erfurt, 6 km um das Zentrum. Jeder Schritt ist ein echter Werkzeugaufruf über MCP (stdio); die Zahlen und Namen stammen aus den Antworten.

## 1. Katalog ansehen, Stapel zusammenstellen

**Agent:** Ich sehe zuerst nach, welche fertigen Schichtdefinitionen es gibt.

→ `geoqb_search_tags` `{}`

22 fertige Schichtdefinitionen in den Themen demand, environment, learning, leisure, meeting, services, transport.

→ `geoqb_create_stack` `{"name": "Kita-Versorgung Erfurt", "center_lat": 50.9787, "center_lon": 11.0328, "radius_km": 6, "resolution": 9, "description": "Wo ist das Angebot an Kitas im Verhältnis zu den Wohnlagen knapp?"}`

Stapel `1d1f2243-5c7f-4ceb-9e65-6ab4b825cdca` angelegt: „Kita-Versorgung Erfurt“.

**Agent:** Angebot sind die Kindergärten, mit der Platzzahl aus dem Tag `capacity`, wo er eingetragen ist. Nachfrage sind näherungsweise die Wohngebäude.

| Schicht | Herkunft | Tags | Gewicht | Warum |
|---|---|---|---|---|
| Kitas | eigene Tags | `{"amenity": "kindergarten"}` | 1 | Angebot, Größe aus `capacity` |
| Wohngebäude | Katalog `residential_buildings` | `{"building": "apartments\|residential\|house\|detached\|semidetached_house\|terrace\|dormitory"}` | 0 | Näherung für Nachfrage: Wohngebäude, gewichtet mit der Geschosszahl |
| ÖPNV-Haltestellen | Katalog `public_transport` | `{"public_transport": "station\|stop_position\|platform", "railway": "station\|halt\|tram_stop"}` | 0 | nur um Orte zu benennen, zählt nicht im Score |

→ `geoqb_add_layer` „Kitas“ `{"name": "Kitas", "polarity": "positive", "weight": 1, "reach_m": 1000, "max_count": 2, "value_tag": "capacity"}`

→ `geoqb_add_layer` „Wohngebäude“ `{"name": "Wohngebäude", "polarity": "positive", "weight": 0, "reach_m": 500, "max_count": 3, "value_tag": "building:levels"}`

→ `geoqb_add_layer` „ÖPNV-Haltestellen“ `{"name": "ÖPNV-Haltestellen", "polarity": "positive", "weight": 0, "reach_m": 600, "max_count": 2}`


## 2. Aufbau aus OpenStreetMap

→ `geoqb_get_stack` `{"wait_seconds": 120}`

Wartezeit: 0 s.

| Schicht | Status | Objekte | Fehlermeldung |
|---|---|---|---|
| Kitas | completed | 100 | – |
| Wohngebäude | completed | 14378 | – |
| ÖPNV-Haltestellen | completed | 1384 | – |


## 3. Sind die Schichten plausibel gefüllt?

→ `geoqb_layer_stats` `{"stack_id": "1d1f2243-5c7f-4ceb-9e65-6ab4b825cdca"}`

| Schicht | Objekte | Zellen mit Objekten | häufigste Werte |
|---|---|---|---|
| Kitas | 100 | 83 | amenity=kindergarten (100) |
| Wohngebäude | 14378 | 568 | building=apartments (6907), building=house (2898), building=detached (1878) |
| ÖPNV-Haltestellen | 1384 | 334 | public_transport=platform (778), public_transport=stop_position (593), railway=platform (192) |

> Die Objektzahlen umfassen einen Rand von 2 km um das Gebiet. Er wird mitgeladen, damit Orte am Rand auch Einrichtungen knapp außerhalb sehen.


## 4. Versorgung im Überblick

**Agent:** Zwei-Schritt-Einzugsbereichsmethode (2SFCA), Einzugsbereich 1000 m, nähere Kitas zählen mehr.

→ `geoqb_supply_demand` `{"catchment_m": 1000, "decay": "gaussian", "limit": 30}`

| Kennzahl | Wert |
|---|---|
| Kitas | 100 |
| Summe der Kapazität | 149.0 |
| Zellen mit Nachfrage | 458 |
| Nachfrage gesamt (Gebäude × Geschosse) | 27873.2 |
| Anteil der Nachfrage ohne Kita in 1000 m | 3.2 % |

> Summe der Kapazität 149.0 bei 100 Kitas: Das Tag `capacity` ist kaum gepflegt, fast jede Kita zählt als 1. Die Auswertung vergleicht also im Wesentlichen die Zahl der Einrichtungen mit der Nachfrage, nicht die Zahl der Plätze.


## 5. Wo ist es knapp, wo gut?

|  | Lage | vom Zentrum | Nachfrage in der Zelle | Erreichbarkeit (Kapazität je Nachfrage) |
|---|---|---|---|---|
| unterversorgt | nahe Haltestelle Niedernissa (237 m) | 5.9 km | 134.0 | 0.0 |
| unterversorgt | nahe Haltestelle Sulzer Siedlung (148 m) | 5.4 km | 104.0 | 0.0 |
| unterversorgt | nahe Haltestelle Urbich, Schule (332 m) | 4.5 km | 77.0 | 0.0 |
| gut versorgt | nahe Haltestelle Schmira (174 m) | 5.1 km | 4.0 | 0.049578 |
| gut versorgt | nahe Haltestelle Kerspleben (39 m) | 5.7 km | 2.0 | 0.047151 |
| gut versorgt | nahe Haltestelle Am Roten Hof (255 m) | 5.0 km | 7.0 | 0.034973 |

> Weniger als 2 km vom Rand des Gebiets (Radius 6 km) liegen: nahe Haltestelle Schmira (174 m); nahe Haltestelle Kerspleben (39 m); nahe Haltestelle Am Roten Hof (255 m). Die Kitas dort bekommen keine Nachfrage von jenseits des Rands zugerechnet; die Erreichbarkeit kann dort zu hoch sein.


## 6. Welche Kitas stehen unter dem größten Druck?

| Kita | Kapazität | Nachfrage, nach Entfernung gewichtet | Kapazität je Nachfrage |
|---|---|---|---|
| [Evangelischer Pergamenterkindergarten](https://www.openstreetmap.org/way/273804448) | 1.0 | 1781.9 | 0.000561 |
| [Lindenparadies](https://www.openstreetmap.org/way/415462783) | 1.0 | 1634.4 | 0.000612 |
| [Evangelischer Predigerkindergarten](https://www.openstreetmap.org/way/508611852) | 1.0 | 1609.8 | 0.000621 |
| [Stiftskindergarten](https://www.openstreetmap.org/way/998397012) | 1.0 | 1573.8 | 0.000635 |
| [Kinderwelt](https://www.openstreetmap.org/way/464882954) | 1.0 | 1478.8 | 0.000676 |

> Die Nachfrage ist gewichtet wie in der Berechnung: Nachfrage an der Kita zählt voll, in 500 m Entfernung etwa ein Drittel, in 1.000 m kaum noch. Sie ist deshalb kleiner als die Nachfrage im Umkreis von 1.000 m.


## 7. Wie stark hängt das am Einzugsbereich?

→ `geoqb_supply_demand` `{"catchment_m": 500, "decay": "step", "limit": 1}`

→ `geoqb_supply_demand` `{"catchment_m": 1500, "decay": "gaussian", "limit": 1}`

| Einzugsbereich | Anteil der Nachfrage ohne Kita in Reichweite |
|---|---|
| 1000 m, gaussian | 3.2 % |
| 500 m, step | 18.6 % |
| 1500 m, gaussian | 0.5 % |


## 8. Was diese Analyse nicht beurteilen kann

- Die Nachfrage ist eine Näherung: als Wohngebäude getaggte Gebäude in OpenStreetMap, gewichtet mit der Geschosszahl, wo sie eingetragen ist (sonst 1). Das sind keine Einwohner, Haushalte oder Kunden. Für eine belastbare Aussage lädt man eigene Zahlen mit `geoqb_upload_layer` hoch. Hier besonders: Wohngebäude sind keine Kinder im Kita-Alter.
- Die Erreichbarkeit ist deshalb kein Wert „Plätze je Kind“, sondern ein Vergleichsmaß zwischen Lagen derselben Stadt.
- Rand des Gebiets: Angebot wird bis 2 km über das Gebiet hinaus geladen, Nachfrage zählt nur innerhalb der 6 km um das Zentrum. Einrichtungen und Kandidaten am Rand bekommen deshalb zu wenig Nachfrage zugerechnet, und Zellen am Rand wirken besser versorgt, als sie sind.
- Freie Plätze, Träger, Öffnungszeiten und Wartelisten sind nicht bekannt.
- OpenStreetMap ist stellenweise lückenhaft und uneinheitlich getaggt. Eine fehlende Einrichtung heißt nicht, dass es sie nicht gibt.
- Entfernungen sind Luftlinie; Wege und Barrieren sind nicht berücksichtigt.
- Gewichte, Reichweiten und Modellparameter sind Annahmen dieses Drehbuchs, keine gemessenen Präferenzen.

**Quelle:** OpenStreetMap via Overpass API. **Lizenz:** Open Database License (ODbL), © OpenStreetMap contributors.

→ `geoqb_delete_stack` `{"stack_id": "1d1f2243-5c7f-4ceb-9e65-6ab4b825cdca"}`

---

17 Werkzeugaufrufe in 5 s.
