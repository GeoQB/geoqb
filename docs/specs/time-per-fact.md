# SPEC — Time per fact (temporal foundation for the Lage-Radar)

**Status:** Draft for review. No code until approved.
**Where:** geoqb-api (model, upload, queries) + geoqb-mcp. **Additive — no breaking changes.**
**Why:** the smallest step that unlocks "facts relevant at time X (± y)" — the temporal core
behind the Lage-Radar, the photo-EXIF pinning experiment, and the fleet "current / at-time-t
position" experiment.

## 1. Goal
Give each fact (feature) an optional **observation time** and an optional **entity id**, and let
every spatial query filter the facts it considers to a **time window**. OSM facts stay timeless
and keep working unchanged.

## 2. Today (ground truth, from the code)
- `LayerFeature` (`app/models.py`): `id, layer_id, osm_type, osm_id, name, lat, lon, h3_index,
  value, tags` — **no time, no entity.**
- Uploaded facts: `POST /api/v1/workspaces/{id}/layers/upload` (`app/api/v1/layers.py:164`) turns
  `UploadFeature{lat, lon, value, name}` into `LayerFeature(osm_type="upload", …)` (line 240).
- Every query builds an in-memory `LayerIndex` per request in `query._prepare` (groups a layer's
  features into H3 cells); `describe`/`score`/`top-cells`/`stats` all run off those indexes. So
  filtering the features **once, at index build**, flows through the whole pipeline.

## 3. Scope
**In:** `observed_at` + `entity_id` on facts; accept them on upload; a time-window filter on
`describe`/`score`/`top-cells`/`stats`; a latest-position query; MCP support; tests; docs.
**Out (future, noted):** a server-side EXIF/photo upload endpoint; streaming/live push;
per-fact source/confidence as typed columns (use `tags` for now); a dashboard time slider;
alerting/geofencing.

## 4. Data model
Add two **nullable** columns to `layer_features`:
- `observed_at DATETIME NULL` — when the fact was observed / valid (UTC, like every timestamp
  here). `NULL` = timeless (OSM, or an upload without a time).
- `entity_id VARCHAR(64) NULL`, indexed — identifies the thing a fact is about across time (a
  vehicle, a drone, an asset), for trajectories / latest position.

Both nullable, so existing rows and OSM features are unaffected.

**Migration:** GeoQB has no Alembic ("after a change to an existing table, use a fresh database"
— `docs/DEVELOPMENT.md`). Document both paths:
- Fresh demo DB: `demo/start.sh stop && rm demo/.data/geoqb-demo.db && demo/start.sh`.
- Or additive and safe on SQLite, keeping data:
  ```sql
  ALTER TABLE layer_features ADD COLUMN observed_at DATETIME;
  ALTER TABLE layer_features ADD COLUMN entity_id VARCHAR(64);
  CREATE INDEX ix_layer_features_entity_id ON layer_features (entity_id);
  ```
New databases get the columns from `create_all` automatically.

## 5. Ingestion
- `UploadFeature` (`app/schemas.py`) gains optional `observed_at: datetime` and
  `entity_id: str` (`max_length=64`). `observed_at` normalized to UTC; `entity_id` trimmed.
- `upload_layer` (`app/api/v1/layers.py:240`) writes both onto each `LayerFeature`.
- The layer-feature response schema exposes `observed_at` and `entity_id`.
- **Photo / EXIF:** out of the API for v1. A tiny helper or agent step extracts
  `{lat, lon, timestamp}` from a photo's EXIF and POSTs an upload point with `observed_at`. A
  worked example goes in the docs. (Future: `POST …/layers/upload/photo` that extracts
  server-side.)
- **MCP:** `geoqb_upload_layer` (`geoqb-mcp/geoqb_mcp/server.py:583`) accepts `observed_at` and
  `entity_id` per point, so an agent can pin a timed fact.

