# SPEC — Potential overlay map with per-layer toggles (stack viewer)

**Status:** Draft for review. No code until approved.
**Where:** geoqb-web stack viewer (`src/app/dashboard/workspaces/[id]`) + one new read-only API endpoint.

## 1. Goal

On the stack page, show the stack's attraction **potential** as a soft, translucent overlay on
the map, and let the user switch individual layers on and off to see how each layer shifts the
potential — live, without leaving the page or rebuilding anything.

## 2. Ground truth: how the score is computed

From `geoqb-api/app/services/potential.py` and `app/services/query.py` (do not re-derive —
match these exactly):

- **Layer potential** `p_k ∈ [0,1]` at a point: the nearest `max_count` features of layer *k*
  count, each half as much as the one before (ranks 1, ½, ¼, …), times a Gaussian
  `decay(distance, reach_m)` that is ~1 at the spot and 0 at `reach_m`; normalized by the sum
  of the rank weights. (`layer_potential`, `decay`.)
- **Cell score** `s ∈ [−1,1]` = `Σ_k w_k·p_k / Σ_k |w_k|`, over layers with `weight ≠ 0`; it is
  0 when all weights are 0 or nothing is in reach. (`potential.combine`.)
- **Cells worth scoring** = every H3 cell that holds a feature of any layer, plus its six
  neighbors (`h3.grid_disk(cell, 1)`), restricted to the workspace area, capped at
  `MAX_CANDIDATE_CELLS`. (`query.candidate_cells`.)

**Key consequence:** toggling a layer off is *exactly* dropping its `(w_k, p_k)` term from both
sums. So if the client holds, per cell, each layer's potential `p_k` and the layer weights
`w_k`, it can recompute every cell's score locally — identical to the server to 3 decimals —
with **no extra request per toggle.**

## 3. User experience

- A **"Potential map"** panel on the stack page (expandable, below the Layers list), reusing the
  existing Leaflet `MapView`.
