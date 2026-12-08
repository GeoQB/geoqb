# Inserate anreichern: Umgebungstext und Lage-Score

**Zielgruppe:** Produktleitung eines Immobilienportals. **Frage:** Kann ein Agent zu jedem Inserat automatisch beschreiben, was in der Umgebung liegt, mit Zahlen statt Floskeln?

Lauf vom 2026-12-07 16:59 UTC gegen http://127.0.0.1:8071, Gebiet: Erfurt, 6 km um das Zentrum. Jeder Schritt ist ein echter Werkzeugaufruf über MCP (stdio); die Zahlen und Namen stammen aus den Antworten.

## 1. Katalog ansehen, Stapel zusammenstellen

**Agent:** Ich sehe zuerst nach, welche fertigen Schichtdefinitionen es gibt.

→ `geoqb_search_tags` `{}`

22 fertige Schichtdefinitionen in den Themen demand, environment, learning, leisure, meeting, services, transport.

→ `geoqb_create_stack` `{"name": "Lagebeschreibung Inserate Erfurt", "center_lat": 50.9787, "center_lon": 11.0328, "radius_km": 6, "resolution": 9, "description": "Umgebungstexte und Lage-Score für Wohnungsinserate."}`

Stapel `55455570-6feb-409b-b465-2bf2670466aa` angelegt: „Lagebeschreibung Inserate Erfurt“.

**Agent:** Für eine Lagebeschreibung reichen Schichten aus dem Katalog.

| Schicht | Herkunft | Tags | Gewicht | Warum |
|---|---|---|---|---|
| Lebensmittel | Katalog `groceries` | `{"shop": "supermarket\|convenience\|greengrocer"}` | 1.0 | täglicher Bedarf |
| ÖPNV-Haltestellen | Katalog `public_transport` | `{"public_transport": "station\|stop_position\|platform", "railway": "station\|halt\|tram_stop"}` | 1.0 | Anbindung |
| Schulen | Katalog `schools` | `{"amenity": "school"}` | 1.0 | für Familien |
| Kitas | Katalog `childcare` | `{"amenity": "kindergarten\|childcare"}` | 1.0 | für Familien |
| Parks und Naturschutzgebiete | Katalog `parks` | `{"leisure": "park\|nature_reserve"}` | 1.0 | Erholung |
| Ärzte und Apotheken | Katalog `healthcare` | `{"amenity": "hospital\|clinic\|doctors\|pharmacy"}` | 1.0 | Versorgung |
| Spiel- und Sportplätze | Katalog `playgrounds_and_sports` | `{"leisure": "playground\|sports_centre\|pitch"}` | 1.0 | Freizeit |
| Autobahnen und Schnellstraßen | Katalog `major_roads` | `{"highway": "motorway\|trunk"}` | −1.0 | Lärm, zählt negativ |

→ `geoqb_add_layer` „Lebensmittel“ `{"name": "Lebensmittel", "polarity": "positive", "weight": 1.0, "reach_m": 800, "max_count": 2}`

→ `geoqb_add_layer` „ÖPNV-Haltestellen“ `{"name": "ÖPNV-Haltestellen", "polarity": "positive", "weight": 1.0, "reach_m": 600, "max_count": 2}`

→ `geoqb_add_layer` „Schulen“ `{"name": "Schulen", "polarity": "positive", "weight": 1.0, "reach_m": 1500, "max_count": 2}`

→ `geoqb_add_layer` „Kitas“ `{"name": "Kitas", "polarity": "positive", "weight": 1.0, "reach_m": 1000, "max_count": 2}`

→ `geoqb_add_layer` „Parks und Naturschutzgebiete“ `{"name": "Parks und Naturschutzgebiete", "polarity": "positive", "weight": 1.0, "reach_m": 800, "max_count": 2}`

→ `geoqb_add_layer` „Ärzte und Apotheken“ `{"name": "Ärzte und Apotheken", "polarity": "positive", "weight": 1.0, "reach_m": 1500, "max_count": 2}`

→ `geoqb_add_layer` „Spiel- und Sportplätze“ `{"name": "Spiel- und Sportplätze", "polarity": "positive", "weight": 1.0, "reach_m": 800, "max_count": 3}`

→ `geoqb_add_layer` „Autobahnen und Schnellstraßen“ `{"name": "Autobahnen und Schnellstraßen", "polarity": "negative", "weight": 1.0, "reach_m": 500, "max_count": 1}`


