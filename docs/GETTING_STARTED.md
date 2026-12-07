# Getting started

Run GeoQB on your machine, build a first stack, query it with curl and with an agent, and look
at it in the dashboard. Everything here was run as written; outputs are real and shortened with
`…`.

You need Linux or macOS, Python 3.10 to 3.12 with the `venv` module (on Debian and Ubuntu the
package `python3.12-venv`, or the one for your Python version; the API's pinned dependencies
do not build on 3.13, and the MCP server needs 3.10 or later), `curl`, and internet access to
an Overpass server. Node.js 22.13 or later is only needed for the dashboard.

- [1. Start the demo](#1-start-the-demo)
- [2. Start from the example](#2-start-from-the-example)
- [3. Build a stack with curl](#3-build-a-stack-with-curl)
- [4. Query the stack](#4-query-the-stack)
- [5. Supply, demand and competition](#5-supply-demand-and-competition)
- [6. Ask an agent](#6-ask-an-agent)
- [7. Run the dashboard](#7-run-the-dashboard)
- [8. Stop and reset](#8-stop-and-reset)
- [When layers fail: Overpass](#when-layers-fail-overpass)

## 1. Start the demo

**With Docker.** If you have Docker with Compose and do not want to install Python, start
the API, the MCP server and the dashboard in containers instead:

```bash
docker compose up -d --build
```

The API is then at `http://localhost:8000` and the dashboard at `http://localhost:3000`, both
bound to `127.0.0.1`. `docker logs geoqb-demo` shows the login; `docker exec geoqb-demo
geoqb-demo key` prints the API key for the curl examples below, and `docker exec geoqb-demo
geoqb-demo help` lists the demo commands. The details are in
[the demo guide](../demo/README.md#mit-docker) (German). The rest of this guide works the same
way, except that

- `KEY=$(docker exec geoqb-demo geoqb-demo key)` takes the place of
  `KEY=$(cat demo/.data/api-key)`,
- the demo scripts run with `docker exec geoqb-demo geoqb-demo analysis`, `... lernort` and
  `... zielgruppen <name>`,
- an agent is connected with `docker exec geoqb-demo geoqb-demo mcp-config > .mcp.json`
  ([section 5](#5-ask-an-agent)),
- the dashboard of [section 6](#6-run-the-dashboard) already runs at `http://localhost:3000`,
- [section 7](#7-stop-and-reset) is `docker compose down`, and `docker compose down -v` to
  start from scratch
  ([Beenden, zurücksetzen, aktualisieren](../demo/README.md#beenden-zurücksetzen-aktualisieren),
  German).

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

The first run takes about a minute; later runs start in seconds, unless the packages changed.
Running it again while the API is up only refreshes the agent configuration. `demo/.data/`
and `.mcp.json` are ignored by git; they contain the key.

Check that the API answers:

```bash
curl -s http://127.0.0.1:8000/health
```

```json
{"status":"healthy","app":"GeoQB API","version":"1.0.0","environment":"development"}
```

The schema of every endpoint is at `http://127.0.0.1:8000/openapi.json`. The interactive
docs at `/docs` are off in the demo. To get them, restart the API in debug mode with
`demo/start.sh stop && DEBUG=true demo/start.sh`; `DEBUG=true demo/start.sh` alone does not
restart a running API. In debug mode the API also writes every SQL statement, without its
parameter values, to `demo/.data/api.log` ([Configuration](CONFIGURATION.md#demo-demostartsh)).

## 2. Start from the example

GeoQB can set up a ready-made stack in any account on request: "Learning places in Erfurt". A
team planning a learning journey (Lernreise) looks for places where it can meet people who
learn, teach and organize. The example is a stack for 2 km around the old town with four layers
from OpenStreetMap, community centers, libraries, public transport and cafés, and the profile
`lernreise`, which weighs them 9, 8, 6 and 4. These are the layers and weights of the picture
in the [README](../README.md).

- **In the dashboard** ([section 7](#7-run-the-dashboard)), click **Set up the example** on the
  overview. The stack page explains the example, follows the build and shows the five best
  places on request.
- **With an agent** ([section 6](#6-ask-an-agent)), ask "Set up the GeoQB example and show me
  the best places."
- **With curl**, with the key the demo stored (with Docker,
  `docker exec geoqb-demo geoqb-demo key` prints it):

```bash
B=http://127.0.0.1:8000/api/v1
H="X-API-Key: $(cat demo/.data/api-key)"
curl -s -X POST $B/examples/learning-places-erfurt -H "$H"
```

```json
{"created":true,
 "example":{"id":"learning-places-erfurt","name":"Learning places in Erfurt",
            "description":"A team plans a learning journey (Lernreise) to Erfurt …",
            "layers":[{"catalog_id":"community_spaces","name":"Community centers and social spaces",
                       "role":"Where local groups, clubs and initiatives meet: …",…},…],
            "questions":[…,{"question":"Where are the best places for the team?","query":"top-cells",
                            "arguments":{"profile":"lernreise","limit":5}},…],
            "workspace_id":"ea2b6dae-…"},
 "workspace":{"id":"ea2b6dae-…","name":"Learning places in Erfurt","radius_km":2.0,"resolution":9,"layer_count":4,…},
 "layers":[{"name":"Community centers and social spaces","status":"pending",…},…],
 "profiles":[{"name":"lernreise","weights":{"894f006b-…":9.0,"83f01d76-…":8.0,"830dc1fb-…":6.0,"cf8c5d78-…":4.0},…}]}
```

The layers build one after the other, as in [section 3](#3-build-a-stack-with-curl); in our
runs that took one to four minutes, and seconds when the same data had been loaded in the last
24 hours. Asking again creates nothing: the answer is `"created":false` with your copy, and
layers of it whose build failed or stopped (the API was stopped during the build) are built
again. It does not restore what you deleted or changed; to start over, delete the stack and ask
again. `GET $B/examples` lists the examples, their questions and your copy.

When the layers are built, ask the example's questions. Where are the best places for the team?

```bash
WS=ea2b6dae-…   # "workspace_id"
curl -s "$B/workspaces/$WS/query/top-cells?profile=lernreise&limit=5" -H "$H"
```

```json
{"profile":"lernreise","resolution":9,"cells_evaluated":130,
 "cells":[{"h3_index":"891fad31237ffff","lat":50.978567,"lon":11.027401,"score":0.893,
           "breakdown":[{"name":"Community centers and social spaces","weight":9.0,"nearest_distance_m":53,…},…]},
          {"h3_index":"891fad31223ffff","score":0.874,…},{"h3_index":"891fad31227ffff","score":0.848,…},…],…}
```

These three are the numbered cells of the README picture. Which is the better base, the
cathedral square or the main station?

```bash
curl -s -X POST $B/workspaces/$WS/query/score -H "$H" -H 'Content-Type: application/json' \
  -d '{"profile": "lernreise", "locations": [{"label": "Domplatz", "lat": 50.9776, "lon": 11.0235}, {"label": "Hauptbahnhof", "lat": 50.9726, "lon": 11.0381}]}'
```

```json
{"locations":[{"label":"Domplatz","score":0.911,…},
              {"label":"Hauptbahnhof","score":0.532,
               "breakdown":[{"name":"Community centers and social spaces","nearest_distance_m":419,"potential":0.386,…},
                            {"name":"Libraries","nearest_distance_m":938,"potential":0.156,…},…]}],…}
```

The main station has the best connections, but community centers and libraries are far away.
A point can score higher than the best cell, because cells are scored at their center. The
next sections build a stack by hand and explain every query.

## 3. Build a stack with curl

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
{"id":"9427fe03-…","name":"Libraries","tags":{"amenity":"library"},
 "bbox":[50.942768,10.975729,51.014632,11.089871],"resolution":9,"polarity":"positive",
 "weight":1.0,"reach_m":1500.0,"max_count":2,"status":"pending","feature_count":0,…}
```

**Wait for the build.** Layers are fetched one after the other; these four took about two and
a half minutes. Repeat until every layer is `completed` or `failed`:

```bash
curl -s $B/workspaces/$WS/layers -H "$H" | python3 -c '
import json, sys
for l in json.load(sys.stdin): print(l["id"], l["status"], l["feature_count"], l["name"], l["error_message"] or "")'
```

```
9427fe03-0757-481f-86d2-49b97049179b completed 16 Libraries
8188997f-bddb-4ac0-ad05-ea55d3fea1d4 completed 89 Cafés
c07fbf2a-f6f2-4b8f-b7be-920a1670b3df completed 89 Major roads
35e55c14-97fc-4818-bcb2-04b547d90732 completed 67 Supermarkets
```

The first column is the layer id. Keep the ids: the profiles and models below ask for
`<libraries id>`, `<supermarkets id>` and so on.

A `failed` layer names every Overpass server and what went wrong. See
[When layers fail](#when-layers-fail-overpass).

## 4. Query the stack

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

Counts and coverage refer to the layer's bounding box, the area plus the margin: here 8 × 8 km
or 608 cells. The 2 km area itself holds about 120 to 130 cells and, for example, 11 of the 16
libraries.

**What is around a point?** Here the Fischmarkt, the square in front of the town hall:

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
  -d '{"locations": [{"lat": 50.9777, "lon": 11.0292, "label": "Fischmarkt"}, {"lat": 50.9726, "lon": 11.0381, "label": "Hauptbahnhof"}]}'
```

```json
{"method":"Potential score between -1 and 1. …",
 "weights":{"9427fe03-…":1.0,"8188997f-…":1.0,"c07fbf2a-…":-1.0,"35e55c14-…":1.0},
 "locations":[{"label":"Fischmarkt","score":0.593,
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

Use `order=worst` for the opposite and `layer_id=…` to rank by one layer. `top-cells` ranks
only the cells inside the area that hold a feature of any built layer, also one with weight 0,
and their six neighbors; with `layer_id`, those of that layer alone. Places farther from every
feature are never listed, also not with `order=worst`, although they are often the real gaps:
in this stack `order=worst&layer_id=<libraries id>` reports 0.468 as the worst cell, while
three cells in the area have no library within reach and score 0. Check such places with
`score`, or use `supply-demand`
([Methods](METHODS.md#3-ranking-cells-top-cells-and-compare-profiles)).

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

## 5. Supply, demand and competition

These models need a **demand layer**: points with a number of people. OpenStreetMap has no
population, so upload your own. The values below are made up for the example:

```bash
curl -s -X POST $B/workspaces/$WS/layers/upload -H "$H" -H "$J" -d '{
  "name": "Residents (example)", "value_unit": "residents", "source": "Made-up example values", "weight": 0,
  "features": [
    {"lat": 50.9850, "lon": 11.0200, "value": 1200, "name": "Block A"},
    {"lat": 50.9700, "lon": 11.0450, "value": 800,  "name": "Block B"},
    {"lat": 50.9650, "lon": 11.0150, "value": 1500, "name": "Block C"},
    {"lat": 50.9900, "lon": 11.0500, "value": 600,  "name": "Block D"}]}'
```

```json
{"id":"885599f5-…","polarity":"positive","weight":0.0,"status":"completed","feature_count":4,
 "metadata":{"source":"Made-up example values","license":null,"cell_count":4,"h3_resolution":9,"value_unit":"residents","value_total":4100.0,…},…}
```

The `id` of this answer is the `<residents id>` below. Uploaded layers are ready at once.
Without a profile, an uploaded layer counts in `score` and `top-cells` like any other layer,
by default as attracting with weight 1. `"weight": 0` keeps the residents out of the score:
with weight 1 the best cell of `top-cells` above would drop from 0.663 to 0.53. Without
population data, the catalog entry `residential_buildings` gives a rough proxy (buildings
weighted by their number of floors); give it weight 0 as well when it only serves as demand.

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
"supermarkets per resident": 0.002 is 2 per 1000 residents. The summary counts all 67
supermarkets of the loaded square, 29 of them in the margin, but only the demand inside the
area, so `capacity_per_demand_overall` overstates the supply; compare `mean_accessibility`
([Methods](METHODS.md#5-supply-and-demand-two-step-floating-catchment-area)). A facility's
`demand_in_catchment` is weighted by distance with the default Gaussian decay, so it is less
than the number of residents within `catchment_m`.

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

`summary` and `stores` describe the market as it is, without the candidate. `candidate` and
its `rank_among_stores` describe the market with the new store, so its share does not add up
with the listed ones: with it, Nahkauf keeps 238.9 − 10.9 = 228.0 of its demand
([Methods](METHODS.md#6-market-shares-huff-model)). The exponents α and β are assumptions;
present shares as estimates and say which values you used.

## 6. Ask an agent

`demo/start.sh` wrote `.mcp.json` in the repository root. An MCP-capable agent started there,
for example Claude Code, finds the GeoQB server and its 19 tools and works on the stacks of the
demo account:

```bash
claude
```

On its first start there, Claude Code asks whether to use the `geoqb` server from `.mcp.json`;
confirm it. `/mcp` shows whether the server is connected.

Questions to try:

- "Set up the GeoQB example and tell me what it shows."
- "Which GeoQB stacks are there? Show the layers of Erfurt Altstadt."
- "Where in Erfurt Altstadt is it best for the student profile, and what is there?"
- "Build a stack for Weimar with libraries, cafés and public transport and show the five best
  cells."

How agents use GeoQB, and the tool reference, are in [Agents](AGENTS.md) and
[`geoqb-mcp/README.md`](../geoqb-mcp/README.md). A scripted run of the three models for Erfurt
is [`demo/analysis/`](../demo/analysis/); scripted agent walkthroughs for ten target groups,
with recorded runs, are in [`demo/mcp/`](../demo/mcp/README.md) (both in German).

## 7. Run the dashboard

The dashboard is a preview: you can sign up, log in, set up the example, create stacks on a
map, build layers from the layer library with an editor and a live preview, and rebuild or
delete them. On request it shows the statistics of a stack, in the editor those of a built
layer, and the example's best places; each load is one query against the quota. It runs no
other query and cannot manage profiles yet. In a second terminal:

```bash
cd geoqb-web
npm ci
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000 npm run dev
```

Open `http://localhost:3000/auth/login` and log in with `demo@geoqb.local.example.com` /
`geoqb-local-demo`. The dashboard lists the demo stacks with their layers; **Set up the
example** on the overview adds the example stack; **Layer library** in the side bar leads to
the catalog and the editor. The first page load
compiles the app and can take half a minute. Use `localhost:3000`, not `127.0.0.1:3000`: the
API only accepts browser requests from the origins in `CORS_ORIGINS`.

See [`geoqb-web/README.md`](../geoqb-web/README.md) for what works and what is only a design preview.

## 8. Stop and reset

```bash
demo/start.sh stop
```

```
GeoQB API stopped.
```

The script waits up to 10 seconds for the API to end. An API that is still building layers
keeps running until all running and queued builds are done, with the settings it was started
with; when Overpass servers do not answer, that can take many minutes. After those 10 seconds
the script says that the API is still building, names the process and exits with status 1,
and `demo/start.sh` does not start a second API while that process runs: the two would share the database, and the old one would later
overwrite the status of the layers it was building. Run `demo/start.sh stop` again later: it
prints "GeoQB API stopped." or "GeoQB API is not running." once the process has ended. To end
it at once, use the `kill -9` command it prints; the layers it was building or had queued then
stay `processing` or `pending` until you rebuild them with `reingest`. For the example, asking
for it again rebuilds them. The next API marks them with `"build_stopped": true`, and the
dashboard shows them as "Build stopped", with **Rebuild**.

To start from scratch, stop the API and delete `demo/.data/` (database, cached Overpass
answers, key and log). The next `demo/start.sh` creates a new demo account and key and writes
the key to `.mcp.json`. An agent that is already running keeps the old key, because the MCP
server reads it only when it starts: restart the agent, or every GeoQB tool answers with error
401. The same holds after starting the demo on another `GEOQB_DEMO_PORT`. The script reminds
you when it writes a new key or address to `.mcp.json`.

**After pulling a new version**, run `demo/start.sh stop` and `demo/start.sh`: the script
installs the API's packages again when `geoqb-api/requirements.txt` is newer than the last
install, though only while no API runs, and the MCP server's when `geoqb-mcp/pyproject.toml`
is newer. Restart a running agent, so that it uses the new MCP server. "Notes for upgrading" in the [CHANGELOG](../CHANGELOG.md) says when
a database has to be recreated.

## When layers fail: Overpass

GeoQB gets OpenStreetMap data from public Overpass servers. They are shared, rate limited and
sometimes down, and which one works changes from hour to hour. During the test runs for this
guide, `overpass-api.de` was unreachable, `overpass.kumi.systems` and
`overpass.private.coffee` answered at some times and returned server errors at others, and
`maps.mail.ru` answered most requests but not all (some with status 504). One layer of the Erfurt demo failed after
three rounds over all four servers and built on the next try.

The API already tries every server in `OVERPASS_URLS` in turn, three rounds with a pause
between them, and caches every answer for 24 hours. If layers fail or building is slow:

1. **Rebuild the failed layer** with `POST $B/workspaces/$WS/layers/{layer_id}/reingest`, or
   delete it with `DELETE $B/workspaces/$WS/layers/{layer_id}` and add it again. Often that is
   enough. A failed layer you leave in the stack is listed under `layers_not_ready` in every
   answer and counts against the layer quota.
2. **Find a server that answers.** This sends a tiny query to each and, like the API, counts
   only a JSON answer without a `remark` (a timeout or overload inside Overpass) as a success:

   ```bash
   for u in https://overpass-api.de/api/interpreter https://overpass.kumi.systems/api/interpreter \
            https://overpass.private.coffee/api/interpreter https://maps.mail.ru/osm/tools/overpass/api/interpreter; do
     printf '%s ' "$u"
     curl -s -m 30 --data-urlencode 'data=[out:json][timeout:25];node["amenity"="library"](50.97,11.02,50.99,11.04);out 1;' "$u" \
       | python3 -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if "elements" in d and not d.get("remark") else 1)' 2>/dev/null \
       && echo OK || echo FAIL
   done
   ```

   ```
   https://overpass-api.de/api/interpreter FAIL
   https://overpass.kumi.systems/api/interpreter FAIL
   https://overpass.private.coffee/api/interpreter FAIL
   https://maps.mail.ru/osm/tools/overpass/api/interpreter OK
   ```

3. **Restrict the API to the servers that answer**, then restart it:

   ```bash
   demo/start.sh stop
   OVERPASS_URLS='["https://maps.mail.ru/osm/tools/overpass/api/interpreter"]' demo/start.sh
   ```

   A stopped API first finishes the layers it was still building, with the old server list.
   Until it has ended, `demo/start.sh stop` says so and `demo/start.sh` refuses to start;
   run both again later ([Stop and reset](#8-stop-and-reset)). Then rebuild the layers that
   failed with `reingest`.

4. Check the timestamp: a server can answer with old data. The `osm3s.timestamp_osm_base` field
   of a raw Overpass answer says how current it is.

For anything beyond demos, run your own Overpass instance.
