# Konzept: Agent-based GeoQB Operations

Stand: 7. Dezember 2026 · Status: Phasen 0 bis 2 umgesetzt, Phase 3 läuft

Dieses Konzept ist auf Deutsch, weil GeoQB in internen Demos einem deutschsprachigen Team
gezeigt wird. Die englische Beschreibung für Nutzer steht in [Agents](AGENTS.md), die
Werkzeugreferenz in [`geoqb-mcp/README.md`](../geoqb-mcp/README.md).

## 1. Ziel

Ein Fachagent soll sich über einen MCP-Server selbst einen Stapel von Netzwerkschichten
(Layern) für eine Region zusammenstellen, den GeoQB-Dienst diese Schichten aufbauen lassen und
sie anschließend befragen können. Der Agent braucht dafür kein Wissen über Overpass, SPARQL,
H3 oder TigerGraph.

Beispiel: Ein Standort-Agent bekommt die Frage „Wo in Erfurt ist die Versorgung für Familien
am besten?“. Er legt einen Stapel „Erfurt Familien“ an, fügt Schichten für Kitas, Schulen,
Spielplätze, ÖPNV-Haltestellen und Hauptverkehrsstraßen hinzu, wartet auf den Aufbau und fragt
dann die am besten bewerteten Zellen ab.

## 2. Prüfung der Idee

*Ausgangslage vor der Umsetzung. Die drei Lücken sind inzwischen geschlossen (Abschnitt 7).*

**Die Idee trägt.** GeoQB passt gut zu Agenten, weil eine Schicht schon heute eine kleine,
deklarative Definition ist (Tags, Gebiet, Auflösung) und weil alle Schichten über H3-Zellen
vergleichbar werden. Ein Agent muss also nur Parameter wählen, keinen Code schreiben.

**Der MCP-Server ist aber nicht der Engpass.** Er ist eine dünne Hülle um die REST-API, und
der API fehlten vor der Umsetzung drei Dinge, ohne die kein Agent sinnvoll arbeiten kann:

| Lücke | Stand vor der Umsetzung | Folge für Agenten |
|-------|-------------------------|-------------------|
| Aufbau von Schichten | Die Ingestion in `geoqb-api/app/services/ingestion.py` rief Funktionen auf, die es in pyGeoQB nicht gibt. Jeder Layer endete mit Status `failed`. | Ein Agent konnte Schichten definieren, aber nie Daten bekommen. |
| Abfragen | Es gab keinen einzigen Abfrage-Endpunkt. Die API kannte nur Konten, Workspaces und Layer-Definitionen. | „Befragen“ war nicht möglich. |
| Zugang für Maschinen | Anmeldung nur per E-Mail und Passwort mit 30-Minuten-Token. Das Modell `APIKey` existierte, wurde aber nirgends verwendet. | Agenten hätten ein Benutzerpasswort gebraucht. |

**Konsequenz:** Erst die API abfragbar machen, dann den MCP-Server darüberlegen. Der
MCP-Server enthält keine Fachlogik und keinen eigenen Zustand.

## 3. Begriffe

| Begriff | Bedeutung | Abbildung in der API |
|---------|-----------|----------------------|
| Schicht (Layer) | Eine Menge von Orten mit gleichem Thema in einem Gebiet, zum Beispiel alle Schulen im Umkreis von 15 km um Erfurt, abgebildet auf H3-Zellen. | `Layer` (vorhanden) |
| Stapel (Stack) | Die Schichten, die ein Agent für eine Fragestellung kombiniert. Alle liegen auf demselben H3-Raster. | `Workspace` (vorhanden) |
| Polarität | Ob eine Schicht den Wert eines Ortes erhöht (`positive`, etwa Parks) oder senkt (`negative`, etwa Industrie). Entspricht POS/NEG in pyGeoQB. | `polarity` am Layer |
| Gewicht | Wie stark eine Schicht in eine Bewertung eingeht. | `weight` am Layer |
| Reichweite | Entfernung, ab der ein Ort dieser Art nicht mehr zählt, etwa 500 m für Cafés. | `reach_m` am Layer |
| Profil | Benannter Satz von Gewichten mit Vorzeichen für eine Gruppe von Menschen, etwa Familien oder Studierende. Ersetzt beim Abfragen Gewicht und Polarität der Schichten. | `Profile` je Workspace |
| Wert | Zahl je Objekt: Kapazität, Attraktivität oder Zahl der Menschen. Aus einem OSM-Tag gelesen oder hochgeladen. | `value` am Feature, `value_tag` am Layer |

