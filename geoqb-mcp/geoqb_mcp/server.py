"""
MCP server for GeoQB.

Lets an agent put together its own stack of layers for an area, have GeoQB build
them from OpenStreetMap and then ask questions about locations. The server holds
no state and no logic of its own: every tool is one or two calls to the GeoQB API.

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

Typical workflow:
1. geoqb_search_tags: find layer definitions for the topic.
2. geoqb_create_stack: create a stack for an area (center and radius).
3. geoqb_add_layer: add one layer per aspect. Building runs in the background.
4. geoqb_get_stack with wait_seconds: wait until all layers are "completed".
5. Ask: geoqb_layer_stats, geoqb_top_cells, geoqb_describe_location,
   geoqb_score_locations.

A layer with status "failed" has an error_message; adding it again usually helps
when the data source was overloaded. Layers that are not completed are left out
of answers and listed under layers_not_ready.

Data comes from OpenStreetMap, which is incomplete in places: a missing feature
is not proof that nothing is there. Mention the source and license from the
provenance block when you report results.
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
        "status": layer["status"],
        "feature_count": layer["feature_count"],
        "error_message": layer["error_message"],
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
        query: Free text in English or German, e.g. "library" or "bibliothek".
        topic: Restrict to one topic. Call without arguments to see all topics.

    Returns entries with id, label, tags and a suggested polarity. Pass tags and
    polarity to geoqb_add_layer unchanged.
    """
    params = {k: v for k, v in {"q": query, "topic": topic}.items() if v}
    return _call("GET", "/catalog/tags", params=params)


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
    them comparable.

    Args:
        name: Short name, e.g. "Learning places Erfurt".
        center_lat: Latitude of the area's center.
        center_lon: Longitude of the area's center.
        radius_km: Radius of the area. At most 25 km; a city fits in 5 to 15 km.
        resolution: H3 resolution. 9 (cells about 350 m across) suits cities,
            8 (about 900 m) suits regions.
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
        weight: Importance of the layer in scores, relative to the others.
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

    Layer status is one of pending, processing, completed, failed.
    """
    deadline = time.monotonic() + max(0, min(wait_seconds, 120))
    while True:
        layers = _call("GET", f"/workspaces/{stack_id}/layers")
        building = [l for l in layers if l["status"] in ("pending", "processing")]
        if not building or time.monotonic() >= deadline:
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
    """Remove a layer and its data from a stack."""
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
    layer_id: Optional[str] = None,
) -> dict:
    """Find the best or worst spots in a stack.

    Scores every H3 cell between -1 and 1 and returns the top ones with their
    coordinates and the contribution of each layer. Follow up with
    geoqb_describe_location to see what is actually there.

    Args:
        stack_id: The stack to search.
        limit: Number of cells to return, at most 50.
        order: "best" or "worst".
        reach_m: Distance at which a place stops counting. A layer contributes
            fully when a feature is at the spot and nothing beyond reach_m.
            About 800 m is a ten-minute walk.
        layer_id: Rank by this layer only.
    """
    params: Dict[str, Any] = {"limit": limit, "order": order, "reach_m": reach_m}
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
    weights: Optional[Dict[str, float]] = None,
) -> dict:
    """Score and rank specific points, to compare candidate locations.

    Args:
        stack_id: The stack to use.
        locations: Up to 50 points, each {"lat": ..., "lon": ..., "label": ...}.
        reach_m: Distance at which a place stops counting (see geoqb_top_cells).
        weights: Override layer weights for this call: {layer_id: weight}.

    Returns the points ordered from best to worst, each with a score between
    -1 and 1 and the contribution of every layer.
    """
    body: Dict[str, Any] = {"locations": locations, "reach_m": reach_m}
    if weights:
        body["weights"] = weights
    return _call("POST", f"/workspaces/{stack_id}/query/score", json=body)


def main() -> None:
    """Run the server on stdio."""
    mcp.run("stdio")


if __name__ == "__main__":
    main()
