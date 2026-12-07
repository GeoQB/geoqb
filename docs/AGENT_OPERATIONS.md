# Konzept: Agent-based GeoQB Operations

Stand: 7. Dezember 2026 · Status: Entwurf zur Abstimmung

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

**Die Idee trägt.** GeoQB passt gut zu Agenten, weil eine Schicht schon heute eine kleine,
deklarative Definition ist (Tags, Gebiet, Auflösung) und weil alle Schichten über H3-Zellen
vergleichbar werden. Ein Agent muss also nur Parameter wählen, keinen Code schreiben.

**Der MCP-Server ist aber nicht der Engpass.** Er ist eine dünne Hülle um die REST-API, und
der API fehlen heute drei Dinge, ohne die kein Agent sinnvoll arbeiten kann:

| Lücke | Stand heute | Folge für Agenten |
|-------|-------------|-------------------|
| Aufbau von Schichten | Die Ingestion in `geoqb-api/app/services/ingestion.py` ruft Funktionen auf, die es in pyGeoQB nicht gibt. Jeder Layer endet mit Status `failed`. | Ein Agent kann Schichten definieren, aber nie Daten bekommen. |
| Abfragen | Es gibt keinen einzigen Abfrage-Endpunkt. Die API kennt nur Konten, Workspaces und Layer-Definitionen. | „Befragen“ ist nicht möglich. |
| Zugang für Maschinen | Anmeldung nur per E-Mail und Passwort mit 30-Minuten-Token. Das Modell `APIKey` existiert, wird aber nirgends verwendet. | Agenten bräuchten ein Benutzerpasswort. |

**Konsequenz:** Erst die API abfragbar machen, dann den MCP-Server darüberlegen. Der
MCP-Server enthält keine Fachlogik und keinen eigenen Zustand.

## 3. Begriffe

| Begriff | Bedeutung | Abbildung in der API |
|---------|-----------|----------------------|
| Schicht (Layer) | Eine Menge von Orten mit gleichem Thema in einem Gebiet, zum Beispiel alle Schulen im Umkreis von 15 km um Erfurt, abgebildet auf H3-Zellen. | `Layer` (vorhanden) |
| Stapel (Stack) | Die Schichten, die ein Agent für eine Fragestellung kombiniert. Alle liegen auf demselben H3-Raster. | `Workspace` (vorhanden) |
| Polarität | Ob eine Schicht den Wert eines Ortes erhöht (`positive`, etwa Parks) oder senkt (`negative`, etwa Industrie). Entspricht POS/NEG in pyGeoQB. | neues Feld am Layer |
| Gewicht | Wie stark eine Schicht in eine Bewertung eingeht. | neues Feld am Layer |

Ein Stapel wird auf den vorhandenen `Workspace` abgebildet. Es braucht keine neue Entität.

## 4. Architektur

```mermaid
flowchart LR
    A[Fachagent] -- MCP --> M[GeoQB MCP-Server]
    M -- REST + API-Key --> API[GeoQB API]
    API --> DB[(Postgres: Definitionen, Features, Zellen)]
    API -- Aufbau --> OSM[Overpass / Sophox]
    API -. Phase 4 .-> TG[(TigerGraph)]
```

- **MCP-Server:** eigenes Paket `geoqb-mcp/` auf Basis des Python-MCP-SDK. Er übersetzt
  Tool-Aufrufe in API-Aufrufe und kürzt Antworten auf eine für Agenten brauchbare Größe.
- **API:** bleibt die einzige Stelle mit Fachlogik, Kontingenten und Zugriffsrechten.
  Dashboard und Agenten sehen dieselben Daten.
- **Speicher in Phase 1:** Postgres. Features und Zell-Aggregate reichen für Zählen, Umkreis
  und Bewertung. TigerGraph kommt erst dazu, wenn Graph-Analysen (Cluster, ähnliche Orte)
  gebraucht werden.

## 5. Arbeitsablauf eines Agenten

