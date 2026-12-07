"""Tests for uploaded layers, the two-step floating catchment area and the Huff model."""

import json
import math

import h3
import pytest
from fastapi import status

from app.services.ingestion import feature_value

# Three places in Erfurt, several kilometers apart
A = (50.9780, 11.0290)
B = (50.9400, 11.0600)
C = (51.0100, 10.9800)


def center_of(point, resolution=9):
    """Center of the H3 cell of a point, where aggregated demand is placed."""
    return h3.cell_to_latlng(h3.latlng_to_cell(point[0], point[1], resolution))


@pytest.fixture
def base(client, auth_headers):
    response = client.post(
        "/api/v1/workspaces",
        headers=auth_headers,
        json={
            "name": "Erfurt",
            "center_lat": 50.9787,
            "center_lon": 11.0328,
            "radius_km": 10,
            "resolution": 9,
        },
    )
    return f"/api/v1/workspaces/{response.json()['id']}"


def upload(client, auth_headers, base, name, points, **extra):
    response = client.post(
        f"{base}/layers/upload",
        headers=auth_headers,
        json={
            "name": name,
            "features": [
                {"lat": lat, "lon": lon, "value": value, "name": label}
                for (lat, lon), value, label in points
            ],
            **extra,
        },
    )
    assert response.status_code == status.HTTP_201_CREATED, response.text
    return response.json()


# ---------------------------------------------------------------------------
# Uploads and values
# ---------------------------------------------------------------------------


def test_upload_layer(client, auth_headers, base):
    layer = upload(
        client,
        auth_headers,
        base,
        "Residents",
        [(A, 100, "block a"), (B, 400, "block b")],
        value_unit="residents",
        source="City statistics 2025",
    )
    assert layer["status"] == "completed"
    assert layer["feature_count"] == 2
    assert layer["metadata"]["value_total"] == 500
    assert layer["metadata"]["value_unit"] == "residents"

    # Provenance names the uploaded source instead of OpenStreetMap
    data = client.get(f"{base}/query/stats", headers=auth_headers).json()
    assert data["provenance"]["source"] is None
    assert data["provenance"]["layers"][0]["source"] == "City statistics 2025"

    # There is nothing to fetch again
    response = client.post(
        f"{base}/layers/{layer['id']}/reingest", headers=auth_headers
    )
    assert response.status_code == status.HTTP_409_CONFLICT


