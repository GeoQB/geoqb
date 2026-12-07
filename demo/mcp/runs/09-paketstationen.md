# Paketstationen: Wo fehlt eine in Laufweite?

**Zielgruppe:** Netzplanung in der Logistik. **Frage:** Wie viel Nachfrage hat keine Paketstation in Laufweite, und welcher neue Standort schließt die größte Lücke?

Lauf vom 2026-12-07 17:00 UTC gegen http://127.0.0.1:8071, Gebiet: Erfurt, 6 km um das Zentrum. Jeder Schritt ist ein echter Werkzeugaufruf über MCP (stdio); die Zahlen und Namen stammen aus den Antworten.

## 1. Katalog ansehen, Stapel zusammenstellen

**Agent:** Ich sehe zuerst nach, welche fertigen Schichtdefinitionen es gibt.

→ `geoqb_search_tags` `{}`

22 fertige Schichtdefinitionen in den Themen demand, environment, learning, leisure, meeting, services, transport.

→ `geoqb_create_stack` `{"name": "Paketstationen Erfurt", "center_lat": 50.9787, "center_lon": 11.0328, "radius_km": 6, "resolution": 9, "description": "Wo fehlt eine Paketstation in Laufweite, und welcher neue Standort bringt am meisten?"}`

Stapel `857eea4a-b4b5-4774-b630-d7b5a9e3c653` angelegt: „Paketstationen Erfurt“.

**Agent:** Paketstationen stehen nicht im Katalog, in OpenStreetMap aber schon (`amenity=parcel_locker`). Nachfrage sind näherungsweise die Wohngebäude.

| Schicht | Herkunft | Tags | Gewicht | Warum |
|---|---|---|---|---|
| Paketstationen | eigene Tags | `{"amenity": "parcel_locker"}` | 1 | bestehendes Netz, alle Betreiber |
| Wohngebäude | Katalog `residential_buildings` | `{"building": "apartments\|residential\|house\|detached\|semidetached_house\|terrace\|dormitory"}` | 0 | Näherung für Nachfrage: Wohngebäude, gewichtet mit der Geschosszahl |
| ÖPNV-Haltestellen | Katalog `public_transport` | `{"public_transport": "station\|stop_position\|platform", "railway": "station\|halt\|tram_stop"}` | 0 | nur um Orte zu benennen, zählt nicht im Score |

→ `geoqb_add_layer` „Paketstationen“ `{"name": "Paketstationen", "polarity": "positive", "weight": 1, "reach_m": 500, "max_count": 1}`

→ `geoqb_add_layer` „Wohngebäude“ `{"name": "Wohngebäude", "polarity": "positive", "weight": 0, "reach_m": 500, "max_count": 3, "value_tag": "building:levels"}`

→ `geoqb_add_layer` „ÖPNV-Haltestellen“ `{"name": "ÖPNV-Haltestellen", "polarity": "positive", "weight": 0, "reach_m": 600, "max_count": 2}`


## 2. Aufbau aus OpenStreetMap

→ `geoqb_get_stack` `{"wait_seconds": 120}`

Wartezeit: 0 s.

| Schicht | Status | Objekte | Fehlermeldung |
|---|---|---|---|
| Paketstationen | completed | 63 | – |
| Wohngebäude | completed | 14378 | – |
| ÖPNV-Haltestellen | completed | 1384 | – |


## 3. Sind die Schichten plausibel gefüllt?

→ `geoqb_layer_stats` `{"stack_id": "857eea4a-b4b5-4774-b630-d7b5a9e3c653"}`

| Schicht | Objekte | Zellen mit Objekten | häufigste Werte |
|---|---|---|---|
| Paketstationen | 63 | 55 | amenity=parcel_locker (63) |
| Wohngebäude | 14378 | 568 | building=apartments (6907), building=house (2898), building=detached (1878) |
| ÖPNV-Haltestellen | 1384 | 334 | public_transport=platform (778), public_transport=stop_position (593), railway=platform (192) |

> Die Objektzahlen umfassen einen Rand von 2 km um das Gebiet. Er wird mitgeladen, damit Orte am Rand auch Einrichtungen knapp außerhalb sehen.


