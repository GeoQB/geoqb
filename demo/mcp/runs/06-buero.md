# Bürostandort: Welche Adresse passt zum Team?

**Zielgruppe:** Geschäftsführung und HR. **Frage:** Vier Adressen stehen zur Wahl. Welche passt zu Pendlern, zu Eltern und zu denen, die Ausgleich suchen?

Lauf vom 2026-12-07 16:59 UTC gegen http://127.0.0.1:8071, Gebiet: Erfurt, 6 km um das Zentrum. Jeder Schritt ist ein echter Werkzeugaufruf über MCP (stdio); die Zahlen und Namen stammen aus den Antworten.

## 1. Katalog ansehen, Stapel zusammenstellen

**Agent:** Ich sehe zuerst nach, welche fertigen Schichtdefinitionen es gibt.

→ `geoqb_search_tags` `{}`

22 fertige Schichtdefinitionen in den Themen demand, environment, learning, leisure, meeting, services, transport.

→ `geoqb_create_stack` `{"name": "Bürostandort Erfurt", "center_lat": 50.9787, "center_lon": 11.0328, "radius_km": 6, "resolution": 9, "description": "Welche von vier Adressen passt zu unserem Team?"}`

Stapel `a61e26c5-d497-4d5e-9010-94189790533e` angelegt: „Bürostandort Erfurt“.

**Agent:** Drei Schichten definiere ich selbst (Bahnhöfe, Restaurants, Fitnessstudios), der Rest kommt aus dem Katalog.

| Schicht | Herkunft | Tags | Gewicht | Warum |
|---|---|---|---|---|
| ÖPNV-Haltestellen | Katalog `public_transport` | `{"public_transport": "station\|stop_position\|platform", "railway": "station\|halt\|tram_stop"}` | 1.0 | täglicher Arbeitsweg |
| Bahnhöfe | eigene Tags | `{"railway": "station"}` | 1.0 | Pendler und Geschäftsreisen |
| Restaurants | eigene Tags | `{"amenity": "restaurant"}` | 1.0 | Mittagspause |
| Cafés | Katalog `cafes` | `{"amenity": "cafe"}` | 0.5 | Besprechungen außer Haus |
| Kitas | Katalog `childcare` | `{"amenity": "kindergarten\|childcare"}` | 1.0 | Eltern im Team |
| Lebensmittel | Katalog `groceries` | `{"shop": "supermarket\|convenience\|greengrocer"}` | 0.5 | Einkauf auf dem Heimweg |
| Fitnessstudios | eigene Tags | `{"leisure": "fitness_centre"}` | 0.5 | Ausgleich |
| Parks und Naturschutzgebiete | Katalog `parks` | `{"leisure": "park\|nature_reserve"}` | 0.5 | Mittagspause im Freien |

→ `geoqb_add_layer` „ÖPNV-Haltestellen“ `{"name": "ÖPNV-Haltestellen", "polarity": "positive", "weight": 1.0, "reach_m": 600, "max_count": 2}`

→ `geoqb_add_layer` „Bahnhöfe“ `{"name": "Bahnhöfe", "polarity": "positive", "weight": 1.0, "reach_m": 3000, "max_count": 1}`

→ `geoqb_add_layer` „Restaurants“ `{"name": "Restaurants", "polarity": "positive", "weight": 1.0, "reach_m": 500, "max_count": 3}`

→ `geoqb_add_layer` „Cafés“ `{"name": "Cafés", "polarity": "positive", "weight": 0.5, "reach_m": 500, "max_count": 3}`

→ `geoqb_add_layer` „Kitas“ `{"name": "Kitas", "polarity": "positive", "weight": 1.0, "reach_m": 1000, "max_count": 2}`

→ `geoqb_add_layer` „Lebensmittel“ `{"name": "Lebensmittel", "polarity": "positive", "weight": 0.5, "reach_m": 800, "max_count": 2}`

