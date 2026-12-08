# Changelog

All notable changes to GeoQB are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). There has been no release yet; what
gets a version number and which scheme applies is open (see [RELEASING](RELEASING.md)).

## [Unreleased]

Changes since the merge of pull request #6 (commit 393955c), the state of `main` before
this work.

### Added

- **ER1 connector (Markt-Erkundung).** A layer with `source: "er1"` builds its facts from an ER1
  context's memory items (onboarding.guide / aims-core) via `GET /memory/{ctx_id}` — paged, with a
  `range` window and a Bearer key. aims-core exposes the coordinate as
  `location_lat`/`location_lon` (`0,0` means no location); each geo-located item becomes a fact
  carrying its `description` as the name, its `created_at` as `observed_at`, its tag list, and a
  `source_ref` back to the item. aims-core memories carry no relevance score, so the value
  defaults to 1. Items without a coordinate or outside the layer's area are skipped and counted,
  duplicate items (by id) are dropped, and a page cap bounds each build. The `ctx_id` must be a plain identifier.
  `source_config` holds `{ctx_id, range}`; the base URL is the `ER1_API_URL` setting and the
  key is the `ER1_API_KEY` setting, never stored on the layer or returned. `describe` carries
  `source_ref` for each nearest fact. OSM and uploaded layers are unchanged.
- **Data Market source on layers.** A layer carries a `source` — the connector that builds its
  facts — and an optional `source_config`. `osm` is the default source; it
  fetches from Overpass using the layer's `tags`, as before. `POST …/layers` accepts `source`,
  returns it with `source_config`, and refuses an unknown source (422). Ingestion dispatches to
  the named connector, so adding a provider later is adding a connector, not changing the build.
  OSM layers are unchanged.
- **Potential overlay.** `GET …/query/potential-grid` returns every scorable cell with its H3
  boundary and each built layer's potential there (0 to 1), plus each layer's weight. A client
  colours the cells by the score (the weighted mean of the potentials) and can switch a layer
  off by dropping its term, recomputing locally with no further request; the time filter limits
  the facts that count. It feeds the dashboard's soft potential overlay with per-layer toggles.
- **Time per fact.** Uploaded points may carry an `observed_at` time (UTC) and an `entity_id`.
  `describe`, `score`, `top-cells` and `stats` take an optional time filter — `at`, `window_s`
  (a window of `at ± window_s`) and `include_timeless` — so an answer can be limited to the
  facts observed around a moment; facts without a time stay in unless `include_timeless` is
  false. `GET …/query/positions` returns the most recent fact of each `entity_id` at or before
  a time, for fleet or asset positions. OpenStreetMap layers are timeless and unchanged.
- **Layers from OpenStreetMap.** The API fetches the objects matching a layer's tags from
  Overpass, places each on the H3 grid and stores it. Requests are cached for 24 hours,
  serialized and sent to several public Overpass servers in turn until one answers, with
  retries; two builds or previews of the same tags and area at the same time ask Overpass only
  once. Layer status and error messages show progress and failures. Tags are checked before
  they go into a query: keys and values hold letters, digits, `_`, `:` and `-`, and a value is
  `*` (any value) or plain values separated by `|`; anything else, such as `school*` or
  `school|`, is refused (422).
- **Workspace areas.** A workspace ("stack") can define a center, a radius of up to 25 km and
  an H3 resolution from 7 to 10 shared by its layers. Data is loaded for the square around the
  area, at least 2 km beyond the radius, so that places near the edge are not undervalued.
- **Queries**: `describe`, `score`, `top-cells` and `stats`. Every query answer carries the
  source, license (none for uploaded layers) and fetch time of the layers it used
  (`provenance`), where `needs_rebuild` marks a layer whose definition changed after its data
  was fetched. Layers that are not built are left out and listed under `layers_not_ready`; for
  a failed one the note says that it stays out until a rebuild succeeds. Searches for nearby
  features cover the whole requested distance in every direction.
- **Potential score with profiles.** Gaussian distance decay up to a reach per layer, a cap
  on the features counted per layer (`max_count`), signed weights and polarity. Profiles are
  named weight sets per workspace; `compare-profiles` shows where two profiles disagree. A
  score request can also set the weights of single layers, from −1 000 000 000 to
  1 000 000 000.