## 4. Wie viel Nachfrage hat keine Station in Laufweite?

**Agent:** Laufweite setze ich auf 500 m Luftlinie; innerhalb zählt jede Station gleich.

→ `geoqb_supply_demand` `{"catchment_m": 500, "decay": "step", "limit": 40}`

| Kennzahl | Wert |
|---|---|
| Paketstationen | 63 |
| Nachfrage gesamt (Gebäude × Geschosse) | 27873.2 |
| Anteil der Nachfrage ohne Station in 500 m | 42.5 % |


## 5. Drei Kandidaten in den größten Lücken

**Agent:** Je Kandidat frage ich: Wie viel Nachfrage läge neu in Laufweite, und wie viel würde die Station insgesamt anziehen?

→ `geoqb_market_shares` `candidate`: nahe Haltestelle Webergasse/Andreaskirche (174 m), `max_distance_m`: 500

→ `geoqb_market_shares` `candidate`: nahe Haltestelle Ruhrstraße (96 m), `max_distance_m`: 500

→ `geoqb_market_shares` `candidate`: nahe Haltestelle Hochheimer Straße (163 m), `max_distance_m`: 500

| Kandidat | neu versorgte Nachfrage | Anteil an der Gesamtnachfrage | erwartete Nachfrage der Station |
|---|---|---|---|
| nahe Haltestelle Webergasse/Andreaskirche (174 m) | 1461.5 | 5.2 % | 1547.5 |
| nahe Haltestelle Ruhrstraße (96 m) | 1124.0 | 4.0 % | 1258.0 |
| nahe Haltestelle Hochheimer Straße (163 m) | 674.5 | 2.4 % | 803.1 |


## 6. Welche bestehenden Stationen sind am stärksten belastet?

| Station | Nachfrage in 500 m | Kapazität je Nachfrage |
|---|---|---|
| [DHL Packstation](https://www.openstreetmap.org/node/11916256675) | 1463.0 | 0.000684 |
| [DHL Packstation](https://www.openstreetmap.org/node/9050020329) | 1445.0 | 0.000692 |
| [110](https://www.openstreetmap.org/node/12481063186) | 1417.0 | 0.000706 |
| [DHL Packstation](https://www.openstreetmap.org/node/9721632467) | 1320.0 | 0.000758 |
| [amazon hub](https://www.openstreetmap.org/node/13008985737) | 1242.0 | 0.000805 |


## 7. Was diese Analyse nicht beurteilen kann

- Die Nachfrage ist eine Näherung: als Wohngebäude getaggte Gebäude in OpenStreetMap, gewichtet mit der Geschosszahl, wo sie eingetragen ist (sonst 1). Das sind keine Einwohner, Haushalte oder Kunden. Für eine belastbare Aussage lädt man eigene Zahlen mit `geoqb_upload_layer` hoch.
- Rand des Gebiets: Angebot wird bis 2 km über das Gebiet hinaus geladen, Nachfrage zählt nur innerhalb der 6 km um das Zentrum. Einrichtungen und Kandidaten am Rand bekommen deshalb zu wenig Nachfrage zugerechnet, und Zellen am Rand wirken besser versorgt, als sie sind.
- Alle Betreiber liegen in einer Schicht. Für ein einzelnes Netz müsste man nach Betreiber trennen oder die eigenen Standorte hochladen.
- Fachzahl, Auslastung und Sendungsmengen sind nicht bekannt; jede Station zählt als 1.
- OpenStreetMap ist stellenweise lückenhaft und uneinheitlich getaggt. Eine fehlende Einrichtung heißt nicht, dass es sie nicht gibt.
- Entfernungen sind Luftlinie; Wege und Barrieren sind nicht berücksichtigt.
- Gewichte, Reichweiten und Modellparameter sind Annahmen dieses Drehbuchs, keine gemessenen Präferenzen.

**Quelle:** OpenStreetMap via Overpass API. **Lizenz:** Open Database License (ODbL), © OpenStreetMap contributors.

→ `geoqb_delete_stack` `{"stack_id": "857eea4a-b4b5-4774-b630-d7b5a9e3c653"}`

---

15 Werkzeugaufrufe in 5 s.
