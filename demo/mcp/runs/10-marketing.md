# Lokales Marketing: Wo häufen sich Orte der Zielgruppe?

**Zielgruppe:** Marketingleitung. **Frage:** In welchen Lagen der Stadt häufen sich Orte, die Studierende oder Familien aufsuchen?

Lauf vom 2026-12-07 17:00 UTC gegen http://127.0.0.1:8071, Gebiet: Erfurt, 6 km um das Zentrum. Jeder Schritt ist ein echter Werkzeugaufruf über MCP (stdio); die Zahlen und Namen stammen aus den Antworten.

## 1. Katalog ansehen, Stapel zusammenstellen

**Agent:** Ich sehe zuerst nach, welche fertigen Schichtdefinitionen es gibt.

→ `geoqb_search_tags` `{}`

22 fertige Schichtdefinitionen in den Themen demand, environment, learning, leisure, meeting, services, transport.

→ `geoqb_create_stack` `{"name": "Lokales Marketing Erfurt", "center_lat": 50.9787, "center_lon": 11.0328, "radius_km": 6, "resolution": 9, "description": "In welchen Lagen häufen sich Orte, die eine Zielgruppe aufsucht?"}`

Stapel `ef3fcfe7-fc77-4be5-8aeb-7b2c47f16ea9` angelegt: „Lokales Marketing Erfurt“.

**Agent:** Ich stelle einen Stapel für zwei Zielgruppen zusammen. Welche Schicht für wen zählt, legen danach die Profile fest.

| Schicht | Herkunft | Tags | Gewicht | Warum |
|---|---|---|---|---|
| Hochschulen | Katalog `higher_education` | `{"amenity": "university\|college"}` | 1.0 |  |
| Bibliotheken | Katalog `libraries` | `{"amenity": "library"}` | 1.0 |  |
| Cafés | Katalog `cafes` | `{"amenity": "cafe"}` | 1.0 |  |
| Bars und Kneipen | Katalog `nightlife` | `{"amenity": "bar\|pub\|nightclub"}` | 1.0 |  |
| Fitnessstudios | eigene Tags | `{"leisure": "fitness_centre"}` | 1.0 |  |
| Kitas | Katalog `childcare` | `{"amenity": "kindergarten\|childcare"}` | 1.0 |  |
| Schulen | Katalog `schools` | `{"amenity": "school"}` | 1.0 |  |
| Spiel- und Sportplätze | Katalog `playgrounds_and_sports` | `{"leisure": "playground\|sports_centre\|pitch"}` | 1.0 |  |
| Lebensmittel | Katalog `groceries` | `{"shop": "supermarket\|convenience\|greengrocer"}` | 1.0 |  |
| ÖPNV-Haltestellen | Katalog `public_transport` | `{"public_transport": "station\|stop_position\|platform", "railway": "station\|halt\|tram_stop"}` | 1.0 |  |

→ `geoqb_add_layer` „Hochschulen“ `{"name": "Hochschulen", "polarity": "positive", "weight": 1.0, "reach_m": 2500, "max_count": 2}`

→ `geoqb_add_layer` „Bibliotheken“ `{"name": "Bibliotheken", "polarity": "positive", "weight": 1.0, "reach_m": 1500, "max_count": 2}`

→ `geoqb_add_layer` „Cafés“ `{"name": "Cafés", "polarity": "positive", "weight": 1.0, "reach_m": 500, "max_count": 3}`

→ `geoqb_add_layer` „Bars und Kneipen“ `{"name": "Bars und Kneipen", "polarity": "positive", "weight": 1.0, "reach_m": 600, "max_count": 3}`

→ `geoqb_add_layer` „Fitnessstudios“ `{"name": "Fitnessstudios", "polarity": "positive", "weight": 1.0, "reach_m": 1000, "max_count": 2}`

→ `geoqb_add_layer` „Kitas“ `{"name": "Kitas", "polarity": "positive", "weight": 1.0, "reach_m": 1000, "max_count": 2}`

