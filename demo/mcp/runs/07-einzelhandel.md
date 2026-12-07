# Standortwahl: Was gewinnt ein neuer Supermarkt?

**Zielgruppe:** Expansionsleitung im Einzelhandel. **Frage:** Wo ist die Nahversorgung dünn, und welchen Anteil würde ein neuer Markt dort gewinnen?

Lauf vom 2026-12-07 16:59 UTC gegen http://127.0.0.1:8071, Gebiet: Erfurt, 6 km um das Zentrum. Jeder Schritt ist ein echter Werkzeugaufruf über MCP (stdio); die Zahlen und Namen stammen aus den Antworten.

## 1. Katalog ansehen, Stapel zusammenstellen

**Agent:** Ich sehe zuerst nach, welche fertigen Schichtdefinitionen es gibt.

→ `geoqb_search_tags` `{}`

22 fertige Schichtdefinitionen in den Themen demand, environment, learning, leisure, meeting, services, transport.

→ `geoqb_create_stack` `{"name": "Standortwahl Supermarkt Erfurt", "center_lat": 50.9787, "center_lon": 11.0328, "radius_km": 6, "resolution": 9, "description": "Welchen Anteil der Nachfrage würde ein neuer Markt gewinnen, und wem nähme er ihn?"}`

Stapel `a569bbd5-8bee-4a4c-ad46-e7988062adb2` angelegt: „Standortwahl Supermarkt Erfurt“.

**Agent:** Ich brauche zwei Schichten: die Wettbewerber und die Nachfrage. Beide hat der Katalog. Einwohner hat OpenStreetMap nicht; als Näherung nehme ich Wohngebäude, gewichtet mit der Geschosszahl.

| Schicht | Herkunft | Tags | Gewicht | Warum |
|---|---|---|---|---|
| Supermärkte | Katalog `supermarkets` | `{"shop": "supermarket"}` | 1 | Wettbewerber |
| Wohngebäude | Katalog `residential_buildings` | `{"building": "apartments\|residential\|house\|detached\|semidetached_house\|terrace\|dormitory"}` | 0 | Näherung für Nachfrage: Wohngebäude, gewichtet mit der Geschosszahl |
| ÖPNV-Haltestellen | Katalog `public_transport` | `{"public_transport": "station\|stop_position\|platform", "railway": "station\|halt\|tram_stop"}` | 0 | nur um Orte zu benennen, zählt nicht im Score |

→ `geoqb_add_layer` „Supermärkte“ `{"name": "Supermärkte", "polarity": "positive", "weight": 1, "reach_m": 1000, "max_count": 2}`

→ `geoqb_add_layer` „Wohngebäude“ `{"name": "Wohngebäude", "polarity": "positive", "weight": 0, "reach_m": 500, "max_count": 3, "value_tag": "building:levels"}`

→ `geoqb_add_layer` „ÖPNV-Haltestellen“ `{"name": "ÖPNV-Haltestellen", "polarity": "positive", "weight": 0, "reach_m": 600, "max_count": 2}`


## 2. Aufbau aus OpenStreetMap

→ `geoqb_get_stack` `{"wait_seconds": 120}`

Wartezeit: 0 s.

| Schicht | Status | Objekte | Fehlermeldung |
|---|---|---|---|
| Supermärkte | completed | 81 | – |
| Wohngebäude | completed | 14378 | – |
| ÖPNV-Haltestellen | completed | 1384 | – |


## 3. Sind die Schichten plausibel gefüllt?

→ `geoqb_layer_stats` `{"stack_id": "a569bbd5-8bee-4a4c-ad46-e7988062adb2"}`

| Schicht | Objekte | Zellen mit Objekten | häufigste Werte |
|---|---|---|---|
| Supermärkte | 81 | 64 | shop=supermarket (81) |
| Wohngebäude | 14378 | 568 | building=apartments (6907), building=house (2898), building=detached (1878) |
| ÖPNV-Haltestellen | 1384 | 334 | public_transport=platform (778), public_transport=stop_position (593), railway=platform (192) |

> Die Objektzahlen umfassen einen Rand von 2 km um das Gebiet. Er wird mitgeladen, damit Orte am Rand auch Einrichtungen knapp außerhalb sehen.


## 4. Ausgangslage: Wer hat heute welchen Anteil?

**Agent:** Huff-Modell mit den üblichen Annahmen alpha 1, beta 2. Alle Märkte gelten als gleich attraktiv, weil OpenStreetMap keine Verkaufsflächen liefert.

→ `geoqb_market_shares` `{"alpha": 1, "beta": 2, "limit": 5}`

| Kennzahl | Wert |
|---|---|
| Märkte | 81 |
| Zellen mit Nachfrage | 458 |
| Nachfrage gesamt (Gebäude × Geschosse) | 27873.2 |
| Nachfrage ohne Markt in 5 km | 0.0 |

