# Changelog

All notable changes to GeoQB are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). There has been no release yet; what
gets a version number and which scheme applies is open (see [RELEASING](RELEASING.md)).

## [Unreleased]

Changes since the last state of `main` (merge of pull request #6).

### Added

- **Layers from OpenStreetMap.** The API fetches the objects matching a layer's tags from
  Overpass, places each on the H3 grid and stores it. Requests are cached for 24 hours,
  serialized and spread over several public Overpass servers with retries. Layer status and
  error messages show progress and failures.
- **Workspace areas.** A workspace ("stack") can define a center, a radius of up to 25 km and
  an H3 resolution shared by its layers. Data is loaded with a 2 km margin so that places near
  the edge are not undervalued.
- **Queries**: `describe`, `score`, `top-cells` and `stats`, and every answer carries the
  source, license and fetch time of its layers (`provenance`).
- **Potential score with profiles.** Gaussian distance decay up to a reach per layer, a cap
  on the features counted per layer (`max_count`), signed weights and polarity. Profiles are
  named weight sets per workspace; `compare-profiles` shows where two profiles disagree.
- **Supply and demand.** Features carry a value read from an OSM tag (`value_tag`) or
  uploaded. `supply-demand` computes a two-step floating catchment area (2SFCA); `huff`
  estimates market shares and what a candidate site would capture.
- **Uploaded layers** from your own points with values, for data OpenStreetMap does not have,
  such as residents.
- **API keys** for scripts and agents (`X-API-Key` or `Bearer gqb_…`), with optional expiry.
- **Tag catalog** with ready-made layer definitions in seven topics, searchable in English and
  German.
- **MCP server** (`geoqb-mcp/`) with 17 tools, so that AI agents can build and query stacks,
  and a role description for a learning-place analyst agent (German).
- **Demo** (`demo/`): `demo/start.sh` installs and starts the API on SQLite and connects an
  agent; `demo/analysis/run_demo.py` runs all three models for Erfurt, with a recorded report
  (German).
- **Layer library and layer editor** in the dashboard. A layer definition (tags and counting
  settings without an area) is kept in a per-user library and can be built in any stack;
  definitions are versioned, and layers built from an older version are marked out of date.
  The editor checks input as you type, draws the decay curve of the reach and previews what
  the tags find in a stack's area. Stacks are created by picking an area on a map (Leaflet
  with OpenStreetMap tiles, configurable with `NEXT_PUBLIC_TILE_URL`). New API endpoints
  `POST /api/v1/layer-preview` and `/api/v1/layer-assets…`, and two new tables,
  `layer_assets` and `layer_asset_uses`. Concept in `docs/UI_CONCEPT.md` (German).
- **Scripted MCP demos** (`demo/mcp/`, German): a walkthrough of the learning-place analysis
  for Erfurt through the MCP server and nine more scripts for other target groups, each with a
  recorded run.
- **Documentation**: getting started, concepts, methods with references, API reference with
  a generated endpoint table, configuration reference, agents, architecture, deployment
  review, development guide, component READMEs, documentation index, this changelog, a
  contribution guide and a release checklist. Concept for agent-based operations (German).
- **Docker demo.** `docker compose up -d --build` in the repository root builds and starts the
  API with the demo scripts and the MCP server (`demo/docker/Dockerfile`) and the dashboard;
  `compose.yaml` includes `demo/docker-compose.yml`, which defines the services; `docker exec geoqb-demo
  geoqb-demo …` runs the demos and connects an agent. Only Docker is needed.
- **README hero image** (`docs/images/hero.png`, source `docs/images/hero.svg`), drawn from
  real GeoQB output: four OpenStreetMap layers for central Erfurt and the potential score of
  the profile Lernreise on H3 resolution 9.

### Changed

- **Supply and demand and Huff leave out demand outside the workspace area.** Demand in the
  2 km data margin used to count and looked underserved, because the supply that serves it
  from farther out is not loaded. Facilities in the margin still count as supply. Results of
  `supply-demand` and `huff` for stacks with an area change; `demo/analysis/sample-report.md`
  was recorded again.
