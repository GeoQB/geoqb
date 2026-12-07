> **Aufzeichnung eines echten Laufs** von `demo/mcp/lernort_walkthrough.py`, ab der
> Überschrift unverändert. Kalter Start: leere Demo-Datenbank, kein Cache. Die API lief mit
> `OVERPASS_URLS='["https://maps.mail.ru/osm/tools/overpass/api/interpreter"]'`, weil die
> anderen drei voreingestellten Overpass-Server aus der Umgebung der Aufzeichnung nicht
> antworteten. Eine Schicht scheiterte beim ersten Versuch (504 des Servers) und wurde im
> zweiten Versuch aufgebaut, siehe Schritt 5. IDs, Zeiten und Daten ändern sich von Lauf
> zu Lauf.

# Lernort-Analyse Erfurt: ein Agent arbeitet mit GeoQB über MCP

Lauf vom 2026-12-07 11:30 UTC gegen http://127.0.0.1:8000. Jeder Schritt ist ein echter Werkzeugaufruf über MCP (stdio); die Zahlen und Namen stammen aus den Antworten.

## 1. Was kann der Server?

**Agent:** Ich sehe mir an, welche Werkzeuge mir der GeoQB-Server anbietet.

→ MCP `tools/list`: 17 Werkzeuge

`geoqb_search_tags`, `geoqb_create_stack`, `geoqb_add_layer`, `geoqb_get_stack`, `geoqb_list_stacks`, `geoqb_remove_layer`, `geoqb_delete_stack`, `geoqb_layer_stats`, `geoqb_top_cells`, `geoqb_describe_location`, `geoqb_score_locations`, `geoqb_upload_layer`, `geoqb_supply_demand`, `geoqb_market_shares`, `geoqb_set_profile`, `geoqb_list_profiles`, `geoqb_compare_profiles`


## 2. Katalog durchsuchen

**Agent:** Welche fertigen Schichten gibt es zum Thema Lernen? Ich frage den Katalog, statt OpenStreetMap-Tags zu raten.

→ `geoqb_search_tags` `{"topic": "learning"}`

| id | Bezeichnung | Tags | Polarität | reach_m | max_count |
|---|---|---|---|---|---|
| libraries | Libraries | `{"amenity": "library"}` | positive | 1500 | 2 |
| higher_education | Universities and colleges | `{"amenity": "university\|college"}` | positive | 2500 | 2 |
| schools | Schools | `{"amenity": "school"}` | positive | 1500 | 2 |
| adult_education | Adult education and training centers | `{"amenity": "training\|language_school\|music_school", "office": "educational_institution"}` | positive | 2000 | 3 |
| community_spaces | Community centers and social spaces | `{"amenity": "community_centre\|social_centre"}` | positive | 1000 | 3 |
| maker_and_coworking | Makerspaces, hackerspaces and coworking | `{"leisure": "hackerspace", "amenity": "coworking_space"}` | positive | 2000 | 2 |
| museums_and_culture | Museums, galleries and arts centers | `{"tourism": "museum\|gallery", "amenity": "arts_centre"}` | positive | 1500 | 3 |
| childcare | Kindergartens and childcare | `{"amenity": "kindergarten\|childcare"}` | positive | 1000 | 2 |

**Agent:** Für die Planung einer Lernreise brauche ich außerdem Treffpunkte und Erreichbarkeit.

→ `geoqb_search_tags` `{"query": "cafe"}`

| id | Bezeichnung | Tags | Polarität | reach_m | max_count |
|---|---|---|---|---|---|
| cafes | Cafés | `{"amenity": "cafe"}` | positive | 500 | 3 |

→ `geoqb_search_tags` `{"query": "haltestelle"}`

| id | Bezeichnung | Tags | Polarität | reach_m | max_count |
|---|---|---|---|---|---|
| public_transport | Public transport stops and stations | `{"public_transport": "station\|stop_position\|platform", "railway": "station\|halt\|tram_stop"}` | positive | 600 | 2 |


## 3. Stapel anlegen