## 6. Querying by time
Three optional params on `describe`, `score`, `top-cells`, `stats`:
- `at` — ISO-8601 timestamp. **Absent → no time filter (today's behavior, unchanged).**
- `window_s` — integer ≥ 0 seconds (default 0). The window is `[at − window_s, at + window_s]` —
  exactly the vision's "X ± y".
- `include_timeless` — bool (default **true**). With a filter active, also keep facts whose
  `observed_at` is `NULL` (OSM and untimed uploads). Set `false` for only facts timed in-window.

**Rule:** a fact counts iff `at` is absent, **or** `observed_at ∈ [at−w, at+w]`, **or**
(`observed_at IS NULL` and `include_timeless`). Applied in `query._prepare` when building each
`LayerIndex`, so scoring, describe, top-cells and stats all honour it automatically. A range form
`from`/`to` MAY be added as sugar; `at`+`window_s` is primary.

**Response:** echo the effective `{at, window_s, include_timeless}` and `facts_considered`, so the
answer is self-describing.

## 7. Latest position (fleet enabler)
New: `GET /api/v1/workspaces/{id}/query/positions`
- Params: `layer_id` (optional; else all upload layers), `at` (optional ISO ts).
- Returns, per `entity_id`, its most recent fact with `observed_at ≤ at` (or the latest overall
  when `at` is absent): `[{entity_id, lat, lon, observed_at, name, value, tags}]`.
- Answers "where is my fleet now / at time t". One query (quota-counted).

## 8. Potential / score with time (ties to the overlay map)
Because the filter is applied at index build, `top-cells` / `score` / the future `potential-grid`
compute the potential from the **in-window** facts with no extra work. "Potential at time X"
falls out for free, and the potential-overlay map (separate SPEC) gets a natural **time axis**
later — a slider just sets `at` / `window_s`.

## 9. Edge cases
- No facts in window → empty / zero result (valid, not an error).
- Future `observed_at` or future `at` → allowed (planning / forecast facts).
- Mixed timed + timeless in one layer → `include_timeless` controls the timeless ones.
- Several facts for one `entity_id` at the same `observed_at` → `positions` picks a stable one
  (max `id`) and may note the tie.
- OSM layers: `observed_at` always `NULL` → unaffected; kept in while `include_timeless`.
- Time zones: inputs normalized to UTC; naive timestamps treated as UTC (as the codebase does).
- Very large `window_s` / open ranges: cap `window_s` or bound `facts_considered` (see Open Q 4).

## 10. Testing
- Upload round-trips `observed_at` + `entity_id`; the response exposes them.
- Time filter: a layer with facts at t1, t2, t3 → `describe`/`top-cells` with `at=t2, window_s=…`
  includes exactly the right facts; `include_timeless` true/false toggles the NULL-time facts;
  **absent params == today's result (regression).**
- `positions`: 3 entities × several timestamps → each entity's latest ≤ `at`; respects
  `layer_id`.
- Scoring honours the window (potential changes as the window changes).
- Migration: the `ADD COLUMN` path keeps existing rows; a fresh DB works.
- MCP: upload with `observed_at`/`entity_id` (+ optional `geoqb_positions`).

## 11. Rollout (each its own commit; one PR)
1. Model columns + migration note.
2. Upload schema + endpoint + response fields.
3. Time filter in `query._prepare` + params on describe/score/top-cells/stats.
4. `positions` endpoint.
5. MCP upload fields (+ optional `geoqb_positions`).
6. Tests.
7. Docs: `API.md` (fields + params + positions), `CONCEPTS`/`METHODS` (time), a photo-EXIF
   example, `CHANGELOG`.

## 12. Acceptance scenarios (the Christmas experiments)
- **Photo pin:** extract `{lat, lon, timestamp}` from a photo's EXIF → POST an upload point with
  `observed_at` into a "sightings" layer → `describe`/`top-cells` with `at = that time ± y`
  shows it; outside the window it is gone.
- **Fleet:** POST position points with `entity_id` + `observed_at` over time →
  `GET …/query/positions?at=T` returns each vehicle's position as of T.

## 13. Open questions (your call)
1. `at` + `window_s` as the primary time API (recommended — matches "X ± y"); also add
   `from`/`to`?
2. `include_timeless` default **true** (recommended) — OSM facts stay visible unless excluded?
3. `positions`: skip facts without `entity_id`, or return them under a null / "unassigned" group?
4. A cap on `window_s` / range width and a `facts_considered` guard for huge windows?
5. Keep EXIF extraction out of the API for v1 (recommended — the API just accepts `observed_at`),
   or add `/upload/photo` now?
6. `observed_at` settable only at upload (recommended for v1 — re-upload to change), or via a
   light per-feature edit path too?