1. **Erkunden:** Welche Themen und Tags gibt es? (`geoqb_search_tags`)
2. **Zusammenstellen:** Stapel für ein Gebiet anlegen, Schichten hinzufügen.
3. **Aufbauen:** Die API lädt die Daten im Hintergrund. Der Agent fragt den Status ab.
4. **Befragen:** Zellen, Umgebung eines Punktes, Bewertung, Vergleich.
5. **Aufräumen:** Stapel löschen oder für Menschen im Dashboard stehen lassen.

## 6. Werkzeuge des MCP-Servers (Version 1)

Bewusst wenige Werkzeuge mit strukturierten Parametern. Freie Abfragesprachen (GSQL, SPARQL,
Overpass QL) gibt es für Agenten in Version 1 nicht.

### Erkunden

| Werkzeug | Zweck | API |
|----------|-------|-----|
| `geoqb_search_tags(topic)` | Liefert passende OSM-Tags zu einem Thema, etwa „Gesundheit“ → `amenity=hospital`, `amenity=pharmacy`. Quelle ist ein gepflegter Katalog auf Basis der pyGeoQB-Profile (Environment, Leisure, Lifestyle, Services, Transport). | neu |

### Zusammenstellen und aufbauen

| Werkzeug | Zweck | API |
|----------|-------|-----|
| `geoqb_create_stack(name, center, radius_km, resolution)` | Legt einen Stapel für ein Gebiet an. Gebiet und Auflösung gelten für alle Schichten. | `POST /workspaces`, erweitert um Gebiet |
| `geoqb_add_layer(stack_id, name, tags, polarity, weight)` | Fügt eine Schicht hinzu und startet den Aufbau. | `POST /workspaces/{id}/layers`, vorhanden, Ingestion neu |
| `geoqb_get_stack(stack_id)` | Zeigt Schichten mit Status, Anzahl der Features und Fehlermeldung. Damit wartet der Agent auf den Aufbau. | `GET /workspaces/{id}/layers`, vorhanden |
| `geoqb_list_stacks()` | Zeigt die eigenen Stapel. | `GET /workspaces`, vorhanden |
| `geoqb_remove_layer`, `geoqb_delete_stack` | Entfernt eigene Schichten oder Stapel. | vorhanden |

### Befragen

| Werkzeug | Frage, die es beantwortet | API |
|----------|---------------------------|-----|
| `geoqb_describe_location(stack_id, lat, lon, ring)` | „Was liegt hier im Umkreis?“ Liefert je Schicht Anzahl und nächste Entfernung. | neu |
| `geoqb_score_locations(stack_id, locations, weights?)` | „Wie gut ist dieser Ort, wie schneiden diese Orte im Vergleich ab?“ Gewichtete Bewertung aus positiven und negativen Schichten, mit Aufschlüsselung je Schicht. | neu |
| `geoqb_top_cells(stack_id, limit, weights?)` | „Wo ist es am besten oder am schlechtesten?“ Liefert die bestbewerteten Zellen mit Koordinaten. | neu |
| `geoqb_layer_stats(stack_id, layer_id?)` | „Wie viel ist da und wie ist es verteilt?“ Anzahl Features, belegte Zellen, Abdeckung. | neu |

Jede Antwort enthält Datenquelle, Abrufzeitpunkt und den OSM-Lizenzhinweis, damit der Agent
seine Aussagen belegen kann.

## 7. Nötige Erweiterungen der API

1. **API-Keys:** Erzeugen, Widerrufen und Prüfen auf Basis des vorhandenen Modells `APIKey`.
   Ein Key gehört zu einem Benutzer und erbt dessen Kontingent.
2. **Ingestion:** Overpass-Abfrage aus Tags und Gebiet, H3-Indexierung, Ablage der Features
   und der Zähler je Zelle in Postgres. Bewusst ohne die schweren pyGeoQB-Abhängigkeiten.
3. **Gebiet am Workspace:** Mittelpunkt, Radius und Auflösung, damit alle Schichten eines
   Stapels deckungsgleich sind.
