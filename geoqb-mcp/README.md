# GeoQB MCP server

Lets an AI agent put together its own stack of layers for an area, have GeoQB build them from
OpenStreetMap and then ask questions about locations.

The server is a thin wrapper around the [GeoQB API](../geoqb-api/). It keeps no state and
contains no logic of its own. Status: preview, 19 tools, MCP Python SDK 2.x, Python 3.10 or
later.

The quickest way to try it is `demo/start.sh` in the repository root, which installs the
server, starts a local API and writes `.mcp.json` for you ([Getting started](../docs/GETTING_STARTED.md)).
How agents use GeoQB is described in [Agents](../docs/AGENTS.md); what the numbers mean in
[Methods](../docs/METHODS.md).

## Tools

| Tool | Purpose |
|------|---------|
| `geoqb_search_tags` | Find ready-made layer definitions for a topic |
| `geoqb_list_examples` | Ready-made example stacks, their questions and your copy |
| `geoqb_set_up_example` | Set up the example stack in your account, or rebuild the layers of your copy whose build failed or stopped |
| `geoqb_create_stack` | Create a stack for an area (center, radius and an H3 resolution from 7 to 10) |
| `geoqb_add_layer` | Add a layer and start building it |
| `geoqb_get_stack` | Show layers, build status, `needs_rebuild` and `build_stopped`, optionally wait for the build |
| `geoqb_list_stacks` | List your stacks |
| `geoqb_remove_layer`, `geoqb_delete_stack` | Clean up |
| `geoqb_layer_stats` | How much data each layer holds |
| `geoqb_top_cells` | Best or worst spots in the stack |
| `geoqb_describe_location` | What is around a point |
| `geoqb_score_locations` | Score and rank candidate locations |
| `geoqb_set_profile`, `geoqb_list_profiles` | Named weight sets for groups of people |
| `geoqb_compare_profiles` | Where two profiles disagree about an area |
| `geoqb_upload_layer` | Add your own points, e.g. residents as demand |
| `geoqb_supply_demand` | Is there enough supply for the demand (2SFCA) |
| `geoqb_market_shares` | Who wins which share, what would a new site capture (Huff) |

## Setup

You need a running GeoQB API and an API key. The server reads two environment variables:

| Variable | Default | |
|---|---|---|
| `GEOQB_API_URL` | `http://localhost:8000` | Base URL of the API, without `/api/v1` |
| `GEOQB_API_KEY` | none | API key (`gqb_…`) |

The server reads both only when it starts. After a new key or URL, for example after the demo
was reset, restart the agent (or its `geoqb` server). With an old key every tool answers with
error 401.

Install the server in its own virtual environment in `geoqb-mcp/`. It needs newer versions of
some packages than the API does, so do not share the API's environment. From the repository
root:

```bash
cd geoqb-mcp
```

```bash
python3.12 -m venv .venv   # or any Python 3.10 or later
```

```bash
.venv/bin/pip install -e .
```

Create an API key. If you have no account on the API yet, sign up first; the password needs at
least 8 characters:

```bash
curl -s -X POST http://localhost:8000/api/v1/auth/signup -H 'Content-Type: application/json' -d '{"email": "you@example.com", "password": "your-password", "full_name": "Your Name"}'
```

Log in to get a token:

```bash
curl -s -X POST http://localhost:8000/api/v1/auth/login -H 'Content-Type: application/json' -d '{"email": "you@example.com", "password": "your-password"}'
```

Then create the key with that token. The key is shown only once:

```bash
curl -s -X POST http://localhost:8000/api/v1/api-keys -H "Authorization: Bearer <token>" -H 'Content-Type: application/json' -d '{"name": "my-agent"}'
```

A new account is on the free plan, which with the API's defaults is too small for an agent; see
[Limits](#limits).

## Connect an agent

The server speaks MCP over stdio. For Claude Code, add it to `.mcp.json` in your project:

```json
{
  "mcpServers": {
    "geoqb": {
      "command": "/absolute/path/to/geoqb-mcp/.venv/bin/geoqb-mcp",
      "env": {
        "GEOQB_API_URL": "http://localhost:8000",
        "GEOQB_API_KEY": "gqb_..."
      }
    }
  }
}
```

Keep the key out of version control.

## Example agents

[`agents/lernort-analyst.md`](agents/lernort-analyst.md) is a role description for an agent
that looks for learning places in a city.

Without a role description, ask for "the GeoQB example": the agent sets up the example stack
with `geoqb_set_up_example` and can answer the questions it lists.

## Tests

The tests replace the API with a fake, so they need no running API. In `geoqb-mcp/`:

```bash
.venv/bin/pip install -e '.[test]'
```

```bash
.venv/bin/python -m pytest
```

## Limits

- An area may have a radius of at most 25 km, and a stack an H3 resolution from 7 to 10.
- Layers and queries count against the quota of the user who owns the API key. A new account
  is on the free plan, which with the API's defaults allows 5 layers in total and 100 queries
  a month (`FREE_PLAN_LAYER_LIMIT`, `FREE_PLAN_QUERY_LIMIT`; see
  [Configuration](../docs/CONFIGURATION.md#quotas)). The recorded learning-place run in
  [`demo/mcp/sample-run.md`](../demo/mcp/sample-run.md) builds 8 layers and makes 10 queries.
  Raise both limits for the API before you connect an agent, as `demo/start.sh` does (500 and
  100 000). Failed layers and stacks left in place keep their layer slots.
- Data comes from public Overpass servers, which are overloaded at times. A layer that fails
  to build reports why. Remove it and add it again, which usually works; adding it again
  without removing it leaves the failed layer in the stack. On the example's stack, call
  `geoqb_set_up_example` again instead: it builds the layer in place, so the profile keeps its
  weight for it.
- A build stops when the API process stops. `geoqb_get_stack` marks a layer that waits for
  such a build with `build_stopped` and does not wait for it. The layer is built only after it
  is removed and added again, or, on the example's stack, when `geoqb_set_up_example` is
  called again.
- OpenStreetMap is incomplete in places. A missing feature is not proof that nothing is there.
- Every object is one point: ways and areas count at the center of their bounding box, so a
  long road or a large park is near only around its middle.
- Distances are straight lines; weights, reaches and Huff exponents are assumptions.
- `geoqb_upload_layer` takes the points inside the tool call; the server cannot read a file or
  a URL. That suits up to a few hundred points. Upload larger data, such as a census grid, with
  `POST /api/v1/workspaces/{id}/layers/upload`
  ([Getting started](../docs/GETTING_STARTED.md#5-supply-demand-and-competition)) and give the
  agent the layer id.
- There is no tool to change a stack or a layer, rebuild a layer in place (`reingest`; only
  `geoqb_set_up_example` rebuilds the example's layers whose build failed or stopped), delete a
  profile, use the layer library or the preview (`/layer-assets`, `/layer-preview`), or manage
  API keys; use the API for those. A layer that is removed and added again gets a new id: set
  the profiles that used it again (`geoqb_set_profile`), or it has weight 0 there.

OpenStreetMap data is © OpenStreetMap contributors and available under the
[Open Database License](https://www.openstreetmap.org/copyright).