→ `geoqb_add_layer` „Fitnessstudios“ `{"name": "Fitnessstudios", "polarity": "positive", "weight": 0.5, "reach_m": 1000, "max_count": 2}`

→ `geoqb_add_layer` „Parks und Naturschutzgebiete“ `{"name": "Parks und Naturschutzgebiete", "polarity": "positive", "weight": 0.5, "reach_m": 800, "max_count": 2}`


## 2. Aufbau aus OpenStreetMap

→ `geoqb_get_stack` `{"wait_seconds": 120}`

Wartezeit: 0 s.

| Schicht | Status | Objekte | Fehlermeldung |
|---|---|---|---|
| ÖPNV-Haltestellen | completed | 1384 | – |
| Bahnhöfe | completed | 7 | – |
| Restaurants | completed | 226 | – |
| Cafés | completed | 89 | – |
| Kitas | completed | 103 | – |
| Lebensmittel | completed | 120 | – |
| Fitnessstudios | completed | 18 | – |
| Parks und Naturschutzgebiete | completed | 118 | – |


## 3. Sind die Schichten plausibel gefüllt?

→ `geoqb_layer_stats` `{"stack_id": "a61e26c5-d497-4d5e-9010-94189790533e"}`

| Schicht | Objekte | Zellen mit Objekten | häufigste Werte |
|---|---|---|---|
| ÖPNV-Haltestellen | 1384 | 334 | public_transport=platform (778), public_transport=stop_position (593), railway=platform (192) |
| Bahnhöfe | 7 | 7 | railway=station (7) |
| Restaurants | 226 | 131 | amenity=restaurant (226) |
| Cafés | 89 | 51 | amenity=cafe (89) |
| Kitas | 103 | 84 | amenity=kindergarten (100), amenity=childcare (3) |
| Lebensmittel | 120 | 89 | shop=supermarket (81), shop=convenience (32), shop=greengrocer (7) |
| Fitnessstudios | 18 | 17 | leisure=fitness_centre (18) |
| Parks und Naturschutzgebiete | 118 | 85 | leisure=park (111), leisure=nature_reserve (7) |

> Die Objektzahlen umfassen einen Rand von 2 km um das Gebiet. Er wird mitgeladen, damit Orte am Rand auch Einrichtungen knapp außerhalb sehen.


## 4. Vier Adressen mit den Standardgewichten

> Die Adressen sind angenommen; ihre Koordinaten sind die der genannten Haltestelle. Weil die Orte auf Haltestellen liegen, ist das ÖPNV-Potenzial überall nahe 1 und unterscheidet sie nicht.

→ `geoqb_score_locations` `{"stack_id": "a61e26c5-d497-4d5e-9010-94189790533e", "locations": [{"label": "Bahnhofsviertel (Hst. Erfurt Hbf)", "lat": 50.9723, "lon": 11.0381}, {"label": "Brühl (Hst. Bundesarbeitsgericht)", "lat": 50.9764, "lon": 11.0103}, {"label": "Hanseviertel (Hst. Hanseplatz / FH)", "lat": 50.9844, "lon": 11.0455}, {"label": "Erfurt-Nord (Hst. Europaplatz)", "lat": 51.0129, "lon": 10.9919}]}`

| Ort | Score | ÖPNV-Haltestellen | Bahnhöfe | Restaurants | Cafés | Kitas | Lebensmittel | Fitnessstudios | Parks und Naturschutzgebiete |
|---|---|---|---|---|---|---|---|---|---|
| Bahnhofsviertel (Hst. Erfurt Hbf) | 0.739 | 0.999 | 1.0 | 0.717 | 0.89 | 0.322 | 0.962 | 0.387 | 0.556 |
| Hanseviertel (Hst. Hanseplatz / FH) | 0.623 | 1.0 | 0.353 | 0.472 | 0.361 | 0.725 | 0.829 | 0.301 | 0.882 |
| Brühl (Hst. Bundesarbeitsgericht) | 0.477 | 1.0 | 0.136 | 0.345 | 0.0 | 0.847 | 0.63 | 0.028 | 0.41 |
| Erfurt-Nord (Hst. Europaplatz) | 0.43 | 1.0 | 0.497 | 0.057 | 0.276 | 0.717 | 0.132 | 0.024 | 0.184 |