- **Supply and demand.** Features carry a value read from an OSM tag (`value_tag`) or
  uploaded. `supply-demand` computes a two-step floating catchment area (2SFCA); `huff`
  estimates market shares and what a candidate site would capture (attractiveness above 0, at
  most 1 000 000 000). Demand counts only inside the workspace area; facilities in the margin
  count as supply.
- **Uploaded layers** from your own points with values (0 to 1 000 000 000), for data
  OpenStreetMap does not have, such as residents.
- **API keys** for scripts and agents (`X-API-Key` or `Bearer gqb_…`), with optional expiry.
- **Tag catalog** with ready-made layer definitions in seven topics, searchable in English and
  German. The search looks at each word of a query: as a whole word, also in the plural
  (`Bibliotheken`, `Kindergärten`, `Supermärkte`), or else as part of a compound, where a
  keyword at the end counts, or else one of at least five letters at the start
  (`Stadtbibliothek`, `Industriegebiet`); so `Bushaltestelle Bibliothek` finds stops and
  libraries. `parking`, `Parkplatz`, `Sparkasse` and `Barrierefreiheit` find nothing
  unrelated, and compounds that start with a shorter keyword, such as `Buslinie` or
  `Lärmschutz`, find nothing. A query has at most 100 characters (422 otherwise). `parks`
  covers `leisure=park` and `leisure=nature_reserve`, with the keywords Parkanlage, Grünanlage
  and Grünfläche, but not `leisure=garden`, which mostly marks private and allotment gardens.
- **MCP server** (`geoqb-mcp/`) with 19 tools, so that AI agents can build and query stacks,
  and a role description for a learning-place analyst agent (German). `geoqb_upload_layer`
  takes `polarity`, `weight`, `reach_m` and `max_count` with the API's defaults, so that a
  demand layer can get weight 0 and stay out of scores. The instructions and tool descriptions
  say what agents need to read results right: the best possible score is below 1 when a layer
  repels (0.5 for +1 and −1), a demand layer counts in scores unless it gets weight 0, `ready`
  in `geoqb_get_stack` includes failed layers, a failed layer is removed before it is added
  again, objects count as one point, data is loaded in a margin around the area, and which
  ranges the API enforces. They also say which cells `geoqb_compare_profiles` scores (those of
  `geoqb_top_cells`), which run of the Huff model each part of a `geoqb_market_shares` answer
  describes, that `geoqb_supply_demand` lists up to `limit` cells and weights
  `demand_in_catchment` by distance, which resolutions `geoqb_create_stack` accepts (7 to 10;
  9 or finer for the demand models) and that `geoqb_upload_layer` suits up to a few hundred
  points; the API's endpoint descriptions say the same. `geoqb_get_stack` shows
  `needs_rebuild` per layer. Tests in `geoqb-mcp/tests` replace the API with a fake
  (`pip install -e '.[test]'`); the workflow `mcp-ci.yml` runs them. The code passes black and
  ruff in the versions pinned for the API.
- **Demo** (`demo/`): `demo/start.sh` installs and starts the API on SQLite and connects an
  agent (Python 3.10 to 3.12); `demo/analysis/run_demo.py` runs all three models for Erfurt,
  with a recorded report (German). The report explains contributions (weight × potential),
  lists each profile's weights, shows every weighted layer around the best cell with its count
  within 400 m and says when the OpenStreetMap data was fetched. The script calls the API on
  the port in `GEOQB_DEMO_PORT` or at a URL given as its first argument. It gives the
  residential-buildings layer, the proxy for demand, weight 0, also in an existing stack, so
  that it does not lead scores without a profile, and the report labels `demand_in_catchment`
  as demand weighted by distance. `demo/start.sh stop` waits up to 10 seconds; when the API is
  still finishing layer builds, it says so, names the process and exits with 1. `demo/start.sh`
  runs one API on the demo database: while that process runs it starts no second one, and when
  the process answers on another port, it names that port. It installs the API's packages
  again when `geoqb-api/requirements.txt` is newer than the last install, though only while no
  API runs, and the MCP server's when `geoqb-mcp/pyproject.toml` is newer, and says to restart
  a running agent when it writes a new key or API address to `.mcp.json`.
