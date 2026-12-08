# SPEC — Data Market abstraction and source connectors (streaming I/O)

**Status:** Draft for review. No code until approved.
**Where:** geoqb-api (the build path, the layer model) + a new `connectors` package. Additive.
**Why:** generalize GeoQB's single hard-wired OpenStreetMap ingestion into a **Data Market** of
pluggable **source connectors**, and make **streaming** — send a query, read the results from a
**KafScale** topic — a first-class input/output channel. This realises the "Data Market" box of
the architecture overview (`architecture.md`) and makes
[Markt-Erkundung](markt-erkundung.md)'s ER1 path one connector among several.

## 1. Goal
One abstraction — the **Data Market** — behind which any number of **source connectors** produce a
common **GeoFact** stream. Two connectors now: **OSM** (Overpass, batch) and **KafScale** (a
Kafka-style topic, streaming). The build path consumes GeoFacts from whichever connector a layer
names, so adding a source is adding a connector, not changing the engine. **Streaming is the native
shape; batch is a finite stream.**

## 2. Today (ground truth)
- `ingest_layer_task(layer_id, db)` (`app/services/ingestion.py`) hard-wires
  `overpass.fetch_osm_features(layer.tags, layer.bbox, db)`, writes one `LayerFeature` per result,
  then sets provenance in `extra_metadata`. Only two sources exist: OSM and `upload`.
- A `LayerFeature` already carries what a GeoFact needs: `lat, lon, h3_index, value, tags, name,
  osm_type, osm_id`, plus `observed_at` and `entity_id` (from time-per-fact).

## 3. The GeoFact — the common currency
Every connector yields `GeoFact`s; the build maps each to a `LayerFeature`.
```
GeoFact = { lat, lon, tags?, value=1.0, name?, observed_at?, entity_id?, source_ref? }
```
(Matches `LayerFeature` plus the per-fact `source`/`source_ref` fields proposed in Markt-Erkundung.)

## 4. The connector interface (streaming-first)
```python
class SourceConnector(Protocol):
    source: str  # "osm", "kafscale", "er1", ...

    def validate(self, query: dict) -> None: ...          # reject a bad layer config early
    def stream_geofacts(
        self, query: dict, area: Area, window: TimeWindow | None
    ) -> Iterator[GeoFact]: ...                            # yields facts as they arrive
    def provenance(self) -> dict: ...                      # source, fetched_at, counts
```
Returns an **iterator**: OSM yields a finite batch, KafScale yields as messages arrive. The build
task iterates and writes features incrementally, so a slow or large stream shows progress and can
be bounded.

## 5. The Data Market registry
A registry `source -> connector`. A layer names its `source` and holds a `source_config` (the
connector's query). The build dispatches:
```python
connector = market[layer.source]
for fact in connector.stream_geofacts(layer.source_config, area, window):
    write LayerFeature(fact)
```
`ingest_layer_task` becomes this dispatch; today's Overpass code moves into the OSM connector.

## 6. Connector: OSM (batch, today's path generalized)
`source = "osm"`, `source_config = { tags }`. `stream_geofacts` calls the existing Overpass fetch
and yields each feature as a GeoFact. Finite; completes when drained. **No behaviour change** for
existing OSM layers.

## 7. Connector: KafScale (streaming) — the future channel
The pattern the user named: **send a query, read the results from a topic**, iterating as over the
OSM query.
- **Request:** produce a query message to a request topic (or call KafScale's API):
  `{ query_id, bbox, filter/tags, time }`.
- **Response:** consume GeoFacts from a result topic, keep those whose `query_id` matches, until an
  **end-of-stream marker** (`{ query_id, done: true }`) or a bound (max facts / timeout).
- **Message schema** (JSON v1; Avro + schema registry optional later): a GeoFact plus `query_id`;
  a terminal `{ query_id, done: true }`.
- **Two modes:**
  - **one-shot (drain):** send query, consume until `done` → the layer is **built** (fits today's
    lifecycle). **v1.**
  - **continuous (live):** stay subscribed; new GeoFacts keep arriving → a **living layer** (§9).
    The important future channel.

## 8. Streaming as an Input/Output layer
- **Input:** connectors consume GeoFacts from topics (above).
- **Output (sink):** GeoQB can also **produce** GeoFacts/results to a KafScale topic — emit a
  personal fact, or a computed score, for downstream systems. Symmetric producer, same GeoFact
  schema. *(v1 reads; the sink is designed here, built next.)*
- The interface is streaming-native; OSM's batch is the degenerate finite case.

## 9. Layer lifecycle: one-shot vs living layer (the key decision)
Today a layer goes `pending → processing → completed` — which fits a **one-shot** connector (drain
→ completed). A **continuous** KafScale layer never "completes": it is a **living layer** fed by a
background consumer. **v1: one-shot only** (completes like OSM). **v2: a `live` layer kind** with a
managed consumer, a "last message at" instead of `completed`, and a stop control. This is the main
architectural change the future channel needs, called out so v1 does not paint it into a corner.

## 10. Fit to the code
- `Layer` gains `source` (String, default `"osm"`) and `source_config` (JSON, nullable) — additive;
  existing rows read as OSM. (Migration note as in time-per-fact: fresh DB or `ALTER TABLE`.)
- `ingest_layer_task` → dispatch to `market[layer.source]`. Overpass code → `connectors/osm.py`.
  New `connectors/base.py` (Protocol + registry + GeoFact), `connectors/kafscale.py`.
- Dependency: a Kafka client (`confluent-kafka` or `aiokafka`), isolated to the KafScale connector.

## 11. Config & security
- KafScale broker (bootstrap servers, SASL/API key) as **environment secrets**; redacted from logs.
  A layer's `source_config` holds only the query/topic, **never** credentials.
- Bounds: max facts per build, a consume timeout, a stop control.

## 12. Testing
- A `fake` connector and an in-memory mock KafScale (a list-backed topic) so tests need **no
  broker**.
- OSM connector reproduces today's build (regression). KafScale one-shot: a request is produced,
  GeoFacts are drained until `done`, mapped to features; a timeout / max bounds it; the broker
  credentials are never echoed. Dispatch picks the right connector by `source`.

## 13. Rollout (one PR per step)
1. GeoFact + connector Protocol + registry (`connectors/base.py`); move OSM into
   `connectors/osm.py`; dispatch in `ingest_layer_task` — **no behaviour change**.
2. `Layer.source` + `source_config`; validate on create.
3. KafScale connector (one-shot) + config + tests.
4. Output sink (produce to a topic).
5. Living-layer lifecycle (continuous) — separate and larger.

## 14. Open questions (your call)
1. **Request transport:** a KafScale request **topic**, or its **API/REST**, to kick a query? And a
   per-query result topic, or one shared result topic keyed by `query_id`?
2. **Message format:** JSON for v1, or Avro + a schema registry from the start?
3. **v1 scope:** one-shot drain only (recommended), or continuous/live from the start?
4. **End-of-stream contract:** who emits `done`, and the timeout when it never comes?
5. **Output sink** in this SPEC or a follow-up (recommended follow-up)?
6. **Delivery guarantees:** KafScale at-least-once → dedup by a fact key; ordering needed?
