"""Tests for the example stacks that any account can set up on request."""

import asyncio
import threading
import uuid

from fastapi import status

from app import catalog, examples
from app.config import get_settings
from app.services import overpass
from app.services.geo import bbox_from_center

EXAMPLE = "learning-places-erfurt"
URL = f"/api/v1/examples/{EXAMPLE}"


def _set_up(client, headers, expected=status.HTTP_201_CREATED):
    response = client.post(URL, headers=headers)
    assert response.status_code == expected, response.text
    return response.json()


def _headers_for(test_db, email):
    """Log-in headers for a second account."""
    from app.auth import create_access_token, get_password_hash
    from app.models import User

    user = User(
        id=str(uuid.uuid4()),
        email=email,
        password_hash=get_password_hash("otherpass123"),
        full_name="Other",
    )
    test_db.add(user)
    test_db.commit()
    return {"Authorization": f"Bearer {create_access_token({'sub': user.id})}"}


def _add_layers(test_db, workspace, count):
    """Layers that take up room in the account's quota."""
    from app.models import Layer, LayerStatus

    for i in range(count):
        test_db.add(
            Layer(
                id=str(uuid.uuid4()),
                workspace_id=workspace.id,
                name=f"Layer {i}",
                layer_type="amenity",
                tags={"amenity": "test"},
                bbox=[50.0, 8.0, 50.2, 8.3],
                resolution=9,
                status=LayerStatus.COMPLETED,
            )
        )
    test_db.commit()


# ---------------------------------------------------------------------------
# Definitions
# ---------------------------------------------------------------------------


def test_example_definitions_are_valid():
    settings = get_settings()
    entries = {entry["id"] for entry in catalog.CATALOG}
    for example in examples.EXAMPLES:
        layer_ids = [item["catalog_id"] for item in example["layers"]]
        assert set(layer_ids) <= entries
        assert len(set(layer_ids)) == len(layer_ids)
        # Fits the free plan with the default limit, with room to spare
        assert len(layer_ids) < settings.FREE_PLAN_LAYER_LIMIT
        assert example["area"]["radius_km"] <= settings.MAX_RADIUS_KM
        names = [profile["name"] for profile in example["profiles"]]
        for profile in example["profiles"]:
            assert set(profile["weights"]) <= set(layer_ids)
            assert all(-10 <= w <= 10 for w in profile["weights"].values())
        for question in example["questions"]:
            assert question["query"] in ("stats", "top-cells", "describe", "score")
            profile = question["arguments"].get("profile")
            assert profile is None or profile in names


# ---------------------------------------------------------------------------
# Listing
# ---------------------------------------------------------------------------