- On open, **one** API call fetches the potential grid (all scorable cells + per-layer
  potentials + each layer's weight).
- The map draws the area circle (as today) plus a **translucent H3 hexagon overlay**, each cell
  coloured by its score, with a **legend** for the score→colour scale. Hovering or tapping a
  cell shows its score and the per-layer breakdown.
- A **layer selector** (one checkbox per layer, showing name + weight) enables/disables layers.
  Every toggle **instantly** recomputes and recolours the overlay client-side (no network).
  "All on" is the default and equals the stack's current score.
- A single headline figure in the legend: the **mean score** over the shown cells (updates with
  the toggles), as a plain-language answer to "what is the potential for this area?".

## 4. Data & API

### 4.1 New endpoint
`GET /api/v1/workspaces/{workspace_id}/query/potential-grid`

- **Auth / quota:** same as the other `/query/...` endpoints (X-API-Key or Bearer). Counts as
  **one** query (like `top-cells`). One call per map open; toggles are free.
- **Params:** `reach_m` (default 1000, ≤ 10000), `profile` (optional). No `limit` — it returns
  every scorable cell.
- **Response (compact):**
  ```json
  {
    "resolution": 8,
    "cells_evaluated": 412,
    "layers": [{"layer_id": "…", "name": "Pharmacies", "weight": 1.0}, "…"],
    "cells": [
      {
        "h3_index": "88…",
        "lat": 51.3100, "lon": 11.9300,
        "boundary": [[51.311, 11.931], "… 6–7 [lat,lon] points …"],
        "potentials": {"<layer_id>": 0.81, "<layer_id>": 0.0}
      }
    ]
  }
  ```
  - `potentials` holds `p_k` for **every built layer** (not only non-zero-weight ones), so the
    client can toggle any built layer. `layers[]` carries each layer's stored weight.
  - No per-cell `score` is strictly needed (the client computes it), but we MAY include the
    all-layers-on score for convenience/caching.
- **Implementation:** reuse `candidate_cells` + the per-layer potential loop in
  `score_location`, but compute `p_k` for **all built layers regardless of weight**, return the
  **full** cell list (no `[:limit]`), and emit a compact `potentials` map instead of the verbose
  `breakdown`. (`top_cells` stays unchanged.)
- **Guardrails:** `candidate_cells` already caps at `MAX_CANDIDATE_CELLS` and raises with a clear
  message; surface that as **422** ("area too large — use a smaller area or coarser resolution").

### 4.2 Why a new endpoint, not `top-cells`
`top-cells` caps at 50 cells and returns a verbose per-layer breakdown. The overlay needs *every*
cell and a *compact* per-layer potential map, and must include zero-weight built layers so they
can be toggled on. A dedicated read-only endpoint keeps `top-cells`'s contract intact.

### 4.3 Hexagon geometry — DECISION NEEDED
The client needs each cell's outline to draw a hexagon. Options:
- **(A) API returns `boundary` per cell** — the server already imports `h3` (`h3.cell_to_boundary`).
  No new frontend dependency; response grows by ~6 coordinate pairs per cell. **← recommended.**
- **(B) Add `h3-js` to geoqb-web** and compute boundaries from `h3_index` client-side. Smaller
  response, one new (small, canonical) dependency — but we just trimmed frontend packages.
- **(C) No hexagons:** draw each cell as a translucent `L.circleMarker` sized to the cell. No
  dependency, no boundaries; reads as a soft blob grid, slightly less precise.

Recommendation: **(A)** for v1 (lean frontend, crisp hexagons). Fall back to (B) only if the
response size becomes a problem.

## 5. Frontend design

- **Files**
  - `src/lib/api.ts`: add `getPotentialGrid(workspaceId, { reach_m?, profile? })` + types.
  - `src/components/map/PotentialMap.tsx` (new): owns the fetch, the layer-toggle state, the
    client-side score recompute, the colour scale/legend, and renders through `MapView`.
  - `src/components/MapView.tsx`: extend with an optional `overlay` prop — a list of
    `{ boundary | center, color, opacity, tooltip }` drawn as translucent polygons/circles in a
    **dedicated layer group** with hover tooltips. Existing behaviour (area circle, point badges)
    stays untouched.
  - `src/app/dashboard/workspaces/[id]/page.tsx`: mount `PotentialMap` in a "Potential map"
    section for built stacks.
- **Client recompute (matches `potential.combine`):**
  ```ts
  function cellScore(cell, enabledIds, weightById) {
    let num = 0, den = 0
    for (const id of enabledIds) {
      const w = weightById[id] ?? 0
      if (w === 0) continue
      const p = cell.potentials[id] ?? 0
      num += w * p; den += Math.abs(w)
    }
    return den === 0 ? 0 : num / den
  }
  ```
- **Colour scale**
  - All weights ≥ 0 → scores in `[0,1]` → **sequential** scale (viridis-like, echoing the hero /
    H3 look), `fillOpacity ≈ 0.55` for "soft".
  - Any weight < 0 → scores in `[−1,1]` → **diverging** scale (repel ↔ attract) centred at 0.
  - **Fixed domain** so colours stay comparable as layers toggle; the legend shows the scale.
    Cells scoring 0 (nothing in reach) render faint/empty.
- **Robustness:** escape all text (layer names) in tooltips; keyboard-focusable 44px toggles;
  overlay redraw is O(cells) and debounced; theme-aware (light/dark); no layout shift on toggle.

## 6. Edge cases
- **Unbuilt / failed layers:** excluded from the grid (score only built layers); shown greyed in
  the selector with "not built".
- **Empty stack / no features:** map shows the area with an empty-state note.
- **All layers off:** every score 0 → uniform/empty overlay + a hint.
- **Zero-weight built layers:** present in `potentials` so they can be toggled; but a layer whose
  stored weight is 0 contributes 0 even when "on" (see Open Question 2).
- **Large grids:** `MAX_CANDIDATE_CELLS` cap → 422 with guidance. A few hundred to low-thousands
  of polygons render fine.
- **Negative weights:** handled by the diverging scale and the `Σ|w|` normaliser.

## 7. Testing
- **API** (`tests/test_potential_grid.py`): `cells` length == `cells_evaluated`; every cell has a
  potential for each built layer; a sampled cell's client-formula score matches
  `score_location`; the cap raises 422; auth required (403); the query is quota-counted.
- **Client:** a unit test that `cellScore()` reproduces the server score for a fixture.
- **Dashboard:** `lint`, `type-check`, `build`; a Playwright smoke — panel renders, toggling a
  layer changes the overlay, a tooltip shows the breakdown.
- **Manual:** on the "Home-Area" stack (Adult education, Pharmacies, Schools), toggle each layer
  and confirm the overlay shifts; cross-check one cell against `top-cells` for the same weights.

## 8. Milestones (each its own commit; one PR)
1. API `/potential-grid` endpoint + tests.
2. `api.ts` client + types.
3. `MapView` overlay support.
4. `PotentialMap` component (fetch, toggles, recompute, colours, legend).
5. Mount on the stack page; dashboard checks + Playwright smoke.
6. Docs: a short "Potential map" note in `geoqb-web/README.md` and `docs/UI_CONCEPT.md`; CHANGELOG.

## 9. Open questions (your call before coding)
1. **Geometry:** hexagons via server `boundary` (A, recommended), hexagons via `h3-js` (B), or
   soft circles (C)?
2. **Zero-weight layers:** should the selector let a user *enable* a layer the stack currently
   weights 0? A weight-0 layer stays 0 even when on, so making it matter means also letting the
   user set a weight in the map — a bigger feature. v1 recommendation: selector toggles only
   non-zero-weight layers; zero-weight ones shown greyed as "not in the scoring".
3. **Placement:** expandable panel below Layers (recommended), a new tab, or replace the small
   corner map?
4. **Profiles:** v1 uses the stack's stored weights. Add a profile picker in the map later?
5. **Headline figure:** show the mean score of shown cells in the legend (recommended), or also
   a best/worst cell callout?