def test_upload_rejects_points_spread_too_far(client, auth_headers, base):
    response = client.post(
        f"{base}/layers/upload",
        headers=auth_headers,
        json={
            "name": "Germany",
            "features": [{"lat": 47.5, "lon": 8.0}, {"lat": 54.5, "lon": 13.5}],
        },
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_feature_value_from_osm_tag():
    assert feature_value({"beds": "120"}, "beds") == 120
    assert feature_value({"capacity": "1,5"}, "capacity") == 1.5
    assert feature_value({"beds": "120 beds"}, "beds") == 120
    # Missing, unreadable or zero values count as one
    assert feature_value({"beds": "many"}, "beds") == 1
    assert feature_value({"beds": "0"}, "beds") == 1
    assert feature_value({}, "beds") == 1
    assert feature_value({"beds": "120"}, None) == 1


# ---------------------------------------------------------------------------
# Two-step floating catchment area
# ---------------------------------------------------------------------------


@pytest.fixture
def clinics_and_residents(client, auth_headers, base):
    supply = upload(
        client,
        auth_headers,
        base,
        "Doctors",
        [(center_of(A), 10, "Practice A"), (center_of(B), 10, "Practice B")],
    )
    demand = upload(
        client,
        auth_headers,
        base,
        "Residents",
        [(A, 100, None), (B, 400, None), (C, 50, None)],
    )
    return {"supply_layer_id": supply["id"], "demand_layer_id": demand["id"]}


def test_two_step_fca(client, auth_headers, base, clinics_and_residents):
    response = client.post(
        f"{base}/query/supply-demand",
        headers=auth_headers,
        json={**clinics_and_residents, "catchment_m": 1000, "decay": "step"},
    )
    assert response.status_code == status.HTTP_200_OK, response.text
    data = response.json()

    summary = data["summary"]
    assert summary["total_capacity"] == 20
    assert summary["total_demand"] == 550
    # 50 of 550 people have no practice within reach
    assert summary["share_of_demand_without_access"] == round(50 / 550, 4)
    # (100 * 0.1 + 400 * 0.025 + 50 * 0) / 550
    assert summary["mean_accessibility"] == pytest.approx(20 / 550, abs=1e-6)

    # Worst first: nobody in reach, then the crowded practice
    underserved = data["underserved_cells"]
    assert [cell["demand"] for cell in underserved] == [50, 400, 100]
    assert [cell["accessibility"] for cell in underserved] == [0, 0.025, 0.1]

    pressure = data["facilities_under_most_pressure"]
    assert pressure[0]["name"] == "Practice B"
    assert pressure[0]["capacity_per_demand"] == 0.025
    assert pressure[0]["demand_in_catchment"] == 400


def test_two_step_fca_lists_only_the_ends_of_the_ranking(
    client, auth_headers, base, clinics_and_residents
):
    response = client.post(
        f"{base}/query/supply-demand",
        headers=auth_headers,
        json={
            **clinics_and_residents,
            "catchment_m": 1000,
            "decay": "step",
            "limit": 1,
        },
    )
    data = response.json()
    assert data["summary"]["demand_cells"] == 3
    # Up to limit cells per list, not every demand cell
    assert [cell["demand"] for cell in data["underserved_cells"]] == [50]
    assert [cell["demand"] for cell in data["best_served_cells"]] == [100]
    assert len(data["facilities_under_most_pressure"]) == 1


def test_demand_in_catchment_is_weighted_by_the_decay(client, auth_headers, base):
    lat, lon = center_of(A)
    supply = upload(client, auth_headers, base, "Pharmacy", [((lat, lon), 1, "P")])
    # 100 people at the pharmacy, about 400 m and about 700 m east of it
    demand = upload(
        client,
        auth_headers,
        base,
        "Residents",
        [((lat, lon + d), 100, None) for d in (0, 0.0057, 0.01)],
    )
    body = {"supply_layer_id": supply["id"], "demand_layer_id": demand["id"]}
    within = {}
    for decay in ("step", "gaussian"):
        response = client.post(
            f"{base}/query/supply-demand",
            headers=auth_headers,
            json={**body, "catchment_m": 1000, "decay": decay},
        )
        facility = response.json()["facilities_under_most_pressure"][0]
        within[decay] = facility["demand_in_catchment"]
        assert facility["capacity_per_demand"] == pytest.approx(
            1 / within[decay], rel=1e-3
        )
    # Everybody lives within the catchment, but farther people count for less
    assert within["step"] == 300
    assert 100 < within["gaussian"] < 250


def test_two_step_fca_conserves_capacity(
    client, auth_headers, base, clinics_and_residents
):
    """With every facility reached, demand times accessibility adds up to capacity."""
    response = client.post(
        f"{base}/query/supply-demand",
        headers=auth_headers,
        json={**clinics_and_residents, "catchment_m": 1000, "decay": "gaussian"},
    )
    data = response.json()
    cells = data["underserved_cells"]
    total = sum(cell["demand"] * cell["accessibility"] for cell in cells)
    assert total == pytest.approx(data["summary"]["total_capacity"], rel=1e-3)


def test_demand_outside_the_area_is_left_out(client, auth_headers, base):
    """Demand in the margin around the area must not count as underserved."""
    outside = (51.0800, 11.0328)  # about 11 km north of the center, radius is 10 km
    supply = upload(client, auth_headers, base, "Doctors", [(center_of(A), 10, "A")])
    demand = upload(
        client, auth_headers, base, "Residents", [(A, 100, None), (outside, 900, None)]
    )
    body = {"supply_layer_id": supply["id"], "demand_layer_id": demand["id"]}

    response = client.post(
        f"{base}/query/supply-demand",
        headers=auth_headers,
        json={**body, "catchment_m": 1000, "decay": "step"},
    )
    assert response.status_code == status.HTTP_200_OK, response.text
    summary = response.json()["summary"]
    assert summary["total_demand"] == 100
    assert summary["share_of_demand_without_access"] == 0

    response = client.post(
        f"{base}/query/huff",
        headers=auth_headers,
        json={"store_layer_id": supply["id"], "demand_layer_id": demand["id"]},
    )
    assert response.status_code == status.HTTP_200_OK, response.text
    assert response.json()["summary"]["total_demand"] == 100


def test_supply_demand_needs_built_layers(client, auth_headers, base):
    response = client.post(
        f"{base}/query/supply-demand",
        headers=auth_headers,
        json={"supply_layer_id": "nope", "demand_layer_id": "nope"},
    )
    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert "supply layer" in response.json()["detail"]


# ---------------------------------------------------------------------------
# Huff model
# ---------------------------------------------------------------------------


def stores_around_demand(client, auth_headers, base, attractiveness_east):
    """Demand in one cell, with a store 0.01 degrees to the west and to the east."""
    lat, lon = center_of(A)
    stores = upload(
        client,
        auth_headers,
        base,
        "Shops",
        [
            ((lat, lon - 0.01), 1, "West"),
            ((lat, lon + 0.01), attractiveness_east, "East"),
        ],
    )
    demand = upload(client, auth_headers, base, "Customers", [((lat, lon), 1000, None)])
    return {"store_layer_id": stores["id"], "demand_layer_id": demand["id"]}, (lat, lon)


def test_huff_splits_demand_evenly_between_equal_stores(client, auth_headers, base):
    layers, _ = stores_around_demand(client, auth_headers, base, 1)
    response = client.post(f"{base}/query/huff", headers=auth_headers, json=layers)
    assert response.status_code == status.HTTP_200_OK, response.text
    stores = response.json()["stores"]
    assert [store["market_share"] for store in stores] == [0.5, 0.5]
    assert [store["expected_demand"] for store in stores] == [500, 500]


def test_huff_favors_the_more_attractive_store(client, auth_headers, base):
    layers, center = stores_around_demand(client, auth_headers, base, 4)
    response = client.post(
        f"{base}/query/huff",
        headers=auth_headers,
        json={**layers, "locations": [{"lat": center[0], "lon": center[1]}]},
    )
    data = response.json()
    # Same distance, four times the attractiveness, alpha = 1
    assert [(s["name"], s["market_share"]) for s in data["stores"]] == [
        ("East", 0.8),
        ("West", 0.2),
    ]
    assert data["locations"][0]["most_likely"][0] == {
        "name": "East",
        "is_candidate": False,
        "probability": 0.8,
    }

    # With alpha = 0 attractiveness is ignored
    response = client.post(
        f"{base}/query/huff", headers=auth_headers, json={**layers, "alpha": 0}
    )
    assert [s["market_share"] for s in response.json()["stores"]] == [0.5, 0.5]


def test_huff_candidate_site(client, auth_headers, base):
    layers, center = stores_around_demand(client, auth_headers, base, 1)
    response = client.post(
        f"{base}/query/huff",
        headers=auth_headers,
        json={
            **layers,
            "candidate": {"lat": center[0], "lon": center[1], "label": "New shop"},
        },
    )
    data = response.json()
    candidate = data["candidate"]
    # Right at the customers, against two stores about 700 m away
    assert candidate["market_share"] > 0.9
    assert candidate["rank_among_stores"] == 1
    assert candidate["newly_served_demand"] == 0
    losses = candidate["takes_most_from"]
    assert len(losses) == 2
    assert losses[0]["demand_lost"] == losses[1]["demand_lost"]
    assert losses[0]["share_lost"] > 0.9
    # The store list describes the market without the candidate
    assert [store["market_share"] for store in data["stores"]] == [0.5, 0.5]
    assert [loss["demand_before"] for loss in losses] == [500, 500]


def test_huff_reports_demand_out_of_reach(client, auth_headers, base):
    layers, _ = stores_around_demand(client, auth_headers, base, 1)
    response = client.post(
        f"{base}/query/huff",
        headers=auth_headers,
        json={**layers, "max_distance_m": 300},
    )
    data = response.json()
    assert data["summary"]["demand_without_store_in_reach"] == 1000
    assert data["stores"] == []


# ---------------------------------------------------------------------------
# Numbers JSON does not have
# ---------------------------------------------------------------------------


def post_text(client, auth_headers, url, data):
    """
    Post data as JSON text with NaN and Infinity, which json.dumps writes and
    the API's JSON reader accepts, although JSON has no such numbers.
    """
    return client.post(
        url,
        headers={**auth_headers, "Content-Type": "application/json"},
        content=json.dumps(data),
    )


def test_non_finite_numbers_are_refused(client, auth_headers, base):
    # An infinite value used to be stored, and listing the layers then failed
    points = [{"lat": A[0], "lon": A[1], "value": math.inf}]
    response = post_text(
        client,
        auth_headers,
        f"{base}/layers/upload",
        {"name": "Residents", "features": points},
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    # The answer names the field, without the value
    assert [error["loc"] for error in response.json()["detail"]] == [
        ["body", "features", 0, "value"]
    ]
    response = client.get(f"{base}/layers", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == []

    # Large values add up to infinity: refused as well
    points = [{"lat": A[0], "lon": A[1], "value": 1e308}] * 2
    response = client.post(
        f"{base}/layers/upload",
        headers=auth_headers,
        json={"name": "Residents", "features": points},
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    # NaN fails a range check, and the answer that says so is valid JSON
    response = post_text(
        client,
        auth_headers,
        "/api/v1/workspaces",
        {"name": "Erfurt", "center_lat": math.nan, "center_lon": 11.03, "radius_km": 3},
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert [error["loc"] for error in response.json()["detail"]] == [
        ["body", "center_lat"]
    ]

    layers, center = stores_around_demand(client, auth_headers, base, 1)
    for attractiveness in (math.inf, 1e300):
        candidate = {
            "lat": center[0],
            "lon": center[1],
            "attractiveness": attractiveness,
        }
        response = post_text(
            client,
            auth_headers,
            f"{base}/query/huff",
            {**layers, "alpha": 2, "candidate": candidate},
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    response = post_text(
        client,
        auth_headers,
        f"{base}/query/score",
        {
            "locations": [{"lat": center[0], "lon": center[1]}],
            "weights": {layers["store_layer_id"]: math.nan},
        },
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_score_weights_are_bounded(client, auth_headers, base):
    # Two weights of 1e308 add up to infinity, and the score is lost
    layers, center = stores_around_demand(client, auth_headers, base, 1)
    ids = [layers["store_layer_id"], layers["demand_layer_id"]]
    location = [{"lat": center[0], "lon": center[1]}]
    for weight in (1e308, -1.1e9):
        response = client.post(
            f"{base}/query/score",
            headers=auth_headers,
            json={"locations": location, "weights": {i: weight for i in ids}},
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    # Up to the limit only the ratio of the weights counts
    scores = []
    for weight in (1, 1e9):
        response = client.post(
            f"{base}/query/score",
            headers=auth_headers,
            json={"locations": location, "weights": {i: weight for i in ids}},
        )
        assert response.status_code == status.HTTP_200_OK, response.text
        scores.append(response.json()["locations"][0]["score"])
    assert scores[0] == scores[1] > 0
