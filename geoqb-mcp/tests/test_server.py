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


EXAMPLE_ID = "learning-places-erfurt"

# An example as GET /examples returns it, shortened to two layers
API_EXAMPLE = {
    "id": EXAMPLE_ID,
    "name": "Learning places in Erfurt",
    "summary": "Where in the center of Erfurt does a team find places to visit?",
    "description": "A team plans a learning journey to Erfurt.",
    "center_lat": 50.9787,
    "center_lon": 11.0328,
    "radius_km": 2.0,
    "resolution": 9,
    "layers": [
        {
            "catalog_id": "libraries",
            "name": "Libraries",
            "role": "Places of learning open to everyone.",
            "tags": {"amenity": "library"},
            "polarity": "positive",
            "reach_m": 1500.0,
            "max_count": 2,
        },
        {
            "catalog_id": "cafes",
            "name": "Cafés",
            "role": "Where the team can sit down between visits.",
            "tags": {"amenity": "cafe"},
            "polarity": "positive",
            "reach_m": 500.0,
            "max_count": 3,
        },
    ],
    "profiles": [
        {
            "name": "lernreise",
            "description": "A team that plans learning journeys.",
            "weights": {"libraries": 8.0, "cafes": 4.0},
        }
    ],
    "questions": [
        {
            "question": "Where are the best places for the team?",
            "query": "top-cells",
            "arguments": {"profile": "lernreise", "limit": 5},
        }
    ],
    "workspace_id": None,
}


class FakeAPI:
    """Records the calls and answers with fixed layers."""

    def __init__(self, layers=()):
        self.calls = []
        self.layers = list(layers)
        self.example_copy = None

    def __call__(self, method: str, path: str, **kwargs):
        self.calls.append((method, path, kwargs))
        if method == "POST" and path.endswith("/layers/upload"):
            body = {k: v for k, v in kwargs["json"].items() if k != "features"}
            return api_layer("uploaded", layer_type="upload", **body)
        if method == "GET" and path == f"/workspaces/{STACK_ID}/layers":
            return self.layers
        if method == "GET" and path == f"/workspaces/{STACK_ID}":
            return API_WORKSPACE
        if method == "GET" and path == "/examples":
            return [dict(API_EXAMPLE, workspace_id=self.example_copy)]
        if method == "POST" and path == f"/examples/{EXAMPLE_ID}":
            created = self.example_copy is None
            self.example_copy = STACK_ID
            return {
                "created": created,
                "example": dict(API_EXAMPLE, workspace_id=STACK_ID),
                "workspace": API_WORKSPACE,
                "layers": self.layers,
                "profiles": [
                    {
                        "name": "lernreise",
                        "description": "A team that plans learning journeys.",
                        "weights": {"lib-1": 8.0, "cafe-1": 4.0},
                        "updated_at": "2026-12-07T12:00:00",
                    }
                ],
            }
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


def test_get_stack_does_not_wait_for_a_stopped_build(fake_api, monkeypatch):
    """A build that stopped with the API never ends: say so instead of waiting."""
    fake_api.layers = [
        api_layer("a"),
        api_layer("b", status="processing", build_stopped=True),
        api_layer("c", status="pending", build_stopped=True),
    ]
    monkeypatch.setattr(server.time, "sleep", lambda seconds: pytest.fail("waited"))

    stack = server.geoqb_get_stack(STACK_ID, wait_seconds=60)

    assert stack["ready"] is False
    stopped = {layer["layer_id"]: layer["build_stopped"] for layer in stack["layers"]}
    assert stopped == {"a": False, "b": True, "c": True}


def test_get_stack_waits_while_a_build_runs(fake_api, monkeypatch):
    fake_api.layers = [
        api_layer("a", status="processing"),
        api_layer("b", status="pending", build_stopped=True),
    ]
    waits = []

    def sleep(seconds):
        waits.append(seconds)
        fake_api.layers = [api_layer("a"), fake_api.layers[1]]

    monkeypatch.setattr(server.time, "sleep", sleep)

    stack = server.geoqb_get_stack(STACK_ID, wait_seconds=60)

    assert waits == [3]
    assert stack["ready"] is False
    assert [layer["status"] for layer in stack["layers"]] == ["completed", "pending"]


def test_get_stack_shows_layers_that_wait_for_a_rebuild(fake_api):
    fake_api.layers = [
        api_layer("a", metadata={"needs_rebuild": True}),
        api_layer("b", metadata={"source": "OpenStreetMap"}),
        api_layer("c"),
    ]

    stack = server.geoqb_get_stack(STACK_ID)

    marks = {layer["layer_id"]: layer["needs_rebuild"] for layer in stack["layers"]}
    assert marks == {"a": True, "b": False, "c": False}


def test_list_examples_shows_the_copy_and_the_keys_of_the_weights(fake_api):
    listed = server.geoqb_list_examples()["examples"]

    assert fake_api.calls[0][:2] == ("GET", "/examples")
    example = listed[0]
    assert example["example_id"] == EXAMPLE_ID
    assert example["stack_id"] is None
    assert example["area"]["radius_km"] == 2.0
    assert example["layers"][0] == {
        "name": "Libraries",
        "catalog_id": "libraries",
        "role": "Places of learning open to everyone.",
    }
    # The definition weighs layers by catalog id, not by layer id
    assert example["profiles"][0]["weights_by_catalog_id"] == {
        "libraries": 8.0,
        "cafes": 4.0,
    }
    assert example["questions"][0]["query"] == "top-cells"


def test_set_up_example_returns_the_stack_with_its_layers(fake_api):
    fake_api.layers = [
        api_layer("lib-1", status="pending", name="Libraries"),
        api_layer("cafe-1", status="pending", name="Cafés"),
    ]

    first = server.geoqb_set_up_example()

    assert fake_api.calls[0][:2] == ("POST", f"/examples/{EXAMPLE_ID}")
    assert first["created"] is True
    assert first["example"]["stack_id"] == STACK_ID
    stack = first["stack"]
    assert stack["stack_id"] == STACK_ID
    assert [layer["layer_id"] for layer in stack["layers"]] == ["lib-1", "cafe-1"]
    assert {layer["status"] for layer in stack["layers"]} == {"pending"}
    # The stack's profile weighs its layers by layer id
    assert stack["profiles"][0]["weights"] == {"lib-1": 8.0, "cafe-1": 4.0}

    again = server.geoqb_set_up_example(EXAMPLE_ID)
    assert again["created"] is False
    assert server.geoqb_list_examples()["examples"][0]["stack_id"] == STACK_ID


def test_example_tools_are_offered_to_agents():
    tools = {tool.name: tool for tool in asyncio.run(server.mcp.list_tools())}
    assert "geoqb_list_examples" in tools
    properties = tools["geoqb_set_up_example"].input_schema["properties"]
    assert properties["example_id"]["default"] == EXAMPLE_ID
