![GeoQB: OpenStreetMap layers for central Erfurt (community centers, libraries, public transport and cafés) on a shared H3 hexagon grid, stacked above the potential score they combine into for the profile Lernreise, with its three best cells marked](docs/images/hero.png)

# GeoQB

**Layer stacks for questions about places, built from OpenStreetMap, usable by people and AI
agents.**

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Status](https://img.shields.io/badge/status-preview-orange.svg)](#status)

GeoQB combines layers of open geodata on a shared [H3](https://h3geo.org/) hexagon grid and
answers questions about places: *What is around this point? Where in this city is it best
for families, and where for students? Where is a pharmacy missing? What would a new
supermarket here take from the others?*

You describe a **stack** for an area and add **layers** such as libraries, bus stops or major
roads, picked from a catalog or defined by OpenStreetMap tags. GeoQB fetches the data, places
it on the grid and answers queries with three models: a distance-weighted potential score
with profiles for different groups of people, a two-step floating catchment area for supply
and demand, and a Huff model for market shares. Every query answer says where its data comes
from.

An AI agent can do all of this on its own through the GeoQB MCP server.

## Status

GeoQB is a **preview**. There is no tagged release yet.

| Component | Path | Status |
|---|---|---|
| REST API | [`geoqb-api/`](geoqb-api/) | Preview, the core of GeoQB. Layers from OpenStreetMap or uploaded points; describe, score, top-cells, profiles and profile comparison, supply and demand (2SFCA), market shares (Huff); API keys and quotas; a layer library with preview; an example stack that any account can set up. 165 tests. |
| MCP server | [`geoqb-mcp/`](geoqb-mcp/) | Preview. 19 tools that let an agent build and query stacks or set up the example. |
| Demo | [`demo/`](demo/) | Works. One command starts the API on SQLite and connects an agent; a scripted analysis of the three models for Erfurt; scripted MCP walkthroughs for ten target groups. Guides in German. |
| Web dashboard | [`geoqb-web/`](geoqb-web/) | Preview. Stacks on a map, a layer library and a layer editor with live preview, and the example stack, which explains itself and shows its best places; statistics and those best places on request, no other queries and no profile editing yet; the settings and billing pages are design previews. |
| Deployment (Docker, Kubernetes, Terraform) and CI | [`docker-compose.dev.yml`](docker-compose.dev.yml), [`start.sh`](start.sh), [`start.bat`](start.bat), [`Makefile`](Makefile), [`k8s/`](k8s/), [`terraform/`](terraform/), [`.github/workflows/`](.github/workflows/) | Drafts that have never run end to end. Known problems are listed in [Deployment](docs/DEPLOYMENT.md). |
| pyGeoQB | [`pyGeoQB/`](pyGeoQB/) | The original 2022 library and CLI on TigerGraph. Kept for reference, not published, not used by the components above. |
| Sample workspace | [`workspace/`](workspace/) | Output of pyGeoQB for German cities (2022). |

## Quick start

You need Linux or macOS, Python 3.10 to 3.12 with the `venv` module (on Debian and Ubuntu
the package `python3.12-venv`, or the one for your Python version), `curl` and internet
access. With Docker instead of Python: `docker compose up -d --build` in the repository root
starts API, MCP server and dashboard in containers; see
[the demo guide](demo/README.md#mit-docker) (German).

```bash
git clone https://github.com/GeoQB/geoqb.git
cd geoqb
demo/start.sh
```

The script installs the API and the MCP server into two virtual environments, starts the API
at `http://127.0.0.1:8000` with a local SQLite database, creates a demo account with an API
key and writes `.mcp.json`. Then:

- **Start from the example.** Click **Set up the example** in the dashboard, or ask an agent to
  "set up the GeoQB example". GeoQB builds the four layers and the profile of the picture above
  for 2 km around the old town of Erfurt in your account and says which questions to ask; with
  curl it is `POST /api/v1/examples/learning-places-erfurt`
  ([Getting started](docs/GETTING_STARTED.md#2-start-from-the-example)).
- **Ask an agent.** Start an MCP-capable agent such as Claude Code in the repository root. It
  finds the GeoQB tools. On first start it asks whether to use the `geoqb` server from
  `.mcp.json`; confirm it. In Claude Code `/mcp` shows whether the server is connected. Ask,
  for example, "Build a stack for Erfurt with libraries, cafés and public transport and show
  me the best places."
- **Use curl.** [Getting started](docs/GETTING_STARTED.md) builds a stack and runs every query
  step by step, with real output.
- **Run the analysis demo.** `geoqb-api/.venv/bin/python demo/analysis/run_demo.py` builds ten
  layers for Erfurt and runs all three models (about five minutes the first time; see
  [`demo/analysis/`](demo/analysis/), in German).
- **Watch an agent at work.** `geoqb-mcp/.venv/bin/python demo/mcp/lernort_walkthrough.py`
  plays a scripted analysis through the MCP server; [`demo/mcp/`](demo/mcp/) has ten of them
  with recorded runs (in German).
- **Open the dashboard.** Set up the example, create stacks and build layers with the editor;
  see [`geoqb-web/`](geoqb-web/).

`demo/start.sh stop` stops the API. The `start.sh` in the repository root is something else: a
draft that starts the development stack in `docker-compose.dev.yml`, with PostgreSQL and Redis
(see [Deployment](docs/DEPLOYMENT.md#makefile-startsh-startbat)). OpenStreetMap data comes from
public Overpass servers, which are often slow or down;
[Getting started](docs/GETTING_STARTED.md#when-layers-fail-overpass) shows what to do.

### Test the setup

`demo/start.sh` (above) already created the API's and the MCP server's virtual environments,
so their tests run straight away. These are the checks CI runs; from the repository root:

```bash
# API — 165 tests, in-memory SQLite, no network
(cd geoqb-api && .venv/bin/python -m pytest -q)

# MCP server — 11 tests, with the API replaced by a fake
(cd geoqb-mcp && .venv/bin/python -m pytest -q)

# Dashboard — lint, types and a production build (Next.js 16, Node.js 22)
(cd geoqb-web && npm ci && npm run lint && npm run type-check && npm run build)

# Docs — the Markdown links and the API endpoint table
geoqb-api/.venv/bin/python docs/scripts/check_links.py
geoqb-api/.venv/bin/python docs/scripts/api_endpoints.py --check
```

With Docker you can check the running stack instead: after `docker compose up` the API answers
at `http://127.0.0.1:8000/health` and the dashboard at `http://127.0.0.1:3000`, and
`docker exec geoqb-demo geoqb-demo info` prints the demo's URLs, login and API key.
[Development](docs/DEVELOPMENT.md) covers a fresh setup without the demo script, the supported
Python versions and what the test warnings mean.

## What you can do

| Question | Query | Method |
|---|---|---|
| What is around this point? | `describe` | Counts and nearest places per layer |
| How good are these places, for whom? | `score`, `top-cells`, `compare-profiles` | Gravity-based potential with a Gaussian decay, signed layer weights and profiles |
| Is there enough supply, where is it short? | `supply-demand` | Two-step floating catchment area (Luo & Wang 2003) |
| Who wins which share, what would a new site capture? | `huff` | Huff model (Huff 1963) |
| How much data is there? | `stats` | Feature counts and coverage per layer |

Places are given as coordinates; GeoQB does not look up addresses. Demand (people) usually
comes from your own data, uploaded as a layer of points with values. Results rest on
straight-line distances and on assumptions such as profile weights; read
[Methods](docs/METHODS.md) before you draw conclusions.

## Documentation

| | |
|---|---|
| [Getting started](docs/GETTING_STARTED.md) | Run the demo, build and query a stack with curl and an agent, look at it in the dashboard |
| [Concepts](docs/CONCEPTS.md) | Stacks, layers, H3 cells, catalog, profiles, provenance |
| [Methods](docs/METHODS.md) | How results are computed, their limits, references |
| [API](docs/API.md) | Authentication, quotas, errors, endpoints |
| [Agents](docs/AGENTS.md) | How agents use GeoQB through MCP |
| [Configuration](docs/CONFIGURATION.md) | Every setting with its default |
| [Architecture](docs/ARCHITECTURE.md) | Components, data flow, storage, relation to pyGeoQB |
| [Deployment](docs/DEPLOYMENT.md) | State of the deployment drafts |
| [Development](docs/DEVELOPMENT.md) | Layout, tests, lint, catalog entries |
| [All documents](docs/README.md) | Index with audience and language |

[Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Releasing](RELEASING.md) ·
[Security](SECURITY.md)

## History

GeoQB started at the [Graph for All hackathon](https://devpost.com/software/geoqb) in 2022 and
was presented at the Knowledge Graph Conference 2022. The original library,
[pyGeoQB](pyGeoQB/), defined layers as SPARQL or Overpass queries, indexed them on H3 and
analyzed them as a multi-layer graph in TigerGraph. The current API keeps the core idea,
layers that line up on a shared grid, without the graph database. It was inspired by the
[Google Data Commons sustainability work](https://blog.google/outreach-initiatives/sustainability/data-commons-sustainability/)
and by Terraform's declarative workflow. Created by Mirko Kämpf and contributors.

## License and data

The code is licensed under the [Apache License 2.0](LICENSE). Data and files from third
parties keep their own terms; the paragraphs below say where they are and where their terms
and credits are given.

Data from OpenStreetMap is © OpenStreetMap contributors and available under the
[Open Database License (ODbL)](https://www.openstreetmap.org/copyright). This applies to every
layer GeoQB builds, to every result derived from it, to the OpenStreetMap-derived sample data
in [`workspace/`](workspace/) and to the recorded demo reports. When you show or publish
results, credit "© OpenStreetMap contributors". Each query answer names, in its `provenance`
block, the source and license of the layers it used; for uploaded layers it shows the source
given at upload and no license. The dashboard screenshots in
[`docs/images/ui/`](docs/images/ui/) show map tiles from openstreetmap.org, © OpenStreetMap
contributors ([copyright and license](https://www.openstreetmap.org/copyright)).

[`workspace/`](workspace/) also holds population values from Meta's Data for Good program
(HDX dataset
"[Germany: High Resolution Population Density Maps + Demographic Estimates](https://data.humdata.org/dataset/germany-high-resolution-population-density-maps-demographic-estimates)",
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). The credit their license asks for,
and how pyGeoQB changed the values, are in
[`workspace/README.md`](workspace/README.md#sources-and-licenses).

[`pyGeoQB/`](pyGeoQB/) also holds a TigerGraph GraphStudio export that contains source files of
TigerGraph and files without a recorded origin, and diagrams that show TigerGraph's logo.
[Third-party files](pyGeoQB/README.md#third-party-files) in its README describes it, together
with the third-party files that were removed because no permission to share them was
recorded.