- **Layer library and layer editor** in the dashboard. A layer definition (tags and counting
  settings without an area) is kept in a per-user library and can be built in any stack;
  definitions are versioned. Library, editor and stack page tell a layer built from an older
  version ("out of date") from one that was changed in its stack ("differs from library") and
  ask before the definition replaces a layer's settings. "Build as is" on a catalog entry
  reuses a library copy only if its whole definition is unchanged. The editor checks input as
  you type, draws the decay curve of the reach, previews what the tags find around a stack,
  keeps a missing reach (a score then uses the reach of the query) and saves only the fields
  that changed; before a change to tags, size tag or counting settings, which raises the
  version, it says that layers already built stay as they are. Preview and statistics count
  over the whole loaded box (the area plus the margin) and say so. The editor loads a layer's
  statistics only on request, like the stack page, and says that each load counts as one
  query; a saved definition without changes is built as it is ("Build in …"). Stacks are
  created by picking an area on a map (Leaflet with OpenStreetMap tiles, configurable with
  `NEXT_PUBLIC_TILE_URL`) and a grid named by its use (8 regions and small towns, 9 cities,
  10 neighborhoods). New API endpoints `POST /api/v1/layer-preview` and
  `/api/v1/layer-assets…`, and two new tables, `layer_assets` and `layer_asset_uses`. `apply`
  also builds a layer that still waits for a rebuild, for example after an `apply` with
  `rebuild=false`. Concept in `docs/UI_CONCEPT.md` (German).
- **Scripted MCP demos** (`demo/mcp/`, German): a walkthrough of the learning-place analysis
  for Erfurt through the MCP server (`lernort_walkthrough.py`) and nine more scripted demos for
  other target groups in `zielgruppen.py`, each with a recorded run (`sample-run.md` and
  `runs/`). The nine take their layers from the tag catalog where it has them. Demos 07 and 08
  and the analysis report show how far candidates and cells lie from the center and flag those
  within 2 km of the edge, where the models leave out the demand beyond the area; 07 to 09
  list the edge effect among their limits. Demo 08 labels `demand_in_catchment` as demand
  weighted by distance. The German guides document the demo names and `--cleanup`.
- **Documentation**: getting started, concepts, methods with references, API reference with
  a generated endpoint table, configuration reference, agents, architecture, deployment
  review, development guide, component READMEs, documentation index, this changelog, a
  contribution guide and a release checklist, which includes a check for credentials in all
  files and in the history. Concept for agent-based operations (German).
  Methods and Concepts cover what changes conclusions: weight overrides, what `order=worst`
  lists, what the 2SFCA summary counts, the two runs in a Huff answer, the data margin, demand
  at cell centers and places that OpenStreetMap maps as several objects; API and Architecture
  say that a query blocks the API process. Getting started uploads its example residents with
  `"weight": 0`. The agent documents say that the default free plan (5 layers, 100 queries a
  month) is too small for an agent, that an API key can create and revoke keys, and how to set
  up the MCP server for another API, starting with signup.
- **Docker demo.** `docker compose up -d --build` in the repository root builds and starts the
  API with the demo scripts and the MCP server (`demo/docker/Dockerfile`) and the dashboard;
  `compose.yaml` includes `demo/docker-compose.yml`, which defines the services; `docker exec
  geoqb-demo geoqb-demo …` runs the demos and connects an agent. Only Docker is needed. The
  demos write their reports and transcripts to standard output; `zielgruppen --save` is
  refused in the container, where it cannot write.
- **README hero image** (`docs/images/hero.png`, source `docs/images/hero.svg`), drawn from
  real GeoQB output: four OpenStreetMap layers for central Erfurt and the potential score of
  the profile Lernreise on H3 resolution 9.