def test_list_examples(client, auth_headers):
    response = client.get("/api/v1/examples", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    example = response.json()[0]
    assert example["id"] == EXAMPLE
    assert example["name"] == "Learning places in Erfurt"
    assert example["workspace_id"] is None
    assert [layer["catalog_id"] for layer in example["layers"]] == [
        "community_spaces",
        "libraries",
        "public_transport",
        "cafes",
    ]
    assert example["layers"][1]["tags"] == {"amenity": "library"}
    assert example["profiles"][0]["weights"]["community_spaces"] == 9


def test_examples_need_login(client):
    assert client.get("/api/v1/examples").status_code == status.HTTP_403_FORBIDDEN
    assert client.post(URL).status_code == status.HTTP_403_FORBIDDEN


def test_unknown_example(client, auth_headers):
    response = client.post("/api/v1/examples/nope", headers=auth_headers)
    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert EXAMPLE in response.json()["detail"]


# ---------------------------------------------------------------------------
# Setting up
# ---------------------------------------------------------------------------


def test_set_up_example_builds_a_stack(client, auth_headers, fake_overpass):
    data = _set_up(client, auth_headers)
    assert data["created"] is True
    workspace = data["workspace"]
    assert workspace["name"] == "Learning places in Erfurt"
    assert workspace["description"].startswith("Where in the center of Erfurt")
    assert (workspace["center_lat"], workspace["center_lon"]) == (50.9787, 11.0328)
    assert workspace["radius_km"] == 2.0
    assert workspace["resolution"] == 9
    assert workspace["layer_count"] == 4
    assert data["example"]["workspace_id"] == workspace["id"]

    # The layers carry the catalog's settings and were queued for building
    by_name = {layer["name"]: layer for layer in data["layers"]}
    libraries = by_name["Libraries"]
    assert libraries["tags"] == {"amenity": "library"}
    assert (libraries["reach_m"], libraries["max_count"]) == (1500, 2)
    assert libraries["weight"] == 1.0
    assert len(fake_overpass) == 4
    expected_bbox = bbox_from_center(50.9787, 11.0328, 2.0 + 2.0)
    assert all(call["bbox"] == expected_bbox for call in fake_overpass)

    # The background builds ran in the test client
    base = f"/api/v1/workspaces/{workspace['id']}"
    layers = client.get(f"{base}/layers", headers=auth_headers).json()
    assert [layer["status"] for layer in layers] == ["completed"] * 4

    # The profile refers to the new layers
    profiles = client.get(f"{base}/profiles", headers=auth_headers).json()
    assert [profile["name"] for profile in profiles] == ["lernreise"]
    ids = {layer["name"]: layer["id"] for layer in layers}
    assert profiles[0]["weights"] == {
        ids["Community centers and social spaces"]: 9,
        ids["Libraries"]: 8,
        ids["Public transport stops and stations"]: 6,
        ids["Cafés"]: 4,
    }

    listed = client.get("/api/v1/examples", headers=auth_headers).json()
    assert listed[0]["workspace_id"] == workspace["id"]


def test_example_answers_its_questions(client, auth_headers):
    data = _set_up(client, auth_headers)
    base = f"/api/v1/workspaces/{data['workspace']['id']}/query"
    for question in data["example"]["questions"]:
        query, arguments = question["query"], question["arguments"]
        if query in ("stats", "top-cells"):
            response = client.get(
                f"{base}/{query}", params=arguments, headers=auth_headers
            )
        else:
            response = client.post(
                f"{base}/{query}", json=arguments, headers=auth_headers
            )
        assert response.status_code == status.HTTP_200_OK, question["question"]
        assert response.json()["layers_not_ready"] == []


def test_answer_is_complete_before_the_builds_run(client, auth_headers, monkeypatch):
    """
    The builds run after the answer, on the request's connection. The answer
    must be complete before they start: a browser that sends its next request
    over the same connection would otherwise wait for all of them, and the
    stack page would stop following the build (as with Starlette's
    BaseHTTPMiddleware, which holds the answer until background tasks end).
    """
    from app.api.v1 import layers as layers_api
    from app.main import app

    answered = threading.Event()
    builds = []

    def build(layer_id, db):
        builds.append(answered.wait(timeout=5))

    monkeypatch.setattr(layers_api, "ingest_layer_task", build)
    statuses = []
    requests = [{"type": "http.request", "body": b"", "more_body": False}]

    async def receive():
        # As a server does: the request once, then a disconnect after the answer
        if requests:
            return requests.pop()
        while not answered.is_set():
            await asyncio.sleep(0.01)
        return {"type": "http.disconnect"}

    async def send(message):
        if message["type"] == "http.response.start":
            statuses.append(message["status"])
            assert any(name == b"x-process-time" for name, _ in message["headers"])
        if message["type"] == "http.response.body" and not message.get("more_body"):
            answered.set()

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": URL,
        "raw_path": URL.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": [(k.lower().encode(), v.encode()) for k, v in auth_headers.items()],
        "client": ("127.0.0.1", 50000),
        "server": ("testserver", 80),
    }
    asyncio.run(app(scope, receive, send))

    assert statuses == [status.HTTP_201_CREATED]
    assert builds == [True] * 4


def test_set_up_again_returns_the_copy(client, auth_headers, fake_overpass):
    first = _set_up(client, auth_headers)
    client.patch(
        f"/api/v1/workspaces/{first['workspace']['id']}",
        headers=auth_headers,
        json={"name": "Our learning journey"},
    )

    again = _set_up(client, auth_headers, expected=status.HTTP_200_OK)
    assert again["created"] is False
    assert again["workspace"]["id"] == first["workspace"]["id"]
    assert again["workspace"]["name"] == "Our learning journey"
    assert len(again["layers"]) == 4
    # Nothing new was built or counted
    assert len(fake_overpass) == 4
    assert len(client.get("/api/v1/workspaces", headers=auth_headers).json()) == 1


