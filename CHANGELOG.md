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
- **Documentation**: getting started, concepts, methods with references, API reference with
  a generated endpoint table, configuration reference, agents, architecture, deployment
  review, development guide, component READMEs, documentation index, this changelog, a
  contribution guide and a release checklist. Concept for agent-based operations (German).

### Changed

- README rewritten around the API, the MCP server and the demo; the pyGeoQB quick start moved
  to [`pyGeoQB/README.md`](pyGeoQB/README.md).
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md)
  rewritten to describe the current code and the real state of the deployment drafts.
- Example configuration files (`.env.example`, `geoqb-api/.env.example`,
  `geoqb-web/.env.local.example`) now list the settings the code reads.
- [`SECURITY.md`](SECURITY.md) describes the security properties of the API.
- API code formatted with black and checked with ruff.

### Fixed

- The API starts: reserved SQLAlchemy attribute renamed, doubled layer route prefix removed,
  validation errors serializable, SQLite supported for tests.
- The dashboard builds: missing API client and auth store added, type and lint errors fixed,
  lockfile and lint configuration added.
- Docker: a `COPY` outside the build context removed; `docker-compose.yml` uses the
  development image.

### Removed

- Internal business documents, duplicate READMEs, a checked-in virtual environment, editor
  and OS files and pitch material.
- Generated documents that described features GeoQB does not have (Stripe billing, SendGrid
  e-mail, Redis caching, learner journeys): `docs/MODULES.md`, `docs/DEPLOYMENT_GUIDE.md`,
  `docs/QUICKSTART.md`, `docs/LOCAL_DEVELOPMENT.md`, `docs/TEST_LOCALLY.md`,
  `docs/SAAS_README.md`, `docs/SAAS_IMPLEMENTATION_GUIDE.md` and `docs/manuals/`.

### Notes for upgrading

- There are no database migrations. Databases created before these changes must be recreated.

[Unreleased]: https://github.com/GeoQB/geoqb/compare/main...HEAD