Ein Stapel wird auf den vorhandenen `Workspace` abgebildet. Es braucht keine neue Entität.

## 4. Architektur

```mermaid
flowchart LR
    A[Fachagent] -- MCP --> M[GeoQB MCP-Server]
    M -- REST + API-Key --> API[GeoQB API]
    API --> DB[(SQLite oder Postgres: Definitionen, Features, Profile)]
    API -- Aufbau --> OSM[Overpass]
    API -. Phase 4 .-> TG[(TigerGraph)]
```

- **MCP-Server:** eigenes Paket `geoqb-mcp/` auf Basis des Python-MCP-SDK. Er übersetzt
  Tool-Aufrufe in API-Aufrufe. Antworten der Abfragen gibt er unverändert weiter, nur Stapel-
  und Schichtlisten kürzt er. Die Größe begrenzt `limit`: `geoqb_top_cells` mit `limit` 50
  liefert für die zehn Schichten des Stapels „Demo Erfurt“ rund 110 KB JSON.
- **API:** bleibt die einzige Stelle mit Fachlogik, Kontingenten und Zugriffsrechten.
  Dashboard und Agenten sehen dieselben Daten.
- **Speicher:** eine relationale Datenbank, SQLite in der Demo, Postgres vorgesehen für den Betrieb (noch nicht erprobt). Die
  Features mit ihrer H3-Zelle reichen für Zählen, Umkreis, Bewertung und die Modelle für
  Angebot und Nachfrage. TigerGraph kommt erst dazu, wenn Graph-Analysen (Cluster, ähnliche Orte)
  gebraucht werden.

## 5. Arbeitsablauf eines Agenten

1. **Erkunden:** Welche Themen und Tags gibt es? (`geoqb_search_tags`)
2. **Zusammenstellen:** Stapel für ein Gebiet anlegen, Schichten hinzufügen.
3. **Aufbauen:** Die API lädt die Daten im Hintergrund. Der Agent fragt den Status ab.
4. **Befragen:** Zellen, Umgebung eines Punktes, Bewertung, Vergleich von Profilen,
   Angebot und Nachfrage, Marktanteile.
5. **Aufräumen:** Stapel löschen oder für Menschen im Dashboard stehen lassen.

Bittet der Nutzer um ein Beispiel oder einen Einstieg, ersetzt `geoqb_set_up_example` die
Schritte 1 bis 3: Es legt den Beispielstapel „Learning places in Erfurt“ im Konto an und nennt
die Fragen, die er beantwortet, jede mit Abfrage und Argumenten. Ein zweiter Aufruf legt keine
zweite Kopie an, sondern baut die Schichten neu, deren Aufbau gescheitert ist oder mit der API
abgebrochen wurde. Gelöschte Schichten und ein geändertes oder gelöschtes Profil stellt er nicht
wieder her; von vorn beginnt man, indem man den Stapel mit `geoqb_delete_stack` löscht und das
Beispiel neu anlegt. Die Gewichte des Beispiels stehen je Katalog-ID
(`weights_by_catalog_id`), die Profile des Stapels gewichten seine Schichten je Schicht-ID, wie
`geoqb_set_profile` sie nimmt.

## 6. Werkzeuge des MCP-Servers

Bewusst wenige Werkzeuge mit strukturierten Parametern. Freie Abfragesprachen (GSQL, SPARQL,
Overpass QL) gibt es für Agenten nicht. Der Server hat 19 Werkzeuge; jedes ist ein oder zwei
Aufrufe der API, nur `geoqb_get_stack` fragt beim Warten alle 3 s nach den Schichten. Die
vollständige Beschreibung steht in [`geoqb-mcp/README.md`](../geoqb-mcp/README.md).

### Beispiel

| Werkzeug | Zweck | API |
|----------|-------|-----|
| `geoqb_list_examples()` | Zeigt die fertigen Beispielstapel: was sie zeigen, ihre Schichten und Profile, die Fragen, die sie beantworten, und die eigene Kopie, falls es sie gibt. | `GET /examples` |
| `geoqb_set_up_example(example_id)` | Legt einen Beispielstapel im eigenen Konto an, heute nur „learning-places-erfurt“. Gibt es die Kopie schon, entsteht nichts Neues; Schichten, deren Aufbau gescheitert oder abgebrochen ist, werden neu gebaut. | `POST /examples/{id}` |

### Erkunden

