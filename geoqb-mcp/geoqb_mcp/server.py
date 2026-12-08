"""
MCP server for GeoQB.

Lets an agent put together its own stack of layers for an area, have GeoQB build
them from OpenStreetMap and then ask questions about locations. The server holds
no state and no logic of its own: every tool is one or two calls to the GeoQB API,
except geoqb_get_stack with wait_seconds, which asks for the layers every 3 seconds
while it waits.

Configuration (environment variables):
    GEOQB_API_URL   Base URL of the GeoQB API, default http://localhost:8000
    GEOQB_API_KEY   API key created with POST /api/v1/api-keys
"""

import logging
import os
import time
from typing import Any, Dict, List, Optional

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

API_URL = os.environ.get("GEOQB_API_URL", "http://localhost:8000").rstrip("/")
API_KEY = os.environ.get("GEOQB_API_KEY", "")

INSTRUCTIONS = """\
GeoQB answers questions about places by combining layers of OpenStreetMap data.

When the user asks for an example, a demo or a place to start,
geoqb_set_up_example creates a ready-made stack in the account and says
which questions it answers; geoqb_list_examples lists the examples. Then
continue with step 4. If a layer of the example failed to build, or its
build stopped because the API was restarted (build_stopped true in
geoqb_get_stack), call geoqb_set_up_example again: it builds those layers
again. It does not add back deleted layers or restore a changed or deleted
profile; to start over, delete the stack with geoqb_delete_stack and call it
again.

Typical workflow:
1. geoqb_search_tags: find layer definitions for the topic.
2. geoqb_create_stack: create a stack for an area (center and radius).
3. geoqb_add_layer: add one layer per aspect. Building runs in the background.
4. geoqb_get_stack with wait_seconds: wait until ready is true, which means
   that no layer is pending or processing any more. Then check each layer's
   status: a failed layer has an error_message.
5. Ask: geoqb_layer_stats, geoqb_top_cells, geoqb_describe_location,
   geoqb_score_locations.
6. To see an area through the eyes of different groups, define profiles with
   geoqb_set_profile and use them in geoqb_top_cells, geoqb_score_locations
   and geoqb_compare_profiles.
7. For questions about enough supply or about competition you need a demand
   layer (people per place), usually from geoqb_upload_layer. Then use
   geoqb_supply_demand (is there enough, where is it short) or
   geoqb_market_shares (who wins the demand, what would a new site capture).
   A demand layer also counts in scores like any other layer, so give it
   weight 0 when you upload or add it.

When a layer failed because the data source was overloaded, or its build
stopped (build_stopped true), remove it with geoqb_remove_layer and add it
again. Adding it again without removing it leaves the failed layer in the
stack. For the example's stack, call geoqb_set_up_example again instead: it
builds the layer again in place, so the profile keeps its weight for it. The
example's stack is the one whose id geoqb_list_examples returns as stack_id;
check that before removing a layer, because a re-added layer gets a new id and a
profile that weighed the old one (as the example's profile does) then counts the
new layer with weight 0. Layers that are not completed are left out of answers
and listed under layers_not_ready.

Data comes from OpenStreetMap, which is incomplete in places: a missing feature
is not proof that nothing is there. Every object counts as one point: a road, a
park or an industrial area counts at the center of its bounding box, so it is
near only around its middle. Distances are straight lines, and weights, reaches
and the Huff exponents are assumptions; say which you used. Mention the source,
the license and the fetch time (fetched_at) from the provenance block when you
report results. A layer with needs_rebuild true there was changed after its data
was fetched: its name and tags show the new definition, but the answer used the
old data.
"""

# One log line per API call would drown the agent host's log
logging.getLogger("httpx").setLevel(logging.WARNING)

mcp = MCPServer(name="geoqb", instructions=INSTRUCTIONS)


class GeoQBError(ToolError):
    """An error the agent can act on. ToolError messages are passed to the agent."""