**Agent:** Ich lege einen Stapel für Erfurt an: Zentrum 50.9787, 11.0328, Radius 6 km. Das deckt das Stadtgebiet ohne die äußeren Ortsteile ab.

→ `geoqb_create_stack` `{"name": "Lernorte Erfurt", "center_lat": 50.9787, "center_lon": 11.0328, "radius_km": 6, "resolution": 9, "description": "Lernort-Analyse: Wo erreicht das Team Menschen und Einrichtungen für Lernreisen?"}`

Stapel `83d52c19-6c16-46e5-838c-3f9d309799b9` angelegt: „Lernorte Erfurt“, H3-Auflösung 9.


## 4. Schichten hinzufügen

**Agent:** Ich wähle die Schichten, die für die Frage zählen, und übernehme Tags, Reichweite und max_count aus dem Katalog. Schulen und Kitas lasse ich weg: Sie sind für Lernreisen mit Erwachsenen selten Ansprechpartner. Kultur, Cafés und ÖPNV gewichte ich halb, weil sie die Reise stützen, aber nicht ihr Ziel sind.

| Schicht | Gewicht | Warum |
|---|---|---|
| Bibliotheken | 1.0 | offene Lernorte mit Publikum |
| Hochschulen | 1.0 | Lehrende und Studierende |
| Erwachsenenbildung | 1.0 | VHS, Sprach- und Musikschulen |
| Nachbarschaftszentren | 1.0 | Zugang zu Menschen im Quartier |
| Makerspaces und Coworking | 1.0 | Praktiker und Initiativen |
| Museen und Kultur | 0.5 | Kulturorte als Lernanlass |
| Cafés | 0.5 | Orte, an denen man sich treffen kann |
| ÖPNV-Haltestellen | 0.5 | Erreichbarkeit für die Gruppe |

→ `geoqb_add_layer` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "name": "Bibliotheken", "tags": {"amenity": "library"}, "polarity": "positive", "weight": 1.0, "reach_m": 1500, "max_count": 2}`

→ `geoqb_add_layer` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "name": "Hochschulen", "tags": {"amenity": "university|college"}, "polarity": "positive", "weight": 1.0, "reach_m": 2500, "max_count": 2}`

→ `geoqb_add_layer` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "name": "Erwachsenenbildung", "tags": {"amenity": "training|language_school|music_school", "office": "educational_institution"}, "polarity": "positive", "weight": 1.0, "reach_m": 2000, "max_count": 3}`

→ `geoqb_add_layer` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "name": "Nachbarschaftszentren", "tags": {"amenity": "community_centre|social_centre"}, "polarity": "positive", "weight": 1.0, "reach_m": 1000, "max_count": 3}`

→ `geoqb_add_layer` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "name": "Makerspaces und Coworking", "tags": {"leisure": "hackerspace", "amenity": "coworking_space"}, "polarity": "positive", "weight": 1.0, "reach_m": 2000, "max_count": 2}`

→ `geoqb_add_layer` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "name": "Museen und Kultur", "tags": {"tourism": "museum|gallery", "amenity": "arts_centre"}, "polarity": "positive", "weight": 0.5, "reach_m": 1500, "max_count": 3}`

→ `geoqb_add_layer` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "name": "Cafés", "tags": {"amenity": "cafe"}, "polarity": "positive", "weight": 0.5, "reach_m": 500, "max_count": 3}`

→ `geoqb_add_layer` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "name": "ÖPNV-Haltestellen", "tags": {"public_transport": "station|stop_position|platform", "railway": "station|halt|tram_stop"}, "polarity": "positive", "weight": 0.5, "reach_m": 600, "max_count": 2}`

8 Schichten angelegt, der Aufbau läuft im Hintergrund.


## 5. Auf den Aufbau warten

**Agent:** Ich warte mit `wait_seconds`, statt in einer Schleife nachzufragen. Die Daten kommen von einem öffentlichen Overpass-Server; das kann dauern oder scheitern.

→ `geoqb_get_stack` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "wait_seconds": 120}`

Nach 122 s noch im Aufbau: ÖPNV-Haltestellen

→ `geoqb_get_stack` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "wait_seconds": 120}`