- `PATCH /workspaces/{id}/layers/{layer_id}` checks tags as on creation, can change or clear
  `value_tag` and clear `reach_m`, and sets `metadata.needs_rebuild` when tags, area,
  resolution or `value_tag` change.
- Catalog entry `parks` is now "Parks and nature reserves" (`leisure=park|nature_reserve`);
  `leisure=garden` mostly matched private and allotment gardens.
- User-facing texts match the code: `GET /` points to `/openapi.json` and says whether the
  interactive docs are on; the startup log no longer prints a `/docs` link when they are off;
  area-limit errors state the real limit (54.5 km including the data margin); quota errors no
  longer offer a plan upgrade that does not exist; layer texts no longer mention TigerGraph;
  the method texts of score and huff name the Gaussian cut-off and the 100 m minimum
  distance; catalog and MCP texts say that a layer needs a name; the top-cells tool describes
  which cells it scores.
- Dashboard landing page: no more claims of TigerGraph, graph queries, routing, customers or a
  free trial, no links to missing pages, license and OpenStreetMap attribution added. The
  billing page is marked as a design preview, and the settings page no longer hard-codes
  limits.

- README rewritten around the API, the MCP server and the demo; the pyGeoQB quick start moved
  to [`pyGeoQB/README.md`](pyGeoQB/README.md).
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md)
  rewritten to describe the current code and the real state of the deployment drafts.
- Example configuration files (`.env.example`, `geoqb-api/.env.example`,
  `geoqb-web/.env.local.example`) now list the settings the code reads.
- [`SECURITY.md`](SECURITY.md) describes the security properties of the API.
- Third-party data is credited: the README's "License and data" limits the ODbL to the
  OpenStreetMap-derived data, [`workspace/README.md`](workspace/README.md#sources-and-licenses)
  gives the source, license (CC BY 4.0), citation and changes of the population values, and
  pyGeoQB's README lists its [third-party files](pyGeoQB/README.md#third-party-files).
- API code formatted with black and checked with ruff.
- pyGeoQB: `tornado` raised from 5.0 to 6.6.1 in `pyGeoQB/requirements.txt` (security updates
  proposed by Dependabot); 6.6.1 needs Python 3.11 or later.
- `hiredis` raised from 2.2.3 to 2.3.2: 2.2.3 has no prebuilt wheel for Python 3.12 and
  needed a compiler.
- `python-multipart` raised from 0.0.6 to 0.0.31 and `python-dotenv` from 1.0.0 to 1.2.2
  (proposed by Dependabot). Both need Python 3.10 or later, so the API now needs Python 3.10
  to 3.12, and `geoqb-api/Dockerfile` and `geoqb-api/Dockerfile.dev` use Python 3.12
  instead of 3.9.
- `black` raised from 23.12.0 to 26.10.1 (proposed by Dependabot), and the API code
  reformatted with it; only blank lines and one pair of parentheses change.
- `geoqb-web/Dockerfile`: Node.js 22, two stages, build arguments for the API URL and the map
  tiles.
- Dashboard: Next.js 16.5.1 and React 19 instead of Next.js 14.0.4 and React 18, with
  framer-motion 11.18 and lucide-react 0.397 (React 19 support starts with framer-motion
  11.13.5 and lucide-react 0.397.0). `npm run lint` runs `eslint .` with ESLint 10 and the
  flat config `eslint.config.mjs`, using the core-web-vitals config of eslint-config-next as
  before; Next.js 16 removed `next lint`. That config now also enforces the React Compiler
  rules of eslint-plugin-react-hooks 7 (for example no synchronous setState in effects, no
  reading or writing refs during render), so code that passed lint before can fail now. This
  takes up the Dependabot pull requests #13 to #16 (Next.js, PostCSS, ESLint, glob,
  fast-xml-parser); `npm audit` reports no advisories for the dashboard.