def _call(method: str, path: str, **kwargs) -> Any:
    """Call the GeoQB API and turn failures into readable messages."""
    if not API_KEY:
        raise GeoQBError(
            "GEOQB_API_KEY is not set. Create a key with POST /api/v1/api-keys "
            "and start the server with it."
        )
    try:
        response = httpx.request(
            method,
            f"{API_URL}/api/v1{path}",
            headers={"X-API-Key": API_KEY},
            timeout=60,
            **kwargs,
        )
    except httpx.HTTPError as exc:
        raise GeoQBError(f"GeoQB API at {API_URL} is not reachable: {exc}") from exc

    if response.status_code == 204:
        return None
    if response.status_code >= 400:
        try:
            detail = response.json().get("detail")
        except ValueError:
            detail = response.text[:300]
        if isinstance(detail, list):
            # Validation errors: keep the field and the message
            detail = "; ".join(
                f"{'.'.join(str(p) for p in item.get('loc', []))}: {item.get('msg')}"
                for item in detail
            )
        raise GeoQBError(f"GeoQB API error {response.status_code}: {detail}")
    return response.json()


def _layer_summary(layer: dict) -> dict:
    return {
        "layer_id": layer["id"],
        "name": layer["name"],
        "tags": layer["tags"],
        "polarity": layer["polarity"],
        "weight": layer["weight"],
        "reach_m": layer["reach_m"],
        "max_count": layer["max_count"],
        "status": layer["status"],
        "feature_count": layer["feature_count"],
        "error_message": layer["error_message"],
        # The definition changed after the data was fetched; see geoqb_get_stack
        "needs_rebuild": bool((layer.get("metadata") or {}).get("needs_rebuild")),
        # Pending or processing, but no build runs for it any more; see geoqb_get_stack
        "build_stopped": bool(layer.get("build_stopped")),
    }


def _stack_summary(workspace: dict) -> dict:
    return {
        "stack_id": workspace["id"],
        "name": workspace["name"],
        "description": workspace["description"],
        "center_lat": workspace["center_lat"],
        "center_lon": workspace["center_lon"],
        "radius_km": workspace["radius_km"],
        "resolution": workspace["resolution"],
        "layer_count": workspace["layer_count"],
    }


# ---------------------------------------------------------------------------
# Explore
# ---------------------------------------------------------------------------


@mcp.tool()
def geoqb_search_tags(query: Optional[str] = None, topic: Optional[str] = None) -> dict:
    """Find ready-made layer definitions for a topic.

    Use this before adding layers, to get valid OpenStreetMap tags.

    Args:
        query: Free text in English or German, up to 100 characters, e.g.
            "library" or "bibliothek". Each word counts as a whole word, also in
            the plural, or else as part of a compound such as "Stadtbibliothek".
        topic: Restrict to one topic. Call without arguments to see all topics.

    Returns entries with id, label, tags and suggested polarity, reach_m,
    max_count and value_tag. Pass them to geoqb_add_layer together with a name. The topic
    "demand" holds a proxy for where people live, for geoqb_supply_demand and
    geoqb_market_shares when no population data is at hand. Add it with weight
    0, or it counts in scores like any other layer.
    """
    params = {k: v for k, v in {"q": query, "topic": topic}.items() if v}
    return _call("GET", "/catalog/tags", params=params)


# ---------------------------------------------------------------------------
# Examples
# ---------------------------------------------------------------------------


def _example_summary(example: dict) -> dict:
    return {
        "example_id": example["id"],
        "name": example["name"],
        "summary": example["summary"],
        "description": example["description"],
        "area": {
            "center_lat": example["center_lat"],
            "center_lon": example["center_lon"],
            "radius_km": example["radius_km"],
            "resolution": example["resolution"],
        },
        "layers": [
            {
                "name": layer["name"],
                "catalog_id": layer["catalog_id"],
                "role": layer["role"],
            }
            for layer in example["layers"]
        ],
        # The definition's weights refer to the layers by catalog id; a stack's
        # profiles refer to its layers by layer id.
        "profiles": [
            {
                "name": profile["name"],
                "description": profile["description"],
                "weights_by_catalog_id": profile["weights"],
            }
            for profile in example["profiles"]
        ],
        "questions": example["questions"],
        "stack_id": example["workspace_id"],
    }


@mcp.tool()
def geoqb_list_examples() -> dict:
    """List ready-made example stacks that can be set up in your account.

    Each example says what it shows, which layers and profiles it creates and
    which questions it answers. A profile's weights_by_catalog_id refer to the
    layers by catalog_id. stack_id is your copy of the example, or null if you
    have none; geoqb_set_up_example creates it.
    """
    return {"examples": [_example_summary(e) for e in _call("GET", "/examples")]}