| Werkzeug | Zweck | API |
|----------|-------|-----|
| `geoqb_search_tags(query, topic)` | Liefert fertige Schicht-Definitionen zu einem Thema, etwa „Bibliothek“ → `amenity=library`, mit Vorschlägen für Polarität, Reichweite und Anzahl. Sucht deutsch und englisch. | `GET /catalog/tags` |

### Zusammenstellen und aufbauen

| Werkzeug | Zweck | API |
|----------|-------|-----|
| `geoqb_create_stack(name, center_lat, center_lon, radius_km, resolution, description)` | Legt einen Stapel für ein Gebiet an. Gebiet und Auflösung gelten für alle Schichten; die Daten werden im Quadrat um das Gebiet geladen, mindestens 2 km über den Radius hinaus. Die Auflösung liegt zwischen 7 und 10; für Angebot und Nachfrage und für Huff 9 oder feiner. | `POST /workspaces` |
| `geoqb_add_layer(stack_id, name, tags, polarity, weight, reach_m, max_count, value_tag)` | Fügt eine Schicht aus OpenStreetMap hinzu und startet den Aufbau. | `POST /workspaces/{id}/layers` |
| `geoqb_upload_layer(stack_id, name, features, value_unit, source, polarity, weight, reach_m, max_count)` | Fügt eine Schicht aus eigenen Punkten mit Werten hinzu, vor allem für Nachfrage (Einwohner). Sofort fertig. Eine Nachfrageschicht bekommt das Gewicht 0, sonst zählt sie in Bewertungen wie jede andere Schicht. Die Punkte stehen im Werkzeugaufruf selbst; das passt für einige hundert Punkte. Größere Daten wie ein Zensus-Gitter über die API hochladen und dem Agenten die Schicht-ID geben. | `POST /workspaces/{id}/layers/upload` |
| `geoqb_get_stack(stack_id, wait_seconds)` | Zeigt Schichten mit Status, Anzahl der Objekte, Fehlermeldung, `needs_rebuild` (die Daten sind älter als die Definition) und `build_stopped` (der Aufbau ist mit der API abgebrochen); wartet auf Wunsch bis zu 120 s auf den Aufbau, aber nicht auf abgebrochene. `ready` ist wahr, sobald keine Schicht mehr wartet oder aufgebaut wird, auch wenn welche gescheitert sind. | `GET /workspaces/{id}`, `GET /workspaces/{id}/layers` |
| `geoqb_list_stacks()` | Zeigt die eigenen Stapel. | `GET /workspaces` |
| `geoqb_remove_layer`, `geoqb_delete_stack` | Entfernt eigene Schichten oder Stapel. | `DELETE …` |

### Befragen

| Werkzeug | Frage, die es beantwortet | API |
|----------|---------------------------|-----|
| `geoqb_layer_stats(stack_id)` | „Wie viel ist da und wie ist es verteilt?“ Anzahl Objekte, belegte Zellen, Abdeckung. | `GET …/query/stats` |
| `geoqb_top_cells(stack_id, limit, order, reach_m, profile, layer_id)` | „Wo ist es am besten oder am schlechtesten?“ Bestbewertete Zellen mit Koordinaten und Beitrag jeder Schicht. | `GET …/query/top-cells` |
| `geoqb_describe_location(stack_id, lat, lon, radius_m)` | „Was liegt hier im Umkreis?“ Je Schicht Anzahl, nächste Entfernung und die drei nächsten Orte. | `POST …/query/describe` |
| `geoqb_score_locations(stack_id, locations, reach_m, profile, weights)` | „Wie gut sind diese Orte im Vergleich?“ Bewertung mit Aufschlüsselung je Schicht. | `POST …/query/score` |

### Profile

| Werkzeug | Zweck | API |
|----------|-------|-----|
| `geoqb_set_profile(stack_id, name, weights, description)` | Legt ein Profil an oder ersetzt es: Gewichte von −10 bis 10 je Schicht. | `PUT …/profiles/{name}` |
| `geoqb_list_profiles(stack_id)` | Zeigt die Profile eines Stapels. | `GET …/profiles` |
| `geoqb_compare_profiles(stack_id, profile_a, profile_b, limit, reach_m)` | „Wo sind sich zwei Gruppen uneinig?“ Ähnlichkeit der Bewertungen und die Zellen mit dem größten Unterschied. | `GET …/query/compare-profiles` |

### Angebot und Nachfrage