Wartezeit: 125 s.

| Schicht | Status | Objekte | Fehlermeldung |
|---|---|---|---|
| Bibliotheken | completed | 16 | – |
| Hochschulen | completed | 29 | – |
| Erwachsenenbildung | failed | 0 | No Overpass server could answer the request. maps.mail.ru: status 504 |
| Nachbarschaftszentren | completed | 44 | – |
| Makerspaces und Coworking | completed | 4 | – |
| Museen und Kultur | completed | 40 | – |
| Cafés | completed | 89 | – |
| ÖPNV-Haltestellen | completed | 1384 | – |

**Agent:** Fehlgeschlagene Schichten füge ich genau einmal erneut hinzu. Die alte Schicht entferne ich vorher, damit sie nicht doppelt im Stapel steht.

→ `geoqb_remove_layer` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "layer_id": "95241b7d-9373-4520-9e6d-28bfaa0a5909"}`

→ `geoqb_add_layer` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "name": "Erwachsenenbildung", "tags": {"amenity": "training|language_school|music_school", "office": "educational_institution"}, "polarity": "positive", "weight": 1.0, "reach_m": 2000, "max_count": 3}`

→ `geoqb_get_stack` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "wait_seconds": 120}`

Wartezeit: 12 s.

| Schicht | Status | Objekte | Fehlermeldung |
|---|---|---|---|
| Bibliotheken | completed | 16 | – |
| Hochschulen | completed | 29 | – |
| Nachbarschaftszentren | completed | 44 | – |
| Makerspaces und Coworking | completed | 4 | – |
| Museen und Kultur | completed | 40 | – |
| Cafés | completed | 89 | – |
| ÖPNV-Haltestellen | completed | 1384 | – |
| Erwachsenenbildung | completed | 23 | – |

Alle Schichten sind aufgebaut.


## 6. Sind die Schichten plausibel gefüllt?

**Agent:** Bevor ich Fragen stelle, prüfe ich, wie viel in jeder Schicht steckt. Eine fast leere Schicht kann heißen: selten vor Ort, falsche Tags oder Lücken in OpenStreetMap.

→ `geoqb_layer_stats` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9"}`

| Schicht | Objekte | Zellen | Abdeckung | häufigste Werte |
|---|---|---|---|---|
| Bibliotheken | 16 | 15 | 0.6 % | amenity=library (16) |
| Hochschulen | 29 | 23 | 0.9 % | amenity=university (15), amenity=college (14) |
| Nachbarschaftszentren | 44 | 39 | 1.6 % | amenity=community_centre (40), amenity=social_centre (4) |
| Makerspaces und Coworking | 4 | 2 | 0.1 % | leisure=hackerspace (2), amenity=coworking_space (2) |
| Museen und Kultur | 40 | 26 | 1.1 % | tourism=museum (25), tourism=gallery (9), amenity=arts_centre (6) |
| Cafés | 89 | 51 | 2.1 % | amenity=cafe (89) |
| ÖPNV-Haltestellen | 1384 | 334 | 13.7 % | public_transport=platform (778), public_transport=stop_position (593), railway=platform (192), railway=tram_stop (186), railway=stop (27) |
| Erwachsenenbildung | 23 | 15 | 0.6 % | office=educational_institution (19), amenity=music_school (3), amenity=training (1) |

> Die Zahl der Objekte umfasst auch einen Rand um das Gebiet, der für korrekte Werte am Rand mitgeladen wird.

**Agent:** Dünn besetzt (unter 10 Objekte): Makerspaces und Coworking. Ich nutze diese Schichten, lese ihre Aussagen aber vorsichtig: Hier entscheidet ein einzelner Eintrag in OpenStreetMap über das Ergebnis.


## 7. Wo häufen sich Lernorte?

**Agent:** Ich lasse alle Zellen bewerten und hole die besten 30. Benachbarte Zellen beschreiben dieselbe Gegend, deshalb fasse ich Zellen zusammen, die weniger als 900 m auseinanderliegen.

