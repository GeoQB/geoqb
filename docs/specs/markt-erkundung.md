# SPEC — Markt-Erkundung (Market Exploration): fact layers from ER1

**Status:** The ER1 connector is built — `source="er1"` layers pull an ER1 context's memory items
from onboarding.guide (aims-core) `GET /memory/{ctx_id}`, each fact keeping a `source_ref`. The
adapter maps the item fields by key. A live run confirmed the real shape — `location_lat`/
`location_lon` (often `0,0` = no location), `created_at`, `description`/`transcript`, a `tags`
list, and no relevance score — and the adapter now matches it; so most memories are non-geo and
their geo-relevance comes from the [Geo-Relevanz Extraktion](geo-relevanz.md) layer, not this
connector. Remaining: per-workspace ER1 credentials, caching, and the MCP tool.
**Where:** geoqb-api (model, a connector, the build task, create/query) + geoqb-mcp. Additive.
**Feature name:** *Markt-Erkundung* — exploring a market or area by pulling **geo-relevant,
scored, linked facts** onto the map so the user can focus on what matters now. ER1 is its first
data source; the connector pattern is reusable for further sources (LLM facts, photos).

**Why:** GeoQB asks ER1 for geo-relevant items and turns them into a **Markt-Erkundung fact
layer** — points carrying a relevance score, a coordinate, and a **link back to the real ER1
context**. This is the first concrete "fact connector" from the gap analysis, reuses the
time-per-fact spec, feeds the potential-overlay map with clickable, sourced facts, and is the
engine behind the field-rep "Markt-Erkundung" use case.

## 1. Goal
**Markt-Erkundung** is a new kind of layer whose features come from **ER1's API** instead of
OpenStreetMap: each fact is an ER1 item with `{lat, lon, relevance, title, link}` (and an optional time). The layer is built
and rebuilt like an OSM layer, scores and queries like any other layer, and every fact keeps a
`source_ref` back to its ER1 item.

## 2. Today (ground truth, from the code)
- A layer stores its query + area: `Layer.layer_type`, `Layer.tags` (OSM query), `Layer.bbox`,
  `weight`, `reach_m`, `max_count`, `value_tag`, and `extra_metadata` (provenance). (`app/models.py`.)
- `ingest_layer_task(layer_id, db)` (`app/services/ingestion.py:51`) is the single build path: it
  calls `overpass.fetch_osm_features(layer.tags, layer.bbox, db)`, deletes old `LayerFeature`s,
  writes one per item (`lat, lon, h3_index, value, tags, name, osm_type, osm_id`), then sets
  `extra_metadata = {source, license, fetched_at, from_cache, cell_count, h3_resolution}`.
- `create_layer` (`app/api/v1/layers.py:84`) rejects `layer_type="upload"` and validates `tags`
  as Overpass identifiers. There is **no** per-fact source/link field, and **only two** sources
  (OSM, upload).

## 3. Scope
**In:** a new `layer_type="er1"`; an ER1 connector; dispatch in `ingest_layer_task`; a layer-level
ER1 query config; per-fact `source` + `source_ref` (link); relevance → `value`; optional time
window + relevance threshold; surfacing the links in query answers; ER1 auth config; tests; docs;
MCP support.
**Out (future, noted):** a generic multi-connector framework (ER1 is the first, built to be
copyable for LLM/photo facts); per-workspace ER1 credentials; webhook/push updates from ER1
(v1 is pull-on-build/rebuild).

## 4. The ER1 contract (what GeoQB sends and expects)
GeoQB is the client; this is the shape it expects. If ER1's real API differs, a thin **adapter**
inside the connector maps ER1's response to this shape (one place to change).

**Request** `GET {ER1_API_URL}{path}` (path from config, default e.g. `/geo-items`), headers
`Authorization: Bearer {ER1_API_KEY}`:
- `bbox` = `lat_min,lon_min,lat_max,lon_max` — the layer's area (incl. the margin GeoQB already
  loads), so ER1 returns only items in view.
- `topic` / `query` — from the layer's ER1 config (which kind of items).
- `from`, `to` — optional ISO time window (ties to time-per-fact).
- `min_relevance` — optional threshold.
- `limit`, `cursor` — paging.

**Response** JSON:
```json
{
  "items": [
    {"id": "er1:12345", "lat": 50.98, "lon": 11.03, "relevance": 0.87,
     "title": "…", "url": "https://er1.example/item/12345",
     "observed_at": "2026-12-08T10:00:00Z", "attributes": {"…": "…"}}
  ],
  "next_cursor": null
}
```
GeoQB normalizes each item → a `LayerFeature`. `id` and `url` are required (the link to real
context); `relevance` defaults to 1.0 if absent; `observed_at` and `attributes` are optional.

## 5. Data model
- New nullable columns on `layer_features` (reusable for every future connector):
  - `source VARCHAR(32) NULL` — e.g. `"er1"` (or `"osm"`/`"upload"`/`"er1"`; NULL = legacy).
  - `source_ref VARCHAR(1024) NULL` — the link/URL (or id) back to the real context.
- New nullable column on `layers`:
  - `source_config JSON NULL` — the connector's query for non-OSM layers (ER1 `path`, `topic`,
    `min_relevance`, time defaults). Keeps `tags` meaning "OSM tags" only.
- Mapping ER1 item → `LayerFeature`: `osm_type="er1"`, `osm_id=item.id`, `name=item.title[:255]`,
  `lat/lon`, `value=item.relevance` (so relevance flows into stats / 2SFCA / Huff),
  `tags=item.attributes`, `observed_at=item.observed_at`, `source="er1"`, `source_ref=item.url`.
