# GeoQB API

The REST API at the core of GeoQB. It builds layers from OpenStreetMap on an H3 grid, accepts
your own points as layers, and answers questions about places: what is around, how good a spot
is for a given profile, where supply falls short of demand and which share of demand competing
places win.

Status: preview. Used by the [MCP server](../geoqb-mcp/), the [dashboard](../geoqb-web/) and
the [demo](../demo/).

## Run it

You need Python 3.10 to 3.12; the pinned requirements do not build on 3.13. The quickest way
is the demo from the repository root, which installs and starts the API on SQLite and creates
a demo account:

```bash
demo/start.sh
```

To run it by hand:

```bash
cd geoqb-api
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env          # set SECRET_KEY and DATABASE_URL
.venv/bin/uvicorn app.main:app --reload
```

The API listens on `http://127.0.0.1:8000`. `GET /health` reports its status,
`GET /openapi.json` the full schema. The interactive docs at `/docs` are only served with
`DEBUG=true`.

## What it offers

| Area | Endpoints |
|---|---|
| Accounts | signup, login (JWT), API keys (`X-API-Key` or `Bearer gqb_…`) |
| Workspaces ("stacks") | create with an optional area (center, radius up to 25 km) and H3 resolution (7 to 10), list, read, rename, delete |
| Layers | build from OpenStreetMap tags in the background, upload your own points with values, rebuild, delete |
| Catalog | ready-made layer definitions in seven topics, searchable in English and German |
| Layer library | save layer definitions with a version, build them in any stack with an area, bring built layers up to date; preview what tags find in an area without building a layer |
| Examples | a ready-made stack, "Learning places in Erfurt", that any account sets up on request; asking again returns it and rebuilds its layers whose build failed or stopped |
| Queries | describe, score, top-cells, stats, profiles, compare-profiles, supply-demand (2SFCA), huff |

Every query answer carries the source, license and fetch time of each layer it used.

## Documentation

- [Getting started](../docs/GETTING_STARTED.md): the demo and every query with curl
- [API reference](../docs/API.md): authentication, quotas, errors, all endpoints
- [Methods](../docs/METHODS.md): how scores, 2SFCA and Huff are computed, and their limits
- [Concepts](../docs/CONCEPTS.md): stacks, layers, profiles, catalog, provenance
- [Configuration](../docs/CONFIGURATION.md): every setting with its default
- [Development](../docs/DEVELOPMENT.md): tests, lint, catalog entries, migrations

## Tests

```bash
.venv/bin/python -m pytest -q
.venv/bin/black --check .
.venv/bin/ruff check .
```

The tests never contact Overpass.

## Know before you use it

- Tables are created at startup; there are no migrations. A change to an existing table needs
  a fresh database; a new table does not.
- Layer building runs inside the API process, one Overpass request at a time. Run one process.
- Data comes from public Overpass servers, which are often slow or down. See
  [When layers fail](../docs/GETTING_STARTED.md#when-layers-fail-overpass).
- Several settings (Redis, TigerGraph, SendGrid, Stripe) are not used; four of them
  (`REDIS_URL`, `TIGERGRAPH_HOST`, `TIGERGRAPH_USERNAME`, `TIGERGRAPH_PASSWORD`) are required
  anyway. See [Configuration](../docs/CONFIGURATION.md#settings-without-effect).

OpenStreetMap data is © OpenStreetMap contributors and available under the
[Open Database License](https://www.openstreetmap.org/copyright).
