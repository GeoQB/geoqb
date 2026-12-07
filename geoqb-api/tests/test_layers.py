"""Tests for layer endpoints."""

from fastapi import status


def test_create_layer_success(client, auth_headers, test_workspace):
    """Test successful layer creation."""
    response = client.post(
        f"/api/v1/workspaces/{test_workspace.id}/layers",
        headers=auth_headers,
        json={
            "name": "Hospitals",
            "layer_type": "amenity",
            "tags": {"amenity": "hospital"},
            "bbox": [50.0, 8.0, 50.2, 8.3],
            "resolution": 9,
        },
    )
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["name"] == "Hospitals"
    assert data["layer_type"] == "amenity"
    assert data["tags"] == {"amenity": "hospital"}
    assert data["status"] == "pending"


def test_create_layer_invalid_bbox(client, auth_headers, test_workspace):
    """Test layer creation with invalid bbox fails."""
    response = client.post(
        f"/api/v1/workspaces/{test_workspace.id}/layers",
        headers=auth_headers,
        json={
            "name": "Test Layer",
            "layer_type": "amenity",
            "tags": {"amenity": "hospital"},
            "bbox": [50.0, 8.0, 45.0, 9.0],  # Invalid: lat_min > lat_max
            "resolution": 9,
        },
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_list_layers(client, auth_headers, test_workspace, test_layer):
    """Test listing layers in workspace."""
    response = client.get(
        f"/api/v1/workspaces/{test_workspace.id}/layers", headers=auth_headers
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    assert data[0]["name"] == test_layer.name


def test_get_layer(client, auth_headers, test_workspace, test_layer):
    """Test getting layer by ID."""
    response = client.get(
        f"/api/v1/workspaces/{test_workspace.id}/layers/{test_layer.id}",
        headers=auth_headers,
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["id"] == test_layer.id
    assert data["name"] == test_layer.name


def test_update_layer(client, auth_headers, test_workspace, test_layer):
    """Test updating layer."""
    response = client.patch(
        f"/api/v1/workspaces/{test_workspace.id}/layers/{test_layer.id}",
        headers=auth_headers,
        json={"name": "Updated Layer"},
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["name"] == "Updated Layer"


def test_delete_layer(client, auth_headers, test_workspace, test_layer):
    """Test deleting layer."""
    response = client.delete(
        f"/api/v1/workspaces/{test_workspace.id}/layers/{test_layer.id}",
        headers=auth_headers,
    )
    assert response.status_code == status.HTTP_204_NO_CONTENT

    # Verify layer is deleted
    response = client.get(
        f"/api/v1/workspaces/{test_workspace.id}/layers/{test_layer.id}",
        headers=auth_headers,
    )
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_reingest_layer(client, auth_headers, test_workspace, test_layer):
    """Test re-ingesting layer."""
    response = client.post(
        f"/api/v1/workspaces/{test_workspace.id}/layers/{test_layer.id}/reingest",
        headers=auth_headers,
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["status"] == "pending"
    assert data["feature_count"] == 0


def test_layer_answers_say_when_a_build_stopped(
    client, auth_headers, test_db, test_workspace, test_layer
):
    """
    Builds die with the API process. A layer still pending or processing that
    was last changed before this process started waits for a build that no
    longer runs; the answers say so. A build of this process does not count.
    """
    from datetime import datetime, timezone

    from app.models import LayerStatus

    url = f"/api/v1/workspaces/{test_workspace.id}/layers"
    # The API's times are UTC without a time zone
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    def stopped(layer_status, updated_at):
        test_layer.status = layer_status
        test_db.commit()
        # On its own: with the status, the update would set it to now
        test_layer.updated_at = updated_at
        test_db.commit()
        listed = client.get(url, headers=auth_headers).json()
        one = client.get(f"{url}/{test_layer.id}", headers=auth_headers).json()
        assert listed[0]["build_stopped"] == one["build_stopped"]
        return one["build_stopped"]

    before_start = datetime(2026, 1, 1)
    assert stopped(LayerStatus.PENDING, before_start) is True
    assert stopped(LayerStatus.PROCESSING, before_start) is True
    # Queued or building in this process
    assert stopped(LayerStatus.PENDING, now) is False
    assert stopped(LayerStatus.PROCESSING, now) is False
    # Not waiting for a build at all
    assert stopped(LayerStatus.COMPLETED, before_start) is False
    assert stopped(LayerStatus.FAILED, before_start) is False


# ---------------------------------------------------------------------------
# Changing a layer
# ---------------------------------------------------------------------------

AREA = {"center_lat": 50.9787, "center_lon": 11.0328, "radius_km": 10}
AT_LIBRARY = {"lat": 50.9780, "lon": 11.0290}


def make_stack(client, auth_headers, **area):
    """A workspace with the given area and one built layer of three libraries."""
    response = client.post(
        "/api/v1/workspaces", headers=auth_headers, json={"name": "Erfurt", **area}
    )
    assert response.status_code == status.HTTP_201_CREATED
    base = f"/api/v1/workspaces/{response.json()['id']}"
    response = client.post(
        f"{base}/layers",
        headers=auth_headers,
        json={
            "name": "Libraries",
            "layer_type": "amenity",
            "tags": {"amenity": "library"},
        },
    )
    assert response.status_code == status.HTTP_201_CREATED
    return base, f"{base}/layers/{response.json()['id']}"


def test_layer_update_checks_bbox_as_on_creation(client, auth_headers, fake_overpass):
    base, url = make_stack(client, auth_headers, **AREA, resolution=9)

    for bbox in ([51.0, 12.0, 50.0], [51.1, 11.1, 50.9, 10.9]):
        response = client.patch(url, headers=auth_headers, json={"bbox": bbox})
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    response = client.patch(
        url, headers=auth_headers, json={"bbox": [-90, -180, 90, 180]}
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert response.json()["detail"].startswith("The area is 20038 km x 40075 km.")

    # Queries still work, and a valid bbox is used by the next build
    assert (
        client.get(f"{base}/query/stats", headers=auth_headers).status_code
        == status.HTTP_200_OK
    )
    small = [50.95, 11.0, 51.0, 11.06]
    response = client.patch(url, headers=auth_headers, json={"bbox": small})
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["metadata"]["needs_rebuild"] is True
    client.post(f"{url}/reingest", headers=auth_headers)
    assert fake_overpass[-1]["bbox"] == small


def test_changed_resolution_keeps_the_old_features_until_rebuilt(client, auth_headers):
    # An area without a resolution, possible through the API only
    base, url = make_stack(client, auth_headers, **AREA)

    def describe_and_score():
        described = client.post(
            f"{base}/query/describe", headers=auth_headers, json=AT_LIBRARY
        ).json()
        scored = client.post(
            f"{base}/query/score",
            headers=auth_headers,
            json={"locations": [AT_LIBRARY]},
        ).json()
        return described["layers"][0]["count"], scored["locations"][0]["score"]

    assert describe_and_score() == (1, 0.571)

    def best_cell():
        top = client.get(f"{base}/query/top-cells?limit=1", headers=auth_headers).json()
        return top["resolution"], top["cells"][0]["score"]

    assert best_cell()[0] == 9
    best_before = best_cell()

    response = client.patch(url, headers=auth_headers, json={"resolution": 8})
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["resolution"] == 8
    assert response.json()["metadata"]["needs_rebuild"] is True
    # The stored features still count, on the grid they were built on
    assert describe_and_score() == (1, 0.571)
    stats = client.get(f"{base}/query/stats", headers=auth_headers).json()
    assert stats["layers"][0]["resolution"] == 9
    assert best_cell() == best_before

    client.post(f"{url}/reingest", headers=auth_headers)
    assert describe_and_score() == (1, 0.571)
    stats = client.get(f"{base}/query/stats", headers=auth_headers).json()
    assert stats["layers"][0]["resolution"] == 8


def test_workspace_resolution_cannot_be_changed_per_layer(client, auth_headers):
    base, url = make_stack(client, auth_headers, **AREA, resolution=9)

    response = client.patch(url, headers=auth_headers, json={"resolution": 8})
    assert response.status_code == status.HTTP_409_CONFLICT
    assert "resolution of all its layers to 9" in response.json()["detail"]

    # The same resolution is no change
    response = client.patch(url, headers=auth_headers, json={"resolution": 9})
    assert response.status_code == status.HTTP_200_OK
    assert not response.json()["metadata"].get("needs_rebuild")


def test_uploaded_layer_cannot_change_its_data(client, auth_headers):
    response = client.post(
        "/api/v1/workspaces",
        headers=auth_headers,
        json={"name": "Erfurt", **AREA, "resolution": 9},
    )
    base = f"/api/v1/workspaces/{response.json()['id']}"
    layer = client.post(
        f"{base}/layers/upload",
        headers=auth_headers,
        json={
            "name": "Residents",
            "features": [
                {**AT_LIBRARY, "value": 100},
                {"lat": 50.99, "lon": 11.05, "value": 200},
            ],
        },
    ).json()
    url = f"{base}/layers/{layer['id']}"

    for change in (
        {"bbox": [50.9, 11.0, 51.0, 11.1]},
        {"resolution": 8},
        {"value_tag": "capacity"},
    ):
        response = client.patch(url, headers=auth_headers, json=change)
        assert response.status_code == status.HTTP_409_CONFLICT, change
        assert "Upload the data again" in response.json()["detail"]

    # Scoring settings can change, and sending the current values is no change
    response = client.patch(
        url,
        headers=auth_headers,
        json={"weight": 0, "value_tag": None, "resolution": 9, "bbox": layer["bbox"]},
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["weight"] == 0
    assert not response.json()["metadata"].get("needs_rebuild")
    assert (
        client.get(f"{base}/query/stats", headers=auth_headers).status_code
        == status.HTTP_200_OK
    )


def test_layer_type_upload_is_reserved(client, auth_headers, test_workspace):
    response = client.post(
        f"/api/v1/workspaces/{test_workspace.id}/layers",
        headers=auth_headers,
        json={
            "name": "Libraries",
            "layer_type": "upload",
            "tags": {"amenity": "library"},
            "bbox": [50.0, 8.0, 50.2, 8.3],
        },
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert "reserved for uploaded layers" in response.json()["detail"]


def test_resolution_must_be_7_to_10(client, auth_headers, test_workspace):
    for resolution in (7, 10):
        response = client.post(
            "/api/v1/workspaces",
            headers=auth_headers,
            json={"name": "Erfurt", **AREA, "resolution": resolution},
        )
        assert response.status_code == status.HTTP_201_CREATED, resolution

    base, url = make_stack(client, auth_headers, **AREA)
    upload = {"name": "Residents", "features": [{**AT_LIBRARY, "value": 100}]}
    preview = {"tags": {"amenity": "library"}, "bbox": [50.95, 11.0, 51.0, 11.06]}
    for resolution in (6, 11, 15):
        requests = [
            ("post", "/api/v1/workspaces", {"name": "Erfurt", **AREA}),
            ("post", f"{base}/layers", {**preview, "name": "L", "layer_type": "x"}),
            ("post", f"{base}/layers/upload", upload),
            ("patch", url, {}),
            ("post", "/api/v1/layer-preview", preview),
        ]
        for method, path, body in requests:
            response = getattr(client, method)(
                path, headers=auth_headers, json={**body, "resolution": resolution}
            )
            assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY, (
                resolution,
                path,
            )


def test_one_point_upload_can_send_its_bbox_back(client, auth_headers):
    response = client.post(
        "/api/v1/workspaces", headers=auth_headers, json={"name": "Erfurt", **AREA}
    )
    base = f"/api/v1/workspaces/{response.json()['id']}"
    layer = client.post(
        f"{base}/layers/upload",
        headers=auth_headers,
        json={"name": "School", "features": [{**AT_LIBRARY, "value": 300}]},
    ).json()
    point = [AT_LIBRARY["lat"], AT_LIBRARY["lon"]] * 2
    assert layer["bbox"] == [point[0], point[1], point[0], point[1]]

    # A client that sends the whole layer back changes only what differs
    response = client.patch(
        f"{base}/layers/{layer['id']}",
        headers=auth_headers,
        json={"weight": 0, "bbox": layer["bbox"]},
    )
    assert response.status_code == status.HTTP_200_OK, response.text
    assert response.json()["weight"] == 0

    # A new box without height is still refused, as on creation
    base, url = make_stack(client, auth_headers, **AREA)
    response = client.patch(
        url, headers=auth_headers, json={"bbox": [50.95, 11.0, 50.95, 11.06]}
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert response.json()["detail"] == "Invalid latitude range"
