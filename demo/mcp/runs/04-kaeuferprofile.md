# Dieselbe Wohnung, andere Käufer: Profile im Vergleich

**Zielgruppe:** Marketing und Produkt eines Immobilienportals. **Frage:** Wie gut passt dieselbe Wohnung zu einer Familie, zu Studierenden und zu älteren Menschen?

Lauf vom 2026-12-07 12:00 UTC gegen http://127.0.0.1:8000, Gebiet: Erfurt, 6 km um das Zentrum. Jeder Schritt ist ein echter Werkzeugaufruf über MCP (stdio); die Zahlen und Namen stammen aus den Antworten.

## 1. Katalog ansehen, Stapel zusammenstellen

**Agent:** Ich sehe zuerst nach, welche fertigen Schichtdefinitionen es gibt.

→ `geoqb_search_tags` `{}`

17 fertige Schichtdefinitionen in den Themen environment, learning, leisure, meeting, services, transport.

→ `geoqb_create_stack` `{"name": "Käuferprofile Erfurt", "center_lat": 50.9787, "center_lon": 11.0328, "radius_km": 6, "resolution": 9, "description": "Dieselbe Wohnung aus Sicht verschiedener Zielgruppen."}`

Stapel `f4dfa592-6974-4cb6-b7db-da29b4c3629b` angelegt: „Käuferprofile Erfurt“.

**Agent:** Zu den Alltags-Schichten nehme ich Cafés und Hochschulen aus dem Katalog und definiere Bars und Kneipen selbst: Sie ziehen die einen an und stören die anderen.

| Schicht | Herkunft | Tags | Gewicht | Warum |
|---|---|---|---|---|
| Lebensmittel | Katalog `groceries` | `{"shop": "supermarket\|convenience\|greengrocer"}` | 1.0 | täglicher Bedarf |
| ÖPNV-Haltestellen | Katalog `public_transport` | `{"public_transport": "station\|stop_position\|platform", "railway": "station\|halt\|tram_stop"}` | 1.0 | Anbindung |
| Schulen | Katalog `schools` | `{"amenity": "school"}` | 1.0 | für Familien |
| Kitas | Katalog `childcare` | `{"amenity": "kindergarten\|childcare"}` | 1.0 | für Familien |
| Parks | eigene Tags | `{"leisure": "park"}` | 1.0 | nur öffentliche Parks; der Katalogeintrag zählt auch Gärten mit; Erholung |
| Ärzte und Apotheken | Katalog `healthcare` | `{"amenity": "hospital\|clinic\|doctors\|pharmacy"}` | 1.0 | Versorgung |
| Spiel- und Sportplätze | Katalog `playgrounds_and_sports` | `{"leisure": "playground\|sports_centre\|pitch"}` | 1.0 | Freizeit |
| Autobahnen und Schnellstraßen | Katalog `major_roads` | `{"highway": "motorway\|trunk"}` | −1.0 | Lärm, zählt negativ |
| Cafés | Katalog `cafes` | `{"amenity": "cafe"}` | 1.0 | Treffpunkte |
| Hochschulen | Katalog `higher_education` | `{"amenity": "university\|college"}` | 1.0 | für Studierende |
| Bars und Kneipen | eigene Tags | `{"amenity": "bar\|pub\|nightclub"}` | 1.0 | Ausgehen oder Lärm, je nach Profil |

→ `geoqb_add_layer` „Lebensmittel“ `{"name": "Lebensmittel", "polarity": "positive", "weight": 1.0, "reach_m": 800, "max_count": 2}`

→ `geoqb_add_layer` „ÖPNV-Haltestellen“ `{"name": "ÖPNV-Haltestellen", "polarity": "positive", "weight": 1.0, "reach_m": 600, "max_count": 2}`

→ `geoqb_add_layer` „Schulen“ `{"name": "Schulen", "polarity": "positive", "weight": 1.0, "reach_m": 1500, "max_count": 2}`

→ `geoqb_add_layer` „Kitas“ `{"name": "Kitas", "polarity": "positive", "weight": 1.0, "reach_m": 1000, "max_count": 2}`

→ `geoqb_add_layer` „Parks“ `{"name": "Parks", "polarity": "positive", "weight": 1.0, "reach_m": 800, "max_count": 2}`

→ `geoqb_add_layer` „Ärzte und Apotheken“ `{"name": "Ärzte und Apotheken", "polarity": "positive", "weight": 1.0, "reach_m": 1500, "max_count": 2}`

→ `geoqb_add_layer` „Spiel- und Sportplätze“ `{"name": "Spiel- und Sportplätze", "polarity": "positive", "weight": 1.0, "reach_m": 800, "max_count": 3}`