→ `geoqb_top_cells` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "limit": 30, "order": "best"}`

740 Zellen bewertet. Die besten zehn:

| Rang | Zelle | Lage | Score | stärkste Beiträge (Potenzial 0 bis 1) |
|---|---|---|---|---|
| 1 | `891fad31227ffff` | 50.9763, 11.0301 | 0.875 | Hochschulen 0.969, Erwachsenenbildung 0.957, Nachbarschaftszentren 0.903 |
| 2 | `891fad3122fffff` | 50.9736, 11.0279 | 0.854 | Erwachsenenbildung 0.972, Hochschulen 0.966, Bibliotheken 0.783 |
| 3 | `891fad31237ffff` | 50.9786, 11.0274 | 0.851 | Erwachsenenbildung 0.962, Nachbarschaftszentren 0.959, Bibliotheken 0.94 |
| 4 | `891fad31353ffff` | 50.9767, 11.0350 | 0.842 | Hochschulen 0.991, Nachbarschaftszentren 0.974, Makerspaces und Coworking 0.846 |
| 5 | `891fad31223ffff` | 50.9759, 11.0252 | 0.835 | Bibliotheken 0.96, Hochschulen 0.948, Erwachsenenbildung 0.919 |
| 6 | `891fad313cbffff` | 50.9790, 11.0323 | 0.828 | Hochschulen 0.981, Erwachsenenbildung 0.847, Nachbarschaftszentren 0.829 |
| 7 | `891fad3135bffff` | 50.9740, 11.0328 | 0.827 | Hochschulen 0.977, Erwachsenenbildung 0.96, Makerspaces und Coworking 0.921 |
| 8 | `891fad313dbffff` | 50.9813, 11.0296 | 0.783 | Bibliotheken 0.985, Hochschulen 0.974, Erwachsenenbildung 0.872 |
| 9 | `891fad3ac97ffff` | 50.9713, 11.0306 | 0.777 | Erwachsenenbildung 0.972, Hochschulen 0.962, Makerspaces und Coworking 0.778 |
| 10 | `891fad31233ffff` | 50.9782, 11.0225 | 0.772 | Bibliotheken 0.939, Erwachsenenbildung 0.898, Hochschulen 0.871 |

Daraus ergeben sich 2 getrennte Gegenden unter den besten 30 Zellen:

| Gegend | Lage | Score |
|---|---|---|
| A | 50.9763, 11.0301 | 0.875 |
| B | 50.9844, 11.0366 | 0.712 |


## 8. Was ist dort tatsächlich?

**Agent:** Ein Score ist nur eine Zahl. Ich sehe mir an, welche Einrichtungen im Umkreis von 600 m um jede Gegend liegen, mit Namen und Link.

### Gegend A (50.9763, 11.0301)

→ `geoqb_describe_location` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "lat": 50.976272, "lon": 11.030109, "radius_m": 600}`