## 2. Aufbau aus OpenStreetMap

→ `geoqb_get_stack` `{"wait_seconds": 120}`

Wartezeit: 0 s.

| Schicht | Status | Objekte | Fehlermeldung |
|---|---|---|---|
| Lebensmittel | completed | 120 | – |
| ÖPNV-Haltestellen | completed | 1384 | – |
| Schulen | completed | 93 | – |
| Kitas | completed | 103 | – |
| Parks und Naturschutzgebiete | completed | 118 | – |
| Ärzte und Apotheken | completed | 207 | – |
| Spiel- und Sportplätze | completed | 702 | – |
| Autobahnen und Schnellstraßen | completed | 389 | – |


## 3. Sind die Schichten plausibel gefüllt?

→ `geoqb_layer_stats` `{"stack_id": "55455570-6feb-409b-b465-2bf2670466aa"}`

| Schicht | Objekte | Zellen mit Objekten | häufigste Werte |
|---|---|---|---|
| Lebensmittel | 120 | 89 | shop=supermarket (81), shop=convenience (32), shop=greengrocer (7) |
| ÖPNV-Haltestellen | 1384 | 334 | public_transport=platform (778), public_transport=stop_position (593), railway=platform (192) |
| Schulen | 93 | 69 | amenity=school (93) |
| Kitas | 103 | 84 | amenity=kindergarten (100), amenity=childcare (3) |
| Parks und Naturschutzgebiete | 118 | 85 | leisure=park (111), leisure=nature_reserve (7) |
| Ärzte und Apotheken | 207 | 81 | amenity=doctors (151), amenity=pharmacy (45), amenity=clinic (8) |
| Spiel- und Sportplätze | 702 | 298 | leisure=pitch (339), leisure=playground (310), leisure=sports_centre (53) |
| Autobahnen und Schnellstraßen | 389 | 141 | highway=motorway (197), highway=trunk (192) |

> Die Objektzahlen umfassen einen Rand von 2 km um das Gebiet. Er wird mitgeladen, damit Orte am Rand auch Einrichtungen knapp außerhalb sehen.


## 4. Lage-Score je Inserat

> Die drei Inserate sind angenommen. Ihre Koordinaten sind die einer Haltestelle im jeweiligen Stadtteil. Weil die Orte auf Haltestellen liegen, ist das ÖPNV-Potenzial überall nahe 1 und unterscheidet sie nicht.

→ `geoqb_score_locations` `{"stack_id": "55455570-6feb-409b-b465-2bf2670466aa", "locations": [{"label": "Inserat A (Brühlervorstadt, Hst. Brühler Garten)", "lat": 50.973, "lon": 11.0214}, {"label": "Inserat B (Erfurt-Nord, Hst. Rieth)", "lat": 51.005, "lon": 11.0161}, {"label": "Inserat C (Südost, Hst. Wiesenhügel)", "lat": 50.9503, "lon": 11.0627}]}`

| Ort | Score | Lebensmittel | ÖPNV-Haltestellen | Schulen | Kitas | Parks und Naturschutzgebiete | Ärzte und Apotheken | Spiel- und Sportplätze | Autobahnen und Schnellstraßen |
|---|---|---|---|---|---|---|---|---|---|
| Inserat A (Brühlervorstadt, Hst. Brühler Garten) | 0.761 | 0.481 | 1.0 | 0.974 | 0.944 | 0.792 | 0.978 | 0.917 | 0.0 |
| Inserat B (Erfurt-Nord, Hst. Rieth) | 0.677 | 0.931 | 1.0 | 0.872 | 0.565 | 0.192 | 0.998 | 0.86 | 0.0 |
| Inserat C (Südost, Hst. Wiesenhügel) | 0.579 | 0.43 | 0.995 | 0.837 | 0.659 | 0.052 | 0.787 | 0.871 | 0.0 |

> Die Spalten zeigen das Potenzial je Schicht (0 bis 1). Die Straßen-Schicht zählt negativ: Ein hoher Wert dort senkt den Score.


## 5. Umgebungstext je Inserat

**Agent:** Für den Text frage ich je Inserat ab, was in 800 m liegt, und setze die Antwort in Sätze um. Ich schreibe nur, was in der Antwort steht.

### Inserat A (Brühlervorstadt, Hst. Brühler Garten)

→ `geoqb_describe_location` `{"lat": 50.973, "lon": 11.0214, "radius_m": 800}`

