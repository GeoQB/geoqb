# Tagung und Offsite: Welcher Ort hat alles in Laufweite?

**Zielgruppe:** Operations, HR, Veranstaltungsplanung. **Frage:** Fünf mögliche Veranstaltungsorte: Wo sind Unterkunft, Essen und Anreise am besten?

Lauf vom 2026-12-07 16:59 UTC gegen http://127.0.0.1:8071, Gebiet: Erfurt, 6 km um das Zentrum. Jeder Schritt ist ein echter Werkzeugaufruf über MCP (stdio); die Zahlen und Namen stammen aus den Antworten.

## 1. Katalog ansehen, Stapel zusammenstellen

**Agent:** Ich sehe zuerst nach, welche fertigen Schichtdefinitionen es gibt.

→ `geoqb_search_tags` `{}`

22 fertige Schichtdefinitionen in den Themen demand, environment, learning, leisure, meeting, services, transport.

→ `geoqb_create_stack` `{"name": "Tagungsorte Erfurt", "center_lat": 50.9787, "center_lon": 11.0328, "radius_km": 6, "resolution": 9, "description": "Welcher Veranstaltungsort hat Unterkunft, Essen und Anreise in Laufweite?"}`

Stapel `b5270429-c184-4340-b823-3336a1e0b321` angelegt: „Tagungsorte Erfurt“.

**Agent:** Restaurants und Bahnhöfe stehen nicht im Katalog, ich definiere sie selbst. Für Bahnhöfe setze ich eine große Reichweite und max_count 1: Einer genügt.

| Schicht | Herkunft | Tags | Gewicht | Warum |
|---|---|---|---|---|
| Unterkünfte | Katalog `accommodation` | `{"tourism": "hostel\|hotel\|guest_house"}` | 1 | Gäste übernachten in Laufweite |
| Restaurants | eigene Tags | `{"amenity": "restaurant"}` | 1 | Abendessen ohne Transfer |
| Cafés | Katalog `cafes` | `{"amenity": "cafe"}` | 0.5 | Pausen |
| ÖPNV-Haltestellen | Katalog `public_transport` | `{"public_transport": "station\|stop_position\|platform", "railway": "station\|halt\|tram_stop"}` | 1 | Anreise in der Stadt |
| Bahnhöfe | eigene Tags | `{"railway": "station"}` | 1 | Anreise von außerhalb; einer reicht, darf weiter weg sein |
| Parks und Naturschutzgebiete | Katalog `parks` | `{"leisure": "park\|nature_reserve"}` | 0.5 | Pausen im Freien |

→ `geoqb_add_layer` „Unterkünfte“ `{"name": "Unterkünfte", "polarity": "positive", "weight": 1, "reach_m": 1500, "max_count": 3}`

→ `geoqb_add_layer` „Restaurants“ `{"name": "Restaurants", "polarity": "positive", "weight": 1, "reach_m": 500, "max_count": 3}`

→ `geoqb_add_layer` „Cafés“ `{"name": "Cafés", "polarity": "positive", "weight": 0.5, "reach_m": 500, "max_count": 3}`

→ `geoqb_add_layer` „ÖPNV-Haltestellen“ `{"name": "ÖPNV-Haltestellen", "polarity": "positive", "weight": 1, "reach_m": 600, "max_count": 2}`

→ `geoqb_add_layer` „Bahnhöfe“ `{"name": "Bahnhöfe", "polarity": "positive", "weight": 1, "reach_m": 3000, "max_count": 1}`

→ `geoqb_add_layer` „Parks und Naturschutzgebiete“ `{"name": "Parks und Naturschutzgebiete", "polarity": "positive", "weight": 0.5, "reach_m": 800, "max_count": 2}`


## 2. Aufbau aus OpenStreetMap

→ `geoqb_get_stack` `{"wait_seconds": 120}`

Wartezeit: 0 s.

| Schicht | Status | Objekte | Fehlermeldung |
|---|---|---|---|
| Unterkünfte | completed | 89 | – |
| Restaurants | completed | 226 | – |
| Cafés | completed | 89 | – |
| ÖPNV-Haltestellen | completed | 1384 | – |
| Bahnhöfe | completed | 7 | – |
| Parks und Naturschutzgebiete | completed | 118 | – |


## 3. Sind die Schichten plausibel gefüllt?

→ `geoqb_layer_stats` `{"stack_id": "b5270429-c184-4340-b823-3336a1e0b321"}`

| Schicht | Objekte | Zellen mit Objekten | häufigste Werte |
|---|---|---|---|
| Unterkünfte | 89 | 66 | tourism=hotel (48), tourism=guest_house (35), tourism=hostel (6) |
| Restaurants | 226 | 131 | amenity=restaurant (226) |
| Cafés | 89 | 51 | amenity=cafe (89) |
| ÖPNV-Haltestellen | 1384 | 334 | public_transport=platform (778), public_transport=stop_position (593), railway=platform (192) |
| Bahnhöfe | 7 | 7 | railway=station (7) |
| Parks und Naturschutzgebiete | 118 | 85 | leisure=park (111), leisure=nature_reserve (7) |

> Die Objektzahlen umfassen einen Rand von 2 km um das Gebiet. Er wird mitgeladen, damit Orte am Rand auch Einrichtungen knapp außerhalb sehen.


## 4. Fünf Orte im Vergleich

> Vier Orte sind nach der Haltestelle benannt, deren Koordinaten sie tragen; bei ihnen ist das ÖPNV-Potenzial nahe 1 und unterscheidet sie nicht. Der Zughafen Kulturbahnhof trägt seine eigenen Koordinaten und liegt nicht an einer Haltestelle.