→ `geoqb_add_layer` „Autobahnen und Schnellstraßen“ `{"name": "Autobahnen und Schnellstraßen", "polarity": "negative", "weight": 1.0, "reach_m": 500, "max_count": 1}`

→ `geoqb_add_layer` „Cafés“ `{"name": "Cafés", "polarity": "positive", "weight": 1.0, "reach_m": 500, "max_count": 3}`

→ `geoqb_add_layer` „Hochschulen“ `{"name": "Hochschulen", "polarity": "positive", "weight": 1.0, "reach_m": 2500, "max_count": 2}`

→ `geoqb_add_layer` „Bars und Kneipen“ `{"name": "Bars und Kneipen", "polarity": "positive", "weight": 1.0, "reach_m": 600, "max_count": 3}`


## 2. Aufbau aus OpenStreetMap

→ `geoqb_get_stack` `{"wait_seconds": 120}`

Wartezeit: 0 s.

| Schicht | Status | Objekte | Fehlermeldung |
|---|---|---|---|
| Lebensmittel | completed | 120 | – |
| ÖPNV-Haltestellen | completed | 1384 | – |
| Schulen | completed | 93 | – |
| Kitas | completed | 103 | – |
| Parks | completed | 111 | – |
| Ärzte und Apotheken | completed | 212 | – |
| Spiel- und Sportplätze | completed | 702 | – |
| Autobahnen und Schnellstraßen | completed | 389 | – |
| Cafés | completed | 89 | – |
| Hochschulen | completed | 29 | – |
| Bars und Kneipen | completed | 63 | – |


## 3. Sind die Schichten plausibel gefüllt?

→ `geoqb_layer_stats` `{"stack_id": "f4dfa592-6974-4cb6-b7db-da29b4c3629b"}`

| Schicht | Objekte | Zellen mit Objekten | häufigste Werte |
|---|---|---|---|
| Lebensmittel | 120 | 89 | shop=supermarket (81), shop=convenience (32), shop=greengrocer (7) |
| ÖPNV-Haltestellen | 1384 | 334 | public_transport=platform (778), public_transport=stop_position (593), railway=platform (192) |
| Schulen | 93 | 69 | amenity=school (93) |
| Kitas | 103 | 84 | amenity=kindergarten (100), amenity=childcare (3) |
| Parks | 111 | 78 | leisure=park (111) |
| Ärzte und Apotheken | 212 | 81 | amenity=doctors (150), amenity=pharmacy (45), amenity=hospital (9) |
| Spiel- und Sportplätze | 702 | 298 | leisure=pitch (339), leisure=playground (310), leisure=sports_centre (53) |
| Autobahnen und Schnellstraßen | 389 | 141 | highway=motorway (197), highway=trunk (192) |
| Cafés | 89 | 51 | amenity=cafe (89) |
| Hochschulen | 29 | 23 | amenity=university (15), amenity=college (14) |
| Bars und Kneipen | 63 | 33 | amenity=pub (33), amenity=bar (20), amenity=nightclub (10) |

> Die Objektzahlen umfassen einen Rand um das Gebiet, der für korrekte Werte am Rand mitgeladen wird.


## 4. Drei Profile anlegen

**Agent:** Ein Profil ist ein benannter Satz Gewichte. Dieselbe Schicht kann ein Profil anziehen und ein anderes abstoßen; was ein Profil nicht nennt, zählt für es nicht.

Profil `familie`: Familie mit kleinen Kindern. Gewichte: `{"Kitas": 3, "Schulen": 2, "Spiel- und Sportplätze": 2, "Parks": 2, "Lebensmittel": 1, "ÖPNV-Haltestellen": 1, "Autobahnen und Schnellstraßen": -2, "Bars und Kneipen": -1}`

→ `geoqb_set_profile` `familie`

Profil `studierende`: Studierende. Gewichte: `{"Hochschulen": 3, "Bars und Kneipen": 2, "Cafés": 2, "ÖPNV-Haltestellen": 2, "Lebensmittel": 1}`

→ `geoqb_set_profile` `studierende`

Profil `senioren`: Ältere Menschen, die kurze Wege brauchen. Gewichte: `{"Ärzte und Apotheken": 3, "Lebensmittel": 2, "ÖPNV-Haltestellen": 2, "Parks": 1, "Autobahnen und Schnellstraßen": -1, "Bars und Kneipen": -1}`

→ `geoqb_set_profile` `senioren`


## 5. Dieselben drei Inserate, drei Blickwinkel

