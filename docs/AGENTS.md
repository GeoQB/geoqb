# Agents

GeoQB is built so that AI agents can put together their own layer stacks and query them. This
page explains how that works. The tool reference is
[`geoqb-mcp/README.md`](../geoqb-mcp/README.md).

## How it works

An agent talks to the GeoQB MCP server (`geoqb-mcp/`) over stdio. The server turns each tool
call into one or two calls to the GeoQB API with an API key; only `geoqb_get_stack` with
`wait_seconds` asks for the layers every 3 seconds while it waits. It keeps no state and
contains no logic: quotas, ownership, building and all computations happen in the API, so an
agent sees the same stacks and gets the same answers as the dashboard and curl.

```
agent ──MCP──▶ geoqb-mcp ──REST + API key──▶ geoqb-api ──▶ Overpass, database
```

An agent never writes Overpass QL, SQL or H3 code. It chooses parameters: an area, catalog
entries or OpenStreetMap tags, weights and profiles.

## Connect an agent

The quickest way is the demo: `demo/start.sh` starts a local API, creates an API key for the
demo account and writes `.mcp.json` in the repository root. Claude Code, or any MCP client that
reads `.mcp.json`, started in the repository root gets the GeoQB tools. See
[Getting started](GETTING_STARTED.md#6-ask-an-agent).

For another API or account, install the server in its own virtual environment and configure
`GEOQB_API_URL` and `GEOQB_API_KEY` as described in the
[MCP server README](../geoqb-mcp/README.md#setup). The server reads both only when it starts:
after a new key or URL, restart the agent. With an old key every tool answers with error 401.

A new account is on the free plan. With the API's defaults that allows 5 layers in total and
100 queries a month ([Configuration](CONFIGURATION.md#quotas)). The recorded learning-place
run ([`demo/mcp/sample-run.md`](../demo/mcp/sample-run.md)) builds 8 layers and makes 10
queries. Raise `FREE_PLAN_LAYER_LIMIT` and `FREE_PLAN_QUERY_LIMIT` for the API before you
connect an agent, as `demo/start.sh` does (500 and 100 000), and remove failed layers and
stacks you no longer need: they keep their layer slots.

The key acts as its user: it has that user's quotas and the full rights of the account,
including creating and revoking API keys and deleting stacks
([Security](../SECURITY.md#security-properties-of-the-api)). The MCP server has no tools for
keys, but an agent that can send HTTP requests with the key can manage keys directly. Give
each agent its own key. When you revoke it, also check `GET /api-keys` for keys the agent may
have created.

## The workflow agents follow

The server sends these instructions to the agent when it connects (`INSTRUCTIONS` in
`geoqb-mcp/geoqb_mcp/server.py`), in short:

1. `geoqb_search_tags`: find catalog entries for the topic.
2. `geoqb_create_stack`: create a stack for an area (center, radius up to 25 km).
3. `geoqb_add_layer`: one layer per aspect; building runs in the background.
4. `geoqb_get_stack` with `wait_seconds`: wait until `ready` is true, which means that no
   layer is pending or processing any more, then check for failed layers.
5. Ask: `geoqb_layer_stats` first, then `geoqb_top_cells`, `geoqb_describe_location`,
   `geoqb_score_locations`.
6. Profiles for different groups: `geoqb_set_profile`, then `geoqb_top_cells`,
   `geoqb_score_locations` or `geoqb_compare_profiles` with the profile.
7. Supply and competition: upload demand with `geoqb_upload_layer` (or use the catalog's
   `residential_buildings` proxy), then `geoqb_supply_demand` (2SFCA) or
   `geoqb_market_shares` (Huff). A demand layer also counts in scores like any other layer,
   so it gets weight 0 (`geoqb_upload_layer` and `geoqb_add_layer` both take a `weight`).

When the user asks for an example or a place to start, `geoqb_set_up_example` takes the place
of steps 1 to 3: it sets up the example stack "Learning places in Erfurt" in the account and
returns what it shows and the questions it answers, each with the query and its arguments.
Asking again creates no second copy; it builds again the copy's layers whose build failed or
stopped (the API was stopped during the build; `geoqb_get_stack` shows `build_stopped` true for
such a layer). It does not add back deleted layers or restore a changed or deleted profile: to
start over, delete the stack with `geoqb_delete_stack` and set the example up again. The
example's profile gives its weights by catalog id (`weights_by_catalog_id`); the stack's
profiles weigh its layers by layer id, as `geoqb_set_profile` takes them.

`geoqb_upload_layer` takes the points inside the tool call, and the MCP server cannot read a
file or a URL. That suits up to a few hundred points. Upload larger data, such as a census
grid, with `POST /api/v1/workspaces/{id}/layers/upload`
([Getting started](GETTING_STARTED.md#5-supply-demand-and-competition)) and give the agent the
layer id.

`geoqb_create_stack` takes an H3 resolution from 7 to 10; the API refuses others (422). Its
description recommends 9 or finer for `geoqb_supply_demand` and `geoqb_market_shares`, which
place the demand of a cell at its center ([Concepts](CONCEPTS.md#h3-cells)).

A failed layer, or one whose build stopped (`build_stopped` true), is removed with
`geoqb_remove_layer` and added again; adding it again without removing it leaves the failed
layer in the stack, where it keeps a layer slot. On the example's stack, agents call
`geoqb_set_up_example` again instead, which builds the layer again in place, so the profile
keeps its weight for it. `geoqb_get_stack` does not wait for layers whose build stopped. Layers
that are not ready are left out of answers and listed under `layers_not_ready`; for a failed
layer the note says that it stays out until a rebuild succeeds. Agents are told to cite the
source, license and fetch time from the `provenance` block. A layer with `needs_rebuild` true
there was changed after its data was fetched, so the answer used its old data;
`geoqb_get_stack` shows the same flag.

## The 19 tools

| Group | Tools |
|---|---|
| Explore | `geoqb_search_tags` |
| Examples | `geoqb_list_examples`, `geoqb_set_up_example` |
| Compose and build | `geoqb_create_stack`, `geoqb_add_layer`, `geoqb_upload_layer`, `geoqb_get_stack`, `geoqb_list_stacks`, `geoqb_remove_layer`, `geoqb_delete_stack` |
| Ask | `geoqb_layer_stats`, `geoqb_top_cells`, `geoqb_describe_location`, `geoqb_score_locations` |
| Profiles | `geoqb_set_profile`, `geoqb_list_profiles`, `geoqb_compare_profiles` |
| Supply and demand | `geoqb_supply_demand`, `geoqb_market_shares` |

Some API functions have no tool: changing a stack or a layer, rebuilding a layer in place
(`reingest`), deleting a profile, the layer library and preview (`/layer-assets`,
`/layer-preview`), and API key management. Agents remove and add a layer instead of changing
or rebuilding it. The layer added again gets a new id, and profiles refer to layers by id: set
every profile that used the old layer again with the new id (`geoqb_set_profile`), or the
layer has weight 0 in it. For the example, `geoqb_set_up_example` rebuilds failed and stopped
layers in place, so its profile still refers to them.

## What agents should and should not conclude

Answers are only as good as the data and the assumptions behind them. A good agent:

- checks `geoqb_layer_stats` before it trusts a layer: few features can mean wrong tags or
  gaps in OpenStreetMap;
- says that distances are straight lines and that weights, reaches and Huff exponents are
  assumptions;
- does not treat a missing feature as proof that nothing is there;
- does not read a count of features as a count of places: OpenStreetMap often maps one stop
  as several objects (stop positions and platforms), see [Methods](METHODS.md#7-limitations);
- compares scores only within one weighting: each repelling layer lowers the best possible
  score (with weights +1 and −1 it is 0.5), so a score well below 1 can be the best there is
  ([Methods](METHODS.md#combining-layers));
- knows that every object is one point: ways and areas count at the center of their bounding
  box, so a long road, a large park or an industrial area is near only around its middle.
  Repelling layers such as `major_roads` and `industry` are understated, and distances to
  large sites are often too long;
- treats results near the edge of the area with care when `reach_m`, `catchment_m` or
  `max_distance_m` is larger than the 2 km data margin;
- says when the data was fetched (`fetched_at` in `provenance`): a layer holds the data from
  the time it was built, and Overpass answers are cached for up to 24 hours;
- names the profile and parameters it used and cites "© OpenStreetMap contributors, ODbL".

The full list of limitations is in [Methods](METHODS.md#7-limitations).

## Role descriptions and concept (German)

The agents for the internal demos are described in German:

- [`geoqb-mcp/agents/lernort-analyst.md`](../geoqb-mcp/agents/lernort-analyst.md): an agent
  that looks for learning places in a city, for a team that plans learning journeys. Use it as
  a system prompt or task description.
- [`docs/AGENT_OPERATIONS.md`](AGENT_OPERATIONS.md): the concept behind agent-based
  operations, the guard rails and the phases of the work.
- [`demo/mcp/`](../demo/mcp/README.md): scripted MCP walkthroughs that play an agent's tool
  calls step by step: the learning-place analysis for Erfurt and nine more target groups
  (sales, real estate, events, office search, retail, childcare, parcel stations, marketing),
  each with a recorded run, plus prompts for a live agent.
- [`demo/analysis/`](../demo/analysis/): a scripted run of the three models for Erfurt with a
  recorded report, and questions to ask an agent afterwards.
