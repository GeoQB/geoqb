"""Tests for the layer library: previews, reusable definitions and stale layers."""

import pytest
from fastapi import status

from tests.conftest import FAKE_OSM_FEATURES

LIBRARIES = {
    "name": "Libraries",
    "description": "Public and university libraries",
    "topic": "learning",
    "tags": {"amenity": "library"},
    "polarity": "positive",
    "weight": 2.0,
    "reach_m": 1500,
    "max_count": 2,
}


@pytest.fixture
def stack(client, auth_headers):
    """A workspace with an area, as the dashboard creates it."""
    response = client.post(
        "/api/v1/workspaces",
        headers=auth_headers,
        json={
            "name": "Erfurt",
            "center_lat": 50.9787,
            "center_lon": 11.0328,
            "radius_km": 6,
            "resolution": 8,
        },
    )
    assert response.status_code == status.HTTP_201_CREATED
    return response.json()


def create_asset(client, auth_headers, **overrides):
    response = client.post(
        "/api/v1/layer-assets", headers=auth_headers, json={**LIBRARIES, **overrides}
    )
    assert response.status_code == status.HTTP_201_CREATED, response.text
    return response.json()


# ---------------------------------------------------------------------------
# Preview
# ---------------------------------------------------------------------------


def test_preview_summarizes_without_storing_a_layer(
    client, auth_headers, stack, test_db
):
    response = client.post(
        "/api/v1/layer-preview",
        headers=auth_headers,
        json={"tags": {"amenity": "library"}, "workspace_id": stack["id"]},
    )
    assert response.status_code == status.HTTP_200_OK, response.text
    data = response.json()
    assert data["feature_count"] == len(FAKE_OSM_FEATURES)
    assert data["named_count"] == 2
    assert data["cells_with_features"] == 3
    assert 0 < data["coverage"] <= 1
    assert data["top_values"] == [{"tag": "amenity=library", "count": 3}]
    assert data["features_per_key"] == {"amenity": 3}
    assert data["resolution"] == 8  # the workspace's resolution wins
    assert len(data["points"]) == 3 and data["points_complete"] is True
    # Named features come first in the sample
    assert [f["name"] for f in data["sample"]][:2] == [
        "Stadtbibliothek",
        "Universitätsbibliothek",
    ]
    assert "OpenStreetMap" in data["source"]

    layers = client.get(
        f"/api/v1/workspaces/{stack['id']}/layers", headers=auth_headers
    ).json()
    assert layers == []

    # A usage event is stored, which is not a query and not a layer
    from app.models import UsageEvent

    events = [event.event_type for event in test_db.query(UsageEvent)]
    assert events.count("layer_previewed") == 1
    assert "query_executed" not in events


def test_preview_asks_for_the_same_area_as_a_build(
    client, auth_headers, stack, fake_overpass
):
    """Otherwise the cache would miss and a build would query Overpass again."""
    client.post(
        "/api/v1/layer-preview",
        headers=auth_headers,
        json={"tags": {"amenity": "library"}, "workspace_id": stack["id"]},
    )
    client.post(
        f"/api/v1/workspaces/{stack['id']}/layers",
        headers=auth_headers,
        json={"name": "L", "layer_type": "amenity", "tags": {"amenity": "library"}},
    )
    assert len(fake_overpass) == 2
    assert fake_overpass[0] == fake_overpass[1]


def test_preview_caps_points_and_sample(client, auth_headers, stack):
    response = client.post(
        "/api/v1/layer-preview",
        headers=auth_headers,
        json={
            "tags": {"amenity": "library"},
            "workspace_id": stack["id"],
            "max_points": 2,
            "sample_size": 1,
        },
    )
    data = response.json()
    assert data["feature_count"] == 3
    assert len(data["points"]) == 2 and data["points_complete"] is False
    assert len(data["sample"]) == 1


def test_preview_reports_value_tag(client, auth_headers, stack):
    data = client.post(
        "/api/v1/layer-preview",
        headers=auth_headers,
        json={
            "tags": {"amenity": "library"},
            "value_tag": "capacity",
            "workspace_id": stack["id"],
        },
    ).json()
    assert data["features_with_value"] == 0
    assert data["value_total"] == 3  # every feature counts as 1 without the tag