| Werkzeug | Frage, die es beantwortet | API |
|----------|---------------------------|-----|
| `geoqb_supply_demand(stack_id, supply_layer_id, demand_layer_id, catchment_m, decay, limit)` | „Reicht das Angebot für die Nachfrage, und wo fehlt es?“ Two-Step Floating Catchment Area (2SFCA). | `POST …/query/supply-demand` |
| `geoqb_market_shares(stack_id, store_layer_id, demand_layer_id, candidate, locations, alpha, beta, max_distance_m, limit)` | „Wer gewinnt welchen Anteil, und was gewänne ein neuer Standort?“ Huff-Modell. | `POST …/query/huff` |

Jede Antwort der Abfragewerkzeuge (`geoqb_layer_stats`, `geoqb_top_cells`,
`geoqb_describe_location`, `geoqb_score_locations`, `geoqb_compare_profiles`,
`geoqb_supply_demand`, `geoqb_market_shares`) enthält `provenance`: Quelle und Abrufzeitpunkt
je Schicht, bei OpenStreetMap-Schichten mit dem OSM-Lizenzhinweis. Damit kann der Agent seine
Aussagen belegen. Wie die Werte berechnet werden, steht in [Methods](METHODS.md) (englisch).

## 7. Erweiterungen der API

Alle in Phase 1 geplanten Erweiterungen sind umgesetzt; dazu kamen Profile, Modelle für
Angebot und Nachfrage und eigene Schichten.