→ `geoqb_score_locations` `{"stack_id": "b5270429-c184-4340-b823-3336a1e0b321", "locations": [{"label": "Messe", "lat": 50.961, "lon": 10.9894}, {"label": "egapark", "lat": 50.965, "lon": 10.9979}, {"label": "Stadtmuseum/Kaisersaal", "lat": 50.9796, "lon": 11.0345}, {"label": "Zughafen Kulturbahnhof", "lat": 50.9745, "lon": 11.0479}, {"label": "Thüringenhalle", "lat": 50.9586, "lon": 11.0352}]}`

| Ort | Score | Unterkünfte | Restaurants | Cafés | ÖPNV-Haltestellen | Bahnhöfe | Parks und Naturschutzgebiete |
|---|---|---|---|---|---|---|---|
| Stadtmuseum/Kaisersaal | 0.897 | 0.96 | 0.959 | 0.787 | 0.996 | 0.696 | 0.962 |
| Thüringenhalle | 0.366 | 0.226 | 0.217 | 0.0 | 0.99 | 0.308 | 0.175 |
| Zughafen Kulturbahnhof | 0.342 | 0.601 | 0.0 | 0.0 | 0.336 | 0.766 | 0.009 |
| Messe | 0.327 | 0.621 | 0.0 | 0.0 | 1.0 | 0.012 | 0.0 |
| egapark | 0.327 | 0.281 | 0.231 | 0.0 | 1.0 | 0.014 | 0.215 |


## 5. Warum liegt der beste vorn und der letzte hinten?

### Stadtmuseum/Kaisersaal (Score 0.897)

→ `geoqb_describe_location` `{"lat": 50.9796, "lon": 11.0345, "radius_m": 500}`

| Schicht | Anzahl in 500 m | die drei nächsten |
|---|---|---|
| Unterkünfte | 11 | [Mercure Hotel](https://www.openstreetmap.org/node/9800762120) 139 m; [NYX Hotel Erfurt](https://www.openstreetmap.org/node/12973658597) 146 m; [Hotel am Kaisersaal](https://www.openstreetmap.org/way/216154717) 151 m |
| Restaurants | 47 | [Bâ Badiyel](https://www.openstreetmap.org/node/6715361714) 43 m; [Green Republic](https://www.openstreetmap.org/node/469820530) 51 m; [Zum Rebstock](https://www.openstreetmap.org/node/4791780454) 63 m |
| Cafés | 23 | [Leros‘ - Café - Bar](https://www.openstreetmap.org/node/12270779833) 34 m; [Drogerie Bistro](https://www.openstreetmap.org/node/370274336) 180 m; [The Alley](https://www.openstreetmap.org/node/3085833323) 204 m |
| Bahnhöfe | 0 | – |
| Parks und Naturschutzgebiete | 9 | [ohne Namen](https://www.openstreetmap.org/relation/14738781) 57 m; [Garten des Kaisersaals](https://www.openstreetmap.org/way/390150749) 101 m; [Hospitalplatz](https://www.openstreetmap.org/way/404966601) 201 m |

### egapark (Score 0.327)

→ `geoqb_describe_location` `{"lat": 50.965, "lon": 10.9979, "radius_m": 500}`

| Schicht | Anzahl in 500 m | die drei nächsten |
|---|---|---|
| Unterkünfte | 0 | – |
| Restaurants | 3 | [Rundbau](https://www.openstreetmap.org/node/9642786587) 250 m; [Kantine im Kindermedienzentrum](https://www.openstreetmap.org/node/1591054877) 339 m; [Danakil](https://www.openstreetmap.org/node/9642786586) 395 m |
| Cafés | 0 | – |
| Bahnhöfe | 0 | – |
| Parks und Naturschutzgebiete | 1 | [egapark Erfurt](https://www.openstreetmap.org/relation/10406352) 413 m |


## 6. Was, wenn die Gruppe mit dem Reisebus kommt?

**Agent:** Dann zählen Bahnhof und ÖPNV nicht. Ich setze beide Gewichte für diese eine Abfrage auf 0, ohne den Stapel zu ändern.

→ `geoqb_score_locations` dieselben Orte, `weights`: Bahnhöfe 0, ÖPNV 0

| Ort | Score mit Bahn | Score mit Reisebus |
|---|---|---|
| Stadtmuseum/Kaisersaal | 0.897 | 0.931 |
| Messe | 0.327 | 0.207 |
| egapark | 0.327 | 0.207 |
| Zughafen Kulturbahnhof | 0.342 | 0.202 |
| Thüringenhalle | 0.366 | 0.177 |


## 7. Was diese Analyse nicht beurteilen kann

- Vier Orte sind nach der Haltestelle benannt, deren Koordinaten sie tragen; bei ihnen ist das ÖPNV-Potenzial nahe 1 und unterscheidet sie nicht. Der Zughafen Kulturbahnhof trägt seine eigenen Koordinaten und liegt nicht an einer Haltestelle.
- GeoQB weiß nicht, ob ein Ort Räume in der nötigen Größe hat, ob er frei ist und was er kostet. Dasselbe gilt für die Unterkünfte.
- OpenStreetMap ist stellenweise lückenhaft und uneinheitlich getaggt. Eine fehlende Einrichtung heißt nicht, dass es sie nicht gibt.
- Entfernungen sind Luftlinie; Wege und Barrieren sind nicht berücksichtigt.
- Gewichte, Reichweiten und Modellparameter sind Annahmen dieses Drehbuchs, keine gemessenen Präferenzen.

**Quelle:** OpenStreetMap via Overpass API. **Lizenz:** Open Database License (ODbL), © OpenStreetMap contributors.

→ `geoqb_delete_stack` `{"stack_id": "b5270429-c184-4340-b823-3336a1e0b321"}`

---

15 Werkzeugaufrufe in 1 s.
