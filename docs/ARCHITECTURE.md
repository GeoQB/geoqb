# Architecture

How the parts of GeoQB fit together and how data flows from OpenStreetMap to an answer.

## Components

```mermaid
flowchart LR
    Agent[AI agent] -- MCP over stdio --> MCP[geoqb-mcp]
    MCP -- REST, API key --> API[geoqb-api]
    Browser -- HTTP --> Web[geoqb-web]
    Web -- REST, login token --> API
    Script[curl, scripts, demo] -- REST, API key --> API
    API --> DB[(SQLite or PostgreSQL)]
    API -- Overpass QL --> OSM[Public Overpass servers]
```

| Component | Path | Technology | Role |
|---|---|---|---|
| API | [`geoqb-api/`](../geoqb-api/) | Python 3.10–3.12, FastAPI, SQLAlchemy, `h3` | The only place with logic: accounts, keys, quotas, layer building, all queries |
| MCP server | [`geoqb-mcp/`](../geoqb-mcp/) | Python ≥ 3.10, MCP Python SDK 2.x, `httpx` | Thin wrapper that turns 17 tools into API calls. No state, no logic of its own |
| Dashboard | [`geoqb-web/`](../geoqb-web/) | Next.js 16, React 19, TanStack Query, Tailwind, Leaflet | Preview UI: stacks, layer library, layer editor with preview |
| Demo | [`demo/`](../demo/) | Bash, Python | Starts the API locally and connects an agent |
| pyGeoQB | [`pyGeoQB/`](../pyGeoQB/) | Python, TigerGraph | The original 2022 library and CLI; not used by the components above |

The API, the dashboard and the agents all see the same data: whatever an agent builds appears
in the dashboard of the account that owns the key.

## Data flow

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant O as Overpass
    participant D as Database
    C->>A: POST /workspaces (center, radius, resolution)
    C->>A: POST /workspaces/{id}/layers (tags)
    A->>D: layer, status pending
    A-->>C: 201, layer
    Note over A: background task
    A->>D: cached answer for these tags and bbox?
    alt not cached or older than 24 h
        A->>O: Overpass QL (one request at a time, servers in turn)
        O-->>A: elements
        A->>D: cache answer
    end
    A->>D: features with H3 cell and value, status completed
    C->>A: POST /workspaces/{id}/query/score
    A->>D: load completed layers, count query
    A-->>C: scores, breakdown, provenance
```

1. **Stack.** A workspace with an area fixes center, radius and H3 resolution for its layers.
2. **Layer definition.** A layer stores its tags, bounding box (area plus 2 km margin),
   resolution and scoring parameters. Creating it returns at once with status `pending`.
3. **Building.** A FastAPI background task in the API process fetches the objects from
   Overpass, reduces each to a point, computes its H3 cell and value and stores it as a
   `LayerFeature`. Status goes `processing` → `completed` or `failed`. Uploaded layers skip
   this step.
4. **Query.** Each query loads all completed layers of the stack into memory, grouped by H3
   cell, and computes the answer. Nearby features are found by scanning the H3 cells within
   the search distance and then measuring the great-circle distance to each feature. Nothing
   is precomputed; every query works on the stored features.

The methods are described in [Methods](METHODS.md).

## Storage

The API uses one relational database through SQLAlchemy: SQLite for the demo and the tests,
PostgreSQL in the draft Docker setup. Tables (`geoqb-api/app/models.py`):

| Table | Content |
|---|---|
| `users` | Account, password hash, plan, status |
| `api_keys` | SHA-256 hash of each key, owner, expiry |
| `workspaces` | Name, area (center, radius, resolution) |
| `layers` | Definition, status, error, metadata including provenance |
| `layer_features` | One row per feature: OSM type and id, name, position, H3 cell, value, tags |
| `profiles` | Named weight sets per workspace |
| `overpass_cache` | Raw Overpass answers per tag set and bounding box |
| `layer_assets` | Layer definitions in a user's library: tags and counting settings without an area, with a version |
| `layer_asset_uses` | Which layer was built from which version of which definition |
| `usage_events` | Created layers and executed queries, for quotas |

Tables are created at startup with `create_all`. There are no migrations; see
[Development](DEVELOPMENT.md#database-schema-and-migrations).

Some columns are leftovers of an earlier plan and are not used: `workspaces.tigergraph_graphname`
(filled with a generated name, not connected to anything),
`users.stripe_customer_id`, `users.stripe_subscription_id`, `users.verification_token`.

## Limits that follow from the design

- **One process.** Layer building runs as a background task inside the API process, and the
  lock that serializes Overpass requests is per process. Several API processes or replicas
  would query Overpass in parallel and could get banned. Building is lost if the process
  stops mid-way; the layer then stays `processing` and needs a `reingest`.
- **In-memory queries.** A query loads the features of all layers of the stack. A stack with
  the 14 000 residential buildings of Erfurt answers in seconds on a laptop; very large stacks
  will be slow. `top-cells` refuses more than 50 000 candidate cells.
- **Previews block a request.** `POST /layer-preview` asks Overpass inside the HTTP request
  and waits for the same lock as building, so a preview of uncached tags can take minutes.
- **Shared public data source.** Build times and failures depend on public Overpass servers.

## What pyGeoQB is and is not

`pyGeoQB/` is the library and command-line tool from the 2022
[Graph for All hackathon](https://devpost.com/software/geoqb). It defines layers as SPARQL
(Sophox) or Overpass queries, indexes them on H3, loads them into TigerGraph Cloud and runs
graph analyses (Node2Vec embeddings, clustering) and an impact score on them. It can also
blend in Kafka topics and Data for Good population data and publish to SOLID pods.

The API is a new implementation of the core idea, layers on a shared H3 grid, without the
heavy dependencies:

| | pyGeoQB | API |
|---|---|---|
| Data source | Sophox SPARQL, Overpass | Overpass, uploaded points |
| Storage | TigerGraph Cloud, local workspace folder | SQLite or PostgreSQL |
| Analysis | Graph analytics, Node2Vec, clustering, impact score | Potential score with profiles, 2SFCA, Huff |
| Interface | Python scripts and shell aliases | REST, MCP, dashboard |

The API does not import pyGeoQB and does not use TigerGraph, although some settings and
column names still mention it. The profile weight range of −10 to 10 and the idea of
positive and negative layers come from pyGeoQB's impact score. pyGeoQB stays in the
repository as a reference and is not published; see [`pyGeoQB/README.md`](../pyGeoQB/README.md).
