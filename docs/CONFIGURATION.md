# Configuration

Every setting of the API, the dashboard, the MCP server and the demo, with its default.

## API (`geoqb-api`)

The API reads its settings from environment variables and, if present, from a file `.env` in
the directory it is started from (normally `geoqb-api/`). Names are case-sensitive. List
values are JSON, for example `CORS_ORIGINS='["http://localhost:3000"]'`. The source of truth
is `geoqb-api/app/config.py`; [`geoqb-api/.env.example`](../geoqb-api/.env.example) is a
starting point.

An environment variable wins over the same name in `.env`. Environment variables that are not
settings are ignored, but every name in `.env` must be one of the API settings in this section,
in upper case. Any other name stops the API at startup with `Extra inputs are not permitted`,
for example `debug=true` in lower case, `GEOQB_API_KEY` (a setting of the MCP server, not of
the API), or `POSTGRES_PASSWORD` when the API is started in the repository root, where the
`.env` for `docker-compose.prod.yml` belongs ([Root `.env.example`](#root-envexample)).

The settings are read once when the application is imported. Restart the API after a change.

### Required

The API does not start without these.

| Setting | Used for |
|---|---|
| `SECRET_KEY` | Signing login tokens (JWT). Use a long random value, for example `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`. Changing it logs everybody out; API keys keep working. |
| `DATABASE_URL` | SQLAlchemy URL. `sqlite:///path/to/file.db` for local use, `postgresql://user:password@host:5432/geoqb` for a server. Tables are created at startup; see [Development](DEVELOPMENT.md#database-schema-and-migrations). |
| `REDIS_URL` | **Not used.** Required by the settings class only. Any value works, e.g. `redis://localhost:6379/0`. |
| `TIGERGRAPH_HOST`, `TIGERGRAPH_USERNAME`, `TIGERGRAPH_PASSWORD` | **Not used.** Required by the settings class only. Any value works. |

### Application

| Setting | Default | Effect |
|---|---|---|
| `APP_NAME` | `GeoQB API` | Title in `/openapi.json` and `/health` |
| `APP_VERSION` | `1.0.0` | Version in `/openapi.json`, `/health` and `/`. See [RELEASING](../RELEASING.md#where-versions-live). |
| `ENVIRONMENT` | `development` | Reported by `/health`; changes nothing else |
| `DEBUG` | `false` | `true` serves the interactive docs at `/docs` and `/redoc` and logs every SQL statement, without its parameter values; see [SECURITY](../SECURITY.md#security-properties-of-the-api). `/openapi.json` is served either way; `GET /` says which. |
| `API_V1_PREFIX` | `/api/v1` | Path prefix of all endpoints except `/health`, `/` and `/openapi.json`. The dashboard, the MCP server and the demo scripts use `/api/v1` literally, so leave it unchanged. |
| `ALGORITHM` | `HS256` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Lifetime of a login token |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | Browser origins allowed to call the API. Add the dashboard's origin when it runs elsewhere. |

### Database

| Setting | Default | Effect |
|---|---|---|
| `DATABASE_POOL_SIZE` | `5` | Connection pool size (ignored for SQLite) |
| `DATABASE_MAX_OVERFLOW` | `10` | Extra connections beyond the pool (ignored for SQLite) |

### OpenStreetMap data

| Setting | Default | Effect |
|---|---|---|
| `OVERPASS_URLS` | four public servers, see below | Overpass endpoints, tried in this order |
| `OVERPASS_TIMEOUT_SECONDS` | `90` | Timeout inside the Overpass query; the HTTP timeout is this plus 10 s |
| `OVERPASS_ATTEMPTS` | `3` | Rounds over the whole server list before a layer fails |
| `OVERPASS_RETRY_WAIT_SECONDS` | `10` | Pause between rounds |
| `OVERPASS_CACHE_TTL_HOURS` | `24` | How long an answer is reused for the same tags and area |
| `MAX_RADIUS_KM` | `25` | Largest workspace radius. Together with `AREA_BUFFER_KM` it also limits a layer's `bbox`, the spread of uploaded points and the area of a preview to 2 × (`MAX_RADIUS_KM` + `AREA_BUFFER_KM`) + 1 % per side, 54.5 km by default ([Methods](METHODS.md#area-and-margin)) |
| `AREA_BUFFER_KM` | `2` | Margin loaded beyond a workspace area ([Methods](METHODS.md#area-and-margin)) |

Default `OVERPASS_URLS`:

```json
[
  "https://overpass-api.de/api/interpreter",
  "https://overpass.kumi.systems/api/interpreter",
  "https://overpass.private.coffee/api/interpreter",
  "https://maps.mail.ru/osm/tools/overpass/api/interpreter"
]
```

The `learning-places-erfurt` example stack falls back to a bundled snapshot
(`geoqb-api/app/data/example_fixture.json`, rebuilt with `demo/build_example_fixture.py`) when
Overpass is unreachable or returns nothing, so its map fills offline; those layers are marked
`GeoQB bundled sample` in their provenance. Every other layer always fetches live.

These are public, shared servers with usage policies and no guarantee of service. Their
availability changes from day to day; [Getting started](GETTING_STARTED.md#when-layers-fail-overpass)
shows how to check which one answers. For anything beyond demos, run your own Overpass
instance and list only that.

### Quotas

| Setting | Default |
|---|---|
| `FREE_PLAN_LAYER_LIMIT` | `5` |
| `FREE_PLAN_QUERY_LIMIT` | `100` |
| `PROFESSIONAL_PLAN_LAYER_LIMIT` | `50` |
| `PROFESSIONAL_PLAN_QUERY_LIMIT` | `10000` |
| `BUSINESS_PLAN_LAYER_LIMIT` | `200` |
| `BUSINESS_PLAN_QUERY_LIMIT` | `100000` |

The layer limit counts the layers that exist now, across all workspaces of an account. The
query limit counts queries in the current calendar month (UTC). Enterprise accounts have no
limit. New accounts are always on the free plan, and no endpoint changes the plan, so in
practice only the two `FREE_PLAN_*` values matter; the demo raises them to 500 and 100 000.

### Settings without effect

These exist in `config.py` but no code reads them. They are leftovers of an earlier plan for a
hosted service. Setting them changes nothing.

| Setting | Default |
|---|---|
| `REDIS_URL` (required, see above), `REDIS_CACHE_TTL` | `3600` |
| `SENDGRID_API_KEY`, `FROM_EMAIL`, `SUPPORT_EMAIL` | empty, `noreply@geoqb.io`, `support@geoqb.io` |
| `TIGERGRAPH_HOST`, `TIGERGRAPH_USERNAME`, `TIGERGRAPH_PASSWORD` (required, see above), `TIGERGRAPH_GRAPHNAME` | `GeoQB` |
| `STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY`, `STRIPE_WEBHOOK_SECRET` | empty |
| `FRONTEND_URL` | `http://localhost:3000` |

## Dashboard (`geoqb-web`)

| Variable | Default | Effect |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Base URL of the API, as the browser sees it |
| `NEXT_PUBLIC_TILE_URL` | `https://tile.openstreetmap.org/{z}/{x}/{y}.png` | Map tile server for the maps in the stack and editor pages |
| `NEXT_PUBLIC_TILE_ATTRIBUTION` | `© OpenStreetMap contributors`, linked to openstreetmap.org/copyright | Attribution shown on the maps; set it whenever you change the tile server |

Next.js builds `NEXT_PUBLIC_*` values into the JavaScript bundle. For `npm run dev` it is read
at start; for `npm run build` it is fixed at build time and setting it on the running server
has no effect. Put it in `geoqb-web/.env.local` (see
[`.env.local.example`](../geoqb-web/.env.local.example)) or in the environment.

The API must allow the dashboard's origin in `CORS_ORIGINS`.

The default tile server is the OpenStreetMap Foundation's, meant for light use under its
[tile usage policy](https://operations.osmfoundation.org/policies/tiles/). For regular use by a
team, set another provider.

## MCP server (`geoqb-mcp`)

| Variable | Default | Effect |
|---|---|---|
| `GEOQB_API_URL` | `http://localhost:8000` | Base URL of the API, without `/api/v1` |
| `GEOQB_API_KEY` | none | API key (`gqb_…`). Without it every tool returns an error that says how to create one. |

Both are read once at start. `demo/start.sh` writes them into `.mcp.json` in the repository
root.

## Demo (`demo/start.sh`)

| Variable | Default | Effect |
|---|---|---|
| `GEOQB_DEMO_PORT` | `8000` | Port of the local API on `127.0.0.1`. Read by `demo/start.sh`, the scripts in `demo/mcp/` and `demo/analysis/run_demo.py` (unless it gets a URL as its first argument). |
| `GEOQB_API_URL` | `http://127.0.0.1:$GEOQB_DEMO_PORT` | API that the scripts in `demo/mcp/` use. It wins over `GEOQB_DEMO_PORT`. |
| `GEOQB_API_KEY` | the key in `demo/.data/api-key` | API key that the scripts in `demo/mcp/` use |

`demo/start.sh` sets `SECRET_KEY`, `DATABASE_URL` (SQLite in `demo/.data/`), the unused
required settings and generous free-plan quotas. It starts the API in `geoqb-api/`, so a
`geoqb-api/.env` applies to the demo as well, except for the values the script sets. Other API
settings pass through from the calling shell when the script starts the API, for example:

```bash
OVERPASS_URLS='["https://maps.mail.ru/osm/tools/overpass/api/interpreter"]' demo/start.sh
```

```bash
DEBUG=true demo/start.sh
```

The second makes `http://127.0.0.1:8000/docs` available (and writes every SQL statement,
without parameter values, to `demo/.data/api.log`). If the API is already running, stop it
first with `demo/start.sh stop`; settings only apply when the API starts. An API that is still
building layers finishes those builds first, with its old settings; `demo/start.sh stop` then
says so and exits with 1, and `demo/start.sh` does not start a second API until it has ended
([Getting started](GETTING_STARTED.md#8-stop-and-reset)).

`GEOQB_API_URL` and `GEOQB_API_KEY` have the same names as the MCP server's settings. If they
are still exported for another API, the scripts in `demo/mcp/` build their stacks there; unset
them to use the local demo.

A variable set in front of `demo/start.sh` only reaches that script. With another port, give
`GEOQB_DEMO_PORT` to the demo scripts as well, or export it once. Stop a running demo first
(`demo/start.sh stop`): the script runs one API on the demo database, and while one answers
on another port it says which and starts nothing.

```bash
GEOQB_DEMO_PORT=8001 demo/start.sh
GEOQB_DEMO_PORT=8001 geoqb-api/.venv/bin/python demo/analysis/run_demo.py > demo/analysis/report.md
```

`demo/analysis/run_demo.py` also takes the API's URL as its first argument, which wins over
the variable:

```bash
geoqb-api/.venv/bin/python demo/analysis/run_demo.py http://127.0.0.1:8001 > demo/analysis/report.md
```

## Root `.env.example`

[`.env.example`](../.env.example) in the repository root holds the two values the draft
`docker-compose.prod.yml` substitutes: `POSTGRES_PASSWORD` and `SECRET_KEY`. Docker Compose
reads `.env` from the directory of the compose file. `docker-compose.dev.yml` uses fixed local
values and reads nothing from it. Neither compose file has been run; see
[Deployment](DEPLOYMENT.md).