- **Example stack on request.** Every account can set up "Learning places in Erfurt"
  (`learning-places-erfurt`): the four layers and the profile lernreise of the README picture,
  for 2 km around the old town of Erfurt on H3 resolution 9, with a description, the role of
  each layer and four questions, each with the query and arguments that answer it.
  `GET /api/v1/examples` lists the examples and the account's copy;
  `POST /api/v1/examples/{example_id}` sets one up through the same code as creating a
  workspace, its layers and its profile by hand, so building, checks and quotas are the same.
  It needs room for all four layers and otherwise creates nothing, and an error during the
  set-up leaves nothing behind. Asking again returns the existing copy and builds again its
  layers whose build failed, or stopped because the API was stopped. Two set-ups at the same
  moment keep the older copy when the plan has room for both; otherwise one or both answer
  403, and asking again works. After the stack is deleted, the example is set up anew.
  Definitions in `geoqb-api/app/examples.py`. MCP tools `geoqb_list_examples` and
  `geoqb_set_up_example`; for a failed layer of the example, the instructions tell agents to
  call `geoqb_set_up_example` again instead of removing and adding the layer, which would drop
  its weight in the profile. In the dashboard, **Set up the example** is on the overview and the
  stacks page; the example's stack page explains the example and its layers, follows the build
  (a failed or stopped build at once, with **Try again**; a hint that the servers are slow when
  no layer has changed for 5 minutes) and, once a layer is built, shows its five best places on
  request (one query), numbered on the map. It says so when a layer of the copy was changed or
  deleted.
- **Stopped builds are shown.** Layer answers have `build_stopped`: `true` for a layer that is
  pending or processing although the API process that was to build it has stopped, after a
  crash, a kill or a restart. The dashboard marks such a layer "Build stopped" and offers
  **Rebuild** on every stack page and **Build again** in the editor; saving the layer in the
  editor builds it as well, since after a change the API can no longer tell. The MCP server's
  layer summaries carry it, and `geoqb_get_stack` does not wait for such layers.

### Changed

- **Demo login.** The demo account is now `demo@geoqb.io` / `demodemo` (was
  `demo@geoqb.local.example.com` / `geoqb-local-demo`). `demo/start.sh` and the Docker entrypoint
  run `demo/ensure_demo_user.py` on each start: it creates the account or, if it exists, updates
  its password to match — writing the bcrypt hash straight to the SQLite database, so changing the
  demo credentials never leaves a stale account that blocks a later login. `connect_agent.py` no
  longer fails if the account already exists.
- `PATCH /workspaces/{id}/layers/{layer_id}` checks new tags and a new `bbox` as on creation,
  the area limit of 54.5 km included (422), and sets `metadata.needs_rebuild` when tags, area,
  resolution or `value_tag` change; the layer keeps its features, which count as before, until
  it is rebuilt. A layer in a workspace with a resolution cannot change it, and an uploaded
  layer cannot change its tags, `bbox`, `resolution` or `value_tag` (409). `PATCH` also
  changes the new layer settings (`polarity`, `weight`, `reach_m`, `max_count`, `value_tag`);
  `null` clears `reach_m` and `value_tag`. Sending the layer's current `bbox` back is no
  change, also the zero-size box of an upload of one point.
- Layers accept H3 resolutions 7 to 10 instead of 0 to 15, and so do workspaces, uploads and
  previews (422 otherwise): finer grids slow every query down (23 s instead of 0.1 s for a
  small stack at resolution 13), coarser ones leave small areas without cells.
- Creating a layer with `layer_type` `upload` is refused (422); the value marks uploaded
  layers, which cannot be rebuilt. The `bbox` fields in the OpenAPI schema say that latitude
  comes first.
- Texts that existed on `main` now match the code: `GET /` points to `/openapi.json` and says
  whether the interactive docs are on; the startup log no longer prints a `/docs` link when
  they are off; quota errors no longer offer a plan upgrade that does not exist; layer texts
  no longer mention TigerGraph.