@mcp.tool()
def geoqb_set_up_example(example_id: str = "learning-places-erfurt") -> dict:
    """Set up a ready-made example stack in your account, as a starting point.

    Use it when the user asks for an example, a demo or a place to start. The
    example "learning-places-erfurt" is a stack for 2 km around the old town
    of Erfurt with community centers, libraries, public transport and cafés,
    and the profile "lernreise", for a team that looks for places and people
    for a learning journey. If the account already has the example, nothing
    is created and its stack is returned (created: false). Layers of it whose
    build failed, or stopped because the API was restarted, are built again.
    Deleted layers are not added back, and a changed or deleted profile is not
    restored: to start over, delete the stack with geoqb_delete_stack and call
    this again.

    The layers build in the background, from seconds to a few minutes, and
    count against the layer quota. If there is no room for its layers, tell
    the user and let them choose what to delete; do not delete stacks or
    layers on your own. Call geoqb_get_stack with wait_seconds before asking
    questions. example.questions lists what the example answers, each with a
    query and its arguments: "stats" is geoqb_layer_stats, "top-cells"
    geoqb_top_cells, "describe" geoqb_describe_location and "score"
    geoqb_score_locations. Pass the arguments together with the stack_id.
    example.profiles gives the example's weights by catalog id;
    stack.profiles are the stack's profiles, with weights by layer id as
    geoqb_set_profile takes them.

    Args:
        example_id: An example from geoqb_list_examples.
    """
    data = _call("POST", f"/examples/{example_id}")
    stack = _stack_summary(data["workspace"])
    stack["layers"] = [_layer_summary(layer) for layer in data["layers"]]
    stack["profiles"] = data["profiles"]
    return {
        "created": data["created"],
        "example": _example_summary(data["example"]),
        "stack": stack,
    }


# ---------------------------------------------------------------------------
# Compose and build
# ---------------------------------------------------------------------------


@mcp.tool()
def geoqb_create_stack(
    name: str,
    center_lat: float,
    center_lon: float,
    radius_km: float,
    resolution: int = 9,
    description: Optional[str] = None,
) -> dict:
    """Create a stack: an empty set of layers for one area.

    All layers added later cover this area on the same H3 grid, which makes
    them comparable. Their data is loaded for the square around the area, at
    least 2 km beyond the radius, so that places near the edge are scored with
    what lies just outside. Results near the edge are less complete when a
    reach, catchment_m or max_distance_m is above 2000 m; geoqb_supply_demand
    and geoqb_market_shares also leave out demand outside the radius.

    Args:
        name: Short name, e.g. "Learning places Erfurt".
        center_lat: Latitude of the area's center.
        center_lon: Longitude of the area's center.
        radius_km: Radius of the area. At most 25 km; a city fits in 5 to 15 km.
        resolution: H3 resolution, 7 to 10. 9 (cells about 350 m across) suits
            cities, 8 (about 920 m) regions, 10 (about 130 m) neighborhoods.
            geoqb_supply_demand and geoqb_market_shares place demand at cell
            centers, up to about 530 m away at 8, so use 9 or finer for them.
        description: What the stack is for.
    """
    workspace = _call(
        "POST",
        "/workspaces",
        json={
            "name": name,
            "description": description,
            "center_lat": center_lat,
            "center_lon": center_lon,
            "radius_km": radius_km,
            "resolution": resolution,
        },
    )
    return _stack_summary(workspace)