| Schicht | Anzahl in 600 m | die drei nächsten |
|---|---|---|
| Bibliotheken | 5 | [Bibliothek des Naturkundemuseums](https://www.openstreetmap.org/node/4841651556) 268 m; [Kinder- und Jugendbibliothek Erfurt](https://www.openstreetmap.org/node/358893622) 333 m; [Stadt- und Regionalbibliothek Erfurt](https://www.openstreetmap.org/node/277834166) 452 m |
| Hochschulen | 7 | [Evangelisches Ratsgymnasium](https://www.openstreetmap.org/relation/5615885) 99 m; [Health and Medical University Erfurt](https://www.openstreetmap.org/node/12897988550) 340 m; [iba - Internationale Berufsakademie der F+U Unternehmensgruppe gGmbH](https://www.openstreetmap.org/node/6017474364) 400 m |
| Nachbarschaftszentren | 10 | [Predigerkeller](https://www.openstreetmap.org/node/2900798612) 61 m; [erfurt kultur](https://www.openstreetmap.org/node/1722212876) 217 m; [Gemeindehaus St.Lorenz](https://www.openstreetmap.org/way/1180161986) 243 m |
| Makerspaces und Coworking | 3 | [KrämerLoft Coworking Space](https://www.openstreetmap.org/node/7800976210) 554 m; [everyworks bei KrämerLoft](https://www.openstreetmap.org/node/10830070562) 558 m; [Makerspace Erfurt](https://www.openstreetmap.org/node/4645227973) 577 m |
| Museen und Kultur | 22 | [Neue Mühle](https://www.openstreetmap.org/node/10259492121) 58 m; [Angermuseum - Barfüßerkirche](https://www.openstreetmap.org/way/144371713) 74 m; [Luftschutzkeller](https://www.openstreetmap.org/node/9398848160) 194 m |
| Cafés | 46 | [Segele](https://www.openstreetmap.org/node/14038662557) 39 m; [Barista Coffeeshop](https://www.openstreetmap.org/node/2687753817) 90 m; [Klara Grün](https://www.openstreetmap.org/node/2500006810) 122 m |
| ÖPNV-Haltestellen | 50 | [Fischmarkt/Rathaus](https://www.openstreetmap.org/node/2517459618) 157 m; [Fischmarkt](https://www.openstreetmap.org/way/244428772) 165 m; [Fischmarkt](https://www.openstreetmap.org/way/244428771) 165 m |
| Erwachsenenbildung | 6 | [Akademie für Psychotherapie](https://www.openstreetmap.org/node/11328778521) 178 m; [Landeszentrale für politische Bildung](https://www.openstreetmap.org/node/4551911452) 215 m; [Europäisches Informationszentrum](https://www.openstreetmap.org/node/7288936180) 241 m |

### Gegend B (50.9844, 11.0366)

→ `geoqb_describe_location` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "lat": 50.984355, "lon": 11.036637, "radius_m": 600}`

| Schicht | Anzahl in 600 m | die drei nächsten |
|---|---|---|
| Bibliotheken | 2 | [Hochschulbibliothek der Fachhochschule Erfurt](https://www.openstreetmap.org/node/1389233242) 385 m; [Queer Bibliothek](https://www.openstreetmap.org/node/9817990699) 490 m |
| Hochschulen | 4 | [IU Internationale Hochschule](https://www.openstreetmap.org/node/2999158886) 287 m; [Fachhochschule Erfurt](https://www.openstreetmap.org/way/297866557) 436 m; [Fachhochschule Erfurt](https://www.openstreetmap.org/relation/4801023) 456 m |
| Nachbarschaftszentren | 1 | [Norbu Choeling](https://www.openstreetmap.org/node/4599344474) 414 m |
| Makerspaces und Coworking | 1 | [Bytespeicher Erfurt](https://www.openstreetmap.org/node/2510486680) 262 m |
| Museen und Kultur | 4 | [Museum für Thüringer Volkskunde](https://www.openstreetmap.org/way/128933062) 291 m; [Studio Rosie](https://www.openstreetmap.org/node/2527929321) 340 m; [Zentrale Restaurierungswerkstätten](https://www.openstreetmap.org/way/404966626) 385 m |
| Cafés | 6 | [Schöne Dinge](https://www.openstreetmap.org/node/14364739139) 119 m; [Café Rommel](https://www.openstreetmap.org/node/2817470734) 434 m; [Wilder Mann](https://www.openstreetmap.org/node/2699687163) 467 m |
| ÖPNV-Haltestellen | 32 | [Steinplatz](https://www.openstreetmap.org/node/7462673657) 70 m; [Steinplatz](https://www.openstreetmap.org/node/7462673656) 73 m; [Steinplatz](https://www.openstreetmap.org/way/1020591240) 79 m |
| Erwachsenenbildung | 3 | [Netzwerk für Demokratie und Courage](https://www.openstreetmap.org/node/9788595603) 272 m; [Arbeit und Leben Thüringen e.V.](https://www.openstreetmap.org/node/9788465127) 273 m; [SBH Südost GmbH](https://www.openstreetmap.org/node/8407894011) 541 m |


## 9. Zwei Teams, zwei Blickwinkel

**Agent:** Nicht jedes Team sucht dasselbe. Ich lege zwei Profile an. Ein Profil ersetzt die Gewichte der Schichten; was es nicht nennt, zählt für dieses Profil nicht.

Profil `wissenschaft`: Team, das akademische Partner sucht: Hochschulen, Bibliotheken, Museen.

Gewichte: `{"Hochschulen": 3, "Bibliotheken": 2, "Museen und Kultur": 1, "Makerspaces und Coworking": 1, "ÖPNV-Haltestellen": 1}`

→ `geoqb_set_profile` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "name": "wissenschaft", "weights": {"c0e7f387-7f0b-4cf8-9bce-7f291b0d1c4b": 3, "0e2ab9bd-cc88-43fa-aa82-9d2d76abd200": 2, "8b1a90ba-a4e3-4dd4-86ea-114f389729e9": 1, "1a69d78f-cfbc-49ee-b85a-05b7fbcb88d9": 1, "92704cb9-571b-47c3-b4ab-5899a6ab793a": 1}, "description": "Team, das akademische Partner sucht: Hochschulen, Bibliotheken, Museen."}`

Profil `nachbarschaft`: Team, das Kontakte im Quartier sucht: Nachbarschaftszentren, Erwachsenenbildung, Cafés.

Gewichte: `{"Nachbarschaftszentren": 3, "Erwachsenenbildung": 2, "Bibliotheken": 1, "Cafés": 1, "ÖPNV-Haltestellen": 1}`

→ `geoqb_set_profile` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "name": "nachbarschaft", "weights": {"bb1bd073-4dc5-4b22-939b-36dab3a2ea64": 3, "f86c9ef3-c514-4926-b70d-5c18e7e4513e": 2, "0e2ab9bd-cc88-43fa-aa82-9d2d76abd200": 1, "cb08aff1-7658-4943-a9ed-8f23fe953134": 1, "92704cb9-571b-47c3-b4ab-5899a6ab793a": 1}, "description": "Team, das Kontakte im Quartier sucht: Nachbarschaftszentren, Erwachsenenbildung, Cafés."}`

**Agent:** Wo sind sich die beiden Profile uneinig?

→ `geoqb_compare_profiles` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "profile_a": "wissenschaft", "profile_b": "nachbarschaft", "limit": 3}`

740 Zellen verglichen. Korrelation der beiden Karten: 0.804, mittlere Abweichung: 0.094, größte Abweichung: 0.386.

| bevorzugt von | Lage | Score wissenschaft | Score nachbarschaft | Differenz |
|---|---|---|---|---|
| wissenschaft | 50.9873, 11.0117 | 0.633 | 0.247 | 0.386 |
| wissenschaft | 50.9900, 11.0139 | 0.589 | 0.212 | 0.377 |
| wissenschaft | 50.9892, 11.0041 | 0.542 | 0.173 | 0.369 |
| nachbarschaft | 51.0119, 11.0041 | 0.064 | 0.412 | -0.348 |
| nachbarschaft | 51.0096, 11.0068 | 0.189 | 0.523 | -0.334 |
| nachbarschaft | 51.0012, 11.0274 | 0.374 | 0.703 | -0.329 |

**Agent:** Und wo liegt für jedes Profil die beste Gegend?

→ `geoqb_top_cells` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "limit": 1, "profile": "wissenschaft"}`

Beste Zelle für `wissenschaft`: 50.9759, 11.0252, Score 0.887 (Hochschulen 0.948, Bibliotheken 0.96, Museen und Kultur 0.966).

→ `geoqb_top_cells` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "limit": 1, "profile": "nachbarschaft"}`

Beste Zelle für `nachbarschaft`: 50.9786, 11.0274, Score 0.921 (Nachbarschaftszentren 0.959, Erwachsenenbildung 0.962, Bibliotheken 0.94).


## 10. Konkrete Treffpunkte vergleichen

**Agent:** Das Team hat Treffpunkte im Kopf. Ich bewerte sie einmal mit den Gewichten der Schichten und einmal je Profil. Die Koordinaten der Treffpunkte sind von Hand gesetzt und nur ungefähr.

→ `geoqb_score_locations` `{"stack_id": "83d52c19-6c16-46e5-838c-3f9d309799b9", "locations": [{"label": "Hauptbahnhof", "lat": 50.9725, "lon": 11.038}, {"label": "Anger", "lat": 50.9773, "lon": 11.0355}, {"label": "Domplatz", "lat": 50.9776, "lon": 11.0235}, {"label": "Campus Universität (Nordhäuser Str.)", "lat": 50.9905, "lon": 11.0105}, {"label": "Fachhochschule (Altonaer Str.)", "lat": 50.9853, "lon": 11.0423}, {"label": "Rieth (Erfurt-Nord)", "lat": 51.005, "lon": 11.0161}]}`

→ `geoqb_score_locations`

(wie oben, zusätzlich `"profile": "wissenschaft"`)

→ `geoqb_score_locations`

(wie oben, zusätzlich `"profile": "nachbarschaft"`)

| Treffpunkt | Score standard | Score wissenschaft | Score nachbarschaft | stärkste Beiträge (standard, Potenzial 0 bis 1) |
|---|---|---|---|---|
| Domplatz | 0.817 | 0.854 | 0.896 | Bibliotheken 0.97, Erwachsenenbildung 0.909, Hochschulen 0.9 |
| Anger | 0.801 | 0.816 | 0.798 | Hochschulen 0.994, Nachbarschaftszentren 0.948, Makerspaces und Coworking 0.8 |
| Hauptbahnhof | 0.69 | 0.72 | 0.584 | Makerspaces und Coworking 0.983, Hochschulen 0.917, Erwachsenenbildung 0.738 |
| Fachhochschule (Altonaer Str.) | 0.662 | 0.806 | 0.531 | Hochschulen 0.972, Bibliotheken 0.886, Erwachsenenbildung 0.665 |
| Campus Universität (Nordhäuser Str.) | 0.389 | 0.644 | 0.298 | Hochschulen 0.993, Bibliotheken 0.649, ÖPNV-Haltestellen 0.84 |
| Rieth (Erfurt-Nord) | 0.291 | 0.258 | 0.407 | Erwachsenenbildung 0.553, ÖPNV-Haltestellen 1.0, Cafés 0.47 |

- Bester Treffpunkt `standard`: Domplatz (0.817)
- Bester Treffpunkt `wissenschaft`: Domplatz (0.854)
- Bester Treffpunkt `nachbarschaft`: Domplatz (0.896)

> Zur Einordnung der Zahlen: Der Score liegt zwischen -1 und 1. Eine einzelne Einrichtung direkt am Ort ergibt bei max_count 3 nur 0,571; Werte um 0,5 sind also bereits hoch. Entfernungen sind Luftlinie.


## 11. Was der Agent dem Team sagen würde

Diese Zusammenfassung ist mechanisch aus den Antworten oben erzeugt. Ein echter Agent würde sie ausformulieren; die Fakten wären dieselben.

**Gegend A** (50.9763, 11.0301), Score 0.875. Ausgangspunkte für eine Kontaktaufnahme:

- Bibliothek des Naturkundemuseums (Bibliotheken, 268 m): https://www.openstreetmap.org/node/4841651556
- Kinder- und Jugendbibliothek Erfurt (Bibliotheken, 333 m): https://www.openstreetmap.org/node/358893622
- Stadt- und Regionalbibliothek Erfurt (Bibliotheken, 452 m): https://www.openstreetmap.org/node/277834166
- Evangelisches Ratsgymnasium (Hochschulen, 99 m): https://www.openstreetmap.org/relation/5615885
- Health and Medical University Erfurt (Hochschulen, 340 m): https://www.openstreetmap.org/node/12897988550
- iba - Internationale Berufsakademie der F+U Unternehmensgruppe gGmbH (Hochschulen, 400 m): https://www.openstreetmap.org/node/6017474364
- Predigerkeller (Nachbarschaftszentren, 61 m): https://www.openstreetmap.org/node/2900798612
- erfurt kultur (Nachbarschaftszentren, 217 m): https://www.openstreetmap.org/node/1722212876
- Gemeindehaus St.Lorenz (Nachbarschaftszentren, 243 m): https://www.openstreetmap.org/way/1180161986
- KrämerLoft Coworking Space (Makerspaces und Coworking, 554 m): https://www.openstreetmap.org/node/7800976210
- everyworks bei KrämerLoft (Makerspaces und Coworking, 558 m): https://www.openstreetmap.org/node/10830070562
- Makerspace Erfurt (Makerspaces und Coworking, 577 m): https://www.openstreetmap.org/node/4645227973
- Neue Mühle (Museen und Kultur, 58 m): https://www.openstreetmap.org/node/10259492121
- Angermuseum - Barfüßerkirche (Museen und Kultur, 74 m): https://www.openstreetmap.org/way/144371713
- Luftschutzkeller (Museen und Kultur, 194 m): https://www.openstreetmap.org/node/9398848160
- Akademie für Psychotherapie (Erwachsenenbildung, 178 m): https://www.openstreetmap.org/node/11328778521
- Landeszentrale für politische Bildung (Erwachsenenbildung, 215 m): https://www.openstreetmap.org/node/4551911452
- Europäisches Informationszentrum (Erwachsenenbildung, 241 m): https://www.openstreetmap.org/node/7288936180

**Gegend B** (50.9844, 11.0366), Score 0.712. Ausgangspunkte für eine Kontaktaufnahme:

- Hochschulbibliothek der Fachhochschule Erfurt (Bibliotheken, 385 m): https://www.openstreetmap.org/node/1389233242
- Queer Bibliothek (Bibliotheken, 490 m): https://www.openstreetmap.org/node/9817990699
- IU Internationale Hochschule (Hochschulen, 287 m): https://www.openstreetmap.org/node/2999158886
- Fachhochschule Erfurt (Hochschulen, 436 m): https://www.openstreetmap.org/way/297866557
- Fachhochschule Erfurt (Hochschulen, 456 m): https://www.openstreetmap.org/relation/4801023
- Norbu Choeling (Nachbarschaftszentren, 414 m): https://www.openstreetmap.org/node/4599344474
- Bytespeicher Erfurt (Makerspaces und Coworking, 262 m): https://www.openstreetmap.org/node/2510486680
- Museum für Thüringer Volkskunde (Museen und Kultur, 291 m): https://www.openstreetmap.org/way/128933062
- Studio Rosie (Museen und Kultur, 340 m): https://www.openstreetmap.org/node/2527929321
- Zentrale Restaurierungswerkstätten (Museen und Kultur, 385 m): https://www.openstreetmap.org/way/404966626
- Netzwerk für Demokratie und Courage (Erwachsenenbildung, 272 m): https://www.openstreetmap.org/node/9788595603
- Arbeit und Leben Thüringen e.V. (Erwachsenenbildung, 273 m): https://www.openstreetmap.org/node/9788465127
- SBH Südost GmbH (Erwachsenenbildung, 541 m): https://www.openstreetmap.org/node/8407894011

**Was diese Analyse nicht beurteilen kann:**

- GeoQB zeigt, wo Einrichtungen liegen. Ob dort jemand an einer Zusammenarbeit interessiert ist, ist nicht bekannt. Die Listen sind Ausgangspunkte für die Kontaktaufnahme, keine Partnerlisten.
- OpenStreetMap ist stellenweise lückenhaft. Eine fehlende Einrichtung heißt nicht, dass es sie nicht gibt.
- Entfernungen sind Luftlinie; Wege, Barrieren und Öffnungszeiten sind nicht berücksichtigt.
- Die Gewichte der Schichten und Profile sind Annahmen dieses Drehbuchs, keine gemessenen Präferenzen.

**Quelle:** OpenStreetMap via Overpass API. **Lizenz:** Open Database License (ODbL), © OpenStreetMap contributors.

Daten abgerufen zwischen 2026-12-07T11:30:26.892594 und 2026-12-07T11:32:24.240680 (UTC).

Der Stapel `83d52c19-6c16-46e5-838c-3f9d309799b9` bleibt bestehen, damit das Team ihn weiter befragen kann.

---

29 Werkzeugaufrufe in 142 s.