## 5. Dieselben Adressen aus Sicht von drei Gruppen im Team

Profil `pendler`: Mitarbeitende, die mit der Bahn pendeln. Gewichte: `{"Bahnhöfe": 3, "ÖPNV-Haltestellen": 2, "Restaurants": 1, "Cafés": 1}`

→ `geoqb_set_profile` `pendler`

Profil `eltern`: Mitarbeitende mit kleinen Kindern. Gewichte: `{"Kitas": 3, "Lebensmittel": 2, "ÖPNV-Haltestellen": 1, "Parks und Naturschutzgebiete": 1}`

→ `geoqb_set_profile` `eltern`

Profil `ausgleich`: Mitarbeitende, denen Mittagspause und Sport wichtig sind. Gewichte: `{"Fitnessstudios": 2, "Parks und Naturschutzgebiete": 2, "Restaurants": 2, "Cafés": 1}`

→ `geoqb_set_profile` `ausgleich`

→ `geoqb_score_locations` dieselben Orte, `"profile": "pendler"`

→ `geoqb_score_locations` dieselben Orte, `"profile": "eltern"`

→ `geoqb_score_locations` dieselben Orte, `"profile": "ausgleich"`

| Ort | Score pendler | Score eltern | Score ausgleich |
|---|---|---|---|
| Bahnhofsviertel (Hst. Erfurt Hbf) | 0.944 | 0.635 | 0.601 |
| Brühl (Hst. Bundesarbeitsgericht) | 0.393 | 0.744 | 0.224 |
| Hanseviertel (Hst. Hanseplatz / FH) | 0.556 | 0.817 | 0.525 |
| Erfurt-Nord (Hst. Europaplatz) | 0.546 | 0.514 | 0.115 |

- `pendler`: am besten Bahnhofsviertel (Hst. Erfurt Hbf) (0.944)
- `eltern`: am besten Hanseviertel (Hst. Hanseplatz / FH) (0.817)
- `ausgleich`: am besten Bahnhofsviertel (Hst. Erfurt Hbf) (0.601)


## 6. Ist die Vorauswahl überhaupt gut?

**Agent:** Ich prüfe, ob es in der Stadt Lagen gibt, die besser abschneiden als die beste der vier Adressen.

→ `geoqb_top_cells` `{"stack_id": "a61e26c5-d497-4d5e-9010-94189790533e", "limit": 1}`

|  | Lage | Score |
|---|---|---|
| beste der vier Adressen | Bahnhofsviertel (Hst. Erfurt Hbf) | 0.739 |
| beste von 811 Zellen | nahe Haltestelle Anger (24 m) | 0.872 |


## 7. Was diese Analyse nicht beurteilen kann

- GeoQB kennt keine Mieten, keine freien Flächen und nicht, wo die Mitarbeitenden wohnen. Wohnorte ließen sich als eigene Schicht hochladen (`geoqb_upload_layer`).
- OpenStreetMap ist stellenweise lückenhaft und uneinheitlich getaggt. Eine fehlende Einrichtung heißt nicht, dass es sie nicht gibt.
- Entfernungen sind Luftlinie; Wege und Barrieren sind nicht berücksichtigt.
- Gewichte, Reichweiten und Modellparameter sind Annahmen dieses Drehbuchs, keine gemessenen Präferenzen.

**Quelle:** OpenStreetMap via Overpass API. **Lizenz:** Open Database License (ODbL), © OpenStreetMap contributors.

→ `geoqb_delete_stack` `{"stack_id": "a61e26c5-d497-4d5e-9010-94189790533e"}`

---

22 Werkzeugaufrufe in 2 s.