→ `geoqb_add_layer` „Schulen“ `{"name": "Schulen", "polarity": "positive", "weight": 1.0, "reach_m": 1500, "max_count": 2}`

→ `geoqb_add_layer` „Spiel- und Sportplätze“ `{"name": "Spiel- und Sportplätze", "polarity": "positive", "weight": 1.0, "reach_m": 800, "max_count": 3}`

→ `geoqb_add_layer` „Lebensmittel“ `{"name": "Lebensmittel", "polarity": "positive", "weight": 1.0, "reach_m": 800, "max_count": 2}`

→ `geoqb_add_layer` „ÖPNV-Haltestellen“ `{"name": "ÖPNV-Haltestellen", "polarity": "positive", "weight": 1.0, "reach_m": 600, "max_count": 2}`


## 2. Aufbau aus OpenStreetMap

→ `geoqb_get_stack` `{"wait_seconds": 120}`

Wartezeit: 0 s.

| Schicht | Status | Objekte | Fehlermeldung |
|---|---|---|---|
| Hochschulen | completed | 29 | – |
| Bibliotheken | completed | 16 | – |
| Cafés | completed | 89 | – |
| Bars und Kneipen | completed | 63 | – |
| Fitnessstudios | completed | 18 | – |
| Kitas | completed | 103 | – |
| Schulen | completed | 93 | – |
| Spiel- und Sportplätze | completed | 702 | – |
| Lebensmittel | completed | 120 | – |
| ÖPNV-Haltestellen | completed | 1384 | – |


## 3. Sind die Schichten plausibel gefüllt?

→ `geoqb_layer_stats` `{"stack_id": "ef3fcfe7-fc77-4be5-8aeb-7b2c47f16ea9"}`

| Schicht | Objekte | Zellen mit Objekten | häufigste Werte |
|---|---|---|---|
| Hochschulen | 29 | 23 | amenity=university (15), amenity=college (14) |
| Bibliotheken | 16 | 15 | amenity=library (16) |
| Cafés | 89 | 51 | amenity=cafe (89) |
| Bars und Kneipen | 63 | 33 | amenity=pub (33), amenity=bar (20), amenity=nightclub (10) |
| Fitnessstudios | 18 | 17 | leisure=fitness_centre (18) |
| Kitas | 103 | 84 | amenity=kindergarten (100), amenity=childcare (3) |
| Schulen | 93 | 69 | amenity=school (93) |
| Spiel- und Sportplätze | 702 | 298 | leisure=pitch (339), leisure=playground (310), leisure=sports_centre (53) |
| Lebensmittel | 120 | 89 | shop=supermarket (81), shop=convenience (32), shop=greengrocer (7) |
| ÖPNV-Haltestellen | 1384 | 334 | public_transport=platform (778), public_transport=stop_position (593), railway=platform (192) |

> Die Objektzahlen umfassen einen Rand von 2 km um das Gebiet. Er wird mitgeladen, damit Orte am Rand auch Einrichtungen knapp außerhalb sehen.


## 4. Zwei Zielgruppen als Profile

Profil `studierende`: Orte, die Studierende aufsuchen. Gewichte: `{"Hochschulen": 3, "Bars und Kneipen": 2, "Cafés": 2, "Bibliotheken": 1, "Fitnessstudios": 1, "ÖPNV-Haltestellen": 1}`

→ `geoqb_set_profile` `studierende`

Profil `familien`: Orte, die Familien mit Kindern aufsuchen. Gewichte: `{"Kitas": 3, "Schulen": 2, "Spiel- und Sportplätze": 2, "Lebensmittel": 2, "ÖPNV-Haltestellen": 1}`

→ `geoqb_set_profile` `familien`


## 5. Die drei stärksten Lagen je Zielgruppe

**Agent:** Je Profil die besten Zellen, zusammengefasst zu Lagen mit mindestens 800 m Abstand.