| Markt | erwartete Nachfrage | Marktanteil |
|---|---|---|
| [EDEKA Dom Erfurt](https://www.openstreetmap.org/node/9398692121) | 709.4 | 2.5 % |
| [organics](https://www.openstreetmap.org/node/2560974076) | 648.7 | 2.3 % |
| [Edeka](https://www.openstreetmap.org/node/7312056811) | 643.1 | 2.3 % |
| [Edeka](https://www.openstreetmap.org/node/290304148) | 640.7 | 2.3 % |
| [EDEKA](https://www.openstreetmap.org/way/405269744) | 604.7 | 2.2 % |


## 5. Wo ist die Nahversorgung dünn?

**Agent:** Ich suche Wohnlagen ohne Supermarkt in 1000 m; die größten zuerst.

→ `geoqb_supply_demand` `{"catchment_m": 1000, "decay": "step", "limit": 30}`

Anteil der Nachfrage ohne Supermarkt in 1000 m Luftlinie: 8.5 %.

| Kandidat | Lage | vom Zentrum |
|---|---|---|
| Lücke nahe Haltestelle Büßleben, Eiche (148 m) | 50.9623, 11.1055 | 5.4 km |
| Lücke nahe Haltestelle Niedernissa (237 m) | 50.9523, 11.1065 | 5.9 km |
| Innenstadt (Hst. Anger), zum Vergleich | 50.9764, 11.0343 | 0.3 km |


## 6. Was würde ein neuer Markt gewinnen?

→ `geoqb_market_shares` `candidate`: Lücke nahe Haltestelle Büßleben, Eiche (148 m)

→ `geoqb_market_shares` `candidate`: Lücke nahe Haltestelle Niedernissa (237 m)

→ `geoqb_market_shares` `candidate`: Innenstadt (Hst. Anger), zum Vergleich

| Kandidat | erwartete Nachfrage | Marktanteil | Rang | verliert am meisten |
|---|---|---|---|---|
| Lücke nahe Haltestelle Büßleben, Eiche (148 m) | 371.9 | 1.3 % | 37 von 82 | Globus (−33 %) |
| Lücke nahe Haltestelle Niedernissa (237 m) | 313.3 | 1.1 % | 47 von 82 | Netto Marken-Discount (−19 %) |
| Innenstadt (Hst. Anger), zum Vergleich | 411.3 | 1.5 % | 32 von 82 | REWE (−5 %) |

> Weniger als 2 km vom Rand des Gebiets (Radius 6 km) liegen: Lücke nahe Haltestelle Büßleben, Eiche (148 m); Lücke nahe Haltestelle Niedernissa (237 m). Nachfrage jenseits des Rands zählt nicht mit; ihre erwartete Nachfrage ist deshalb zu niedrig, Anteil und Rang sind unsicher.


## 7. Wie stark hängt das an den Annahmen?

**Agent:** Für den stärksten Kandidaten (Innenstadt (Hst. Anger), zum Vergleich) variiere ich beta: Wie stark schreckt Entfernung ab?

→ `geoqb_market_shares` `{"beta": 1.5}`

→ `geoqb_market_shares` `{"beta": 2.0}`

→ `geoqb_market_shares` `{"beta": 3.0}`

| beta | erwartete Nachfrage | Marktanteil | Rang |
|---|---|---|---|
| 1.5 | 461.4 | 1.7 % | 19 |
| 2.0 | 411.3 | 1.5 % | 32 |
| 3.0 | 296.3 | 1.1 % | 42 |


## 8. Was diese Analyse nicht beurteilen kann

- Die Nachfrage ist eine Näherung: als Wohngebäude getaggte Gebäude in OpenStreetMap, gewichtet mit der Geschosszahl, wo sie eingetragen ist (sonst 1). Das sind keine Einwohner, Haushalte oder Kunden. Für eine belastbare Aussage lädt man eigene Zahlen mit `geoqb_upload_layer` hoch.
- Rand des Gebiets: Angebot wird bis 2 km über das Gebiet hinaus geladen, Nachfrage zählt nur innerhalb der 6 km um das Zentrum. Einrichtungen und Kandidaten am Rand bekommen deshalb zu wenig Nachfrage zugerechnet, und Zellen am Rand wirken besser versorgt, als sie sind.
- Alle Märkte haben dieselbe Attraktivität. Ein Discounter und ein Vollsortimenter zählen gleich, Verkaufsfläche und Parkplätze fehlen.
- alpha und beta sind nicht an beobachtetem Verhalten kalibriert. Die Anteile sind Schätzungen; Schritt 7 zeigt, wie stark sie schwanken.
- OpenStreetMap ist stellenweise lückenhaft und uneinheitlich getaggt. Eine fehlende Einrichtung heißt nicht, dass es sie nicht gibt.
- Entfernungen sind Luftlinie; Wege und Barrieren sind nicht berücksichtigt.
- Gewichte, Reichweiten und Modellparameter sind Annahmen dieses Drehbuchs, keine gemessenen Präferenzen.

**Quelle:** OpenStreetMap via Overpass API. **Lizenz:** Open Database License (ODbL), © OpenStreetMap contributors.

→ `geoqb_delete_stack` `{"stack_id": "a569bbd5-8bee-4a4c-ad46-e7988062adb2"}`

---

18 Werkzeugaufrufe in 8 s.