@mcp.tool()
def geoqb_add_layer(
    stack_id: str,
    name: str,
    tags: Dict[str, str],
    polarity: str = "positive",
    weight: float = 1.0,
    reach_m: Optional[float] = None,
    max_count: int = 3,
    value_tag: Optional[str] = None,
) -> dict:
    """Add a layer to a stack and start building it from OpenStreetMap.

    Building takes from a few seconds to a few minutes. Check progress with
    geoqb_get_stack.

    Args:
        stack_id: The stack to add the layer to.
        name: What the layer shows, e.g. "Libraries".
        tags: OpenStreetMap tags. An object matches if any tag matches.
            Use "a|b" for alternative values and "*" for any value, e.g.
            {"amenity": "library"} or {"tourism": "museum|gallery"}.
        polarity: "positive" if being near these places is good for the
            question at hand, "negative" if it is bad.
        weight: Importance of the layer in scores, relative to the others,
            0 to 100. Use polarity, not the weight, for a repelling layer.
            0 keeps the layer out of scores unless a profile or the weights of
            geoqb_score_locations give it one, e.g. for a demand layer.
        reach_m: Distance at which a place of this kind stops mattering, at
            most 10000. Short for everyday places (a café: 500), long for rare
            ones (a university: 2500). geoqb_search_tags suggests a value.
            Without it the reach given in a query applies.
        max_count: How many of the nearest places count in a score, 1 to 5.
            Use 1 when one is enough (a hospital), more when choice matters.
        value_tag: OpenStreetMap tag whose number is the size of a place, e.g.
            "beds" or "capacity". Only needed for geoqb_supply_demand and
            geoqb_market_shares; places without the tag count as 1.
    """
    layer = _call(
        "POST",
        f"/workspaces/{stack_id}/layers",
        json={
            "name": name,
            "layer_type": "agent",
            "tags": tags,
            "polarity": polarity,
            "weight": weight,
            "reach_m": reach_m,
            "max_count": max_count,
            "value_tag": value_tag,
        },
    )
    return _layer_summary(layer)


@mcp.tool()
def geoqb_get_stack(stack_id: str, wait_seconds: int = 0) -> dict:
    """Show a stack and the build status of its layers.

    Args:
        stack_id: The stack to look at.
        wait_seconds: Wait up to this long (at most 120) for layers that are
            still being built. Use it after adding layers instead of polling.

    Layer status is one of pending, processing, completed, failed. ready is
    true when no layer is pending or processing any more. That includes
    failed layers, so check each layer's status and error_message. ready is
    false when the time ran out first; call again to wait longer.

    needs_rebuild is true for a layer whose tags, area, resolution or size tag
    (value_tag) changed (in the dashboard or the API) after its data was
    fetched. Until it is built again, answers use the old data.

    build_stopped is true for a layer that is pending or processing but whose
    build no longer runs, because the API was stopped or restarted during it.
    It stays like that until it is built again (see the instructions), so the
    wait ends early when only such layers are left; ready stays false.

    To tell the example's own copy from other stacks, compare stack_id with the
    stack_id geoqb_list_examples returns for the example.
    """
    deadline = time.monotonic() + max(0, min(wait_seconds, 120))
    while True:
        layers = _call("GET", f"/workspaces/{stack_id}/layers")
        building = [
            layer for layer in layers if layer["status"] in ("pending", "processing")
        ]
        running = [layer for layer in building if not layer.get("build_stopped")]
        if not running or time.monotonic() >= deadline:
            break
        time.sleep(3)

    stack = _stack_summary(_call("GET", f"/workspaces/{stack_id}"))
    stack["ready"] = not building
    stack["layers"] = [_layer_summary(layer) for layer in layers]
    return stack


@mcp.tool()
def geoqb_list_stacks() -> dict:
    """List your stacks."""
    return {"stacks": [_stack_summary(w) for w in _call("GET", "/workspaces")]}


@mcp.tool()
def geoqb_remove_layer(stack_id: str, layer_id: str) -> dict:
    """Remove a layer and its data from a stack.

    A layer you add back gets a new id, so a profile that weighted the removed
    layer (as the example's profile does) counts the new one with weight 0 until
    you set the profile again for the new id with geoqb_set_profile. For the
    example's stack (see geoqb_list_examples), geoqb_set_up_example rebuilds a
    failed or stopped layer in place and keeps its weight.
    """
    _call("DELETE", f"/workspaces/{stack_id}/layers/{layer_id}")
    return {"removed": layer_id}


@mcp.tool()
def geoqb_delete_stack(stack_id: str) -> dict:
    """Delete a stack with all its layers. This cannot be undone."""
    _call("DELETE", f"/workspaces/{stack_id}")
    return {"deleted": stack_id}


# ---------------------------------------------------------------------------
# Ask
# ---------------------------------------------------------------------------


@mcp.tool()
def geoqb_layer_stats(stack_id: str) -> dict:
    """How much data each layer holds and how it is spread over the area.

    Check this first after building: a layer with very few features may mean
    the topic is rare there, the tags are wrong or OpenStreetMap is incomplete.
    """
    return _call("GET", f"/workspaces/{stack_id}/query/stats")


