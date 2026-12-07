"""
Tests of the MCP server's tools that need no running API.

The API is replaced by a fake that records what a tool sends and answers like
the API would.
"""

import asyncio

import pytest

from geoqb_mcp import server

STACK_ID = "stack-1"


def api_layer(layer_id: str, status: str = "completed", **fields) -> dict:
    """A layer as the API returns it."""
    layer = {
        "id": layer_id,
        "name": f"Layer {layer_id}",
        "tags": {},
        "polarity": "positive",
        "weight": 1.0,
        "reach_m": None,
        "max_count": 3,
        "status": status,
        "feature_count": 0,
        "error_message": None,
    }
    layer.update(fields)
    return layer


API_WORKSPACE = {
    "id": STACK_ID,
    "name": "Test",
    "description": None,
    "center_lat": 50.9787,
    "center_lon": 11.0328,
    "radius_km": 3.0,
    "resolution": 9,
    "layer_count": 2,
}


class FakeAPI:
    """Records the calls and answers with fixed layers."""

    def __init__(self, layers=()):
        self.calls = []
        self.layers = list(layers)

    def __call__(self, method: str, path: str, **kwargs):
        self.calls.append((method, path, kwargs))
        if method == "POST" and path.endswith("/layers/upload"):
            body = {k: v for k, v in kwargs["json"].items() if k != "features"}
            return api_layer("uploaded", layer_type="upload", **body)
        if method == "GET" and path == f"/workspaces/{STACK_ID}/layers":
            return self.layers
        if method == "GET" and path == f"/workspaces/{STACK_ID}":
            return API_WORKSPACE
        raise AssertionError(f"unexpected call {method} {path}")


@pytest.fixture
def fake_api(monkeypatch):
    api = FakeAPI()
    monkeypatch.setattr(server, "_call", api)
    return api


POINTS = [{"lat": 50.97, "lon": 11.04, "value": 400}]


def test_upload_layer_sends_polarity_weight_reach_and_max_count(fake_api):
    layer = server.geoqb_upload_layer(
        STACK_ID,
        "Residents",
        POINTS,
        value_unit="residents",
        polarity="negative",
        weight=0,
        reach_m=300,
        max_count=1,
    )

    method, path, kwargs = fake_api.calls[0]
    assert (method, path) == ("POST", f"/workspaces/{STACK_ID}/layers/upload")
    body = kwargs["json"]
    assert body["polarity"] == "negative"
    # weight 0 keeps a demand layer out of scores, so it must reach the API
    assert body["weight"] == 0
    assert body["reach_m"] == 300
    assert body["max_count"] == 1
    assert body["features"] == POINTS
    assert layer["weight"] == 0
    assert layer["polarity"] == "negative"


def test_upload_layer_defaults_are_the_apis(fake_api):
    server.geoqb_upload_layer(STACK_ID, "Residents", POINTS)

    body = fake_api.calls[0][2]["json"]
    assert body["polarity"] == "positive"
    assert body["weight"] == 1.0
    assert body["reach_m"] is None
    assert body["max_count"] == 3


def test_upload_layer_offers_the_fields_to_agents():
    tools = {tool.name: tool for tool in asyncio.run(server.mcp.list_tools())}
    properties = tools["geoqb_upload_layer"].input_schema["properties"]
    for field in ("polarity", "weight", "reach_m", "max_count"):
        assert field in properties


def test_get_stack_is_ready_when_layers_failed(fake_api):
    fake_api.layers = [
        api_layer("a"),
        api_layer("b", status="failed", error_message="Overpass: status 504"),
    ]

    stack = server.geoqb_get_stack(STACK_ID)

    assert stack["ready"] is True
    statuses = {layer["layer_id"]: layer["status"] for layer in stack["layers"]}
    assert statuses == {"a": "completed", "b": "failed"}
    assert stack["layers"][1]["error_message"] == "Overpass: status 504"


def test_get_stack_is_not_ready_while_a_layer_is_building(fake_api):
    fake_api.layers = [api_layer("a"), api_layer("b", status="processing")]

    stack = server.geoqb_get_stack(STACK_ID, wait_seconds=0)

    assert stack["ready"] is False


def test_get_stack_shows_layers_that_wait_for_a_rebuild(fake_api):
    fake_api.layers = [
        api_layer("a", metadata={"needs_rebuild": True}),
        api_layer("b", metadata={"source": "OpenStreetMap"}),
        api_layer("c"),
    ]

    stack = server.geoqb_get_stack(STACK_ID)

    marks = {layer["layer_id"]: layer["needs_rebuild"] for layer in stack["layers"]}
    assert marks == {"a": True, "b": False, "c": False}
