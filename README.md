# GeoQB

**Data-as-code for multi-layer geospatial knowledge graphs.**

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Status](https://img.shields.io/badge/status-alpha-orange.svg)](#project-status)
[![Python](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)

GeoQB turns open geodata into graph layers you can define, version, combine and analyse.
You describe a layer as a query (SPARQL or Overpass QL), GeoQB fetches the data, indexes it on
an [H3](https://h3geo.org/) hexagon grid and loads it into [TigerGraph](https://www.tigergraph.com/),
where layers from different sources line up on the same cells.

What [Terraform](https://www.terraform.io/) is for cloud infrastructure, GeoQB aims to be for
graph data: _write, plan, apply_ for data layers.

![GeoQB](pyGeoQB/docs/images/temp_logo.png)

## Why GeoQB

Answering a question such as _"how sustainable is life at this address?"_ means combining
transport, healthcare, education, leisure, land use and population data. Each source has its
own data model, and joining them is usually a one-off engineering project.

GeoQB makes the join systematic:

- **A layer is a query.** Each layer is a small, declarative definition that can be reviewed and version-controlled.
- **H3 cells are the join key.** Every fact is attached to a hexagon cell, so layers from unrelated sources become comparable without custom mapping code.
- **The graph is the analysis model.** Layers live side by side in one property graph, ready for graph algorithms and machine learning.

![Architecture overview](pyGeoQB/docs/images/Architecture-Overview-pyGeoQB.png)

## What you can do with it

- Build layer stacks for a location from OpenStreetMap (via [Sophox](https://sophox.org/) SPARQL or the Overpass API)
- Blend in further data, for example Data for Good population density or Kafka topics
- Calculate an impact score for a location from positive and negative layers
- Extract layers from TigerGraph and run Node2Vec embeddings and clustering on them
- Plot results as maps, cluster charts and word clouds

![Cluster analysis](pyGeoQB/docs/graph-images/clusters-mixed-and-separated.png)

_Clusters found in a multi-layer graph: some aspects of a region mix, others stay separate._

## Project status

GeoQB is **alpha software**. It started at the
[Graph for All hackathon](https://devpost.com/software/geoqb) and was presented at the
Knowledge Graph Conference 2022. There is no tagged release yet.

| Component | Path | Status |
|-----------|------|--------|
| Python library and CLI | [`pyGeoQB/`](pyGeoQB/) | Working prototype. Runs from a source checkout, not yet published on PyPI. |
| Sample workspace | [`workspace/`](workspace/), [geoqb-playground](https://github.com/GeoQB/geoqb-playground) | Example data for German cities. |
| REST API | [`geoqb-api/`](geoqb-api/) | Preview. Builds layers from OpenStreetMap on an H3 grid and answers location queries. API keys for agents and scripts. |
| MCP server | [`geoqb-mcp/`](geoqb-mcp/) | Preview. Lets AI agents build and query layer stacks through the API. |
| Web dashboard | [`geoqb-web/`](geoqb-web/) | Preview. Sign-up, workspaces and layer management against the API. |
| Deployment (Docker, Kubernetes, Terraform) | [`docker-compose.yml`](docker-compose.yml), [`k8s/`](k8s/), [`terraform/`](terraform/) | Drafts, not yet verified end to end. |

## Quick start

You need Python 3.8+, a TigerGraph Cloud instance ([free tier](https://tgcloud.io/)) and a
local folder to use as your workspace. The setup script uses Homebrew; on Linux, install
`curl` with your package manager first.

```bash
git clone https://github.com/GeoQB/geoqb.git
cd geoqb/pyGeoQB
```

Create the virtual environment `env1` and install the dependencies:

```bash
script/bootstrap.sh env1
```

Create `env/env.sh` with your workspace path and service credentials. The file is ignored by
git. The full list of variables is in the [setup guide](pyGeoQB/docs/QUICKSTART.md); the
minimum is:

```bash
#!/bin/bash
source $1/bin/activate

# must end with /
export GEOQB_WORKSPACE=/path/to/your/workspace/

export overpass_endpoint="https://overpass.kumi.systems/api/interpreter"
export sophox_endpoint="https://sophox.org:443/sparql"

export TG_URL=https://<your-instance>.i.tgcloud.io/
export TG_USERNAME=...
export TG_PASSWORD=...
export TG_SECRET_ALIAS=...
export TG_SECRET=...
```

Load the CLI aliases:

```bash
source script/set_aliases.sh env1
```

Then build your first layer stack:

```bash
gqws init
```

```bash
gql create Erfurt
```

```bash
gql ingest Erfurt
```

```bash
gql calc-impact-score Erfurt
```

To explore without setting up TigerGraph first, point `GEOQB_WORKSPACE` at a clone of the
[geoqb-playground](https://github.com/GeoQB/geoqb-playground) repository and run `gql ls`.

## Command line tools

| Tool | Purpose | Commands |
|------|---------|----------|
| `gqws` | Manage the workspace | `ls`, `init`, `describe`, `clear`, `delete` |
| `gql` | Manage and process layers | `ls`, `create`, `rm`, `ingest`, `extract`, `extract-all`, `calc-impact-score`, `clusters` |
| `gqblend` | Blend additional data into layers | `ls`, `asset`, `topic`, `init`, `clear` |

Every tool takes the command as its first argument, for example `gql ls` or `gqws ls -f raw`.

## Examples

The scripts in [`pyGeoQB/examples/`](pyGeoQB/examples/) walk through a full workflow. Run them
from the `pyGeoQB` folder, for example:

```bash
source env/env.sh env1; python3 examples/test_szenario_1a.py
```

| Script | What it shows |
|--------|---------------|
| `test_szenario_0.py` | Set up the graph schema in TigerGraph |
| `test_szenario_1.py`, `test_szenario_1a.py` | Load OpenStreetMap layers from Sophox |
| `test_szenario_1d.py` | Extract layers from the graph |
| `test_szenario_2_graph_analysis.py` | Node2Vec embeddings and clustering |
| `test_szenario_5_calc_impact_score.py` | Impact score for a location |

There is also a notebook: [GeoQB Layer Factory](pyGeoQB/notebooks/GeoQB%20Layer%20Factory.ipynb).

## Repository layout

```
pyGeoQB/
  geoanalysis/geoqb/   core library: layers, H3, TigerGraph, OSM, Kafka, plots, graph analysis
  geoanalysis/gsql/    GSQL queries
  examples/            CLI tools and example workflows
  notebooks/           Jupyter notebooks
  docs/                setup guide, concept papers and diagrams
workspace/             sample workspace
geoqb-api/             REST API (preview)
geoqb-mcp/             MCP server for AI agents (preview)
geoqb-web/             web dashboard (preview)
```

## Documentation

- [Setup guide](pyGeoQB/docs/QUICKSTART.md)
- [Concepts and project story](pyGeoQB/README.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Module reference](docs/MODULES.md)
- [Agent-based operations](docs/AGENT_OPERATIONS.md) (German)

## Built with

[TigerGraph](https://www.tigergraph.com/) ·
[H3](https://h3geo.org/) ·
[OpenStreetMap](https://www.openstreetmap.org/) ·
[Wikidata](https://www.wikidata.org/) ·
[Data for Good](https://dataforgood.facebook.com/) ·
[Apache Kafka](https://kafka.apache.org/) ·
[NetworkX](https://networkx.org/) ·
[node2vec](https://github.com/eliorc/node2vec)

OpenStreetMap data is © OpenStreetMap contributors and available under the
[Open Database License](https://www.openstreetmap.org/copyright).

## Contributing

Bug reports, layer definitions, examples and documentation fixes are welcome. Please open an
[issue](https://github.com/GeoQB/geoqb/issues) to discuss larger changes before you send a
pull request.

## Acknowledgments

GeoQB was inspired by the
[Google Data Commons sustainability work](https://blog.google/outreach-initiatives/sustainability/data-commons-sustainability/)
and by Terraform's declarative workflow. Created by Mirko Kämpf and contributors.

## License

[Apache License 2.0](LICENSE)