4. **Polarität und Gewicht am Layer.**
5. **Abfrage-Endpunkte:** die vier aus Abschnitt 6. Jeder Aufruf zählt gegen das vorhandene
   Abfrage-Kontingent (`check_query_quota` existiert bereits, wird aber nicht aufgerufen).
6. **Tag-Katalog:** statische, versionierte Liste, über einen Endpunkt lesbar.

## 8. Leitplanken

| Risiko | Maßnahme |
|--------|----------|
| Ein Agent fordert riesige Gebiete an. | Obergrenze für den Radius, Vorschlag 25 km. Ablehnung mit klarer Meldung. |
| Viele Agenten überlasten den öffentlichen Overpass-Dienst. | Zwischenspeicher je Tag und Gebiet, ein Abruf nach dem anderen, Wartezeit bei Drosselung. Für den Regelbetrieb eine eigene Overpass-Instanz einplanen. |
| Antworten sprengen den Kontext des Agenten. | Feste Obergrenzen und Blättern in allen Listen. Standardmäßig Aggregate, keine Rohdaten. |
| Ein Agent verändert fremde Daten. | Zugriff nur auf Stapel des eigenen Kontos, so wie die API es heute schon prüft. |
| Kosten und Endlosschleifen. | Vorhandene Kontingente für Layer und Abfragen gelten auch für API-Keys. |
| Agent wertet unvollständige Daten aus. | Abfragen auf Schichten, die noch aufgebaut werden, liefern einen eindeutigen Status statt leerer Ergebnisse. |
| Falsche Schlüsse aus lückenhaften OSM-Daten. | `geoqb_layer_stats` zeigt die Abdeckung. Die Werkzeugbeschreibung weist darauf hin. |

## 9. Umsetzung in Phasen

| Phase | Inhalt | Abnahme |
|-------|--------|---------|
| 0 | API startet, Dashboard baut. | Erledigt. |
| 1 | API abfragbar machen: Punkte 1 bis 6 aus Abschnitt 7. | Ein Stapel mit drei Schichten lässt sich per `curl` anlegen, aufbauen und bewerten. Das Dashboard zeigt echte Feature-Zahlen. |
| 2 | MCP-Server `geoqb-mcp/` mit den Werkzeugen aus Abschnitt 6, zunächst lokal über stdio. | Ein Agent beantwortet die Beispielfrage aus Abschnitt 1 ohne menschliche Hilfe. |
| 3 | Interne Demos mit zwei bis drei Fachagenten, etwa Standortanalyse Einzelhandel, Nachhaltigkeit und Stadtplanung, jeweils mit eigener Rollenbeschreibung. | Je Agent ein reproduzierbarer Durchlauf mit nachvollziehbaren Quellen. |
| 4 | TigerGraph als zweiter Speicher, darauf Cluster und „Orte wie dieser“, außerdem Einmischen weiterer Daten wie Bevölkerungsdichte. | Neue Werkzeuge `geoqb_find_similar` und `geoqb_clusters`. |

## 10. Offene Entscheidungen

1. **Speicher in Phase 1.** Empfehlung: Postgres, TigerGraph erst in Phase 4. Die Demos
   hängen dann nicht an einer TigerGraph-Instanz.
2. **Betrieb des MCP-Servers.** Empfehlung: zuerst lokal über stdio für die internen Demos.
   Ein gehosteter Server über HTTP folgt, sobald mehrere Teams ihn nutzen.
3. **Gebiet per Ortsname.** In Version 1 übergibt der Agent Koordinaten. Die Auflösung von
   Ortsnamen bräuchte einen Geocoding-Dienst und damit eine weitere externe Abhängigkeit.
4. **Geteilte Schichten.** Sollen Agenten Schichten anderer Agenten wiederverwenden dürfen?
   Version 1 teilt nur den Zwischenspeicher der Rohdaten, nicht die Stapel.
5. **Tag-Katalog.** Wer pflegt die Zuordnung von Themen zu Tags und der Polarität?