@mcp.tool()
def geoqb_top_cells(
    stack_id: str,
    limit: int = 10,
    order: str = "best",
    reach_m: float = 1000,
    profile: Optional[str] = None,
    layer_id: Optional[str] = None,
) -> dict:
    """Find the best or worst spots in a stack.

    Scores the H3 cells that hold a place of any layer, plus the ring of cells
    around them, inside the stack's area. Scores range from -1 to 1. Returns the
    top cells with their coordinates and the contribution of each layer. Follow
    up with geoqb_describe_location to see what is actually there.

    How the score works: every layer has a potential between 0 and 1 at a
    spot. Its nearest places count (up to the layer's max_count, each half as
    much as the one before; more places do not raise it), faded with distance
    to zero at the layer's reach. A potential of 1 needs max_count places
    right at the spot. Each layer's contribution is its signed weight times
    its potential, and the score is the sum of the contributions divided by
    the sum of |weight| over the layers with a non-zero weight.

    The score reaches 1 only when every such layer attracts and has a
    potential of 1. Each repelling layer lowers the best possible score to
    the sum of the attracting weights divided by the sum of all |weight|:
    0.5 for +1 and -1, 0.33 for +1 and -2, even where no repelling place is
    near. 0 means nothing is in reach, or attraction and repulsion cancel
    out. So compare scores only within one weighting (the layers' own
    weights or one profile). Distances are straight lines.

    Args:
        stack_id: The stack to search.
        limit: Number of cells to return, at most 50.
        order: "best" or "worst". Both rank only the cells described above, so
            "worst" lists weak cells next to places, never spots far from every
            place; check such gaps with geoqb_score_locations.
        reach_m: Reach for layers that have none of their own, at most 10000.
            About 800 m is a ten-minute walk.
        profile: Name of a profile (see geoqb_set_profile) whose weights to use
            instead of the layers' own.
        layer_id: Rank by this layer only, with its own or the profile's
            weight; the cells then come from this layer's places alone. A
            layer with weight 0 then scores 0 everywhere.
    """
    params: Dict[str, Any] = {"limit": limit, "order": order, "reach_m": reach_m}
    if profile:
        params["profile"] = profile
    if layer_id:
        params["layer_id"] = layer_id
    return _call("GET", f"/workspaces/{stack_id}/query/top-cells", params=params)


@mcp.tool()
def geoqb_describe_location(
    stack_id: str, lat: float, lon: float, radius_m: float = 1000
) -> dict:
    """What is around a point?

    For every layer: how many places lie within radius_m, the distance to the
    nearest one, and the three nearest places with name and OpenStreetMap link.
    A way or an area (a road, a park, a campus) is one point at the center of
    its bounding box, so its distance is measured to that center and is often
    longer than the distance to its nearest part.

    Args:
        stack_id: The stack to use.
        lat: Latitude of the point.
        lon: Longitude of the point.
        radius_m: Search radius in meters, at most 10000.
    """
    return _call(
        "POST",
        f"/workspaces/{stack_id}/query/describe",
        json={"lat": lat, "lon": lon, "radius_m": radius_m},
    )


@mcp.tool()
def geoqb_score_locations(
    stack_id: str,
    locations: List[Dict[str, Any]],
    reach_m: float = 1000,
    profile: Optional[str] = None,
    weights: Optional[Dict[str, float]] = None,
) -> dict:
    """Score and rank specific points, to compare candidate locations.

    Args:
        stack_id: The stack to use.
        locations: Up to 50 points, each {"lat": ..., "lon": ..., "label": ...}.
        reach_m: Reach for layers that have none of their own, at most 10000.
        profile: Name of a profile whose weights to use.
        weights: Signed weights for single layers, for this call only:
            {layer_id: weight}, each from -1e9 to 1e9. Negative repels.

    Returns the points ordered from best to worst, each with a score between
    -1 and 1 and the contribution of every layer. The score works as described
    for geoqb_top_cells: with a repelling layer the best possible score is
    below 1, so compare scores only within one weighting.
    """
    body: Dict[str, Any] = {"locations": locations, "reach_m": reach_m}
    if weights:
        body["weights"] = weights
    if profile:
        body["profile"] = profile
    return _call("POST", f"/workspaces/{stack_id}/query/score", json=body)


# ---------------------------------------------------------------------------
# Supply and demand
# ---------------------------------------------------------------------------