> Lebensmittel: 7 Einträge im Umkreis, der nächste (EDEKA Dom Erfurt) in 254 m. ÖPNV-Haltestellen: 79 Einträge im Umkreis, der nächste (Brühler Garten) in 2 m. Schulen: 5 Einträge im Umkreis, der nächste (learn science) in 75 m. Kitas: 10 Einträge im Umkreis, der nächste (St. Vinzenz) in 62 m. Parks und Naturschutzgebiete: 27 Einträge im Umkreis, der nächste (Brühler Garten) in 116 m. Ärzte und Apotheken: 32 Einträge im Umkreis, der nächste (Hausarztpraxis Franziska J. Dittmar) in 79 m. Spiel- und Sportplätze: 26 Einträge im Umkreis, der nächste in 39 m. Keine Autobahnen und Schnellstraßen im Umkreis von 800 m.

### Inserat B (Erfurt-Nord, Hst. Rieth)

→ `geoqb_describe_location` `{"lat": 51.005, "lon": 11.0161, "radius_m": 800}`

> Lebensmittel: 7 Einträge im Umkreis, der nächste (Orientalischer Spezialitätenmarkt) in 84 m. ÖPNV-Haltestellen: 42 Einträge im Umkreis, der nächste (Rieth) in 3 m. Schulen: 5 Einträge im Umkreis, der nächste (Albert-Schweitzer-Gymnasium) in 259 m. Kitas: 7 Einträge im Umkreis, der nächste (Riethspatzen) in 276 m. Parks und Naturschutzgebiete: 3 Einträge im Umkreis, der nächste in 445 m. Ärzte und Apotheken: 7 Einträge im Umkreis, der nächste (Rieth-Apotheke) in 27 m. Spiel- und Sportplätze: 54 Einträge im Umkreis, der nächste in 113 m. Keine Autobahnen und Schnellstraßen im Umkreis von 800 m.

### Inserat C (Südost, Hst. Wiesenhügel)

→ `geoqb_describe_location` `{"lat": 50.9503, "lon": 11.0627, "radius_m": 800}`

> Lebensmittel: 4 Einträge im Umkreis, der nächste (Netto Marken-Discount) in 345 m. ÖPNV-Haltestellen: 36 Einträge im Umkreis, der nächste (Wiesenhügel) in 19 m. Schulen: 3 Einträge im Umkreis, der nächste (Schule am Wiesenhügel) in 229 m. Kitas: 5 Einträge im Umkreis, der nächste (Kindergarten am Wiesenhügel) in 282 m. Parks und Naturschutzgebiete: 1 Einträge im Umkreis, der nächste in 602 m. Ärzte und Apotheken: 9 Einträge im Umkreis, der nächste in 342 m. Spiel- und Sportplätze: 23 Einträge im Umkreis, der nächste in 135 m. Keine Autobahnen und Schnellstraßen im Umkreis von 800 m.


## 6. Was diese Analyse nicht beurteilen kann

- Die drei Inserate sind angenommen. Ihre Koordinaten sind die einer Haltestelle im jeweiligen Stadtteil. Weil die Orte auf Haltestellen liegen, ist das ÖPNV-Potenzial überall nahe 1 und unterscheidet sie nicht.
- Der Text nennt, was in der Nähe liegt, nicht dessen Qualität: keine Aussage über freie Kita-Plätze, Taktung der Linien oder den Ruf einer Schule.
- Die Zahlen zählen Einträge in OpenStreetMap, nicht Einrichtungen, wie man sie im Alltag zählt: Eine Haltestelle besteht aus mehreren Einträgen (je Bahnsteig und Halteposition).
- OpenStreetMap ist stellenweise lückenhaft und uneinheitlich getaggt. Eine fehlende Einrichtung heißt nicht, dass es sie nicht gibt.
- Entfernungen sind Luftlinie; Wege und Barrieren sind nicht berücksichtigt.
- Gewichte, Reichweiten und Modellparameter sind Annahmen dieses Drehbuchs, keine gemessenen Präferenzen.

**Quelle:** OpenStreetMap via Overpass API. **Lizenz:** Open Database License (ODbL), © OpenStreetMap contributors.

→ `geoqb_delete_stack` `{"stack_id": "55455570-6feb-409b-b465-2bf2670466aa"}`

---

17 Werkzeugaufrufe in 2 s.
