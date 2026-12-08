> **Status.** pyGeoQB is the original GeoQB library and command-line tool from the 2022
> [Graph for All hackathon](https://devpost.com/software/geoqb). It is kept in this repository
> as a reference and is **not published**: there is no package on PyPI, and it can only be run
> from a source checkout. It needs a TigerGraph Cloud instance and was last worked on in 2022;
> its requirements no longer install as they are (see [Setup today](#setup-today)). Several
> commands and example scripts do not work as the 2022 text promised;
> [How to use the CLI?](#how-to-use-the-cli) and
> [How to run the examples?](#how-to-run-the-examples) say which. For this revision the code
> was read, not run.
>
> The current GeoQB is the REST API in [`geoqb-api/`](../geoqb-api/), with the MCP server and
> the demo. It reimplements the core idea of pyGeoQB, layers from OpenStreetMap on a shared H3
> grid, without TigerGraph, and does not use this library. Start with the
> [main README](../README.md). How the two relate is described in
> [Architecture](../docs/ARCHITECTURE.md#what-pygeoqb-is-and-is-not).

  
![img.png](docs/images/temp_logo.png)

## What inspired our work on pyGeoQB?

The Google [Data Commons sustainability initiative](https://blog.google/outreach-initiatives/sustainability/data-commons-sustainability/) addresses the same problem as we did when we started GeoQB. We wanted pyGeoQB to wrap knowledge graphs such as Data Commons as layers and blend their data into existing graph structures. A Data Commons connector was never built, and the only graph database pyGeoQB supports is TigerGraph.

<!-- TOC start -->
- [What is the problem we are solving ... and how?](#what-is-the-problem-we-are-solving-and-how)
- [GRAPH FOR BETTER KNOWLEDGE LINKING](#graph-for-better-knowledge-linking)
- [Overview](#overview)
  * [Introduction:](#introduction)
  * [What is the challenge?](#what-is-the-challenge)
  * [What particular problem do we address?](#what-particular-problem-do-we-address)
- [GeoQB Architecture Overview](#geoqb-architecture-overview)
- [Datamodel](#datamodel)
  * [GeoQB Layer Factory](#geoqb-layer-factory)
- [How to use this package?](#how-to-use-this-package)
  * [Setup today](#setup-today)
  * [Modules](#modules)
  * [Preparation](#preparation)
  * [How to use the CLI?](#how-to-use-the-cli)
  * [How to run the examples?](#how-to-run-the-examples)
    + [0. Setup the graph database with OSM-Graph structure.](#0-setup-the-graph-database-with-osm-graph-structure)
    + [1. Populate the graph database with OSM data from Sophox.](#1-populate-the-graph-database-with-osm-data-from-sophox)
    + [2. Load the graph layers from your TigerGraph graph.](#2-load-the-graph-layers-from-your-tigergraph-graph)
    + [3. Additional data enrichment.](#3-additional-data-enrichment)
    + [4. Load layers from the Overpass API (experimental).](#4-load-layers-from-the-overpass-api-experimental)
    + [X. Apply the Node2Vec algorithm.](#x-apply-the-node2vec-algorithm)
- [How to manage a workspace?](#how-to-manage-a-workspace)
- [Analysis Results](#analysis-results)
- [Project Story](#project-story)
  * [Inspiration](#inspiration)
  * [What it does](#what-it-does)
  * [How we built it](#how-we-built-it)
  * [Challenges we ran into](#challenges-we-ran-into)
    + [Challenge 1 ###](#challenge-1-)
    + [Challenge 2 ###](#challenge-2-)
    + [Challenge 3 ###](#challenge-3-)
    + [Challenge 4 ###](#challenge-4-)
  * [Accomplishments that we're proud of](#accomplishments-that-were-proud-of)
  * [What we learned](#what-we-learned)
  * [What's next for GeoQB](#whats-next-for-geoqb)
- [Third-party files](#third-party-files)
- [Resources:](#resources)
<!-- TOC end -->

<!-- TOC --><a name="what-is-the-problem-we-are-solving-and-how"></a>
# What is the problem we are solving ... and how?
We focus on solving a data integration problem, not by providing just another data processing pipeline, but rather by introducing
a methodology which allows us to provide contextualized data assets in a form which fits ideally into the scalable graph database: TigerGraph.

![img.png](docs/images/problem_img.png)

The core concept for our work is named _managed graph layer_.
Layers are defined by metadata exposed with public datasets, or by queries.
Sparql queries are used to read data from public triples stores, and Overpass QL is used to query the Overpass API for OpenStreetmap data.
The data layers will be staged, indexed and integrated in a unified analysis data model, which is managed in the TigerGraph platform.


![img_2.png](docs/images/img_2.png)

Such a managed graph layer represents a particular aspect from a particular knowledge domain.
Multiple of them can easily be integrated by using custom indexing methods, such as geo-spatial indexing.
The plan was to expose managed graph layers through APIs, public service endpoints or public data pods such as SOLID; pyGeoQB built none of these.

![cube_img.png](docs/images/cube_img.png)

Using Pandas, R, or Tensorflow together with graph based data integration methods becomes as easy as baking a cake.

Our package pyGeoQB provides an example solution for handling _managed graph layers_ in the context of sustainability analysis.

We submitted the pyGeoQB project to the _Graph-FOR-All_ hackathon as a self defined challenge:

<!-- TOC --><a name="graph-for-better-knowledge-linking"></a>
# GRAPH FOR BETTER KNOWLEDGE LINKING
X: Next Generation Knowledge management to showcase personal decision support for maintaining a sustainable life style

---
<!-- TOC --><a name="overview"></a>
# Overview
Our pyGeoQB package has been created during the [_Graph-FOR-All hackathon_](https://devpost.com/software/geoqb).
* The work was presented at the Knowledge Graph Conference 2022 (KGC2022, online, May 2022).

<!-- TOC --><a name="introduction"></a>
## Introduction:

With the Green Deal in Europe and other initiatives to integrate sustainability in our lifestyle, we often struggle with how we can be more sustainable and even more if our surroundings are allowing us to be.

What is the problem, or class of problems?

One of the choices we make is the place where we live, i.e., when we buy a property, we are looking at a lot of factors that can guide us whether the surroundings fit our needs. Unfortunately, not every relevant aspect is present in an expose nor is the data accessible easily.

We have to combine lots of different knowledge bases to create a more holistic understanding before we are able to apply interesting analysis algorithms which then help us to find answers to important questions which matter in real life.

The field of data science and data engineering has been growing in the last two decades from single computer applications to scalable cloud-based solutions. Special purpose databases and analytics engines appeared. Those solve many classes of important problems, such as data lake management on scalable clusters with storage, and compute capabilities, real-time streaming data integration, API based system integration, just to name the most obvious.

Technical standardization is ongoing, and unified tool support many projects on multiple levels, i.e., the data import and export across data centers and access to streaming data across continents are well supported by robust open protocols and enterprise ready data management solutions. Reliable exchange of files, messages, events, or database records is not a big problem any longer, due to the progress in  recent technologies on which we can build our systems upon.

But the integration of data models from multiple domains is still a non-trivial task.
Ontologies have been developed to express the knowledge models of existing systems,
Knowledge graphs are in the focus of many projects, products, and start-ups.

But how can we combine all those knowledge spread across many graphs in such a way that allows us for a flexible information management and data analysis, using ML and AI systems, without becoming an expert in all the related domains?

Or in short: How can we link data from multiple sources very efficiently to prepare the input for advanced spatial analysis, combined with time-series analysis, structural analysis, and NLP?

<!-- TOC --><a name="what-is-the-challenge"></a>
## What is the challenge?

Many well specialized data analysis platforms do exist. And most of them have their special optimized data structures and data representations, which typically match their goals best.

The overarching data model we consider is a property graph. Using nodes and edges with specific attributes allows us to represent a variety of data structures, managed in "special purpose data management solutions". Staging the data in a scalable graph database can be a solution which simplifies the information integration processes across organizations, enterprises, and individuals.

<!-- TOC --><a name="what-particular-problem-do-we-address"></a>
## What particular problem do we address?

In order to get a better understanding of the surroundings of a property or the place we visit on a trip we might be interested in how sustainable life in this location could be. We know the projects OpenStreetmap, and Wikidata. In theory, we could start digging in the public data using cloud based systems.

But this is far away from convenient information retrieval and requires a lot of expertise in the OSM and Wikidata data domains. It rather is a data science and data engineering exercise. It includes using multiple knowledge sources which must be combined technically, and logically so that the contained facts are related to each other in a reliable and meaningful way.

Assume a simple and reusable load operation for the graph database, which maps the raw data into a knowledge model. With this we can establish scalable integrated graph layers, to represent a variety of reusable data models which all fit particular use cases.

We would be interested in investigating individual aspect of, let’s say, sustainability related facts in a particular layer on its own, or any combinations of them. And by adding variable personal preferences to the data structures, we would be able to feed a powerful analytics engine which helps us to understand the interaction of several aspects, represented as graph layers, and to cater to the needs of an individual, a community, or the society. The most important aspect of such an approach would be its ability to provide personalized results, rather than just generic maps which are sometimes hard to interpret.

Such a model could help in the future local communities better define needs to become more sustainable. It could become a good decision support for individuals to where they want to settle down or offer the missing services, needed by a sustainable community.





<!-- TOC --><a name="geoqb-architecture-overview"></a>
# GeoQB Architecture Overview
![docs/Architecture-Overview-pyGeoQB.png](docs/images/Architecture-Overview-pyGeoQB.png)

<!-- TOC --><a name="datamodel"></a>
# Datamodel

Based on the OSM data we collect via OverPass API or Sophox Sparql endpoint we have
created the following datamodel:

![img_0.png](docs/images/img_0.png)

Blending more facts into the datamodel can be done in a systematic way.
Some facts are relevant for all layers, hence we add them to the h3-cells
using a generic link with the observed value and timestamp as link attribute.

![img_1.png](docs/images/img_schema.png)

The layer-id attribute is used to manage the multilayer aspects of the graph we construct for our analysis szenario.

<!-- TOC --><a name="geoqb-layer-factory"></a>
## GeoQB Layer Factory
![img.png](docs/images/LayerFactory.png)

<!-- TOC --><a name="how-to-use-this-package"></a>
# How to use this package?

The __examples__ folder contains several demo scripts.

The __script__ folder contains some scripts to prepare the environment.

<!-- TOC --><a name="setup-today"></a>
## Setup today

The steps below are the 2022 instructions, corrected where they were wrong. They have not been
run again for this revision. Known problems:

- `script/bootstrap.sh` installs `curl` with Homebrew. On Linux, remove that line and install
  `curl` with your package manager.
- `requirements.txt` needs these changes before `script/bootstrap.sh` installs it:
  - `sklearn`: the package of that name on PyPI refuses to install, and pip then installs
    nothing from the file. Use `scikit-learn`.
  - `h3`: version 4 renamed the version 3 functions that pyGeoQB calls (`h3.geo_to_h3`,
    `h3.k_ring`, …). Pin `h3<4`.
  - `pandas`: pyGeoQB calls `DataFrame.drop` with a positional axis, which pandas 2 removed,
    so `gql calc-impact-score` stops with a `TypeError`. Pin `pandas<2`.
  - `click` is missing; the three CLI scripts import it.
- pyGeoQB ran on Python 3.8 in 2022. `requirements.txt` now pins `tornado` to 6.6.1, which
  needs Python 3.11 or later, and pandas 1.x has no prebuilt packages for Python 3.12 or
  later. That leaves Python 3.11; pyGeoQB has not been tried with it.
- The full setup also expects an account for TigerGraph Cloud and optionally Tebi S3 and a
  SOLID pod; see [docs/QUICKSTART.md](docs/QUICKSTART.md). Confluent Cloud is optional only
  for `gql`: `gqws` and `gqblend` import `geoqb_kafka`, which creates a Kafka producer from the
  Confluent settings in `env.sh` as soon as it is loaded. Without these variables both tools
  stop at start with a `KafkaException` (`Invalid value for configuration property
  "sasl.mechanisms"`, tried with confluent-kafka 2.16); with the placeholder values of the
  template below they start, and the Kafka library reports failed connections on the terminal.
- `gqws` also imports `geoqb_profiles.py`, which turns off certificate checks for every HTTPS
  request made with Python's `urllib` in the same process, and its SOLID login sends the
  password without checking the server's certificate (`verify=False`).
- Of the public endpoints configured in 2022, `sophox.org` answered queries in December 2026,
  and `overpass.kumi.systems` answered with an error instead of data. `geoqb_plots.py` uses
  that Overpass server directly, whatever `overpass_endpoint` says.

<!-- TOC --><a name="modules"></a>
## Modules

The library lives in `geoanalysis/geoqb/`:

| Module | Purpose |
|---|---|
| `geoqb_layers.py` | Layer definitions and their queries |
| `sample_data/sample_layers.py` | The 2022 demo layer stack that `gql create` and `gql ingest` use: transport, lifestyle, environment, leisure and services, each as a positive and a negative layer group |
| `geoqb_workspace.py` | The local workspace folder (`GEOQB_WORKSPACE`) |
| `geoqb_h3.py` | H3 indexing helpers |
| `geoqb_osm_pandas.py`, `geoqb_sophox.py`, `osm_sparql_queries.py` | OpenStreetMap data via Overpass and Sophox SPARQL |
| `geoqb_tg.py`, `geoqb_tg_layer_extract.py`, `geoqb_tg_layer_tag_histogram.py` | TigerGraph connection, loading and extraction |
| `geoqb_profiles.py`, `calc_impact_score.py` | Profiles and the impact score |
| `graph_analyser.py`, `geoqb_plots.py` | Node2Vec, clustering and plots |
| `geoqb_kafka.py`, `data4good/`, `geoqb_zipcodes.py`, `tebiS3Store/` | Kafka topics, population data, ZIP codes (the list it reads is not included, see [Third-party files](#third-party-files)), S3 storage |
| `cli/` | Helpers for `gqblend` |
| `mtf/` | Experimental TensorFlow calculations of potential layers |
| `reverse_geo_coding.py`, `osm_sparql_experiments.py` | Experiments. `reverse_geo_coding.py` needs `reverse_geocoder`, which `requirements.txt` does not list. |

`geoanalysis/utils/` holds a download helper, a clipboard helper and the word clouds.

pyGeoQB expects a TigerGraph graph named `OSMLayers_Demo6a` with the installed queries
`loadLayer` and `loadAll`. Nothing in pyGeoQB creates them; see
[step 0](#0-setup-the-graph-database-with-osm-graph-structure). The queries are in
`geoanalysis/gsql/` and, with the graph schema, in the GraphStudio export
`graph_studio_solution/export_952978104.tar.gz`. GSQL is described in TigerGraph's
[GSQL reference](https://docs.tigergraph.com/gsql-ref/current/intro/).

---
<!-- TOC --><a name="preparation"></a>
## Preparation
Before you run the examples you need a TigerGraph instance with the graph `OSMLayers_Demo6a`
(see [step 0](#0-setup-the-graph-database-with-osm-graph-structure)).

The credentials for your TigerGraph applications are configured in the file _env/env.sh_ inside the _pyGeoQB_ folder. Git ignores it. It takes the name of the virtual environment as its first argument and activates it.

The following variables must be defined in your _env.sh_ file.
``` 
#!/bin/bash

source $1/bin/activate

### WORKSPACE path
#
# path must end with /
#
export GEOQB_WORKSPACE=/path/to/geoqb-playground/KGC-2022/
# gqws delete moves the workspace into this folder
export GEOQB_WORKSPACE_TC=/path/to/geoqb-trash/

### Overpass-API service - public OSM data service
export overpass_endpoint="https://overpass.kumi.systems/api/interpreter"

### Sophox - public OSM-RDF data service
export sophox_endpoint='https://sophox.org:443/sparql'

### TigerGraph cloud
export TG_URL=https://<your-solution>.i.tgcloud.io/
# the GSQL queries and the example scripts use this graph name
export GEOQB_TG_GRAPHNAME=OSMLayers_Demo6a
export TG_SECRET_ALIAS=...
export TG_SECRET=...
export TG_PASSWORD=...
export TG_USERNAME=...

### Tebi S3 - via boto3
export aws_access_key_id='...'
export aws_secret_access_key='...'
export s3_endpoint_url='https://s3.tebi.io'

### SOLID Cloud Data-POD
export SOLID_IDP='https://solidcommunity.net'
export SOLID_POD_ENDPOINT="https://xxx.solidcommunity.net"
export SOLID_USERNAME="..."
export SOLID_PASSWORD="..."

### Confluent Cloud - Kafka
export bootstrap_servers="..."
export security_protocol="SASL_SSL"
export sasl_mechanisms="PLAIN"
export sasl_username="..."
export sasl_password="..."

# Confluent Cloud - Schema Registry
export schema_registry_url="..."
export basic_auth_credentials_source="USER_INFO"
export basic_auth_user_info="...:..."
``` 

Population data is needed only by `gqblend asset` and by steps 2 and 3 of
[How to run the examples?](#how-to-run-the-examples). Nothing in pyGeoQB downloads it;
`gqws init` only prints a `wget` command. Download the file from the HDX
dataset
[Germany: High Resolution Population Density Maps + Demographic Estimates](https://data.humdata.org/dataset/germany-high-resolution-population-density-maps-demographic-estimates)
(HDX lists it as `population_deu.csv.zip`, about 267 MB) and save it as
`<GEOQB_WORKSPACE>/stage/data4good/population_deu_2019-07-01.csv.zip`; create the folder
first. The link in the `data4good` module still worked in December 2026.

<!-- TOC --><a name="how-to-use-the-cli"></a>
## How to use the CLI?

The CLI has three tools:

- **gqws** : for managing the workspace
- **gql** : for managing and processing layers
- **gqblend** : for simplified data blending

Additional tools for _linking to remote assets_ and for _graph query management_ were planned
but not built.

The tools are shell aliases for the scripts in `examples/`. The aliases use relative paths, so
run them from the `pyGeoQB` folder. Create the virtual environment `env1` and load the
aliases:

```bash
script/bootstrap.sh env1
source script/set_aliases.sh env1
```

| Tool | Purpose | Commands |
|------|---------|----------|
| `gqws` | Manage the workspace | `ls`, `init`, `describe`, `clear`, `delete` |
| `gql` | Manage and process layers | `ls`, `create`, `ingest`, `extract`, `calc-impact-score`, `clusters`; `rm` and `extract-all` are listed but not implemented |
| `gqblend` | Blend additional data into layers | `ls`, `asset`, `topic`; `init` and `clear` are listed but not implemented |

Every tool takes the command as its first argument, for example `gql ls`. Most commands ask
questions: `gql create`, `ingest`, `extract` and `calc-impact-score` ask for the location
(press Enter to take the one given on the command line), `create` also asks for the layer type
(Enter selects Sophox), `gql clusters` waits for Enter, and `gqws init`, `clear` and `delete`
want `Yes!` as confirmation.

Known problems, found by reading the code; the commands were not run for this revision:

- `gqws init` asks whether to reload the data assets. Any answer but `Yes!` ends with an
  error. `Yes!` empties the population file and prints a `wget` command to download it again;
  on a new workspace, where `stage/data4good/` does not exist yet, it ends with an error
  instead. The workspace folders are created either way.
- `gqws ls -f raw` and `-f stage` print only the workspace path. `gqws ls` without `-f` lists
  the layers and describes the population download without opening the file; until December
  2026 it opened `stage/data4good/population_deu_2019-07-01.csv.zip` for writing, which emptied
  it.
- `gql calc-impact-score` fails with pandas 2 or later (see [Setup today](#setup-today)).
- `gqblend topic` is a demo: it reads one message from a Kafka topic whose name starts with
  `GQ` and blends its fields `temp`, `p` and `dp` into the layer stack `Aue`, whatever you
  have loaded.
- `gqblend clear` lists the data assets, asks for a folder name and deletes nothing.

A first layer stack for Erfurt:

```bash
gqws init
gql create Erfurt
gql ingest Erfurt
gql calc-impact-score Erfurt
```

`gqws init` creates the workspace folders (and ends with an error, see above). `gql create`
loads the demo layer stack for Erfurt from Sophox into the workspace, `gql ingest` pushes it
into TigerGraph, and `gql calc-impact-score` computes the impact score from the layers in
TigerGraph.

To explore without TigerGraph, point `GEOQB_WORKSPACE` at the `KGC-2022/` folder of a
[geoqb-playground](https://github.com/GeoQB/geoqb-playground) clone (keep the trailing slash)
and run `gql ls`.

<!-- TOC --><a name="how-to-run-the-examples"></a>
## How to run the examples?

These are the 2022 demo scripts. They hard-code the graph name `OSMLayers_Demo6a`, their
places and some settings, so read and edit them before you run them. Run them from the
`pyGeoQB` folder.

<!-- TOC --><a name="0-setup-the-graph-database-with-osm-graph-structure"></a>
### 0. Setup the graph database with OSM-Graph structure.

pyGeoQB does not create the graph. The complete schema exists only in a TigerGraph
GraphStudio export, `graph_studio_solution/export_952978104.tar.gz` (TigerGraph 3.5, April
2022): the graph `OSMLayers_Demo6a` with all vertex and edge types, including `fact` and
`observed_at` for population data, and the queries `loadLayer`, `loadAll` and
`osm_tag_histogram`, which are also in `geoanalysis/gsql/`. Keep the graph name: the queries
and the scripts use it. The export now holds only GeoQB's own schema and queries; the
TigerGraph sample graph `MyGraph` and source files it used to contain were removed (see
[Third-party files](#third-party-files)). Importing it into a current TigerGraph was not
tried. If you try, use an empty instance: TigerGraph's
[documentation](https://docs.tigergraph.com/gui/current/graphstudio/export-and-import-solution)
warns that importing a solution can overwrite the current database, deleting its schemas,
loading jobs, queries and data files, and that this cannot be undone. Nothing in pyGeoQB
installs the queries (`geoqb_tg.installQueries` only prints "W.I.P."), and `gql extract`,
`calc-impact-score`, `clusters` and `gqblend` need them.

`examples/test_szenario_0.py`, listed here in 2022, sets nothing up: it lists the graphs and
counts the H3 cells per resolution. Its calls that would create a schema are commented out,
and that schema would lack `fact` and `observed_at`. As it is, it cannot import pyGeoQB:
line 12 adds `/` to the module path instead of `./`.

<!-- TOC --><a name="1-populate-the-graph-database-with-osm-data-from-sophox"></a>
### 1. Populate the graph database with OSM data from Sophox.
```
source env/env.sh env1; python3 examples/test_szenario_1.py
```

`test_szenario_1.py` loads the demo layer stack for Erfurt from Sophox and pushes it into
TigerGraph. The push reads the node and link files that `gql create` writes, so run
`gql create Erfurt` first; otherwise the script stops with `FileNotFoundError`.
`test_szenario_1a.py`, also listed here in 2022, loads nothing: it reads the metadata of
earlier Wismar layers (`md/Wi*_MD.json`), and its push into TigerGraph is commented out.

<!-- TOC --><a name="2-load-the-graph-layers-from-your-tigergraph-graph"></a>
### 2. Load the graph layers from your TigerGraph graph.
```
source env/env.sh env1; python3 examples/test_szenario_1d.py
```

Reads the positive and negative layers of the stacks `Helmershausen` and `Chorin` (`locs`,
line 73) from TigerGraph into `workspace/sample1d/` below the current folder, and blends
population data into their cells, which needs the downloaded population file (see
[Preparation](#preparation)). Set `locs` to the places you loaded.

<!-- TOC --><a name="3-additional-data-enrichment"></a>
### 3. Additional data enrichment.
```
source env/env.sh env1; python3 examples/experimental/test_szenario_2.py
```

Meant to show ZIP codes by location name and Data for Good population data on H3 cells. It
does not run: the postcode list it reads is not included (see
[Third-party files](#third-party-files)), and its population step merges on a column `Id`
that its input lacks (`KeyError`). It also needs the downloaded population file.

<!-- TOC --><a name="4-load-layers-from-the-overpass-api-experimental"></a>
### 4. Load layers from the Overpass API (experimental).
```
source env/env.sh env1; python3 examples/experimental/test_szenario_3.py
```

Queries ten amenity types for all of Germany from Overpass and writes metadata, raw responses
and plots to `./workspace/`; it ignores `GEOQB_WORKSPACE` and does not touch TigerGraph. It
does not run as it is: line 9 adds `../../../` to the module path, so it cannot import
pyGeoQB from the `pyGeoQB` folder, and it does not create the folders it writes to. The
Overpass server it uses answered with an error in December 2026 (see
[Setup today](#setup-today)).

<!-- TOC --><a name="x-apply-the-node2vec-algorithm"></a>
### X. Apply the Node2Vec algorithm.
```
source env/env.sh env1; python3 examples/test_szenario_2_graph_analysis.py
```

Exports the whole graph (query `loadAll`), computes Node2Vec embeddings and k-means clusters
and draws word clouds. The script ignores `TG_URL`, `TG_USERNAME` and `TG_PASSWORD` and
connects to the 2022 project host built into `geoqb_tg.initTG`; pass `hostname`, `username`
and `password` in line 65 as the other scripts do. `gql clusters` runs the same analysis with
the settings from `env.sh`.

The impact score of a location is computed by `gql calc-impact-score` and by
`examples/test_szenario_5_calc_impact_score.py`, which uses the location Bonn (`locs`,
line 81). Both fail with pandas 2 or later (see [Setup today](#setup-today)).

<!-- TOC --><a name="how-to-manage-a-workspace"></a>
# How to manage a workspace?

The GeoQB-workspace is a local folder in which all data files are persisted.
Such data is, e.g., responses from data providers, downloaded files, generated temporary data assets,
so that we can reuse previous responses efficiently.
This way we reduce the load on external services and we increase the speed of our development work.

You can configure the *GEOQB_WORKSPACE* variable in your _env.sh_ file. Point it to a temporary folder, to a shared drive, or to a locally available cloud storage volume.
```
### WORKSPACE path
export GEOQB_WORKSPACE=/path/to/geoqb-playground/KGC-2022/
```

Sharing workspace data through _SOLID pods_ was planned but not built. `geoqb_profiles.py` has
functions that store an impact profile in a SOLID pod and read it back; no script calls them.

[![img.png](docs/images/temp_logo_pg.png)](https://github.com/GeoQB/geoqb-playground)

GeoQB playground is a Github based data pod with example data used in our hackathon project.

<!-- TOC --><a name="analysis-results"></a>
# Analysis Results

![img.png](docs/graph-images/clusters-mixed-and-separated.png)

How isolated or how well mixed individual aspects are, is shown in the above image.


![img.png](docs/graph-images/induced-structure.png)

This figure highlights the "backbone" of the graph which represents the problem domains.

----

![img.png](docs/graph-images/img_wordclouds.png)

Word clouds reveal which "items" can be found within a close neighborhood.

The maps and figures show data derived from OpenStreetMap, © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright).

-------
<!-- TOC --><a name="project-story"></a>
# Project Story

<!-- TOC --><a name="inspiration"></a>
## Inspiration
In 2015 we have developed a method to measure the 'representation index' of topics in Wikipedia. Wikipedia has been used as a proxy to study human interaction with complex technical systems. Since then, I was hooked to the idea, of merging arbitrary public data in a geo-context. Creating a personalized map which represents either the geo-local representation of facts & things or even better, their impact on my personal profile became my goal - but without studying GIS systems, and Ontology design using OWL and RDF it was a hard challenge. We decided to develop a proper graph based data model on top of TigerGraph.

There is another element of inspiration to our project: Terraform.
What Terraform is for managing cloud infrastructure, GeoQB is for multi-layer graph data management.

<!-- TOC --><a name="what-it-does"></a>
## What it does
pyGeoQB is used to manage multiple graph layers from a variety of sources, using "layer definition queries". We keep the metadata in a data pod, so the data can be shared easily: a local folder or a versioned GitHub repository. Support for **SOLID data pods** was planned but not built.

<!-- TOC --><a name="how-we-built-it"></a>
## How we built it
The initial version is a Python package for Python3. No active service is needed. This allows you using it in your own applications, e.g., in Flask applications, or in Jupyter notebooks, or in Google Colab.

<!-- TOC --><a name="challenges-we-ran-into"></a>
## Challenges we ran into
<!-- TOC --><a name="challenge-1-"></a>
### Challenge 1 ###
One challenge is the absence of standards for managing data from multiple domains. We do not intend to engineer more ontologies, but rather, we want to reuse existing ontologies and hence, reusing existing triple stores should become easier in the future.

<!-- TOC --><a name="challenge-2-"></a>
### Challenge 2 ###
Mapping object data and metadata into the property graph depends on information about future use-cases and expected queries. Analysis algorithms, such as k-means clustering require vectors as input, rather than edges and nodes. We have to manage the integration of RDF data, property graphs, and ML library specific formats as fluent as possible.

<!-- TOC --><a name="challenge-3-"></a>
### Challenge 3 ###
Managing complex large distributed data structures requires easy traceability and transparency over all transformation steps. No matter what role you are in - analysts, algorithm developers, data product creators need transparency along the data processing pipelines - ideally they follow the FAIR data principles. But currently, no standards do exist.

<!-- TOC --><a name="challenge-4-"></a>
### Challenge 4 ###
Managing data updates requires a different approach - preferably, a continuous change event stream should be handled by the system, so that the modeled multi-layer graph can evolve over time. Real time data processing is crucial and will drive acceptance of future graph data applications.

<!-- TOC --><a name="accomplishments-that-were-proud-of"></a>
## Accomplishments that we're proud of
We were already able to automate the data ingestion from 3 different technical system into a multi-layer property graph, managed in a cloud based TigerGraph instance.
Using SPARQL and Overpass QL allows us to interact with a variety of public open data systems. Static data layers provided by the data for good project have been integrated. Managing the layer definition and additional domain data in a public data pod or in a Kafka topic allows us cloud native operations and to become Web3 - ready.  Users do not have to focus on managing files on their workstations, but rather utilize cloud technologies, and higher abstractions, such as the managed multi-layer graphs we provide.

<!-- TOC --><a name="what-we-learned"></a>
## What we learned
We learned a lot about using TigerGraph and pyTigerGraph. Mapping data from ER models and RDF data into the property graph data model was the most important domain we increased our experience.

Besides the improvement in the technical context, we also learned, that a lot of collaboration will be needed in the future. Data quality and a wide acceptance of public data can only win if users and providers of data come closer together. This holds for commercial systems, for public solutions used by the society, and also for research and free use-cases.

An inversion of control and active management of personal information, such as personal impact profiles, are important aspects of a data centric future. E.g., a personal impact profile allows context sensitive analysis and controlled personalization and customization of data products.

<!-- TOC --><a name="whats-next-for-geoqb"></a>
## What's next for GeoQB
With pyGeoQB we intend to provide a systematic quality analysis of available open data sources with a focus on ESG goals and sustainability information. The question is:
How can individuals know more about the sustainability aspects in their neighborhood, and its evolution.
Missing data can be seen as an indicator of missing awareness. Once the data reaches a critical mass, also awareness will grow, and positive action may start to change the way we interact with our world, using our public data.

---
<!-- TOC --><a name="third-party-files"></a>
# Third-party files

The Apache License of this repository covers the pyGeoQB code. A few things come from third
parties and are not covered by it.

Some diagrams in `docs/images/`, for example `img_2.png` and `Last screen.png`, show
TigerGraph's logo. No permission to use it is recorded, and the Apache License does not
cover it.

The population data that the `data4good` module reads is not stored here; it has to be
downloaded by hand from HDX into the workspace folder (see [Preparation](#preparation)). It is
licensed under CC BY 4.0; the credit it needs is in
[`workspace/README.md`](../workspace/README.md#sources-and-licenses).

These files, and third-party content inside them, were removed because no permission to share
them was recorded:

- From the GraphStudio export `graph_studio_solution/export_952978104.tar.gz`: three source
  files of TigerGraph (`ExprFunctions.hpp`, `ExprUtil.hpp`, `TokenBank.cpp`), each marked
  "Copyright (c) … TigerGraph Inc. All rights reserved."; the sample graph `MyGraph` of
  airports and flight routes with its loading jobs, queries, saved explorations and six icons;
  and the `Airport` vertex and `flight_route` edge they used. The export now holds only
  GeoQB's own schema and queries for the `OSMLayers_Demo6`, `OSMLayers_Demo6a` and
  `OSMLayers_Demo6b` graphs.
- `data/raw/German-Zip-Codes.csv`, the list of German postcodes that `geoqb_zipcodes.py`
  reads: a copy of the GitHub gist
  [German-Zip-Codes.csv](https://gist.github.com/jbspeakr/4565964) of January 2013, which
  names no license and no source for its data. Without it, `geoqb_zipcodes.py` and
  `examples/experimental/test_szenario_2.py` stop with `FileNotFoundError`.
- `docs/images/Places-like-this.png` and `Places-like-this-large.png`, an unused drawing
  marked "© semanpix.de".
- TigerGraph's GSQL reference card, which was in `docs/tigergraph/`. Use TigerGraph's
  [GSQL reference](https://docs.tigergraph.com/gsql-ref/current/intro/) instead.

---
<!-- TOC --><a name="resources"></a>
# Resources:
- https://github.com/GeoQB/geoqb
- https://journals.plos.org/plosone/article/authors?id=10.1371/journal.pone.0141892
- https://www.openstreetmap.org/
- https://www.wikidata.org/wiki/Wikidata:Main_Page
- https://www.tigergraph.com/
- https://dataforgood.facebook.com/