> Die drei Inserate sind angenommen. Ihre Koordinaten sind die einer Haltestelle im jeweiligen Stadtteil. Weil die Orte auf Haltestellen liegen, ist das ÖPNV-Potenzial überall nahe 1 und unterscheidet sie nicht.

→ `geoqb_score_locations` dieselben Orte, `"profile": "familie"`

→ `geoqb_score_locations` dieselben Orte, `"profile": "studierende"`

→ `geoqb_score_locations` dieselben Orte, `"profile": "senioren"`

| Ort | Score familie | Score studierende | Score senioren |
|---|---|---|---|
| Inserat A (Brühlervorstadt, Hst. Brühler Garten) | 0.678 | 0.697 | 0.65 |
| Inserat B (Erfurt-Nord, Hst. Rieth) | 0.534 | 0.441 | 0.704 |
| Inserat C (Südost, Hst. Wiesenhügel) | 0.495 | 0.281 | 0.526 |

- `familie`: am besten Inserat A (Brühlervorstadt, Hst. Brühler Garten) (0.678)
- `studierende`: am besten Inserat A (Brühlervorstadt, Hst. Brühler Garten) (0.697)
- `senioren`: am besten Inserat B (Erfurt-Nord, Hst. Rieth) (0.704)


## 6. Wo sind sich Familie und Studierende uneinig?

→ `geoqb_compare_profiles` `{"stack_id": "f4dfa592-6974-4cb6-b7db-da29b4c3629b", "profile_a": "familie", "profile_b": "studierende", "limit": 2}`

890 Zellen verglichen. Korrelation der beiden Karten: 0.73, mittlere Abweichung 0.106.

| klar bevorzugt von | Lage | Score familie | Score studierende |
|---|---|---|---|
| familie | nahe Haltestelle Akazienallee (140 m) | 0.651 | 0.179 |
| familie | nahe Haltestelle Schienenersatzverkehr (256 m) | 0.58 | 0.146 |
| studierende | nahe Haltestelle Erfurt, Thomaseck (114 m) | 0.455 | 0.871 |
| studierende | nahe Haltestelle Erfurt Hbf (76 m) | 0.375 | 0.777 |


## 7. Die beste Lage je Profil

→ `geoqb_top_cells` `{"stack_id": "f4dfa592-6974-4cb6-b7db-da29b4c3629b", "limit": 1, "profile": "familie"}`

→ `geoqb_top_cells` `{"stack_id": "f4dfa592-6974-4cb6-b7db-da29b4c3629b", "limit": 1, "profile": "studierende"}`

→ `geoqb_top_cells` `{"stack_id": "f4dfa592-6974-4cb6-b7db-da29b4c3629b", "limit": 1, "profile": "senioren"}`

| Profil | beste Zelle | Score | stärkste Beiträge (Potenzial, − = stößt ab) |
|---|---|---|---|
| familie | nahe Haltestelle Lutherkirche (180 m) | 0.696 | Kitas 0.952, Spiel- und Sportplätze 0.951, Parks 0.873 |
| studierende | nahe Haltestelle Anger (24 m) | 0.923 | Hochschulen 0.991, ÖPNV-Haltestellen 0.991, Cafés 0.848 |
| senioren | nahe Haltestelle Melchendorfer Markt (39 m) | 0.711 | Ärzte und Apotheken 0.986, ÖPNV-Haltestellen 0.982, Lebensmittel 0.901 |


## 8. Was diese Analyse nicht beurteilen kann

- Die drei Inserate sind angenommen. Ihre Koordinaten sind die einer Haltestelle im jeweiligen Stadtteil. Weil die Orte auf Haltestellen liegen, ist das ÖPNV-Potenzial überall nahe 1 und unterscheidet sie nicht.
- Die Profile sind Annahmen darüber, was Gruppen wichtig ist. Ob sie stimmen, zeigt erst der Abgleich mit echtem Verhalten, etwa Anfragen je Inserat.
- OpenStreetMap ist stellenweise lückenhaft und uneinheitlich getaggt. Eine fehlende Einrichtung heißt nicht, dass es sie nicht gibt.
- Entfernungen sind Luftlinie; Wege und Barrieren sind nicht berücksichtigt.
- Gewichte, Reichweiten und Modellparameter sind Annahmen dieses Drehbuchs, keine gemessenen Präferenzen.

**Quelle:** OpenStreetMap via Overpass API. **Lizenz:** Open Database License (ODbL), © OpenStreetMap contributors.

→ `geoqb_delete_stack` `{"stack_id": "f4dfa592-6974-4cb6-b7db-da29b4c3629b"}`

---

33 Werkzeugaufrufe in 7 s.