def test_set_up_again_at_the_layer_limit(
    client, auth_headers, test_workspace, test_db, monkeypatch
):
    """Asking again creates nothing, so a full account still gets its copy."""
    from app.services import quota

    monkeypatch.setattr(quota.settings, "FREE_PLAN_LAYER_LIMIT", 5)
    first = _set_up(client, auth_headers)
    _add_layers(test_db, test_workspace, 1)

    again = _set_up(client, auth_headers, expected=status.HTTP_200_OK)
    assert again["workspace"]["id"] == first["workspace"]["id"]


def test_set_up_again_after_deleting_it(client, auth_headers):
    first = _set_up(client, auth_headers)
    response = client.delete(
        f"/api/v1/workspaces/{first['workspace']['id']}", headers=auth_headers
    )
    assert response.status_code == status.HTTP_204_NO_CONTENT
    listed = client.get("/api/v1/examples", headers=auth_headers).json()
    assert listed[0]["workspace_id"] is None

    second = _set_up(client, auth_headers)
    assert second["created"] is True
    assert second["workspace"]["id"] != first["workspace"]["id"]


def test_simultaneous_set_ups_keep_one_copy(
    client, auth_headers, test_db, fake_overpass, monkeypatch
):
    """
    Two set-ups at the same moment, as on two API processes, both find no copy
    and both make one. The one that finishes second sees the older copy,
    removes its own and answers with the older one.
    """
    from app.api.v1 import examples as examples_api
    from app.models import Layer
    from app.services import quota

    monkeypatch.setattr(quota.settings, "FREE_PLAN_LAYER_LIMIT", 50)
    first = _set_up(client, auth_headers)

    # The second request looked for a copy before the first one had made it
    real_copy_of = examples_api._copy_of
    lookups = []

    def copy_not_made_yet(db, user, example_id):
        lookups.append(example_id)
        return None if len(lookups) == 1 else real_copy_of(db, user, example_id)

    monkeypatch.setattr(examples_api, "_copy_of", copy_not_made_yet)
    second = _set_up(client, auth_headers, expected=status.HTTP_200_OK)
    assert second["created"] is False
    assert second["workspace"]["id"] == first["workspace"]["id"]
    assert len(second["layers"]) == 4

    workspaces = client.get("/api/v1/workspaces", headers=auth_headers).json()
    assert [w["id"] for w in workspaces] == [first["workspace"]["id"]]
    assert test_db.query(Layer).count() == 4
    listed = client.get("/api/v1/examples", headers=auth_headers).json()
    assert listed[0]["workspace_id"] == first["workspace"]["id"]
    # The removed copy's builds found no layer: only the first copy's ran
    assert len(fake_overpass) == 4


def test_examples_are_per_account(client, auth_headers, test_db):
    mine = _set_up(client, auth_headers)
    other = _headers_for(test_db, "other@example.com")

    listed = client.get("/api/v1/examples", headers=other).json()
    assert listed[0]["workspace_id"] is None
    theirs = _set_up(client, other)
    assert theirs["workspace"]["id"] != mine["workspace"]["id"]
    response = client.get(
        f"/api/v1/workspaces/{mine['workspace']['id']}", headers=other
    )
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_example_needs_room_for_all_its_layers(
    client, auth_headers, test_workspace, test_db, fake_overpass, monkeypatch
):
    from app.models import Layer
    from app.services import quota

    monkeypatch.setattr(quota.settings, "FREE_PLAN_LAYER_LIMIT", 5)
    _add_layers(test_db, test_workspace, 2)

    response = client.post(URL, headers=auth_headers)
    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.json()["detail"] == (
        "The example needs 4 layers, but your plan allows 5 and 2 are in use. "
        "Delete layers or stacks you no longer need, then try again."
    )
    # Nothing was created or fetched
    assert len(client.get("/api/v1/workspaces", headers=auth_headers).json()) == 1
    assert fake_overpass == []

    # With one layer fewer it fits exactly
    client.delete(
        f"/api/v1/workspaces/{test_workspace.id}/layers/"
        + test_db.query(Layer).first().id,
        headers=auth_headers,
    )
    assert _set_up(client, auth_headers)["created"] is True


