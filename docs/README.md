# GeoQB documentation

Start with the [README](../README.md) for an overview and with
[Getting started](GETTING_STARTED.md) to run GeoQB.

## Using GeoQB

| Document | For | Language | Content |
|---|---|---|---|
| [Getting started](GETTING_STARTED.md) | everyone | English | Run the demo; set up the example; build and query a stack with curl and an agent, look at it in the dashboard; Overpass troubleshooting |
| [Concepts](CONCEPTS.md) | everyone | English | Stack and workspace, the example stack, layers, features and values, H3 cells, catalog, profiles, queries, provenance |
| [Methods](METHODS.md) | analysts, anyone who reports results | English | Potential score, 2SFCA, Huff: formulas as implemented, limitations, references |
| [API](API.md) | developers, script authors | English | Authentication, ownership, quotas, errors, endpoint list (generated) |
| [Agents](AGENTS.md) | people who connect agents | English | MCP server, workflow, tools, what agents should conclude |
| [Configuration](CONFIGURATION.md) | operators, developers | English | Every setting of API, dashboard, MCP server and demo |

## Building and running GeoQB

| Document | For | Language | Content |
|---|---|---|---|
| [Architecture](ARCHITECTURE.md) | developers | English | Components, data flow, storage, design limits, relation to pyGeoQB |
| [Development](DEVELOPMENT.md) | contributors | English | Layout, setup, tests, lint, migrations, catalog entries, MCP and dashboard development |
| [Deployment](DEPLOYMENT.md) | operators | English | State of the Docker, Kubernetes, Terraform and CI drafts; what a deployment needs |
| [Contributing](../CONTRIBUTING.md) | contributors | English | How to propose changes, checks before a pull request |
| [Releasing](../RELEASING.md) | maintainers | English | Release checklist, where versions live, proposed version scheme |
| [Changelog](../CHANGELOG.md) | everyone | English | Changes per release |
| [Security](../SECURITY.md) | everyone | English | Reporting vulnerabilities, known security properties |

## Components

| Document | For | Language | Content |
|---|---|---|---|
| [`geoqb-api/README.md`](../geoqb-api/README.md) | developers, operators | English | The REST API |
| [`geoqb-mcp/README.md`](../geoqb-mcp/README.md) | people who connect agents, developers | English | MCP server: tool reference and setup |
| [`geoqb-web/README.md`](../geoqb-web/README.md) | dashboard users, developers | English | Dashboard: what works, what is a design preview, map tiles |
| [`workspace/README.md`](../workspace/README.md) | anyone who reuses the sample data | English | Sample pyGeoQB output: files, sources, licenses and the credit they need |
| [`pyGeoQB/README.md`](../pyGeoQB/README.md) | pyGeoQB users | English | The original 2022 library (not published), its third-party files and the hackathon story |
| [`pyGeoQB/docs/QUICKSTART.md`](../pyGeoQB/docs/QUICKSTART.md) | pyGeoQB users | English | Setting up pyGeoQB with TigerGraph Cloud |
| [`pyGeoQB/geoanalysis/README.md`](../pyGeoQB/geoanalysis/README.md) | pyGeoQB users | English | Short package description that pyGeoQB's `setup.py` reads |

Deployment drafts (`docker-compose.dev.yml`, `docker-compose.prod.yml`, `k8s/`, `terraform/`)
have no README of their own; they are covered in [Deployment](DEPLOYMENT.md). The Docker demo
(`compose.yaml` in the repository root) is described in [`demo/README.md`](../demo/README.md).

## For the internal demo team (German)

These documents are written in German for the internal demo team and stay German.

| Document | Language | Content |
|---|---|---|
| [`demo/README.md`](../demo/README.md) | **German** | Starting and stopping the demo, list of demos, Overpass problems |
| [`demo/analysis/README.md`](../demo/analysis/README.md) | **German** | Location models demo for Erfurt; questions for the agent; what the demo does not show |
| [`demo/analysis/sample-report.md`](../demo/analysis/sample-report.md) | **German** | Recorded report of the Erfurt demo |
| [`demo/mcp/README.md`](../demo/mcp/README.md) | **German** | Scripted MCP demos: an agent builds and queries its stack (learning places in Erfurt and nine more target groups), live prompts, troubleshooting |
| [`demo/mcp/sample-run.md`](../demo/mcp/sample-run.md), [`demo/mcp/runs/`](../demo/mcp/runs/) | **German** | Recorded runs of the MCP demos |
| [`geoqb-mcp/agents/lernort-analyst.md`](../geoqb-mcp/agents/lernort-analyst.md) | **German** | Role description for the learning-place analyst agent |
| [`AGENT_OPERATIONS.md`](AGENT_OPERATIONS.md) | **German** | Concept for agent-based GeoQB operations: terms, architecture, guard rails, phases |
| [`UI_CONCEPT.md`](UI_CONCEPT.md) | **German** | Dashboard concept: the layer as a reusable definition, library, editor with preview, stack view, designed next screens, API changes |

## Conventions

- Repository documentation is in English; the documents above marked German stay German.
  The dashboard itself is in English; `UI_CONCEPT.md` gives the German terms with the
  English names used on screen.
- File names in `docs/` are upper case with underscores, for example `GETTING_STARTED.md`.
- "Stack" names the idea, "workspace" the API object ([Concepts](CONCEPTS.md#stack-and-workspace)).
- `docs/scripts/` holds tooling for the documentation, such as the generator of the endpoint
  table in [API](API.md).
