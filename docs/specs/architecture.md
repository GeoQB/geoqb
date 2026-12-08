# GeoQB architecture — the Lage-Radar solution

**Status:** overview of the whole solution, with a checked "built / specified / open" map against
the code on `main`. Read the per-feature SPECs for detail:
[time-per-fact](time-per-fact.md), [Markt-Erkundung](markt-erkundung.md),
[potential-overlay-map](potential-overlay-map.md).

## The idea
A **situational map ("Lage-Radar")**: facts relevant to *you*, *now*, blended onto a map and
scored. Facts come from two directions — a **data market** (OpenStreetMap today, more providers
later) and your **own world** (observations, ideas, contacts via ER1) — land in one **fact-layer
stack**, and are **scored and tracked over time** so the map can answer "what matters here, at
time *X ± y*?".

## At a glance

```
            ER1 (your world)                         GeoQB Engine
   ┌──────────────────────────┐        ┌───────────────────────────────────────────────┐
   │ Beobachtungen             │        │  Geo-Relevanz Scoring and Tracking            │
   │ Ideen           ──► API ──┼──►     │  (potential score + time window / positions)  │
   │ Kontakte                  │        ├───────────────────┬───────────────────────────┤
   └──────────────────────────┘        │ Geo-Relevanz      │ Fact Layer Stack          │
                                        │ Extraktion   ───► │  • Fact Layers from       │ ◄── OSM
                                        │ (ER1 → facts)     │    Data Market  (OSM…)    │   Data
                                        │                   │  • Personal Fact Layer    │  Provider
                                        └───────────────────┴───────────────────────────┘
                                        │ Knowledge Agent · MCP Server · Data Manager   │
                                        │ (Skills)           (API)        Agent (Skills)│
                                        └───────────────────────────────────────────────┘
```

## Components, and where each one stands (checked against the code)

| Component | What it is | Status | In the code |
|---|---|---|---|
| **Fact Layer Stack** | A stack (workspace) of layers; each layer is facts (points) on an H3 grid | **Built** | `Workspace`, `Layer`, `LayerFeature` (`app/models.py`) |
| **Geo-Relevanz Scoring** | Gravity potential and ranking across all layers of a stack | **Built** | `load_stack`, `score_location`, `top_cells`, `potential_grid` (`app/services/query.py`), the overlay map |
| **…and Tracking** | Facts carry a time; queries filter to a window; latest position per entity | **Built** | `LayerFeature.observed_at`/`entity_id`, the time filter, `GET …/query/positions` |
| **Fact Layers from Data Market ← OSM** | Layers built from a data provider | **Partly built** | OSM via Overpass only (`OSM_SOURCE`); the layer library is a first "market", multi-provider is open |
| **Geo-Relevanz Extraktion → Personal Fact Layer** | Turn ER1 items (observations/ideas/contacts) into scored, linked geo-facts | **Specified, not built** | none yet; see [Markt-Erkundung](markt-erkundung.md) |
| **MCP Server** | Agent interface over the API | **Built** | `geoqb-mcp/` |
| **Knowledge / Data Manager Agent** | Agents with skills over GeoQB | **Open** | not built |

## Data flows
- **Market path:** a provider (OSM/Overpass today) → built into **Data-Market fact layers** in the
  stack. Rebuildable, cached, licensed/attributed in `provenance`.
- **Personal path:** ER1 (Beobachtungen/Ideen/Kontakte) → **Geo-Relevanz Extraktion** → **Personal
  fact layers**: each fact keeps a relevance score, a coordinate, a time, and a link back to its
  ER1 context (`source_ref`). *(Specified in Markt-Erkundung; the extraction step is under
  research — see below.)*
- **Scoring & tracking** reads the whole stack and answers `describe` / `top-cells` /
  `potential-grid` / `score` / `positions`, with an optional time window.

## Open decisions (before the left-hand path is "in line" with the design)
1. **A `personal` vs `market` origin on layers.** The model has no such field today (only
   `layer_type` = osm-tags or `upload`). A small additive `origin: personal | market` would make
   the two kinds of fact layers first-class, as the diagram draws them.
2. **Where Geo-Relevanz extraction happens.** The diagram puts it inside GeoQB; the Markt-Erkundung
   SPEC assumes ER1 returns `{lat, lon, relevance, url}` ready-made. If GeoQB extracts instead
   (geocode a contact, find a place in an observation, score an idea's relevance), it needs an
   **entity-extraction + OSM-tag↔own-tag mapping module** and a **verification gate** before a
   derived fact reaches the map. This is the subject of the deep research that accompanies this
   document.

## Roadmap
1. **time-per-fact** — temporal substrate. *(merged)*
2. **potential-overlay-map** — the scoring made visible. *(merged / in review)*
3. **Markt-Erkundung** — the first fact connector (ER1 → personal fact layer).
4. **Geo-Relevanz Extraktion** — entity extraction, OSM↔own-tag mapping, relevance (research first).
5. **Data Market** — more providers behind the market path.
6. **Agents** — Knowledge and Data Manager agents with skills.