def test_half_built_example_is_removed(
    client, auth_headers, test_db, fake_overpass, monkeypatch
):
    """If a layer cannot be created after all, no partial example is left."""
    from app.api.v1 import layers as layers_api
    from app.models import Layer

    calls = []

    def quota_runs_out(db, user):
        calls.append(1)
        if len(calls) == 3:
            return False, "Layer limit reached (5/5)."
        return True, ""

    monkeypatch.setattr(layers_api, "check_layer_quota", quota_runs_out)
    response = client.post(URL, headers=auth_headers)
    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert client.get("/api/v1/workspaces", headers=auth_headers).json() == []
    assert test_db.query(Layer).count() == 0
    listed = client.get("/api/v1/examples", headers=auth_headers).json()
    assert listed[0]["workspace_id"] is None
    # The two builds queued before the error never ran
    assert fake_overpass == []


def test_example_is_removed_after_any_error(
    client, auth_headers, test_db, fake_overpass, monkeypatch
):
    """Not only refusals: a database error during set-up leaves nothing either."""
    from sqlalchemy.exc import OperationalError

    from app.api.v1 import query as query_api
    from app.models import Layer, Profile

    def broken_write_profile(*args, **kwargs):
        raise OperationalError("INSERT INTO profiles", {}, Exception("disk I/O error"))

    working_write_profile = query_api.write_profile
    monkeypatch.setattr(query_api, "write_profile", broken_write_profile)
    response = client.post(URL, headers=auth_headers)
    assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
    assert response.json()["detail"] == "Database error occurred"
    assert client.get("/api/v1/workspaces", headers=auth_headers).json() == []
    assert test_db.query(Layer).count() == 0
    assert test_db.query(Profile).count() == 0
    assert fake_overpass == []

    # Nothing is left that would take up the quota or count as a copy
    monkeypatch.setattr(query_api, "write_profile", working_write_profile)
    assert _set_up(client, auth_headers)["created"] is True


def test_example_that_the_plan_cannot_fit(
    client, auth_headers, fake_overpass, monkeypatch
):
    from app.services import quota

    monkeypatch.setattr(quota.settings, "FREE_PLAN_LAYER_LIMIT", 3)
    response = client.post(URL, headers=auth_headers)
    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.json()["detail"] == (
        "The example needs 4 layers, but your plan allows only 3, so it cannot be "
        "set up on this plan."
    )
    assert client.get("/api/v1/workspaces", headers=auth_headers).json() == []
    assert fake_overpass == []