@mcp.tool()
def geoqb_upload_layer(
    stack_id: str,
    name: str,
    features: List[Dict[str, Any]],
    value_unit: Optional[str] = None,
    source: Optional[str] = None,
    polarity: str = "positive",
    weight: float = 1.0,
    reach_m: Optional[float] = None,
    max_count: int = 3,
) -> dict:
    """Add a layer from your own points instead of OpenStreetMap.

    Use it for what OpenStreetMap does not know, above all demand: residents
    per block, pupils, customers. The layer is ready at once.

    The points travel inside this call, which suits up to a few hundred of
    them. For larger data, such as a census grid, ask the user to upload it
    with POST /api/v1/workspaces/{stack_id}/layers/upload and to give you the
    layer id.

    Like every layer, it counts in geoqb_top_cells and geoqb_score_locations
    with its polarity and weight, unless a profile leaves it out. Give a demand
    layer weight 0: geoqb_supply_demand and geoqb_market_shares do not use
    weight and polarity, so it still works there.

    Args:
        stack_id: The stack to add the layer to.
        name: What the layer shows, e.g. "Residents".
        features: Up to 50000 points, each {"lat": ..., "lon": ..., "value": ...,
            "name": ...}. value is the size of the point (people, capacity),
            0 to 1e9; it defaults to 1. Add "observed_at" (an ISO 8601 UTC time)
            to give a point a time, and "entity_id" to follow one thing (a
            vehicle, an asset) across time; queries can then be limited to a time
            window around a moment.
        value_unit: What the values count, e.g. "residents".
        source: Where the data comes from. Shown in the provenance of answers.
        polarity: "positive" if being near these points is good for the
            question at hand, "negative" if it is bad.
        weight: Importance of the layer in scores, 0 to 100. 0 keeps the layer
            out of scores unless a profile or the weights of
            geoqb_score_locations give it one.
        reach_m: Distance at which a point stops mattering in scores, at
            most 10000. Without it the reach given in a query applies.
        max_count: How many of the nearest points count in a score, 1 to 5.
    """
    layer = _call(
        "POST",
        f"/workspaces/{stack_id}/layers/upload",
        json={
            "name": name,
            "features": features,
            "value_unit": value_unit,
            "source": source,
            "polarity": polarity,
            "weight": weight,
            "reach_m": reach_m,
            "max_count": max_count,
        },
    )
    return _layer_summary(layer)


@mcp.tool()
def geoqb_supply_demand(
    stack_id: str,
    supply_layer_id: str,
    demand_layer_id: str,
    catchment_m: float = 1500,
    decay: str = "gaussian",
    limit: int = 10,
) -> dict:
    """Is there enough supply for the demand, and where is it short?

    Two-step floating catchment area (2SFCA), the standard method for access
    to doctors, schools or childcare. It relates the capacity of facilities to
    the people who can reach them, so a facility that many people share counts
    for less.

    Args:
        stack_id: The stack to use.
        supply_layer_id: Layer of facilities. The value of a facility is its
            capacity (1 if unknown, so the result is "facilities per person").
        demand_layer_id: Layer of demand. The value of a point is the number
            of people there.
        catchment_m: How far people travel to a facility, at most 10000.
        decay: "gaussian" lets nearer facilities count more, "step" counts
            everything inside the catchment equally.
        limit: Number of cells and facilities to return per list, 1 to 50.

    Returns a summary (share of demand with no facility in reach, mean
    accessibility, and an overall capacity per person that also counts the
    facilities in the margin around the area, so it overstates the supply of
    small stacks), the most underserved and the best served cells (up to
    limit each, not every cell) and the facilities under most pressure.
    accessibility is capacity per unit of demand: multiply by 1000 for "per
    1000 people". A facility's demand_in_catchment is weighted by distance
    (decay), so with "gaussian" it is less than the number of people within
    catchment_m.
    """
    return _call(
        "POST",
        f"/workspaces/{stack_id}/query/supply-demand",
        json={
            "supply_layer_id": supply_layer_id,
            "demand_layer_id": demand_layer_id,
            "catchment_m": catchment_m,
            "decay": decay,
            "limit": limit,
        },
    )