### Fixed

- The API starts: reserved SQLAlchemy attribute renamed, doubled layer route prefix removed,
  validation errors serializable, SQLite supported for tests.
- pyGeoQB: the empty-argument test in `script/set_aliases.sh` and a typo in the version
  banner.
- The dashboard builds: missing API client and auth store added, type and lint errors fixed,
  lockfile and lint configuration added.
- Docker: a `COPY` outside the build context removed; `docker-compose.dev.yml` uses the
  development image.
- `demo/start.sh` no longer picks Python 3.9, on which the MCP server cannot be installed;
  the demo needs Python 3.10 to 3.12.
- The dashboard login page no longer links to a password reset page that does not exist; it
  says to ask the admin instead. The "remember me" box, which did nothing, is gone.
- CI: the backend lint job installs the `black` and `ruff` versions pinned in
  `requirements.txt` instead of the latest releases; CodeQL uses version 3 of its actions.
- CI: backend jobs run on Python 3.12 and the dashboard job on Node.js 22; GitHub's current
  runners no longer offer Python 3.9.
- CI: `ci.yml`, which tested and released the unpublished pyGeoQB with Poetry and could no
  longer run, is replaced by `docs.yml`. It checks the links and anchors in all Markdown files
  (new script `docs/scripts/check_links.py`) and the endpoint table in `docs/API.md`.
- CI: the build and deploy jobs of `backend-ci` and `frontend-ci` are switched off; they run
  only when the repository variable `GEOQB_DEPLOY` is `true`.

### Removed

- A screenshot of a local configuration file in `pyGeoQB/docs/images/`.
- Internal business documents, duplicate READMEs, a checked-in virtual environment, editor
  and OS files and pitch material.
- Generated documents that described features GeoQB does not have (Stripe billing, SendGrid
  e-mail, Redis caching, learner journeys): `docs/MODULES.md`, `docs/DEPLOYMENT_GUIDE.md`,
  `docs/QUICKSTART.md`, `docs/LOCAL_DEVELOPMENT.md`, `docs/TEST_LOCALLY.md`,
  `docs/SAAS_README.md`, `docs/SAAS_IMPLEMENTATION_GUIDE.md` and `docs/manuals/`.
- Dashboard packages that were never imported: `deck.gl`, `@deck.gl/geo-layers`,
  `@deck.gl/layers`, `mapbox-gl`, `react-map-gl`, `recharts` and `date-fns`, and the CSS
  rules for Mapbox GL. The maps use Leaflet.
- TigerGraph's GSQL reference card (`pyGeoQB/docs/tigergraph/Query Language Cheatsheet.pdf`),
  a TigerGraph document; pyGeoQB's README links to TigerGraph's GSQL reference instead.

### Security

- The release checklist in [RELEASING](RELEASING.md) includes a check for credentials in
  images, PDFs and archives, which secret scanners do not read.

### Notes for upgrading

- There are no database migrations. Databases created before the first changes on this list
  (layers from OpenStreetMap, workspace areas) must be recreated. The layer library adds only
  new tables, which are created at startup, so databases from after those changes keep
  working.
- The draft development stack with PostgreSQL and Redis moved from `docker-compose.yml` to
  `docker-compose.dev.yml`, so that `docker compose up` in the repository root starts the
  demo. The `Makefile`, `start.sh` and `start.bat` use the new name; call Compose yourself
  with `-f docker-compose.dev.yml`.
- The dashboard needs Node.js 22.13 or later (ESLint 10 needs 22.13 on Node.js 22; Node.js 20
  is past its end of life). CI, `geoqb-web/Dockerfile` and `geoqb-web/Dockerfile.dev`, used
  by the `frontend` service of `docker-compose.dev.yml`, now use Node.js 22 instead of 20 and 18.
  Run `npm ci` in `geoqb-web/` again after pulling.

[Unreleased]: https://github.com/GeoQB/geoqb/compare/main...HEAD