→ `geoqb_top_cells` `{"stack_id": "ef3fcfe7-fc77-4be5-8aeb-7b2c47f16ea9", "limit": 40, "profile": "studierende"}`

→ `geoqb_top_cells` `{"stack_id": "ef3fcfe7-fc77-4be5-8aeb-7b2c47f16ea9", "limit": 40, "profile": "familien"}`

| Zielgruppe | Rang | Lage | Score | stärkste Beiträge (Potenzial) |
|---|---|---|---|---|
| studierende | 1 | nahe Haltestelle Stadtmuseum / Kaisersaal (170 m) | 0.913 | Hochschulen 0.981, Cafés 0.968, Bars und Kneipen 0.966 |
| studierende | 2 | nahe Haltestelle Erfurt, Rosengasse (41 m) | 0.724 | Hochschulen 0.962, Cafés 0.635, ÖPNV-Haltestellen 0.979 |
| studierende | 3 | nahe Haltestelle Lutherkirche / SWE (81 m) | 0.676 | Hochschulen 0.909, Cafés 0.766, ÖPNV-Haltestellen 0.917 |
| familien | 1 | nahe Haltestelle Hans-Grundig-Straße (132 m) | 0.909 | Kitas 0.986, Schulen 0.936, Spiel- und Sportplätze 0.877 |
| familien | 2 | nahe Haltestelle Lutherkirche (180 m) | 0.899 | Kitas 0.952, Spiel- und Sportplätze 0.951, Lebensmittel 0.934 |
| familien | 3 | nahe Haltestelle Boyneburgufer (213 m) | 0.895 | Kitas 0.949, Spiel- und Sportplätze 0.972, Schulen 0.968 |


## 6. Wo unterscheiden sich die Zielgruppen am stärksten?

→ `geoqb_compare_profiles` `{"stack_id": "ef3fcfe7-fc77-4be5-8aeb-7b2c47f16ea9", "profile_a": "studierende", "profile_b": "familien", "limit": 3}`

840 Zellen verglichen. Korrelation der beiden Karten: 0.676, mittlere Abweichung 0.186.

| klar stärker für | Lage | Score studierende | Score familien |
|---|---|---|---|
| studierende | nahe Haltestelle Große Schenkgasse (402 m) | 0.288 | 0.06 |
| studierende | nahe Haltestelle Bautzener Weg (266 m) | 0.337 | 0.122 |
| studierende | nahe Haltestelle Krämpfer Gärten (460 m) | 0.354 | 0.147 |
| familien | nahe Haltestelle Bukarester Straße (75 m) | 0.121 | 0.851 |
| familien | nahe Haltestelle Blücherstraße (216 m) | 0.082 | 0.799 |
| familien | nahe Haltestelle Moskauer Platz (94 m) | 0.178 | 0.888 |


## 7. Was diese Analyse nicht beurteilen kann

- Das sind Lagen mit vielen passenden Einrichtungen, keine Passantenzahlen. GeoQB weiß nicht, wie viele Menschen dort vorbeikommen, wann, und ob sie zur Zielgruppe gehören.
- Eine Reichweite oder ein Tausend-Kontakt-Preis lässt sich daraus nicht ableiten. Dafür braucht es Frequenzdaten, die man als eigene Schicht hochladen könnte.
- OpenStreetMap ist stellenweise lückenhaft und uneinheitlich getaggt. Eine fehlende Einrichtung heißt nicht, dass es sie nicht gibt.
- Entfernungen sind Luftlinie; Wege und Barrieren sind nicht berücksichtigt.
- Gewichte, Reichweiten und Modellparameter sind Annahmen dieses Drehbuchs, keine gemessenen Präferenzen.

**Quelle:** OpenStreetMap via Overpass API. **Lizenz:** Open Database License (ODbL), © OpenStreetMap contributors.

→ `geoqb_delete_stack` `{"stack_id": "ef3fcfe7-fc77-4be5-8aeb-7b2c47f16ea9"}`

---

32 Werkzeugaufrufe in 3 s.
