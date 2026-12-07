# Project Setup & Quickstart

> These are the 2022 setup instructions for [pyGeoQB](../README.md), the original library. It
> is not published and needs TigerGraph Cloud. The steps were not run again for this revision;
> known problems with today's package versions are listed under
> [Setup today](../README.md#setup-today). For the current GeoQB (API, MCP server, demo) see
> [Getting started](../../docs/GETTING_STARTED.md).

## Step 1
Create your TigerGraph application in the TigerGraph cloud.

![img.png](images/quickstart/img01.png)

pyGeoQB does not create its graph. Create the graph `OSMLayers_Demo6a` and install its
queries yourself; [step 0](../README.md#0-setup-the-graph-database-with-osm-graph-structure)
in the README says where the schema and the queries are.

## Step 2
Clone the pyGeoQB project.

```
git clone https://github.com/GeoQB/geoqb
```

## Step 3
Create your project data workspace. 

You can use a local folder, or even clone the playground project.
```
git clone https://github.com/GeoQB/geoqb-playground
```

## Step 4
Create your personal _env.sh_ file in the folder _env_ inside the _pyGeoQB_ folder you just
cloned. Git ignores it. It takes the name of the virtual environment as its first argument.

The variables it must set are listed under [Preparation](../README.md#preparation) in the
README, together with the population file that some examples need.

## Step 5 : Setup your virtual environment and install dependencies
Using the provided **bootstrap.sh** script you create a virtual environment.
We activate it and install the required libraries.

In the following example we use **env1** as name of our virtual environment. 

Run it from the `pyGeoQB` folder. It uses Homebrew to install `curl`; on Linux, remove that
line and install `curl` with your package manager. Edit `requirements.txt` first, or the
install fails; [Setup today](../README.md#setup-today) lists the changes.

```
cd geoqb/pyGeoQB
script/bootstrap.sh env1
```

To check your **env.sh** file, load it and connect to TigerGraph:

```
source env/env.sh env1; python3 examples/test_szenario_1a.py
```

`test_szenario_1a.py` creates the workspace folders, connects to TigerGraph and prints the
connection and that it received an API token, valid for an hour; the token itself is not
printed. It loads no data.

## Step 6 : Use the CLI for working with your multi-layer graph

We provide aliases for the CLI command. You can initialize those using the following shell script;

```
source script/set_aliases.sh env1
```

The commands, and which of them are not implemented, are listed in the README under
[How to use the CLI?](../README.md#how-to-use-the-cli).