- Dashboard landing page: no more claims of TigerGraph, graph queries, routing, customers or a
  free trial, no links to missing pages, license and OpenStreetMap attribution added. It says
  that scores and analyses run through the API or an agent, while the browser builds and
  checks stacks. The overview no longer shows an invented $99 upgrade offer or a query counter
  that always showed 0, sign-up no longer hard-codes plan limits, and the remaining "spatial
  knowledge graphs" wording is gone. The overview writes the plan as a word ("Professional")
  and puts its three tiles side by side only from 1024 px, so that the name fits. The billing
  and settings pages are marked as design previews, with their buttons disabled; the billing
  page no longer answers questions about plan changes, payment and a free trial, no longer
  shows a sample card and invoices, and no longer lists a number of stacks per plan, which the
  API does not limit.
- README rewritten around the API, the MCP server and the demo; the pyGeoQB quick start moved
  to [`pyGeoQB/README.md`](pyGeoQB/README.md).
- `ARCHITECTURE.md` and `DEPLOYMENT.md` moved from the repository root to
  [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md)
  and rewritten to describe the current code and the real state of the deployment drafts.
- The tracked root `.env.local` became `.env.example`; it, `geoqb-api/.env.example` and
  `geoqb-web/.env.local.example` now list the settings the code reads.
- [`SECURITY.md`](SECURITY.md) describes the security properties of the API and the
  dashboard, what `DEBUG` logs and what the demo and the compose files expose.