- Migration (no Alembic — "after a change to an existing table, use a fresh database"): fresh demo
  DB, or additive `ALTER TABLE … ADD COLUMN` (SQLite) for `source`, `source_ref`, `source_config`.

## 6. Build / refresh flow
- New connector `app/services/connectors/er1.py`: `fetch_er1_items(config, bbox, time_window) ->
  {items, provenance}` — builds the request, pages through `cursor`, applies `min_relevance`,
  normalizes via the adapter, returns items + provenance (`source="ER1"`, `er1_url`, `query`,
  `fetched_at`, `item_count`). httpx with a timeout; clear errors on 4xx/5xx/timeout.
- `ingest_layer_task` **dispatches by `layer.layer_type`**: `"er1"` → the ER1 connector,
  otherwise → Overpass (today's path). The rest (delete old features, write new, set status,
  `extra_metadata`) is shared; only the fetch and the per-feature mapping differ.
- ER1 layers are **buildable and rebuildable** like OSM layers (re-query ER1), unlike uploads.
- Caching: optionally cache ER1 responses per `(config, bbox, time_window)` with a TTL, mirroring
  the Overpass cache, so a rebuild right after is cheap. (Decide — Open Q 3.)

## 7. Querying & display
- The scoring/queries need no change: ER1 facts are `LayerFeature`s and flow through
  `describe`/`score`/`top-cells`/`stats` and the potential-grid like any layer.
- **Surface the link:** `describe` (its `nearest` items) and the layer-feature/preview responses
  include `name`, `source`, `source_ref`, so an agent or the map can open the ER1 item. The
  dashboard renders ER1 facts as clickable markers (open `source_ref` in a new tab).
- **Relevance:** stored as `value`; usable as a demand/weight in 2SFCA/Huff and shown in stats.
  A build-time `min_relevance` filters weak items. (Relevance-weighted *potential* in `top-cells`
  is a possible later enhancement — Open Q 4.)
- With the time-per-fact filter, "ER1 facts relevant at time X ± y" works out of the box.

## 8. Config & security
- `ER1_API_URL` and `ER1_API_KEY` as settings/env (the key is a **secret** — never stored in the
  layer config or returned in any response; redact it from logs, like the DEBUG SQL hiding).
- Request timeout + a cap on items per build (guardrail). Respect ER1 paging and any rate limit.
- v1: one global ER1 endpoint/key. Per-workspace ER1 credentials: future (Open Q 5).

## 9. Edge cases
- ER1 returns 0 items → an empty built layer (valid), status completed, `feature_count=0`.
- ER1 down / timeout / 401 → layer `failed` with a clear `error_message` (like a failed Overpass
  build); rebuild later.
- Item missing `lat/lon` → skipped with a count in provenance; missing `url` → skipped (the link
  is required); missing `relevance` → defaults to 1.0.
- Duplicate `id`s across pages → de-duplicated by `osm_id` (= item id).
- Huge result sets → the per-build cap + paging; log what was dropped.
- `source_ref` is shown as data, never as markup (escape in UI/agent output).

## 10. Testing
- A `fake_er1` fixture (like `fake_overpass`) returns fixed items; assert the built layer has the
  right features, `value==relevance`, `source=="er1"`, `source_ref==url`, `observed_at` set.
- Create with `layer_type="er1"` is accepted (and skips OSM-tag validation); build dispatches to
  the ER1 connector; rebuild re-queries.
- `min_relevance` filters; paging aggregates; a 401/timeout → `failed` with a message; the key is
  never echoed.
- `describe`/stats expose `source_ref`.
- Regression: OSM and upload layers are unchanged.

## 11. Rollout (each its own commit; one PR)
1. Model columns (`source`, `source_ref`, `source_config`) + migration note.
2. ER1 connector + adapter + config (`ER1_API_URL`, `ER1_API_KEY`).
3. `ingest_layer_task` dispatch + per-feature mapping; allow `layer_type="er1"` on create.
4. Surface `source`/`source_ref` in query/feature responses.
5. MCP: `geoqb_add_er1_layer` (topic, min_relevance, time) — or a `source` arg on add-layer.
6. Tests (mock ER1).
7. Docs: `API.md` (new fields + er1 layer), `CONCEPTS` (fact layers & links), `CHANGELOG`; a
   worked example building an ER1 fact layer in a stack.

## 12. Open questions (your call)
1. ER1's **real** request/response shape — do you have it, so I pin the adapter, or do we hold ER1
   to the contract in §4?
2. `source_ref` as a first-class column (recommended, reusable) vs. stashed in `tags` (no
   migration)?
3. Cache ER1 responses with a TTL (recommended), or always hit ER1 on build?
4. v1: relevance only as `value` (stats/2SFCA/Huff) — or also make `top-cells` potential
   relevance-weighted now?
5. One global ER1 endpoint/key for v1 (recommended), or per-workspace from the start?
6. Time: pass the stack's time-per-fact window to ER1 as `from`/`to` (recommended), and store ER1
   `observed_at` per fact?

## 13. Acceptance scenario
In a stack for an area, add a `layer_type="er1"` layer with a topic. GeoQB queries ER1 for that
area, builds a fact layer of scored points; `describe` near a point lists ER1 items with their
`source_ref` links; the facts combine with OSM layers in `top-cells`; on the map each ER1 fact is
clickable through to its real ER1 context.