def test_preview_rejects_bad_tags(client, auth_headers, stack):
    response = client.post(
        "/api/v1/layer-preview",
        headers=auth_headers,
        json={"tags": {"amenity": 'library"];out;'}, "workspace_id": stack["id"]},
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert "Invalid OSM tag value" in response.json()["detail"]


def test_preview_needs_an_area(client, auth_headers, test_workspace):
    response = client.post(
        "/api/v1/layer-preview",
        headers=auth_headers,
        json={"tags": {"amenity": "library"}, "workspace_id": test_workspace.id},
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    response = client.post(
        "/api/v1/layer-preview",
        headers=auth_headers,
        json={"tags": {"amenity": "library"}, "bbox": [50.9, 11.0, 51.0, 11.1]},
    )
    assert response.status_code == status.HTTP_200_OK


def test_preview_rejects_too_large_area(client, auth_headers):
    response = client.post(
        "/api/v1/layer-preview",
        headers=auth_headers,
        json={"tags": {"amenity": "library"}, "bbox": [50.0, 10.0, 51.0, 12.0]},
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert "limit" in response.json()["detail"]


def test_preview_reports_overpass_failure(client, auth_headers, stack, monkeypatch):
    from app.services import overpass

    def down(tags, bbox, db):
        raise overpass.OverpassError("No Overpass server could answer the request.")

    monkeypatch.setattr(overpass, "fetch_osm_features", down)
    response = client.post(
        "/api/v1/layer-preview",
        headers=auth_headers,
        json={"tags": {"amenity": "library"}, "workspace_id": stack["id"]},
    )
    assert response.status_code == status.HTTP_502_BAD_GATEWAY
    assert "Overpass" in response.json()["detail"]


def test_preview_requires_login(client):
    response = client.post("/api/v1/layer-preview", json={"tags": {"a": "b"}})
    assert response.status_code in (401, 403)


# ---------------------------------------------------------------------------
# Assets
# ---------------------------------------------------------------------------


def test_asset_crud_and_versioning(client, auth_headers):
    asset = create_asset(client, auth_headers)
    assert asset["version"] == 1
    assert asset["uses"] == []
    assert "ODbL" in asset["license"]

    # Renaming is not a new version of the definition
    response = client.patch(
        f"/api/v1/layer-assets/{asset['id']}",
        headers=auth_headers,
        json={"name": "Bibliotheken", "description": "Alle Bibliotheken"},
    )
    assert response.json()["name"] == "Bibliotheken"
    assert response.json()["version"] == 1

    response = client.patch(
        f"/api/v1/layer-assets/{asset['id']}",
        headers=auth_headers,
        json={"reach_m": 800},
    )
    assert response.json()["version"] == 2

    # The same value again changes nothing
    response = client.patch(
        f"/api/v1/layer-assets/{asset['id']}",
        headers=auth_headers,
        json={"reach_m": 800},
    )
    assert response.json()["version"] == 2

    # reach_m can be cleared
    response = client.patch(
        f"/api/v1/layer-assets/{asset['id']}",
        headers=auth_headers,
        json={"reach_m": None},
    )
    assert response.json()["reach_m"] is None
    assert response.json()["version"] == 3

    listed = client.get("/api/v1/layer-assets", headers=auth_headers).json()
    assert [a["id"] for a in listed] == [asset["id"]]

    response = client.delete(
        f"/api/v1/layer-assets/{asset['id']}", headers=auth_headers
    )
    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert client.get("/api/v1/layer-assets", headers=auth_headers).json() == []


def test_asset_rejects_bad_tags(client, auth_headers):
    response = client.post(
        "/api/v1/layer-assets",
        headers=auth_headers,
        json={**LIBRARIES, "tags": {"amenity": "two words"}},
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    asset = create_asset(client, auth_headers)
    response = client.patch(
        f"/api/v1/layer-assets/{asset['id']}",
        headers=auth_headers,
        json={"tags": {"amenity;": "library"}},
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_assets_are_private(client, auth_headers, test_db):
    import uuid

    from app.models import LayerAsset, User, UserPlan, UserStatus

    other = User(
        id=str(uuid.uuid4()),
        email="other@example.com",
        password_hash="x",
        full_name="Other",
        plan=UserPlan.FREE,
        status=UserStatus.ACTIVE,
    )
    foreign = LayerAsset(
        id=str(uuid.uuid4()), user_id=other.id, name="Theirs", tags={"a": "b"}
    )
    test_db.add_all([other, foreign])
    test_db.commit()

    assert client.get("/api/v1/layer-assets", headers=auth_headers).json() == []
    response = client.get(f"/api/v1/layer-assets/{foreign.id}", headers=auth_headers)
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_add_asset_to_workspace_builds_a_layer(client, auth_headers, stack):
    asset = create_asset(client, auth_headers)
    response = client.post(
        f"/api/v1/layer-assets/{asset['id']}/layers",
        headers=auth_headers,
        json={"workspace_id": stack["id"]},
    )
    assert response.status_code == status.HTTP_201_CREATED, response.text
    layer = response.json()
    assert layer["name"] == "Libraries"
    assert layer["tags"] == {"amenity": "library"}
    assert layer["reach_m"] == 1500 and layer["max_count"] == 2
    assert layer["weight"] == 2.0

    # The build ran in the background of the request
    layer = client.get(
        f"/api/v1/workspaces/{stack['id']}/layers/{layer['id']}", headers=auth_headers
    ).json()
    assert layer["status"] == "completed"
    assert layer["feature_count"] == 3

    asset = client.get(
        f"/api/v1/layer-assets/{asset['id']}", headers=auth_headers
    ).json()
    assert len(asset["uses"]) == 1
    use = asset["uses"][0]
    assert use["workspace_name"] == "Erfurt"
    assert use["layer_id"] == layer["id"]
    assert use["status"] == "completed"
    assert use["is_current"] is True


def test_add_asset_needs_workspace_area(client, auth_headers, test_workspace, test_db):
    asset = create_asset(client, auth_headers)
    response = client.post(
        f"/api/v1/layer-assets/{asset['id']}/layers",
        headers=auth_headers,
        json={"workspace_id": test_workspace.id},
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_changed_asset_is_applied_to_layer_and_rebuilds(
    client, auth_headers, stack, fake_overpass
):
    asset = create_asset(client, auth_headers)
    layer = client.post(
        f"/api/v1/layer-assets/{asset['id']}/layers",
        headers=auth_headers,
        json={"workspace_id": stack["id"]},
    ).json()
    assert len(fake_overpass) == 1

    # A scoring change: the layer is out of date, applying it needs no rebuild
    client.patch(
        f"/api/v1/layer-assets/{asset['id']}", headers=auth_headers, json={"weight": 5}
    )
    asset = client.get(
        f"/api/v1/layer-assets/{asset['id']}", headers=auth_headers
    ).json()
    assert asset["uses"][0]["is_current"] is False
    assert asset["uses"][0]["asset_version"] == 1

    apply_url = f"/api/v1/layer-assets/{asset['id']}/apply/{stack['id']}/{layer['id']}"
    response = client.post(apply_url, headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK, response.text
    assert response.json()["weight"] == 5
    assert response.json()["status"] == "completed"
    assert len(fake_overpass) == 1

    # A change of tags: applying it builds the layer again
    client.patch(
        f"/api/v1/layer-assets/{asset['id']}",
        headers=auth_headers,
        json={"tags": {"amenity": "library|public_bookcase"}},
    )
    response = client.post(apply_url, headers=auth_headers)
    assert response.json()["status"] == "pending"
    assert len(fake_overpass) == 2
    assert fake_overpass[1]["tags"] == {"amenity": "library|public_bookcase"}

    layer = client.get(
        f"/api/v1/workspaces/{stack['id']}/layers/{layer['id']}", headers=auth_headers
    ).json()
    assert layer["status"] == "completed"
    assert not (layer["metadata"] or {}).get("needs_rebuild")
    asset = client.get(
        f"/api/v1/layer-assets/{asset['id']}", headers=auth_headers
    ).json()
    assert asset["uses"][0]["is_current"] is True
    assert asset["uses"][0]["asset_version"] == 3


def test_apply_without_rebuild_keeps_the_layer_marked_until_built(
    client, auth_headers, stack, fake_overpass
):
    asset = create_asset(client, auth_headers)
    layer = client.post(
        f"/api/v1/layer-assets/{asset['id']}/layers",
        headers=auth_headers,
        json={"workspace_id": stack["id"]},
    ).json()
    client.patch(
        f"/api/v1/layer-assets/{asset['id']}",
        headers=auth_headers,
        json={"tags": {"amenity": "library|public_bookcase"}},
    )
    apply_url = f"/api/v1/layer-assets/{asset['id']}/apply/{stack['id']}/{layer['id']}"

    response = client.post(f"{apply_url}?rebuild=false", headers=auth_headers)
    data = response.json()
    assert data["status"] == "completed"
    assert data["tags"] == {"amenity": "library|public_bookcase"}
    assert data["metadata"]["needs_rebuild"] is True
    assert len(fake_overpass) == 1

    # The definition is the same now, but the data is not: apply builds it
    response = client.post(apply_url, headers=auth_headers)
    assert response.json()["status"] == "pending"
    assert len(fake_overpass) == 2
    assert fake_overpass[1]["tags"] == {"amenity": "library|public_bookcase"}
    layer = client.get(
        f"/api/v1/workspaces/{stack['id']}/layers/{layer['id']}", headers=auth_headers
    ).json()
    assert layer["status"] == "completed"
    assert not layer["metadata"].get("needs_rebuild")

    # Once built, applying the same definition again builds nothing
    client.post(apply_url, headers=auth_headers)
    assert len(fake_overpass) == 2


def test_asset_from_existing_layer(client, auth_headers, stack):
    layer = client.post(
        f"/api/v1/workspaces/{stack['id']}/layers",
        headers=auth_headers,
        json={
            "name": "Agent libraries",
            "layer_type": "amenity",
            "tags": {"amenity": "library"},
            "reach_m": 900,
        },
    ).json()
    response = client.post(
        "/api/v1/layer-assets/from-layer",
        headers=auth_headers,
        json={
            "workspace_id": stack["id"],
            "layer_id": layer["id"],
            "description": "Built by an agent, kept for reuse",
        },
    )
    assert response.status_code == status.HTTP_201_CREATED, response.text
    asset = response.json()
    assert asset["name"] == "Agent libraries"
    assert asset["tags"] == {"amenity": "library"}
    assert asset["reach_m"] == 900
    assert asset["uses"][0]["layer_id"] == layer["id"]
    assert asset["uses"][0]["is_current"] is True

    # Once is enough
    response = client.post(
        "/api/v1/layer-assets/from-layer",
        headers=auth_headers,
        json={"workspace_id": stack["id"], "layer_id": layer["id"]},
    )
    assert response.status_code == status.HTTP_409_CONFLICT


def test_deleting_layer_or_asset_keeps_the_other(client, auth_headers, stack):
    asset = create_asset(client, auth_headers)
    urls = []
    for _ in range(2):
        layer = client.post(
            f"/api/v1/layer-assets/{asset['id']}/layers",
            headers=auth_headers,
            json={"workspace_id": stack["id"]},
        ).json()
        urls.append(f"/api/v1/workspaces/{stack['id']}/layers/{layer['id']}")

    assert client.delete(urls[0], headers=auth_headers).status_code == 204
    asset = client.get(
        f"/api/v1/layer-assets/{asset['id']}", headers=auth_headers
    ).json()
    assert len(asset["uses"]) == 1

    response = client.delete(
        f"/api/v1/layer-assets/{asset['id']}", headers=auth_headers
    )
    assert response.status_code == 204
    assert client.get(urls[1], headers=auth_headers).status_code == 200

    # Deleting the workspace with a layer that has no asset any more still works
    response = client.delete(f"/api/v1/workspaces/{stack['id']}", headers=auth_headers)
    assert response.status_code == 204


# ---------------------------------------------------------------------------
# Editing a layer of a workspace
# ---------------------------------------------------------------------------


def test_changing_tags_marks_layer_until_rebuilt(client, auth_headers, stack):
    layer = client.post(
        f"/api/v1/workspaces/{stack['id']}/layers",
        headers=auth_headers,
        json={"name": "L", "layer_type": "amenity", "tags": {"amenity": "library"}},
    ).json()
    url = f"/api/v1/workspaces/{stack['id']}/layers/{layer['id']}"

    # Scoring settings do not touch the data
    response = client.patch(
        url, headers=auth_headers, json={"reach_m": 700, "max_count": 1}
    )
    assert response.json()["reach_m"] == 700
    assert not (response.json()["metadata"] or {}).get("needs_rebuild")

    response = client.patch(
        url, headers=auth_headers, json={"tags": {"amenity": "library|school"}}
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["metadata"]["needs_rebuild"] is True
    assert data["feature_count"] == 3  # the old data is still there
    assert data["metadata"]["cell_count"] == 3  # and so is its provenance

    # Answers use the old data and say so next to the new tags
    stats_url = f"/api/v1/workspaces/{stack['id']}/query/stats"
    source = client.get(stats_url, headers=auth_headers).json()["provenance"]
    assert source["layers"][0]["tags"] == {"amenity": "library|school"}
    assert source["layers"][0]["needs_rebuild"] is True

    client.post(f"{url}/reingest", headers=auth_headers)
    data = client.get(url, headers=auth_headers).json()
    assert data["status"] == "completed"
    assert not data["metadata"].get("needs_rebuild")
    source = client.get(stats_url, headers=auth_headers).json()["provenance"]
    assert source["layers"][0]["needs_rebuild"] is False


def test_layer_update_validates_tags_and_sets_value_tag(client, auth_headers, stack):
    layer = client.post(
        f"/api/v1/workspaces/{stack['id']}/layers",
        headers=auth_headers,
        json={
            "name": "L",
            "layer_type": "amenity",
            "tags": {"amenity": "library"},
            "reach_m": 500,
        },
    ).json()
    url = f"/api/v1/workspaces/{stack['id']}/layers/{layer['id']}"

    response = client.patch(
        url, headers=auth_headers, json={"tags": {"amenity": "a b"}}
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    response = client.patch(url, headers=auth_headers, json={"value_tag": "capacity"})
    assert response.json()["value_tag"] == "capacity"
    assert response.json()["metadata"]["needs_rebuild"] is True
    assert response.json()["reach_m"] == 500  # untouched fields stay

    response = client.patch(
        url, headers=auth_headers, json={"value_tag": None, "reach_m": None}
    )
    assert response.json()["value_tag"] is None
    assert response.json()["reach_m"] is None