- Third-party data is credited: the README's "License and data" limits the ODbL to the
  OpenStreetMap-derived data, [`workspace/README.md`](workspace/README.md#sources-and-licenses)
  gives the source, license (CC BY 4.0), citation and changes of the population values, and
  pyGeoQB's README lists its [third-party files](pyGeoQB/README.md#third-party-files).
- [`workspace/README.md`](workspace/README.md) describes the sample graph as the files hold
  it: there is one `fact` node, and the population values sit on 12 843 `observed_at` edges;
  every edge is listed twice; `attributes.res` on `located_on_h3_cell` is an unset default; a
  population value is the estimate at one source point in the cell, not the population of the
  cell; the files came from `examples/test_szenario_1d.py`, not from `gql extract`.
- pyGeoQB's README and QUICKSTART describe the code as it is: which CLI commands are not
  implemented (`gql rm` and `extract-all`, `gqblend init` and `clear`) and which commands and
  example scripts fail, and why; the four changes `requirements.txt` needs (scikit-learn,
  `h3<4`, `pandas<2`, click) and the Python version that should fit (3.11, untried); where the
  TigerGraph schema and queries are and that importing the GraphStudio export can overwrite a
  TigerGraph instance; the `env.sh` variables `GEOQB_TG_GRAPHNAME` and `GEOQB_WORKSPACE_TC`;
  that the population file must be downloaded by hand; that `gqws` and `gqblend` need the
  Confluent settings to start; and that importing `geoqb_profiles.py` turns off certificate
  checks. The claims of a Data Commons connector, of other graph databases and of SOLID
  support are gone. `pyGeoQB/geoanalysis/README.md` is a short status note.
- API code formatted with black and checked with ruff.
- pyGeoQB: `tornado` raised from 5.0 to 6.6.1 in `pyGeoQB/requirements.txt` (security updates
  proposed by Dependabot); 6.6.1 needs Python 3.11 or later.
- `hiredis` raised from 2.2.3 to 2.3.2: 2.2.3 has no prebuilt wheel for Python 3.12 and
  needed a compiler.
- `python-multipart` raised from 0.0.6 to 0.0.31 and `python-dotenv` from 1.0.0 to 1.2.2
  (proposed by Dependabot). Both need Python 3.10 or later, so the API now needs Python 3.10
  to 3.12, and `geoqb-api/Dockerfile` and `geoqb-api/Dockerfile.dev` use Python 3.12
  instead of 3.9.
- `jinja2` raised from 3.1.2 to 3.1.6, `python-jose` from 3.3.0 to 3.5.0 and `pytest` from
  7.4.3 to 9.0.3 (security updates proposed by Dependabot).
- `black` raised from 23.12.0 to 26.10.1 (proposed by Dependabot), and the API code
  reformatted with it; only blank lines and one pair of parentheses change.
- `geoqb-web/Dockerfile`: Node.js 22, two stages, build arguments for the API URL and the map
  tiles. The dashboard turns off Next.js image optimization, which it does not use, and leaves
  the image library `sharp` out of the standalone output (262 MB on Node.js 22 instead of
  331 MB with it).
- Dashboard: Next.js 16.5.1 and React 19 instead of Next.js 14.0.4 and React 18, with
  framer-motion 11.18 and lucide-react 0.397 (React 19 support starts with framer-motion
  11.13.5 and lucide-react 0.397.0) and `@tanstack/react-query` 5.52.1 or later, the first
  release that accepts React 19. `npm run lint` runs `eslint .` with ESLint 10 and the flat
  config `eslint.config.mjs`, using the core-web-vitals config of eslint-config-next as
  before; Next.js 16 removed `next lint`. That config now also enforces the React Compiler
  rules of eslint-plugin-react-hooks 7 (for example no synchronous setState in effects, no
  reading or writing refs during render), so code that passed lint before can fail now.
  `next.config.js` keeps `next dev` from writing an `AGENTS.md` for coding agents into
  `geoqb-web/` and turns off the Next.js upgrade reminders. This takes up the Dependabot pull
  requests #13 to #16 (Next.js, PostCSS, ESLint, glob, fast-xml-parser); `npm audit` reports
  no advisories for the dashboard.
- `docs/GETTING_STARTED.md`: the point 50.9777, 11.0292 is called Fischmarkt instead of
  Domplatz; it is the square in front of the town hall. A new section 2 sets up the example; the
  later sections are numbered one higher.

### Fixed

- The API starts: reserved SQLAlchemy attribute renamed, doubled layer route prefix removed,
  validation errors serializable, SQLite supported for tests.
- Requests with `NaN` or `Infinity`, which JSON does not have but Python's JSON reader accepts,
  are refused with 422 instead of failing with 500.
- A request that starts layer builds (adding or rebuilding a layer, building or updating one
  from the layer library, setting up the example) no longer keeps its connection busy until the
  builds are done. The middleware that adds the `X-Process-Time` header held every answer open
  until the request's background tasks had finished, so a browser that sent its next request
  over the same connection waited for them, and the stack page stopped following a build.
  Measured with a fake Overpass server that answers after 5 s: the request after adding a layer
  waited for the whole build (5.1 s) before, 0.01 s after.
- pyGeoQB: the empty-argument test in `script/set_aliases.sh` and a typo in the version
  banner; `script/bootstrap.sh` no longer clears the screen at the end, which hid a failed
  install; `getURL` in `tebiS3Store/uplaodReport.py` no longer appends a fixed query string to
  every link, which made the links unusable, and asks boto3 for a signed link instead.
- pyGeoQB: `describe()` of the population data, which `gqws ls` calls, no longer opens the
  downloaded file for writing, which emptied it. `gqws init` with `Yes!` still empties it
  ([pyGeoQB's README](pyGeoQB/README.md#how-to-use-the-cli)).
- The dashboard builds: missing API client and auth store added, type and lint errors fixed,
  lockfile and lint configuration added.
- Docker: a `COPY` outside the build context removed; `docker-compose.dev.yml` uses the
  development image. `geoqb-api/Dockerfile` builds an image that starts: it built its wheels
  with `pip wheel --no-deps`, which dropped the extras of `pydantic[email]`,
  `python-jose[cryptography]` and `uvicorn[standard]`, so the API stopped at startup with
  "email-validator is not installed". The runtime stage now installs `requirements.txt` from
  the builder's wheels only.
- The dashboard login page no longer links to a password reset page that does not exist; it
  says that there is no password reset, and that whoever runs the server can only replace a
  password directly in the database. The "remember me" box, which did nothing, is gone.
- Login and sign-up no longer crash on e-mail addresses the API rejects, and no longer call a
  blocked or missing API "wrong credentials": they show the API's message, and when the API
  does not answer, what to check (`CORS_ORIGINS`).
- The dashboard's settings page no longer reports "Settings saved successfully!" for profile
  and password changes that are never sent: it shows name, e-mail and plan, keeps the
  password, two-factor and notification forms disabled and says that there is no supported way
  yet to change a password or e-mail address or to delete an account.
- Sign-up no longer requires agreeing to Terms of Service and a Privacy Policy that do not
  exist, and the overview's "View Documentation" opens the documentation on GitHub instead of a
  missing `/docs` page.
- The dashboard no longer shows the previous user's stacks, layers and library entries after a
  logout and a login or sign-up as someone else in the same tab, and no longer renders
  dashboard pages before the login is confirmed. Logging out from the overview, and opening a
  dashboard page while logged out, no longer send requests without a token, which the API
  refused with 403.
- CI: the backend lint job installs the `black` and `ruff` versions pinned in
  `requirements.txt` instead of the latest releases; CodeQL uses version 3 of its actions.
- CI: backend jobs run on Python 3.12 and the dashboard job on Node.js 22; GitHub's current
  runners no longer offer Python 3.9.
- CI: `ci.yml`, which tested and released the unpublished pyGeoQB with Poetry and could no
  longer run, is replaced by `docs.yml`. It checks the links and anchors in all Markdown files
  (new script `docs/scripts/check_links.py`) and the endpoint table in `docs/API.md`, which
  `docs/scripts/api_endpoints.py` generates with the Auth column taken from the OpenAPI schema;
  a `.env` in the directory it runs from no longer stops it.
- CI: the build and deploy jobs of `backend-ci` and `frontend-ci` are switched off; they run
  only when the repository variable `GEOQB_DEPLOY` is `true`.

### Removed

- A screenshot of a local configuration file in `pyGeoQB/docs/images/`.
- Internal business documents, duplicate READMEs, a checked-in virtual environment, editor
  and OS files and pitch material.
- Generated documents that described features GeoQB does not have (Stripe billing, SendGrid
  e-mail, Redis caching, learner journeys), all in the repository root: `MODULES.md`,
  `DEPLOYMENT_GUIDE.md`, `QUICKSTART.md`, `LOCAL_DEVELOPMENT.md`, `TEST_LOCALLY.md`,
  `SAAS_README.md`, `SAAS_IMPLEMENTATION_GUIDE.md` and `MANUALS/`.
- Dashboard packages that were never imported: `deck.gl`, `@deck.gl/geo-layers`,
  `@deck.gl/layers`, `mapbox-gl`, `react-map-gl`, `recharts` and `date-fns`, and the CSS
  rules for Mapbox GL. The maps use Leaflet.
- TigerGraph's GSQL reference card (`pyGeoQB/docs/tigergraph/Query Language Cheatsheet.pdf`),
  a TigerGraph document; pyGeoQB's README links to TigerGraph's GSQL reference instead.
- Third-party files in pyGeoQB that nobody had recorded permission to share:
  `pyGeoQB/data/raw/German-Zip-Codes.csv`, a copy of a GitHub gist that names no license, and
  `pyGeoQB/docs/images/Places-like-this.png` and `Places-like-this-large.png`, an unused
  drawing marked "© semanpix.de".
- Third-party content inside the GraphStudio export
  `pyGeoQB/graph_studio_solution/export_952978104.tar.gz`: three TigerGraph source files
  (`ExprFunctions.hpp`, `ExprUtil.hpp`, `TokenBank.cpp`, marked "All rights reserved"), the
  sample graph `MyGraph` of airports and flight routes with its loading jobs, queries, saved
  explorations and six icons, and the `Airport` vertex and `flight_route` edge they used. The
  export now holds only GeoQB's own schema and queries for the `OSMLayers_Demo6`,
  `OSMLayers_Demo6a` and `OSMLayers_Demo6b` graphs (411 KB to 3 KB).
- Leftovers in pyGeoQB: `pyGeoQB/docs/TODO.md`, a to-do note from 2022; the CLI figures
  `pyGeoQB/img.png` and `pyGeoQB/docs/img.png`, which named commands that do not exist;
  `pyGeoQB/tempDUMP.tsv` and the placeholder tests in `pyGeoQB/test/`; and the path of a local
  folder stored in the layer definition spreadsheet in `pyGeoQB/docs/`.
- The `./pyGeoQB` mount of the API container in `docker-compose.dev.yml` and the commented
  pyGeoQB line in `geoqb-api/requirements.txt`; the API does not use pyGeoQB.

### Security

- `docker-compose.dev.yml` publishes PostgreSQL, Redis, the API and the dashboard on
  `127.0.0.1` only. Before, the database (password in the file), Redis (no password) and the
  API with `DEBUG` on were open on every network interface of the host.
- `geoqb-api/Dockerfile.dev` copies only `app/`, `tests/` and `pytest.ini`, so a local `.venv/`
  or a SQLite database with accounts and password hashes no longer ends up in the development
  image.
- The backend and frontend workflows and the new docs and MCP workflows give the repository
  token read access only (`permissions: contents: read`); before, backend and frontend had the
  repository's default permissions. CodeQL keeps `security-events: write`, which it needs to
  report its results.
- Validation errors (422) list only `type`, `loc` and `msg` for each error. They no longer
  repeat the request body and the refused values, so a refused password is no longer sent
  back in plain text.
- With `DEBUG=true` the API logs SQL statements without their parameter values. E-mail
  addresses, password hashes and uploaded points no longer end up in the log or in database
  error messages, such as a failed layer's `error_message`.
- `docker-compose.prod.yml` stops unless `SECRET_KEY` and `POSTGRES_PASSWORD` are set; before,
  it fell back to the public placeholders "generate-a-secure-key-here" and
  "change-this-password".
- Git ignores SQLite databases (`*.db`, `*.db-journal`) and the dumps of `make backup-db` in
  `backups/`, which hold accounts with password and API-key hashes. It also ignores `.env`
  files of every name (`.env`, `.env.*`, `*.env`) except the `*.example` templates, and
  `k8s/secrets.yaml`.
- `demo/start.sh` makes `demo/.data/` (database, log, API key) readable only by its owner.
- pyGeoQB: `initTG` no longer prints the TigerGraph API token it requests.

### Notes for upgrading

- There are no database migrations. Recreate every database that was created before the
  supply-and-demand models (commit e0316ff, which added columns to the tables `layers` and
  `layer_features`); this includes every database from `main` before this work. Databases
  created by `demo/start.sh` are newer. The layer library only adds tables, which are created
  at startup, so databases from after that change keep working.
- The Data Market source (see Added) adds the columns `source` and `source_config` to the table
  `layers`; as there are no migrations, recreate any database created before it.
- The ER1 connector adds the column `source_ref` to the table `layer_features`; as there are no
  migrations, recreate any database created before it.
- The API's pinned packages changed (see Changed). `demo/start.sh` installs the API's packages
  again when `geoqb-api/requirements.txt` is newer than its last install, though only while no
  API runs, and the MCP server's when `geoqb-mcp/pyproject.toml` is newer; virtual
  environments made by an older `demo/start.sh` are updated on its first start. Without the
  script, run `geoqb-api/.venv/bin/pip install -r geoqb-api/requirements.txt` and
  `geoqb-mcp/.venv/bin/pip install -e geoqb-mcp`.
- The API accepts H3 resolutions 7 to 10 only. Workspaces and layers stored with another
  resolution keep working, but requests that set one are refused (422).
- `docker-compose.prod.yml` needs `SECRET_KEY` and `POSTGRES_PASSWORD` in the environment or in
  the `.env` next to it ([Configuration](docs/CONFIGURATION.md#root-envexample)).
- The draft development stack with PostgreSQL and Redis moved from `docker-compose.yml` to
  `docker-compose.dev.yml`, so that `docker compose up` in the repository root starts the
  demo. The `Makefile`, `start.sh` and `start.bat` use the new name; call Compose yourself
  with `-f docker-compose.dev.yml`.
- The dashboard needs Node.js 22.13 or later (ESLint 10 needs 22.13 on Node.js 22; Node.js 20
  is past its end of life). CI, `geoqb-web/Dockerfile` and `geoqb-web/Dockerfile.dev`, used
  by the `frontend` service of `docker-compose.dev.yml`, now use Node.js 22 instead of 20 and 18.
  Run `npm ci` in `geoqb-web/` again after pulling.
- The example needs no database change: the account's copy is found through a usage event
  (`example_created`). Existing databases, the demo's Docker volume included, keep working.

[Unreleased]: https://github.com/GeoQB/geoqb/compare/393955c...HEAD