def test_set_up_again_rebuilds_failed_layers(
    client, auth_headers, fake_overpass, monkeypatch
):
    def broken_fetch(tags, bbox, db):
        raise overpass.OverpassError("No Overpass server could answer the request.")

    working_fetch = overpass.fetch_osm_features
    monkeypatch.setattr(overpass, "fetch_osm_features", broken_fetch)
    data = _set_up(client, auth_headers)
    base = f"/api/v1/workspaces/{data['workspace']['id']}"
    layers = client.get(f"{base}/layers", headers=auth_headers).json()
    assert {layer["status"] for layer in layers} == {"failed"}
    assert "Overpass" in layers[0]["error_message"]

    # Overpass answers again: asking again builds the failed layers and adds none
    monkeypatch.setattr(overpass, "fetch_osm_features", working_fetch)
    response = client.post(URL, headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    again = response.json()
    assert again["created"] is False
    assert {layer["status"] for layer in again["layers"]} == {"pending"}
    assert len(fake_overpass) == 4
    layers = client.get(f"{base}/layers", headers=auth_headers).json()
    assert {layer["status"] for layer in layers} == {"completed"}
    assert len(layers) == 4


def test_set_up_again_restarts_stopped_builds(
    client, auth_headers, test_db, fake_overpass
):
    """
    Builds die with the API process. Layers left pending or processing by an
    earlier process are built again; a build of this process is left alone.
    """
    from datetime import datetime

    from app.models import Layer, LayerStatus

    data = _set_up(client, auth_headers)
    assert len(fake_overpass) == 4
    layers = {
        layer.name: layer
        for layer in test_db.query(Layer).filter(
            Layer.workspace_id == data["workspace"]["id"]
        )
    }
    before_start = datetime(2026, 1, 1)
    stopped = ["Libraries", "Cafés"]
    layers["Libraries"].status = LayerStatus.PROCESSING
    layers["Libraries"].updated_at = before_start
    layers["Cafés"].status = LayerStatus.PENDING
    layers["Cafés"].updated_at = before_start
    # Queued by this process: still running, so not stopped
    layers["Community centers and social spaces"].status = LayerStatus.PROCESSING
    test_db.commit()

    again = _set_up(client, auth_headers, expected=status.HTTP_200_OK)
    assert again["created"] is False
    statuses = {layer["name"]: layer["status"] for layer in again["layers"]}
    assert [name for name in stopped if statuses[name] == "pending"] == stopped
    assert statuses["Community centers and social spaces"] == "processing"
    assert len(fake_overpass) == 6

    base = f"/api/v1/workspaces/{data['workspace']['id']}"
    statuses = {
        layer["name"]: layer["status"]
        for layer in client.get(f"{base}/layers", headers=auth_headers).json()
    }
    assert statuses["Libraries"] == statuses["Cafés"] == "completed"
    assert statuses["Community centers and social spaces"] == "processing"


def test_set_up_again_restores_nothing_else(client, auth_headers, test_db):
    """Deleted layers and a deleted profile stay deleted: the copy is the user's."""
    data = _set_up(client, auth_headers)
    base = f"/api/v1/workspaces/{data['workspace']['id']}"
    libraries = next(layer for layer in data["layers"] if layer["name"] == "Libraries")
    client.delete(f"{base}/layers/{libraries['id']}", headers=auth_headers)
    client.delete(f"{base}/profiles/lernreise", headers=auth_headers)

    again = _set_up(client, auth_headers, expected=status.HTTP_200_OK)
    assert again["created"] is False
    assert len(again["layers"]) == 3
    assert again["profiles"] == []


def test_example_without_layer_limit(client, auth_headers, test_user, test_db):
    from app.models import UserPlan

    test_user.plan = UserPlan.ENTERPRISE
    test_db.commit()
    assert _set_up(client, auth_headers)["created"] is True


def test_restart_clears_build_stopped_for_a_queued_layer(
    client, auth_headers, test_db, fake_overpass, monkeypatch
):
    """
    A layer that was only queued when the API stopped (pending, no features, no
    timestamps) must stop reporting build_stopped once its build is restarted,
    even though reingest changes no other field of the row. Regression: reingest
    did not touch updated_at, so SQLAlchemy issued no UPDATE for an unchanged
    pending layer and build_stopped (updated_at < PROCESS_STARTED_AT) stayed true.
    """
    from datetime import timedelta

    from app.api.v1 import layers as layers_api
    from app.models import Layer, LayerStatus
    from app.services.ingestion import PROCESS_STARTED_AT

    data = _set_up(client, auth_headers)
    workspace_id = data["workspace"]["id"]
    stale = PROCESS_STARTED_AT - timedelta(minutes=5)

    def to_queued_before_start(layer):
        # The exact state reingest sets, so only updated_at can differ: this is a
        # layer that was waiting in the queue when the API process ended.
        layer.status = LayerStatus.PENDING
        layer.error_message = None
        layer.feature_count = 0
        layer.ingestion_started_at = None
        layer.ingestion_completed_at = None
        layer.updated_at = stale

    # Keep the restarted builds from completing, so the queued layers stay pending
    # and their build_stopped flag is what the response reports.
    monkeypatch.setattr(layers_api, "ingest_layer_task", lambda *a, **k: None)

    layers = test_db.query(Layer).filter(Layer.workspace_id == workspace_id).all()
    for layer in layers:
        to_queued_before_start(layer)
    test_db.commit()

    # Asking for the example again restarts the stopped builds.
    again = _set_up(client, auth_headers, expected=status.HTTP_200_OK)
    assert all(layer["status"] == "pending" for layer in again["layers"])
    assert all(layer["build_stopped"] is False for layer in again["layers"])

    # The direct reingest endpoint clears it too, with no other field changing.
    one = test_db.query(Layer).filter(Layer.workspace_id == workspace_id).first()
    to_queued_before_start(one)
    test_db.commit()
    resp = client.post(
        f"/api/v1/workspaces/{workspace_id}/layers/{one.id}/reingest",
        headers=auth_headers,
    )
    assert resp.status_code == status.HTTP_200_OK
    assert resp.json()["status"] == "pending"
    assert resp.json()["build_stopped"] is False
