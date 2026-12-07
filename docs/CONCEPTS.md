# Concepts

The words GeoQB uses, what they mean and where they show up in the API, the MCP tools and the
dashboard. For the formulas behind the queries see [Methods](METHODS.md).

## Stack and workspace

A **stack** is a set of layers for one area that are meant to be read together: the layers an
analyst or an agent picks to answer one question, such as "where in Erfurt is it good for
families?".

The API calls a stack a **workspace**. Both words name the same object:

| Where | Word | Identifier |
|---|---|---|
| REST API | workspace | `workspace_id`, `/api/v1/workspaces/{workspace_id}` |
| Dashboard, MCP tools, agent instructions, demos | stack (German: Stapel) | `stack_id` (the same value); the dashboard's URLs say `/dashboard/workspaces/{id}` |

This documentation says **stack** for the idea and **workspace** when it refers to the API
object or endpoint.

A workspace can have an **area**: a center (`center_lat`, `center_lon`) and a radius
(`radius_km`, at most 25 km). Separately, it can have an H3 **resolution**. Layers added
without their own bounding box then all cover the same ground, and with a workspace
resolution they also share one grid, which is what makes them comparable. Data is loaded for
the square around the area, at least 2 km beyond the radius, so that places near the edge are
not undervalued ([Methods, section 1](METHODS.md#area-and-margin)). The MCP tool
`geoqb_create_stack` always creates a workspace with an area and a resolution; so does the
dashboard, where you pick center and radius on a map. Only through the REST API can a
workspace lack an area or a resolution.

The area and the resolution cannot be changed after the workspace is created.

### Example stack

Every account can set up a ready-made stack on request: "Learning places in Erfurt"
(`learning-places-erfurt`), a stack for 2 km around the old town of Erfurt with four layers from
the [catalog](#catalog) and the [profile](#profile) `lernreise`, for a team that looks for places
and people for a learning journey. Its definition says what each layer is for and which
questions the stack answers. Setting it up (`POST /api/v1/examples/learning-places-erfurt`, the
MCP tool `geoqb_set_up_example` or **Set up the example** in the dashboard) creates an ordinary
workspace with ordinary layers and a profile, which you can change or delete like any other.
Asking again returns the account's copy instead of making a second one and builds again its
layers whose build failed or stopped; it restores nothing you deleted or changed. After the copy
is deleted, the example can be set up again.

## Layer

A **layer** is one kind of place in the stack's area: all libraries, all bus stops, all
industrial areas. It has:

| Field | Meaning |
|---|---|
| `tags` | OpenStreetMap tags that select the objects, e.g. `{"amenity": "library"}`. An object matches if **any** tag matches. `"a\|b"` means either value, `"*"` any value. |
| `bbox` | `[lat_min, lon_min, lat_max, lon_max]`, latitude first (unlike GeoJSON). Optional when the workspace has an area. |
| `resolution` | H3 resolution of the layer's cells. In a workspace with a resolution, every layer has that resolution and cannot change it. |
| `polarity` | `positive` (being near is good) or `negative` (being near is bad). |
| `weight` | Importance in a score without profile, 0 to 100. |
| `reach_m` | Distance at which a feature stops counting, up to 10 000 m. Without it the query's reach applies. |
| `max_count` | How many of the nearest features count in a score, 1 to 5. |
| `value_tag` | OpenStreetMap tag whose number is the feature value, e.g. `capacity`. |
| `status` | `pending`, `processing`, `completed` or `failed` (with `error_message`). |
| `build_stopped` | In answers only: `true` for a layer that is `pending` or `processing` although the API process that was to build it has stopped. It is built only by a `reingest` ([API](API.md#errors)). |

There are two kinds:

- **OpenStreetMap layers** are built in the background after they are created: the API asks
  an Overpass server for the objects, assigns each to an H3 cell and stores them. This takes
  seconds to minutes. `POST .../layers/{id}/reingest` builds a layer again.
- **Uploaded layers** (`POST .../layers/upload`) are made from your own points, each with a
  position, an optional name and a value. They are `completed` at once and cannot be
  re-ingested. Use them for data OpenStreetMap does not have, above all demand: residents per
  block, pupils, customers. Like any layer, an uploaded layer counts in scores without a
  profile, with weight 1 by default; give a layer that only holds demand weight 0.

Only `completed` layers take part in queries. The others are listed under
`layers_not_ready` in every query answer.

Changing a layer's tags, bounding box, resolution or `value_tag` with `PATCH` does not rebuild
it: the layer keeps its old features, which count in queries as before, and gets
`metadata.needs_rebuild: true` until you call `reingest`. Uploaded layers cannot change these
four (upload the data again instead). Name, polarity, weight, reach and `max_count` take
effect at the next query.

`reingest` takes the layer out of every answer at once: it is `pending` until the build is
done. If the build fails, for example because no Overpass server answers, the layer is
`failed` and stays out of answers, listed under `layers_not_ready`, until a later rebuild
succeeds; its old features are not used meanwhile. A rebuild with the same tags and area
within 24 hours of the last fetch takes the cached answer and does not contact Overpass.

### Layer definitions in the library

The dashboard's layer library stores **layer definitions** (API: `/api/v1/layer-assets`): tags,
value tag and counting settings with a name, but without an area. A definition can be built in
any stack that has an area (every stack made with the dashboard or the MCP server has one),
which creates an ordinary layer there. A change to the tags, value tag, polarity, weight, reach
or `max_count` raises the definition's version; a new name, description or topic does not. In
the definition's `uses`, a layer whose settings differ from the definition has
`is_current: false`. Layers are brought up to date one by one with `apply`, never silently.
`POST /api/v1/layer-preview` shows what a set of tags would find around a stack, in the box a
build loads (the area and the margin), without building anything. The idea is described in
[`UI_CONCEPT.md`](UI_CONCEPT.md) (German).

## Feature and feature value

A **feature** is one object of a layer: a point with name, OpenStreetMap type and id, tags and
H3 cell. Ways and relations (a park, a road) are reduced to the center point Overpass reports.

Every feature has a **value**, a number used by the supply-and-demand and market-share models:

| Layer | Value |
|---|---|
| OpenStreetMap layer with `value_tag` | The number at the start of that tag, otherwise 1 |
| OpenStreetMap layer without `value_tag` | 1 |
| Uploaded layer | The value you uploaded (default 1) |

The value means capacity for a supply layer (beds, places), attractiveness for a store layer
(sales area, offer) and number of people for a demand layer. Uploaded layers can record what
the values count in `value_unit`, for example `residents`. The potential score does not use
values.

## H3 cells

GeoQB indexes every feature on the [H3](https://h3geo.org/) hexagonal grid. Cells are the
common key that makes layers comparable, and they are the places `top-cells` ranks.

| Resolution | Average edge | Average area | Corner to corner | Typical use |
|---:|---:|---:|---:|---|
| 7 | 1221 m | 5.16 km² | about 2.4 km | large regions |
| 8 | 461 m | 0.74 km² | about 920 m | regions, small towns |
| 9 (default) | 174 m | 0.11 km² | about 350 m | cities |
| 10 | 66 m | 0.015 km² | about 130 m | neighborhoods |

Values from the `h3` library (4.1) for the averages. Distances in GeoQB are measured between
points, with two exceptions that depend on the resolution: `top-cells` and
`compare-profiles` score the center of each cell, and `supply-demand` and `huff` place all
demand of a cell at its center. That moves demand by up to about 200 m at resolution 9,
530 m at 8 and 1.4 km at 7, enough to put a block that lies inside a 1 km catchment outside
it. Use resolution 9 or finer for `supply-demand` and `huff`.

The API accepts only the resolutions of the table above, 7 to 10, for workspaces, layers,
uploads and previews (422 otherwise, also through the MCP tool `geoqb_create_stack`); the
dashboard offers 8, 9 and 10. Finer grids are refused because each finer step makes every
search for nearby features scan about seven times as many cells, and a query blocks the API
while it runs ([API](API.md#queries-run-one-at-a-time)): in a test with two layers of 100
points in a 2 km stack, `top-cells` took 0.1 s at resolution 9, 6.4 s at 12 and 23 s at 13.
Coarser grids are refused because they leave small areas without cells: in a 6 km stack at
resolution 4 or 5 no cell center lies inside the area, so `top-cells` ranks nothing and
`supply-demand` finds no demand.

## Catalog

The **catalog** (`GET /api/v1/catalog/tags`, MCP tool `geoqb_search_tags`) holds ready-made
layer definitions, so that nobody needs to know OpenStreetMap's tagging scheme. Each entry has
an `id`, a `topic`, a `label`, the `tags` and suggested `polarity`, `reach_m`, `max_count` and,
where useful, `value_tag`. Search accepts English and German keywords (`library`,
`bibliothek`). Each word of a query counts as a whole word, also in the plural
(`Bibliotheken`, `Kindergärten`), or else as part of a compound (`Stadtbibliothek`,
`Industriegebiet`), so `Bushaltestelle Bibliothek` finds stops and libraries. A query that is
not a whole word also finds the names it is part of (`bibli`). In a compound, a keyword at
the end counts, or else a keyword of at least five letters at the start, so that `Parkplatz`
does not find parks. Compounds that start with a shorter keyword, such as `Buslinie` or
`Lärmschutz`, find nothing; search for `bus` or `lärm` instead. A query has at most 100
characters (422 otherwise).

To create a layer from an entry, pass its `tags`, `polarity`, `reach_m`, `max_count` and
`value_tag`, and use the `label` as `name`. The API also needs a `layer_type`; any short
string except `upload` works (the MCP server sends `agent`).

Topics and entries (from `geoqb-api/app/catalog.py`):

| Topic | Entries |
|---|---|
| learning | `libraries`, `higher_education`, `schools`, `adult_education`, `community_spaces`, `maker_and_coworking`, `museums_and_culture`, `childcare` |
| meeting | `cafes`, `accommodation` |
| transport | `public_transport`, `major_roads` (negative) |
| services | `healthcare`, `groceries`, `pharmacies`, `doctors`, `supermarkets` |
| environment | `parks` (parks and nature reserves; not `leisure=garden`, which mostly marks private gardens), `industry` (negative) |
| leisure | `playgrounds_and_sports`, `nightlife` |
| demand | `residential_buildings` (value: `building:levels`, a rough proxy for population) |

How to add an entry is described in [Development](DEVELOPMENT.md#add-a-catalog-entry).

## Profile

A **profile** is a named set of signed weights for the layers of one stack: what matters to one
group of people. The same layer can attract one profile and repel another; nightlife may be
`+4` for students and `-3` for families.

- Weights range from −10 to 10.
- A profile **replaces** all layer weights and polarities when it is used. Layers it does not
  list get weight 0 and drop out.
- Profiles belong to a workspace and are addressed by name:
  `PUT /api/v1/workspaces/{id}/profiles/{name}`.
- `score`, `top-cells` and `compare-profiles` accept a profile. Without one, each layer counts
  with its own weight and polarity.
- Profiles refer to layers by id. A layer that is removed and added again gets a new id and
  has weight 0 in every existing profile until you write the profile again with the new id;
  the answer's `weights` show the 0. The profile keeps the old id, which no longer counts.

## Queries

| Query | Question | Method |
|---|---|---|
| `describe` | What is around this point? | Counts and nearest features per layer |
| `score` | How good are these points? | Potential score |
| `top-cells` | Where is it best, or worst? | Potential score over the H3 cells that hold a feature, and their neighbors |
| `compare-profiles` | Where do two groups disagree? | Potential score with two profiles |
| `stats` | How much data is there? | Counts and coverage per layer |
| `supply-demand` | Is there enough supply, where is it short? | Two-step floating catchment area |
| `huff` | Who wins which share, what would a new site capture? | Huff model |

Queries count against the monthly query quota of the account; [API](API.md#quotas) says which
requests count.

## Provenance

Every query answer ends with a `provenance` block, so that results can be traced and
attributed:

```json
"provenance": {
  "source": "OpenStreetMap via Overpass API",
  "license": "Open Database License (ODbL), © OpenStreetMap contributors",
  "layers": [
    {
      "layer_id": "…",
      "name": "Libraries",
      "tags": {"amenity": "library"},
      "source": "OpenStreetMap via Overpass API",
      "license": "Open Database License (ODbL), © OpenStreetMap contributors",
      "fetched_at": "2026-12-07T12:01:05.123456",
      "needs_rebuild": false
    }
  ]
}
```

`fetched_at` is the time GeoQB received the answer from Overpass, in UTC without a time-zone
suffix. A layer built from the cache carries the time of that earlier answer, up to 24 hours
before the build. For uploaded layers `fetched_at` is the upload time, `source` is whatever
was given at upload (default `Uploaded data`) and `license` is empty. Whenever you show
results that rest on OpenStreetMap data, show the attribution "© OpenStreetMap contributors"
and the license (ODbL); see [openstreetmap.org/copyright](https://www.openstreetmap.org/copyright).

Until a changed layer is rebuilt, answers use its old features, but `name` and `tags` in
`provenance` already show the new definition, next to the `fetched_at` of the old data. Such
a layer has `"needs_rebuild": true` in `provenance`; `geoqb_get_stack` shows the same flag.
Say so when you cite it.

## Accounts, API keys and quotas

Everything belongs to a user account. A person logs in with e-mail and password and gets a
JSON Web Token; scripts and agents use an **API key** (`gqb_…`) that acts as that user. Each
account has a plan that limits the number of layers it has at a time and the number of
queries per calendar month (UTC). All new accounts are on the free plan; there is no way to
change the plan through the API. Details are in [API](API.md).
