# Getting started

Run GeoQB on your machine, build a first stack and query it with curl, with an agent and in the
dashboard. Everything here was run as written; outputs are real and shortened with `…`.

You need Linux or macOS, Python 3.10 to 3.12 (the API's pinned dependencies do not build on
3.13, and the MCP server needs 3.10 or later), `curl`, and internet access to an Overpass
server. Node.js 22.13 or later is only needed for the dashboard.

- [1. Start the demo](#1-start-the-demo)
- [2. Build a stack with curl](#2-build-a-stack-with-curl)
- [3. Query the stack](#3-query-the-stack)
- [4. Supply, demand and competition](#4-supply-demand-and-competition)
- [5. Ask an agent](#5-ask-an-agent)
- [6. Run the dashboard](#6-run-the-dashboard)
- [7. Stop and reset](#7-stop-and-reset)
- [When layers fail: Overpass](#when-layers-fail-overpass)

## 1. Start the demo

**With Docker.** If you have Docker with Compose and do not want to install Python, start
the API, the MCP server and the dashboard in containers instead:

```bash
docker compose -f demo/docker-compose.yml up -d --build
```

The API is then at `http://localhost:8000` and the dashboard at `http://localhost:3000`, both
bound to `127.0.0.1`. `docker logs geoqb-demo` shows the login; `docker exec geoqb-demo
geoqb-demo key` prints the API key for the curl examples below, and `docker exec geoqb-demo
geoqb-demo help` lists the demo commands. The details are in
[the demo guide](../demo/README.md#mit-docker) (German). The rest of this guide works the same
way, except that the demo scripts run with `docker exec geoqb-demo geoqb-demo analysis`,
`... lernort` and `... zielgruppen <name>`, and an agent is connected with
`docker exec geoqb-demo geoqb-demo mcp-config > .mcp.json`.

**Without Docker.** From the repository root:

```bash
demo/start.sh
```

```
Installing the API (first run only) ...
Installing the MCP server (first run only) ...
Starting the GeoQB API at http://127.0.0.1:8000 ...
Agent access is set up: /path/to/geoqb/.mcp.json
Start your agent in the repository root to use the GeoQB tools.
Dashboard login: demo@geoqb.local.example.com / geoqb-local-demo
```

The script

1. creates two virtual environments, `geoqb-api/.venv` and `geoqb-mcp/.venv` (the MCP server
   needs newer packages than the API, so they must stay separate),
2. starts the API on `http://127.0.0.1:8000` with a SQLite database in `demo/.data/` (log:
   `demo/.data/api.log`),
3. creates the demo account `demo@geoqb.local.example.com` with the password
   `geoqb-local-demo`, issues an API key (stored in `demo/.data/api-key`) and writes
   `.mcp.json` in the repository root.

The first run takes about a minute; later runs start in seconds. Running it again while the
API is up only refreshes the agent configuration. `demo/.data/` and `.mcp.json` are ignored
by git; they contain the key.

Check that the API answers:

```bash
curl -s http://127.0.0.1:8000/health
```

```json
{"status":"healthy","app":"GeoQB API","version":"1.0.0","environment":"development"}
```

The schema of every endpoint is at `http://127.0.0.1:8000/openapi.json`. The interactive
docs at `/docs` are off in the demo; start it with `DEBUG=true demo/start.sh` to get them
([Configuration](CONFIGURATION.md#demo-demostartsh)).

## 2. Build a stack with curl

Set a few variables first:

```bash
B=http://127.0.0.1:8000/api/v1
J='Content-Type: application/json'
```

**Log in** and keep the token. It is valid for 30 minutes:

```bash
TOKEN=$(curl -s -X POST $B/auth/login -H "$J" \
  -d '{"email": "demo@geoqb.local.example.com", "password": "geoqb-local-demo"}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
```

**Create an API key.** Scripts and agents use keys, which do not expire unless you ask them
to. The secret is shown only in this answer:

```bash
curl -s -X POST $B/api-keys -H "Authorization: Bearer $TOKEN" -H "$J" -d '{"name": "getting-started"}'
```

```json
{"id":"8cff1337-…","name":"getting-started","is_active":true,"last_used_at":null,"created_at":"2026-12-07T11:54:30.448048","expires_at":null,"key":"gqb_…"}
```

```bash
KEY=gqb_…   # the value of "key"
H="X-API-Key: $KEY"
```

(The demo already stored a key in `demo/.data/api-key`; `KEY=$(cat demo/.data/api-key)` works
as well.)

**Find layer definitions** in the catalog, in English or German:

```bash
curl -s "$B/catalog/tags?q=bibliothek" -H "$H"
```

```json
{"topics":["demand","environment","learning","leisure","meeting","services","transport"],
 "count":1,
 "entries":[{"id":"libraries","topic":"learning","label":"Libraries","tags":{"amenity":"library"},
             "polarity":"positive","reach_m":1500,"max_count":2,"value_tag":null}]}
```

**Create a stack** (a workspace with an area): 2 km around the old town of Erfurt on H3
resolution 9:

```bash
curl -s -X POST $B/workspaces -H "$H" -H "$J" \
  -d '{"name": "Erfurt Altstadt", "description": "Getting started", "center_lat": 50.9787, "center_lon": 11.0328, "radius_km": 2, "resolution": 9}'
```

```json
{"id":"e0191c24-9044-4bfd-859c-1df3b38b7240","name":"Erfurt Altstadt","center_lat":50.9787,"center_lon":11.0328,"radius_km":2.0,"resolution":9,"layer_count":0,…}
```

```bash
WS=e0191c24-9044-4bfd-859c-1df3b38b7240   # your id
```

**Add layers.** Each is built from OpenStreetMap in the background:

```bash
curl -s -X POST $B/workspaces/$WS/layers -H "$H" -H "$J" \
  -d '{"name": "Libraries", "layer_type": "catalog", "tags": {"amenity": "library"}, "polarity": "positive", "reach_m": 1500, "max_count": 2}'
curl -s -X POST $B/workspaces/$WS/layers -H "$H" -H "$J" \
  -d '{"name": "Cafés", "layer_type": "catalog", "tags": {"amenity": "cafe"}, "reach_m": 500}'
curl -s -X POST $B/workspaces/$WS/layers -H "$H" -H "$J" \
  -d '{"name": "Major roads", "layer_type": "catalog", "tags": {"highway": "motorway|trunk"}, "polarity": "negative", "reach_m": 500, "max_count": 1}'
curl -s -X POST $B/workspaces/$WS/layers -H "$H" -H "$J" \
  -d '{"name": "Supermarkets", "layer_type": "catalog", "tags": {"shop": "supermarket"}, "reach_m": 1000, "max_count": 2}'
```

The first answer, shortened. The bounding box is the area plus a 2 km margin:

```json
{"id":"a42da397-…","name":"Libraries","tags":{"amenity":"library"},
 "bbox":[50.942768,10.975729,51.014632,11.089871],"resolution":9,"polarity":"positive",
 "weight":1.0,"reach_m":1500.0,"max_count":2,"status":"pending","feature_count":0,…}
```

**Wait for the build.** Layers are fetched one after the other; these four took about two and
a half minutes. Repeat until every layer is `completed` or `failed`:

```bash
curl -s $B/workspaces/$WS/layers -H "$H" | python3 -c '
import json, sys
for l in json.load(sys.stdin): print(l["status"], l["feature_count"], l["name"], l["error_message"] or "")'
```

```
completed 16 Libraries
completed 89 Cafés
completed 89 Major roads
completed 67 Supermarkets
```

A `failed` layer names every Overpass server and what went wrong. See
[When layers fail](#when-layers-fail-overpass).

## 3. Query the stack

Every query answer ends with `layers_not_ready` and a `provenance` block with source, license
and fetch time of each layer. When you show results, credit "© OpenStreetMap contributors"
under the [ODbL](https://www.openstreetmap.org/copyright). What the numbers mean is explained
in [Methods](METHODS.md).

**How much data is there?**

```bash
curl -s $B/workspaces/$WS/query/stats -H "$H"
```

```json
{"layers":[{"name":"Libraries","feature_count":16,"cells_with_features":15,"cells_in_area":608,"coverage":0.0247,
            "top_values":[{"tag":"amenity=library","count":16}],…},
           {"name":"Major roads","feature_count":89,"cells_with_features":30,"top_values":[{"tag":"highway=trunk","count":89}],…},
           …],
 "layers_not_ready":[],"provenance":{…}}
```

**What is around a point?** Here the cathedral square:

```bash
curl -s -X POST $B/workspaces/$WS/query/describe -H "$H" -H "$J" \
  -d '{"lat": 50.9777, "lon": 11.0292, "radius_m": 500}'
```

```json
{"layers":[{"name":"Libraries","polarity":"positive","count":4,"nearest_distance_m":235,
            "nearest":[{"name":"Bibliothek des Naturkundemuseums","distance_m":235,"lat":50.9766143,"lon":11.0263224,
                        "osm_url":"https://www.openstreetmap.org/node/4841651556"},…]},
           {"name":"Cafés","count":42,"nearest_distance_m":49,…},…],…}
```

**Score candidate places.** Without a profile each layer counts with its own weight and
polarity:

```bash
curl -s -X POST $B/workspaces/$WS/query/score -H "$H" -H "$J" \
  -d '{"locations": [{"lat": 50.9777, "lon": 11.0292, "label": "Domplatz"}, {"lat": 50.9726, "lon": 11.0381, "label": "Hauptbahnhof"}]}'
```

```json
{"method":"Potential score between -1 and 1. …",
 "weights":{"a42da397-…":1.0,"c0e5396a-…":1.0,"d76cabd5-…":-1.0,"8c62aa78-…":1.0},
 "locations":[{"label":"Domplatz","score":0.593,
               "breakdown":[{"name":"Libraries","weight":1.0,"reach_m":1500.0,"nearest_distance_m":235,"count_within_reach":9,"potential":0.895,"contribution":0.895},
                            {"name":"Cafés","weight":1.0,"reach_m":500.0,"nearest_distance_m":49,"count_within_reach":42,"potential":0.951,"contribution":0.951},
                            {"name":"Major roads","weight":-1.0,"nearest_distance_m":null,"count_within_reach":0,"potential":0.0,"contribution":-0.0},
                            …]},
              {"label":"Hauptbahnhof",…}],…}
```

The score is the sum of the contributions divided by the sum of the absolute weights.

**Where is it best?**

```bash
curl -s "$B/workspaces/$WS/query/top-cells?limit=3" -H "$H"
```

```json
{"resolution":9,"cells_evaluated":122,
 "cells":[{"h3_index":"891fad313cbffff","lat":50.978966,"lon":11.032285,"score":0.663,"breakdown":[…]},…],…}
```

Use `order=worst` for the opposite and `layer_id=…` to rank by one layer.

**Profiles** describe what matters to one group. A profile replaces all layer weights; layers
it leaves out count 0. Use your own layer ids:

```bash
curl -s -X PUT $B/workspaces/$WS/profiles/student -H "$H" -H "$J" \
  -d '{"description": "Students", "weights": {"<libraries id>": 5, "<cafés id>": 4, "<major roads id>": -2}}'
curl -s -X PUT $B/workspaces/$WS/profiles/family -H "$H" -H "$J" \
  -d '{"description": "Family", "weights": {"<supermarkets id>": 5, "<cafés id>": 1, "<major roads id>": -5}}'
```

```bash
curl -s "$B/workspaces/$WS/query/top-cells?limit=3&profile=student" -H "$H"
```

```json
{"profile":"student","cells":[{"h3_index":"891fad31223ffff","lat":50.975872,"lon":11.025225,"score":0.765,…},…],…}
```

**Where do two profiles disagree?**

```bash
curl -s "$B/workspaces/$WS/query/compare-profiles?profile_a=student&profile_b=family&limit=2" -H "$H"
```

```json
{"cells_evaluated":122,"mean_absolute_difference":0.124,"max_absolute_difference":0.412,"correlation":0.577,
 "cells_where_a_scores_higher":[{"h3_index":"891fad31223ffff","score_a":0.765,"score_b":0.353,"difference":0.412},…],
 "cells_where_b_scores_higher":[{"h3_index":"891fad3136fffff","score_a":0.067,"score_b":0.408,"difference":-0.341},…],…}
```

## 4. Supply, demand and competition

These models need a **demand layer**: points with a number of people. OpenStreetMap has no
population, so upload your own. The values below are made up for the example:

```bash
curl -s -X POST $B/workspaces/$WS/layers/upload -H "$H" -H "$J" -d '{
  "name": "Residents (example)", "value_unit": "residents", "source": "Made-up example values",
  "features": [
    {"lat": 50.9850, "lon": 11.0200, "value": 1200, "name": "Block A"},
    {"lat": 50.9700, "lon": 11.0450, "value": 800,  "name": "Block B"},
    {"lat": 50.9650, "lon": 11.0150, "value": 1500, "name": "Block C"},
    {"lat": 50.9900, "lon": 11.0500, "value": 600,  "name": "Block D"}]}'
```

```json
{"id":"006655b0-…","status":"completed","feature_count":4,
 "metadata":{"source":"Made-up example values","license":null,"cell_count":4,"h3_resolution":9,"value_unit":"residents","value_total":4100.0,…},…}
```

Uploaded layers are ready at once. Without population data, the catalog entry
`residential_buildings` gives a rough proxy (buildings weighted by their number of floors).

**Is there enough supply, and where is it short?** (two-step floating catchment area)

```bash
curl -s -X POST $B/workspaces/$WS/query/supply-demand -H "$H" -H "$J" \
  -d '{"supply_layer_id": "<supermarkets id>", "demand_layer_id": "<residents id>", "catchment_m": 1000, "limit": 2}'
```

```json
{"summary":{"facilities":67,"total_capacity":67.0,"demand_cells":4,"total_demand":4100.0,
            "capacity_per_demand_overall":0.016341,"mean_accessibility":0.007805,"share_of_demand_without_access":0.0},
 "underserved_cells":[{"h3_index":"891fad3acd3ffff","demand":1500.0,"accessibility":0.002},…],
 "best_served_cells":[{"h3_index":"891fad3acb7ffff","demand":800.0,"accessibility":0.015},…],
 "facilities_under_most_pressure":[{"name":"Nahkauf","capacity":1.0,"demand_in_catchment":676.8,"capacity_per_demand":0.001478,…},…],
 "facilities_without_demand_in_reach":35,…}
```

Supermarkets have no capacity in OpenStreetMap, so each counts as 1 and accessibility reads
"supermarkets per resident": 0.002 is 2 per 1000 residents.

**Who wins which share, and what would a new store capture?** (Huff model)

```bash
curl -s -X POST $B/workspaces/$WS/query/huff -H "$H" -H "$J" \
  -d '{"store_layer_id": "<supermarkets id>", "demand_layer_id": "<residents id>", "limit": 3,
       "candidate": {"lat": 50.9800, "lon": 11.0300, "attractiveness": 2, "label": "New store"}}'
```

```json
{"alpha":1.0,"beta":2.0,"max_distance_m":5000,
 "summary":{"stores":67,"demand_cells":4,"total_demand":4100.0,"demand_without_store_in_reach":0.0},
 "stores":[{"name":"Nahkauf","attractiveness":1.0,"expected_demand":238.9,"market_share":0.0583,…},…],
 "candidate":{"label":"New store","expected_demand":140.4,"market_share":0.0343,"rank_among_stores":6,"newly_served_demand":0.0,
              "takes_most_from":[{"name":"Nahkauf","demand_before":238.9,"demand_lost":10.9,"share_lost":0.0458},…]},…}
```

The exponents α and β are assumptions; present shares as estimates and say which values you
used.

## 5. Ask an agent

`demo/start.sh` wrote `.mcp.json` in the repository root. An MCP-capable agent started there,
for example Claude Code, finds the GeoQB server and its 17 tools and works on the stacks of the
demo account:

```bash
claude
```

Questions to try:

- "Which GeoQB stacks are there? Show the layers of Erfurt Altstadt."
- "Where in Erfurt Altstadt is it best for the student profile, and what is there?"
- "Build a stack for Weimar with libraries, cafés and public transport and show the five best
  cells."

How agents use GeoQB, and the tool reference, are in [Agents](AGENTS.md) and
[`geoqb-mcp/README.md`](../geoqb-mcp/README.md). A scripted run of the three models for Erfurt
is [`demo/analysis/`](../demo/analysis/); scripted agent walkthroughs for ten target groups,
with recorded runs, are in [`demo/mcp/`](../demo/mcp/README.md) (both in German).

## 6. Run the dashboard

The dashboard is a preview: you can sign up, log in, create stacks on a map, build layers
from the layer library with an editor and a live preview, and rebuild or delete them. It
cannot run queries or manage profiles yet. In a second terminal:

```bash
cd geoqb-web
npm ci
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000 npm run dev
```

Open `http://localhost:3000/auth/login` and log in with `demo@geoqb.local.example.com` /
`geoqb-local-demo`. The dashboard lists the demo stacks with their layers; **Layer library**
in the side bar leads to the catalog and the editor. The first page load
compiles the app and can take half a minute. Use `localhost:3000`, not `127.0.0.1:3000`: the
API only accepts browser requests from the origins in `CORS_ORIGINS`.

See [`geoqb-web/README.md`](../geoqb-web/README.md) for what works and what is only a design preview.

## 7. Stop and reset

```bash
demo/start.sh stop
```

```
GeoQB API stopped.
```

To start from scratch, stop the API and delete `demo/.data/` (database, cached Overpass
answers, key and log). The next `demo/start.sh` creates a new demo account and key. Delete
`geoqb-api/.venv` and `geoqb-mcp/.venv` to reinstall the packages.

## When layers fail: Overpass

GeoQB gets OpenStreetMap data from public Overpass servers. They are shared, rate limited and
sometimes down, and which one works changes from hour to hour. During the test runs for this
guide, `overpass-api.de` was unreachable, `overpass.kumi.systems` and
`overpass.private.coffee` answered at some times and returned server errors at others, and
`maps.mail.ru` answered most requests but not all (some with status 504). One layer of the Erfurt demo failed after
three rounds over all four servers and built on the next try.

The API already tries every server in `OVERPASS_URLS` in turn, three rounds with a pause
between them, and caches every answer for 24 hours. If layers fail or building is slow:

1. **Add the layer again**, or call `POST $B/workspaces/$WS/layers/{layer_id}/reingest`. Often
   that is enough.
2. **Find a server that answers.** This sends a tiny query to each:

   ```bash
   for u in https://overpass-api.de/api/interpreter https://overpass.kumi.systems/api/interpreter \
            https://overpass.private.coffee/api/interpreter https://maps.mail.ru/osm/tools/overpass/api/interpreter; do
     printf '%s ' "$u"
     curl -s -m 30 --data-urlencode 'data=[out:json][timeout:25];node["amenity"="library"](50.97,11.02,50.99,11.04);out 1;' "$u" \
       | grep -q '"elements"' && echo OK || echo FAIL
   done
   ```

   ```
   https://overpass-api.de/api/interpreter FAIL
   https://overpass.kumi.systems/api/interpreter OK
   https://overpass.private.coffee/api/interpreter FAIL
   https://maps.mail.ru/osm/tools/overpass/api/interpreter OK
   ```

3. **Restrict the API to the servers that answer**, then restart it:

   ```bash
   demo/start.sh stop
   OVERPASS_URLS='["https://maps.mail.ru/osm/tools/overpass/api/interpreter"]' demo/start.sh
   ```

4. Check the timestamp: a server can answer with old data. The `osm3s.timestamp_osm_base` field
   of a raw Overpass answer says how current it is.

For anything beyond demos, run your own Overpass instance.
