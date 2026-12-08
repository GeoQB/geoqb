# API

The GeoQB REST API in `geoqb-api/`. This page covers authentication, quotas, errors and the
list of endpoints. For a walk through every query with real output see
[Getting started](GETTING_STARTED.md); for what the numbers mean see [Methods](METHODS.md).

## Schema and interactive docs

- `GET /openapi.json` returns the OpenAPI schema with every request field. It describes the
  response fields of accounts, workspaces, layers, profiles, API keys and the layer library,
  but not the answers of queries, of the catalog and of the layer preview: those are shown in
  [Getting started](GETTING_STARTED.md#4-query-the-stack) and explained in
  [Methods](METHODS.md). The schema is always served.
- `/docs` (Swagger UI) and `/redoc` are only served when the API runs with `DEBUG=true`. The
  demo (`demo/start.sh`) does not set it, so `/docs` returns 404 there unless you restart the
  demo API with `demo/start.sh stop && DEBUG=true demo/start.sh`
  ([Configuration](CONFIGURATION.md#demo-demostartsh)).
  You can also load `/openapi.json` into any OpenAPI viewer.
- All times in answers (`created_at`, `updated_at`, `expires_at`, `last_used_at`,
  `fetched_at` and others) are UTC, written without a time-zone suffix, for example
  `2026-12-07T11:54:30.448048`.
- `GET /` says where to look:

  ```json
  {"message":"Welcome to GeoQB API","version":"1.0.0","docs":"Interactive docs are off (DEBUG=false)","openapi":"/openapi.json"}
  ```

## Authentication

All endpoints except `/health`, `/`, `/openapi.json`, signup and login need credentials. There
are two kinds, and both act as the user who owns them.

### Login token (people, the dashboard)

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/auth/signup \
  -H 'Content-Type: application/json' \
  -d '{"email": "you@example.com", "password": "at-least-8-chars", "full_name": "Your Name"}'
```

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email": "you@example.com", "password": "at-least-8-chars"}'
```

```json
{"access_token": "eyJhbGciOiJIUzI1NiIs…", "token_type": "bearer"}
```

Send the token as `Authorization: Bearer <token>`. It expires after
`ACCESS_TOKEN_EXPIRE_MINUTES` (30 by default). There is no refresh token; log in again.
`POST /auth/logout` exists but does nothing on the server: the token stays valid until it
expires.

Signup creates an active account on the free plan right away. There is no e-mail
verification and no password reset. Passwords, e-mail addresses and accounts cannot be changed
or deleted through the API.

### API key (scripts, agents)

Create a key with a login token. The secret is shown once and stored only as a hash:

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/api-keys \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"name": "my-agent", "expires_in_days": 90}'
```

```json
{"id": "…", "name": "my-agent", "is_active": true, "last_used_at": null,
 "created_at": "…", "expires_at": "…", "key": "gqb_…"}
```

`expires_in_days` is optional (1 to 3650); without it the key does not expire. Send the key
either way:

```
X-API-Key: gqb_…
Authorization: Bearer gqb_…
```

A Bearer value that starts with `gqb_` is treated as an API key, anything else as a login
token. `GET /api-keys` lists keys without secrets; `DELETE /api-keys/{id}` deletes a key, and
it stops working at once. A key works while its `expires_at` is empty or in the future. The
list does not show whether a key still works: `is_active` is always `true`, and expired keys
stay in the list until you delete them.

An API key has the full rights of its user, including creating further keys and deleting
workspaces. Give each agent or script its own key so that you can revoke it alone.

## Ownership

Every workspace belongs to one user. A user only sees their own workspaces, layers, profiles
and query results; another user's workspace id answers 404. There is no sharing between
accounts.

## Quotas

Each account has a plan with two limits ([Configuration](CONFIGURATION.md#quotas)):

- **Layers**: the number of layers that exist across all workspaces of the account. Creating
  or uploading a layer beyond it answers 403. Deleting a layer frees a slot.
- **Queries**: every request to a `/query/...` endpoint that passes parameter validation and
  names one of your workspaces counts, also when it then fails with 404 (unknown profile or
  layer) or 422 (a demand layer without demand, more than 50 000 cells to rank). Requests
  rejected for invalid parameters, for an unknown workspace or because the quota is used up
  do not count. The count resets on the first day of each month (UTC). Beyond the limit,
  queries answer 403.

Listing, reading and changing workspaces, layers, profiles and library definitions does not
count, and neither does `POST /layer-preview`. Building a layer from a library definition
(`POST /layer-assets/{id}/layers`) counts as a new layer. Setting up an example
(`POST /examples/{id}`) creates its layers as new layers; it needs room for all of them and
otherwise answers 403 and creates nothing. There is no endpoint that reports current usage.

## Errors

Errors are JSON with a `detail` field. An unexpected server error other than a database error
answers 500 with the plain text `Internal Server Error`.

| Status | When | `detail` |
|---|---|---|
| 400 | Signup with an e-mail that exists | `"Email already registered"` |
| 401 | Wrong password, invalid or expired token, unknown or expired API key | `"Incorrect email or password"`, `"Could not validate credentials"` |
| 403 | No credentials at all | `"Not authenticated"` |
| 403 | Quota exceeded | `"Layer limit reached (5/5). …"`, `"Query limit reached (100/100 this month). …"`, `"The example needs 4 layers, but your plan allows 5 and 2 are in use. …"`, `"…, but your plan allows only 3, so it cannot be set up on this plan."` |
| 404 | Workspace, layer, profile, library definition, key or example not found, or not yours; a query names a layer that is not built yet | e.g. `"Workspace not found"`, `"Layer asset not found"`, `"The supply layer was not found or is not built yet"`, `"Example 'x' not found. Examples: learning-places-erfurt"` |
| 409 | An uploaded layer: `reingest`, or `PATCH` with tags, `bbox`, `resolution` or `value_tag` | `"Uploaded layers cannot be re-ingested. Upload the data again."`, `"Uploaded layers have no tags. Upload the data again."`, `"Uploaded layers cannot change bbox, resolution or value_tag. Upload the data again."` |
| 409 | `PATCH` of a layer with a resolution other than its workspace's | `"The workspace sets the resolution of all its layers to 9."` |
| 409 | Layer library: `from-layer` with an uploaded layer or with one that already belongs to a definition; `apply` to an uploaded layer or to a layer built from another definition | `"Uploaded layers have no definition that could be reused"`, `"This layer already belongs to an asset"`, `"Uploaded layers cannot take a definition"`, `"This layer belongs to another asset"` |
| 422 | Invalid input: field validation (for example a `resolution` outside 7 to 10, or `NaN` or `Infinity`, which JSON does not have but some JSON writers produce), tags with characters outside the allowed set or with `*` inside a value ([Methods](METHODS.md#query)), `layer_type` `upload`, an area that is too large (also a `bbox` changed with `PATCH`), no `bbox` for a workspace without an area, a stack with more than 50 000 cells to rank, a demand layer without demand | a message, or for field validation a list of `{type, loc, msg}`; the answer repeats neither the request nor the refused values |
| 500 | Database error | `"Database error occurred"` |
| 502 | `POST /layer-preview` when no Overpass server answers | the message naming each server, as for a failed layer |

The area limit is reported as, for example, `"The area is 60 km x 60 km. The limit is 54.5 km
in each direction: a 25 km radius plus the 2 km data margin."`

A layer that cannot be built is **not** an HTTP error: creating it answers 201, and the layer
later has `status: "failed"` and an `error_message` that names each Overpass server and what
went wrong.

A build runs in the API process and stops with it, for example after a crash or a `kill -9`.
A layer that is still `pending` or `processing` and was last changed before the running API
started waits for a build that no longer runs: every layer in an answer has `build_stopped`,
which is `true` for such a layer, and the layer stays as it is until `reingest` builds it. A
`PATCH` is a change too, so a stopped layer that you change no longer counts as stopped;
rebuild it with `reingest`. With several API processes, a process that started later than
another reports that one's running builds as stopped, and a rebuild through it builds those
layers a second time while the first build still runs.

## Responses of queries

Every query answer has the same frame:

| Field | Content |
|---|---|
| `workspace_id`, `workspace_name` | The stack |
| (query-specific fields) | Examples in [Getting started](GETTING_STARTED.md#4-query-the-stack), meaning in [Methods](METHODS.md) |
| `method` | For score, top-cells, compare-profiles, supply-demand and huff: a one-paragraph description of the method |
| `layers_not_ready` | Layers that are pending, processing or failed and were left out, each with `status` and `error_message`. A failed layer's `note` says that building failed and that the layer stays out until a rebuild succeeds; a pending or processing one says "Layer is not built yet". |
| `provenance` | Source, license, fetch time and `needs_rebuild` per layer ([Concepts](CONCEPTS.md#provenance)) |

## Queries run one at a time

The API computes queries in its own process, and while a query runs, that process answers
no other request, `/health` included; a large upload blocks it the same way. In a test on
the 6 km Erfurt demo stack, a `top-cells` query with `reach_m=10000` took 1.6 s, a `/health`
call sent during it waited 1.3 s, and two such queries sent together both answered after
3.0 s. Sending queries in parallel therefore does not make them faster. See
[Architecture](ARCHITECTURE.md#limits-that-follow-from-the-design).

## Example stacks

`GET /examples` lists ready-made stacks that any account can set up: for each, what it shows
(`summary`, `description`), its area, its `layers` (catalog entries with the `role` each plays),
its `profiles` (weights by catalog id) and its `questions`, each with the `query` (`stats`,
`top-cells`, `describe` or `score`) and the `arguments` that answer it. `workspace_id` is your
copy of the example, or `null`.

`POST /examples/{example_id}` sets an example up. It creates the workspace, its layers and its
profiles as `POST /workspaces`, `POST /workspaces/{id}/layers` and
`PUT /workspaces/{id}/profiles/{name}` do, so the layers build in the background and count
against the layer quota. The answer, 201, has `created: true`, the `example`, the `workspace`,
its `layers` (status `pending`) and its `profiles`. If anything fails during the set-up,
nothing of it is left. If you already have the example, nothing is created: the answer is 200
with `created: false` and your copy, and layers of it whose build failed or stopped
(`build_stopped`, see [Errors](#errors)) are built again. Layers you deleted and a profile you
changed or deleted are not restored. After you delete the stack, the next `POST` sets the
example up anew.

Two set-ups at the same moment, for example on two API processes, can both make a copy. The
one that finishes second then finds the older copy, removes its own and answers 200 with the
older one. Both can also fail with the layer limit, because each counts the other's new
layers; asking again works.

There is one example, `learning-places-erfurt`. [Getting started](GETTING_STARTED.md#2-start-from-the-example)
sets it up and asks its questions with curl.

## Endpoints

All paths below are relative to the API's base URL, for example `http://127.0.0.1:8000`.
`{workspace_id}` is the id of a workspace (an agent's `stack_id`).

The table is generated from the OpenAPI schema by
[`docs/scripts/api_endpoints.py`](scripts/api_endpoints.py); do not edit it by hand. Run
`geoqb-api/.venv/bin/python docs/scripts/api_endpoints.py --check` to see whether it is
current.

<!-- BEGIN ENDPOINTS -->
| Method | Path | Auth | What it does |
|---|---|---|---|
| `GET` | `/health` | no | Health check endpoint. |
| `GET` | `/` | no | Root endpoint. |
| `POST` | `/api/v1/auth/signup` | no | Create a new user account. |
| `POST` | `/api/v1/auth/login` | no | Authenticate user and return access token. |
| `GET` | `/api/v1/auth/me` | yes | Get current user information. |
| `POST` | `/api/v1/auth/logout` | yes | Logout current user. |
| `GET` | `/api/v1/workspaces` | yes | List all workspaces for the current user. |
| `POST` | `/api/v1/workspaces` | yes | Create a new workspace. |
| `GET` | `/api/v1/workspaces/{workspace_id}` | yes | Get workspace by ID. |
| `PATCH` | `/api/v1/workspaces/{workspace_id}` | yes | Update workspace details. |
| `DELETE` | `/api/v1/workspaces/{workspace_id}` | yes | Delete a workspace and all its layers. |
| `GET` | `/api/v1/workspaces/{workspace_id}/layers` | yes | List all layers in a workspace. |
| `POST` | `/api/v1/workspaces/{workspace_id}/layers` | yes | Create a new layer in a workspace. |
| `POST` | `/api/v1/workspaces/{workspace_id}/layers/upload` | yes | Create a layer from your own points instead of OpenStreetMap. |
| `GET` | `/api/v1/workspaces/{workspace_id}/layers/{layer_id}` | yes | Get layer details by ID. |
| `PATCH` | `/api/v1/workspaces/{workspace_id}/layers/{layer_id}` | yes | Update layer details. |
| `DELETE` | `/api/v1/workspaces/{workspace_id}/layers/{layer_id}` | yes | Delete a layer. |
| `POST` | `/api/v1/workspaces/{workspace_id}/layers/{layer_id}/reingest` | yes | Trigger re-ingestion of layer data. |
| `PUT` | `/api/v1/workspaces/{workspace_id}/profiles/{name}` | yes | Create or replace a profile: a named set of signed layer weights. |
| `DELETE` | `/api/v1/workspaces/{workspace_id}/profiles/{name}` | yes | Delete a profile. |
| `GET` | `/api/v1/workspaces/{workspace_id}/profiles` | yes | List the profiles of a workspace. |
| `POST` | `/api/v1/workspaces/{workspace_id}/query/describe` | yes | What is around a point? |
| `POST` | `/api/v1/workspaces/{workspace_id}/query/score` | yes | Score points between -1 and 1 and rank them. |
| `GET` | `/api/v1/workspaces/{workspace_id}/query/top-cells` | yes | Where is it best, or worst? |
| `GET` | `/api/v1/workspaces/{workspace_id}/query/potential-grid` | yes | Every scorable cell with each layer's potential, for a soft overlay map. |
| `GET` | `/api/v1/workspaces/{workspace_id}/query/compare-profiles` | yes | Where do two profiles disagree? |
| `POST` | `/api/v1/workspaces/{workspace_id}/query/supply-demand` | yes | Is there enough supply for the demand, and where is it short? |
| `POST` | `/api/v1/workspaces/{workspace_id}/query/huff` | yes | Who wins which share of the demand, and what would a new site capture? |
| `GET` | `/api/v1/workspaces/{workspace_id}/query/stats` | yes | How much data is there, and how is it spread? |
| `GET` | `/api/v1/workspaces/{workspace_id}/query/positions` | yes | The latest position of each entity, as of a time. |
| `GET` | `/api/v1/api-keys` | yes | List the current user's API keys, without secrets. |
| `POST` | `/api/v1/api-keys` | yes | Create an API key. |
| `DELETE` | `/api/v1/api-keys/{key_id}` | yes | Revoke an API key. It stops working immediately. |
| `GET` | `/api/v1/catalog/tags` | yes | Find ready-made layer definitions. |
| `POST` | `/api/v1/layer-preview` | yes | What would a layer with these tags contain? Nothing is built. |
| `GET` | `/api/v1/layer-assets` | yes | All layer definitions in the user's library, with the layers built from them. |
| `POST` | `/api/v1/layer-assets` | yes | Save a layer definition to the library. Nothing is loaded yet. |
| `POST` | `/api/v1/layer-assets/from-layer` | yes | Keep the definition of an existing layer as an asset, e.g. one an agent built and that turned out useful. The layer is recorded as a use of it. |
| `GET` | `/api/v1/layer-assets/{asset_id}` | yes | One layer definition and the layers built from it. |
| `PATCH` | `/api/v1/layer-assets/{asset_id}` | yes | Change a layer definition. |
| `DELETE` | `/api/v1/layer-assets/{asset_id}` | yes | Remove a definition from the library. Layers built from it stay. |
| `POST` | `/api/v1/layer-assets/{asset_id}/layers` | yes | Build a layer from an asset in a workspace. |
| `POST` | `/api/v1/layer-assets/{asset_id}/apply/{workspace_id}/{layer_id}` | yes | Bring a layer up to the asset's current definition. |
| `GET` | `/api/v1/examples` | yes | Ready-made example stacks that you can set up in your account. |
| `POST` | `/api/v1/examples/{example_id}` | yes | Set up an example in your account: a stack with its layers and profiles. |
<!-- END ENDPOINTS -->

## Query parameters at a glance

Defaults and limits as defined in `geoqb-api/app/schemas.py` and `app/api/v1/query.py`.

| Query | Parameters |
|---|---|
| `POST …/query/describe` | `lat`, `lon`, `radius_m` (1000, ≤ 10 000) |
| `POST …/query/score` | `locations` (1 to 50 of `{lat, lon, label}`), `reach_m` (1000, ≤ 10 000), `profile`, `weights` (`{layer_id: weight}`, each from −1 000 000 000 to 1 000 000 000) |
| `GET …/query/top-cells` | `limit` (10, ≤ 50), `order` (`best` or `worst`), `reach_m` (1000, ≤ 10 000), `profile`, `layer_id` |
| `GET …/query/potential-grid` | `reach_m` (1000, ≤ 10 000), `profile` |
| `GET …/query/compare-profiles` | `profile_a`, `profile_b` (both required), `limit` (5, ≤ 25), `reach_m` (1000, ≤ 10 000) |
| `GET …/query/stats` | none |
| `GET …/query/positions` | `layer_id`, `at` (ISO 8601; default the latest) |
| `POST …/query/supply-demand` | `supply_layer_id`, `demand_layer_id`, `catchment_m` (1500, ≤ 10 000), `decay` (`gaussian` or `step`), `limit` (10, ≤ 50) |
| `POST …/query/huff` | `store_layer_id`, `demand_layer_id`, `alpha` (1, 0 to 5), `beta` (2, 0 to 5), `max_distance_m` (5000, ≤ 10 000), `candidate` (`{lat, lon, attractiveness, label}`, `attractiveness` 1 by default, above 0 and ≤ 1 000 000 000), `locations` (≤ 20), `limit` (10, ≤ 50) |

`describe`, `score`, `top-cells` and `stats` also take an optional time filter: `at` (an ISO
8601 time), `window_s` (half-width in seconds, 0 by default) and `include_timeless` (true by
default). With `at` set, only facts whose `observed_at` lies in `[at − window_s, at + window_s]`
count, together with facts that have no `observed_at` while `include_timeless` is true; without
`at`, every fact counts. `GET …/query/positions` returns, for each `entity_id`, its most recent
fact at or before `at` (or the latest overall), for uploaded points that carry an `entity_id`.

Workspace fields (`POST /workspaces`): `name`, `description`, and for an area `center_lat`,
`center_lon` and `radius_km` (at most 25) together, `resolution`. Every `resolution` field of
the API accepts 7 to 10 (422 otherwise), because finer grids make queries much slower and
coarser ones leave small areas without cells ([Concepts](CONCEPTS.md#h3-cells)).

Layer fields (`POST …/layers`): `name`, `layer_type` (any short text except `upload`, which
marks uploaded layers), `tags`, `bbox` (`[lat_min, lon_min, lat_max, lon_max]`, latitude
first, unlike GeoJSON; optional with a workspace area), `resolution` (9; a workspace's
resolution replaces it), `polarity` (`positive`), `weight` (1, 0 to 100), `reach_m`,
`max_count` (3, 1 to 5), `value_tag`, `source` (the Data Market connector that builds the
layer: `osm` (default) or `er1`; an unknown one is refused, 422) and `source_config` (the
connector's query). For `source: "er1"` the layer needs no `tags`; `source_config` carries
`{ctx_id, range}`, the facts come from an ER1 context's memory items (the `ER1_API_URL` service),
and each keeps a `source_ref` link back to its item, surfaced in `describe`.

Upload fields (`POST …/layers/upload`): `name`, `features` (1 to 50 000 of
`{lat, lon, value, name}`, each with an optional `observed_at` (an ISO 8601 UTC time) and
`entity_id` (up to 64 characters), `value` 1 by default, 0 to 1 000 000 000), `value_unit`, `source`,
`resolution`, `polarity` (`positive`), `weight` (1), `reach_m`, `max_count`. The points may
span at most about 54 km in each direction. Without a profile, an uploaded layer counts in
`score` and `top-cells` with its own polarity and weight like any other layer; give a layer
that only holds demand `"weight": 0`.

Layer changes (`PATCH …/layers/{id}`): name, polarity, weight, `max_count` and `reach_m`
take effect at the next query; `reach_m` and `value_tag` can be cleared with `null`. Changing
tags, `bbox`, `resolution` or `value_tag` keeps the old features, which count in queries as
before, and sets `metadata.needs_rebuild` to `true` until `reingest` builds the layer again.
Tags and `bbox` are checked as on creation, the area limit included; sending the layer's
current `bbox` back is no change. A layer in a workspace with a resolution cannot change it,
and an uploaded layer cannot change tags, `bbox`, `resolution` or `value_tag` (409). Until
the rebuild, `provenance` already shows the new name and tags next to the fetch time of the
old data and marks the layer with `"needs_rebuild": true`. `reingest` takes the layer out of
every answer until its build is done, and a failed build keeps it out until a later one
succeeds ([Concepts](CONCEPTS.md#layer)).

Layer preview (`POST /layer-preview`): `tags`, and either `workspace_id` (a workspace with an
area) or `bbox` (latitude first, as above); optional `resolution`, `value_tag`,
`sample_size`, `max_points`. It sends the Overpass request inside the HTTP request, so the
first preview of a tag set can take as long as a build; it shares the cache with building. A
preview builds nothing. It stores the Overpass answer in the cache, as a build would, and a
usage event `layer_previewed` (user, workspace, tags), which counts against no quota.

Layer library (`/layer-assets`): what a definition is and when its version changes is
described in [Concepts](CONCEPTS.md#layer-definitions-in-the-library); the design is in
[`UI_CONCEPT.md`](UI_CONCEPT.md#6-änderungen-an-der-api) (German).

- `POST /layer-assets` and `PATCH /layer-assets/{id}`: `name`, `description`, `topic`, `tags`,
  `polarity`, `weight`, `reach_m`, `max_count`, `value_tag`, and on creation `catalog_id`.
  `PATCH` changes only the fields it is sent; `description`, `topic`, `reach_m` and
  `value_tag` can be cleared with `null`.
- `POST /layer-assets/from-layer`: `workspace_id`, `layer_id`, optional `name`,
  `description`, `topic`. Keeps the definition of an existing layer; uploaded layers have none
  (409).
- `POST /layer-assets/{id}/layers`: `workspace_id`, optional `name`. Needs a workspace with an
  area (422 otherwise) and counts as a new layer.
- `POST /layer-assets/{id}/apply/{workspace_id}/{layer_id}` gives the layer all settings of
  the definition and builds it again when its tags or `value_tag` differ or when it still
  waits for a rebuild (`metadata.needs_rebuild`). With `?rebuild=false` the layer keeps its
  data and only gets `metadata.needs_rebuild`; a later `apply` without it builds the layer.

Profile (`PUT …/profiles/{name}`): `weights` (`{layer_id: weight}`, −10 to 10, at least one),
`description`. Layer ids must belong to the workspace.