@mcp.tool()
def geoqb_market_shares(
    stack_id: str,
    store_layer_id: str,
    demand_layer_id: str,
    candidate: Optional[Dict[str, Any]] = None,
    locations: Optional[List[Dict[str, Any]]] = None,
    alpha: float = 1.0,
    beta: float = 2.0,
    max_distance_m: float = 5000,
    limit: int = 10,
) -> dict:
    """Who wins which share of the demand, and what would a new site capture?

    Huff model, the standard method for retail site selection. People choose
    among competing places with a probability that rises with attractiveness
    and falls with distance.

    Args:
        stack_id: The stack to use.
        store_layer_id: Layer of competing places. The value of a place is its
            attractiveness (size, offer); 1 if unknown.
        demand_layer_id: Layer of demand. The value of a point is the number
            of people there.
        candidate: A site that does not exist yet:
            {"lat": ..., "lon": ..., "attractiveness": 1, "label": ...}, with an
            attractiveness above 0 and at most 1e9. The answer then shows its
            expected share and whom it takes demand from.
        locations: Up to 20 points for which to list the most likely choices,
            each {"lat": ..., "lon": ..., "label": ...}.
        alpha: How much attractiveness matters, 0 to 5. 0 ignores it.
        beta: How strongly distance deters, 0 to 5. 2 is a common assumption;
            higher values make people stick to the nearest place.
        max_distance_m: Places farther away are not considered, at most 10000.
        limit: Number of places to return, 1 to 50.

    With a candidate the model runs twice. summary and stores describe the
    market today, without the candidate. candidate (its expected demand,
    share and rank) and locations describe the market with it. A store's
    demand with the candidate is demand_before minus demand_lost in
    candidate.takes_most_from.

    alpha and beta are assumptions unless calibrated on observed behavior, so
    present shares as estimates and say which values were used.
    """
    body: Dict[str, Any] = {
        "store_layer_id": store_layer_id,
        "demand_layer_id": demand_layer_id,
        "alpha": alpha,
        "beta": beta,
        "max_distance_m": max_distance_m,
        "limit": limit,
    }
    if candidate:
        body["candidate"] = candidate
    if locations:
        body["locations"] = locations
    return _call("POST", f"/workspaces/{stack_id}/query/huff", json=body)


# ---------------------------------------------------------------------------
# Profiles
# ---------------------------------------------------------------------------


@mcp.tool()
def geoqb_set_profile(
    stack_id: str,
    name: str,
    weights: Dict[str, float],
    description: Optional[str] = None,
) -> dict:
    """Create or replace a profile: what matters to one group of people.

    A profile is a named set of weights for the layers of a stack. Use it to
    look at the same area through different eyes, e.g. "family" and "student".

    Args:
        stack_id: The stack the profile belongs to.
        name: Short name of the profile.
        weights: {layer_id: weight} from -10 (strongly repels) to 10 (strongly
            attracts). The same layer can attract one profile and repel
            another. Layers left out are ignored for this profile.
        description: Who the profile stands for and why the weights were chosen.
    """
    return _call(
        "PUT",
        f"/workspaces/{stack_id}/profiles/{name}",
        json={"weights": weights, "description": description},
    )


@mcp.tool()
def geoqb_list_profiles(stack_id: str) -> dict:
    """List the profiles of a stack with their weights."""
    return {"profiles": _call("GET", f"/workspaces/{stack_id}/profiles")}


@mcp.tool()
def geoqb_compare_profiles(
    stack_id: str,
    profile_a: str,
    profile_b: str,
    limit: int = 5,
    reach_m: float = 1000,
) -> dict:
    """Show where two profiles disagree about an area.

    Scores the same cells as geoqb_top_cells (cells that hold a place of any
    layer, plus the ring around them, inside the stack's area) with both
    profiles. Returns how similar the two sets of scores are (correlation and
    mean difference over these cells) and the cells that each profile rates
    much higher than the other.

    The differences are raw score differences. A profile with repelling
    weights cannot reach a score of 1 (see geoqb_top_cells), so its scores run
    lower and the differences lean towards the other profile; the correlation
    does not depend on that.

    Args:
        stack_id: The stack to use.
        profile_a: Name of the first profile.
        profile_b: Name of the second profile.
        limit: Number of cells to return per direction, at most 25.
        reach_m: Reach for layers that have none of their own, at most 10000.
    """
    return _call(
        "GET",
        f"/workspaces/{stack_id}/query/compare-profiles",
        params={
            "profile_a": profile_a,
            "profile_b": profile_b,
            "limit": limit,
            "reach_m": reach_m,
        },
    )


def main() -> None:
    """Run the server on stdio."""
    mcp.run("stdio")


if __name__ == "__main__":
    main()