| Erweiterung | Stand |
|---|---|
| API-Keys | Umgesetzt. Erzeugen, Auflisten, Widerrufen; Übergabe als `X-API-Key` oder als Bearer-Token mit Präfix `gqb_`. Ein Key gehört zu einem Benutzer und teilt dessen Kontingent. |
| Ingestion | Umgesetzt. Overpass-Abfrage aus Tags und Gebiet, H3-Indexierung, Ablage der Objekte in der Datenbank. Ohne pyGeoQB-Abhängigkeiten. |
| Gebiet am Workspace | Umgesetzt. Mittelpunkt, Radius (höchstens 25 km) und Auflösung; Daten im Quadrat um das Gebiet, mindestens 2 km über den Radius hinaus. |
| Polarität, Gewicht, Reichweite und Anzahl am Layer | Umgesetzt (`polarity`, `weight`, `reach_m`, `max_count`). |
| Abfrage-Endpunkte | Umgesetzt: `describe`, `score`, `top-cells`, `stats`. Jeder Aufruf, der die Prüfung der Parameter besteht und einen eigenen Stapel nennt, zählt gegen das Abfrage-Kontingent, auch wenn er danach mit 404 oder 422 endet ([API, Quotas](API.md#quotas)). |
| Tag-Katalog | Umgesetzt. Statische Liste in `geoqb-api/app/catalog.py`, lesbar über `GET /catalog/tags`. |
| Bewertung als Potential | Umgesetzt. Gauß-Abklingen bis zur Reichweite, die nächsten Objekte zählen abnehmend, Gewichte mit Vorzeichen. |
| Profile | Umgesetzt. Benannte Gewichtssätze je Workspace, Vergleich zweier Profile Zelle für Zelle. |
| Eigene Schichten und Werte | Umgesetzt. Hochladen von Punkten mit Werten; Werte aus OSM-Tags (`value_tag`). |
| Angebot und Nachfrage, Wettbewerb | Umgesetzt. 2SFCA (`supply-demand`) und Huff-Modell (`huff`). |
| Beispielstapel | Umgesetzt. `GET /examples` und `POST /examples/{id}`: ein fertiger Stapel auf Wunsch in jedem Konto, angelegt über dieselben Wege wie Stapel, Schichten und Profile von Hand. Keine Änderung an der Datenbank; die Kopie erkennt die API an einem Nutzungsereignis. |

## 8. Leitplanken

| Risiko | Maßnahme | Stand |
|--------|----------|-------|
| Ein Agent fordert riesige Gebiete an. | Obergrenze für den Radius von 25 km, Ablehnung mit klarer Meldung. Auflösung nur 7 bis 10, weil feinere Raster jede Abfrage stark verlangsamen. | Umgesetzt. |
| Viele Agenten überlasten den öffentlichen Overpass-Dienst. | Zwischenspeicher je Kombination aus OSM-Tags und Gebiet, 24 Stunden gültig; ein Abruf nach dem anderen je API-Prozess; mehrere Server der Reihe nach mit Wiederholung. | Umgesetzt. Für den Regelbetrieb eine eigene Overpass-Instanz einplanen: die öffentlichen Server fallen oft aus. |
| Antworten sprengen den Kontext des Agenten. | Feste Obergrenzen für die Listen in Abfrageantworten (`limit`), standardmäßig Aggregate statt Rohdaten. Blättern gibt es nicht. | Umgesetzt. |
| Ein Agent verändert fremde Daten. | Zugriff nur auf Stapel des eigenen Kontos; ein fremder Stapel antwortet mit 404. | Umgesetzt. |
| Kosten und Endlosschleifen. | Die Kontingente für Layer und Abfragen gelten auch für API-Keys. | Umgesetzt. Die Voreinstellung des kostenlosen Plans (5 Schichten, 100 Abfragen im Monat) reicht für einen Agenten nicht; die Demo hebt sie auf 500 und 100 000 an. |
| Agent wertet unvollständige Daten aus. | Abfragen lassen Schichten weg, die noch aufgebaut werden oder gescheitert sind, und nennen sie unter `layers_not_ready`. Ist noch keine Schicht fertig, ist die Liste leer bzw. der Score 0. Der Agent wartet deshalb mit `geoqb_get_stack` und prüft `layers_not_ready`. | Umgesetzt. |
| Falsche Schlüsse aus lückenhaften OSM-Daten. | `geoqb_layer_stats` zeigt die Abdeckung. Die Anweisungen des Servers und die Werkzeugbeschreibungen weisen auf Lücken, Luftlinien, Objekte als Punkte und Annahmen hin. | Umgesetzt. |
| Falsche Schlüsse aus Annahmen. | Profilgewichte, Reichweiten und Huff-Exponenten sind nicht kalibriert. Die Antworten von Bewertung, Profilvergleich und den beiden Modellen nennen die verwendeten Parameter und die Methode (`method`). | Umgesetzt. |

## 9. Umsetzung in Phasen

| Phase | Inhalt | Stand |
|-------|--------|-------|
| 0 | API startet, Dashboard baut. | Erledigt. |
| 1 | API abfragbar machen: Abschnitt 7. | Erledigt. Geprüft mit einem Lernort-Stapel für Erfurt gegen echte OpenStreetMap-Daten. |
| 2 | MCP-Server `geoqb-mcp/` mit den Werkzeugen aus Abschnitt 6, lokal über stdio. | Erledigt. 19 Werkzeuge. Geprüft über den MCP-Python-Client gegen die lokale Demo-API. |
| 2a | Bewertung als Potential mit Profilen, Modelle für Angebot und Nachfrage (2SFCA) und Wettbewerb (Huff), eigene Schichten. | Erledigt. Durchlauf für Erfurt in `demo/analysis/` mit aufgezeichnetem Bericht. |
| 2b | Demo mit einem Befehl: `demo/start.sh` startet die API auf SQLite, legt ein Demo-Konto mit API-Key an und verbindet einen Agenten über `.mcp.json`. | Erledigt. |
| 3 | Interne Demos mit Fachagenten. Erster Agent: Lernort-Analyse für Lernreisen, Rollenbeschreibung in `geoqb-mcp/agents/lernort-analyst.md`. | Läuft. Je Agent ein reproduzierbarer Durchlauf mit nachvollziehbaren Quellen. |
| 4 | TigerGraph als zweiter Speicher, darauf Cluster und „Orte wie dieser“, außerdem Einmischen weiterer Daten wie Bevölkerungsdichte. | Offen. Neue Werkzeuge `geoqb_find_similar` und `geoqb_clusters`. |

## 10. Entscheidungen

### Entschieden

1. **Speicher.** Relationale Datenbank (SQLite in der Demo, Postgres vorgesehen für den
   Betrieb), TigerGraph erst in Phase 4. Umgesetzt; die Demos hängen nicht an einer
   TigerGraph-Instanz.
2. **Betrieb des MCP-Servers.** Lokal über stdio für die internen Demos. Umgesetzt. Einen
   gehosteten Server über HTTP gibt es nicht; er wird erst nötig, wenn mehrere Teams ihn
   nutzen.

### Offen

3. **Gebiet per Ortsname.** Heute übergibt der Agent Koordinaten. Die Auflösung von
   Ortsnamen bräuchte einen Geocoding-Dienst und damit eine weitere externe Abhängigkeit.
4. **Geteilte Schichten.** Sollen Agenten Schichten anderer Agenten wiederverwenden dürfen?
   Heute teilen Konten nur den Zwischenspeicher der Rohdaten, nicht die Stapel.
5. **Tag-Katalog.** Wer pflegt die Zuordnung von Themen zu Tags und der Polarität?
