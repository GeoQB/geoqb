"""Tests for the potential-grid query that feeds the overlay map."""

from fastapi import status

AREA = {"center_lat": 50.9787, "center_lon": 11.0328, "radius_km": 10}
SPOT = {"lat": 50.9780, "lon": 11.0290}
NEAR = {"lat": 50.9790, "lon": 11.0300}


def _stack(client, headers):
    response = client.post(
        "/api/v1/workspaces",
        headers=headers,
        json={"name": "Grid area", **AREA, "resolution": 9},
    )
    assert response.status_code == status.HTTP_201_CREATED, response.text
    return f"/api/v1/workspaces/{response.json()['id']}"


def _upload(client, headers, base, point, name, weight):
    response = client.post(
        f"{base}/layers/upload",
        headers=headers,
        json={"name": name, "weight": weight, "features": [{**point, "value": 1}]},
    )
    assert response.status_code == status.HTTP_201_CREATED, response.text


def test_potential_grid_shape_and_score(client, auth_headers):
    base = _stack(client, auth_headers)
    _upload(client, auth_headers, base, SPOT, "A", weight=2.0)
    _upload(client, auth_headers, base, NEAR, "B", weight=1.0)

    grid = client.get(f"{base}/query/potential-grid", headers=auth_headers)
    assert grid.status_code == status.HTTP_200_OK, grid.text
    grid = grid.json()

    assert grid["resolution"] == 9
    assert grid["cells"], "expected some scorable cells"
    assert grid["cells_evaluated"] == len(grid["cells"])

    layers = {layer["layer_id"]: layer for layer in grid["layers"]}
    assert len(layers) == 2
    assert {layer["name"] for layer in grid["layers"]} == {"A", "B"}

    cell = grid["cells"][0]
    assert 5 <= len(cell["boundary"]) <= 7  # an H3 hexagon (pentagons have 5)
    assert all(len(point) == 2 for point in cell["boundary"])
    assert set(cell["potentials"]) == set(layers)
    assert all(0.0 <= p <= 1.0 for p in cell["potentials"].values())

    # The client-side score (weighted mean of the potentials) matches the server's
    # score at the cell center -- the whole point of letting the map recompute locally.
    num = sum(layers[lid]["weight"] * p for lid, p in cell["potentials"].items())
    den = sum(abs(layers[lid]["weight"]) for lid in cell["potentials"])
    client_score = num / den if den else 0.0

    scored = client.post(
        f"{base}/query/score",
        headers=auth_headers,
        json={"locations": [{"lat": cell["lat"], "lon": cell["lon"]}]},
    ).json()
    server_score = scored["locations"][0]["score"]
    assert abs(client_score - server_score) < 0.01


def test_potential_grid_needs_auth(client):
    response = client.get("/api/v1/workspaces/whatever/query/potential-grid")
    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_potential_grid_time_filter(client, auth_headers):
    """A time window limits which facts the grid scores."""
    base = _stack(client, auth_headers)
    client.post(
        f"{base}/layers/upload",
        headers=auth_headers,
        json={
            "name": "Sightings",
            "features": [
                {**SPOT, "value": 1, "observed_at": "2026-12-07T10:00:00Z"},
                {**SPOT, "value": 1, "observed_at": "2026-12-07T14:00:00Z"},
            ],
        },
    )
    full = client.get(f"{base}/query/potential-grid", headers=auth_headers).json()
    windowed = client.get(
        f"{base}/query/potential-grid?at=2026-12-07T10:00:00Z&window_s=300",
        headers=auth_headers,
    ).json()
    # The window keeps only the 10:00 fact, so fewer or equal cells are scored.
    assert windowed["cells_evaluated"] <= full["cells_evaluated"]
    assert windowed["cells"], "the 10:00 fact still yields cells"
