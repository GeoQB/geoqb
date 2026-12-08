"""Tests for time per fact: observed_at / entity_id, the query time window, positions."""

from fastapi import status

AREA = {"center_lat": 50.9787, "center_lon": 11.0328, "radius_km": 10}
SPOT = {"lat": 50.9780, "lon": 11.0290}

T1 = "2026-12-07T10:00:00Z"
T2 = "2026-12-07T12:00:00Z"
T3 = "2026-12-07T14:00:00Z"


def _stack(client, headers):
    response = client.post(
        "/api/v1/workspaces",
        headers=headers,
        json={"name": "Sightings area", **AREA, "resolution": 9},
    )
    assert response.status_code == status.HTTP_201_CREATED, response.text
    return f"/api/v1/workspaces/{response.json()['id']}"


def _upload(client, headers, base, features, name="Sightings"):
    response = client.post(
        f"{base}/layers/upload",
        headers=headers,
        json={"name": name, "features": features},
    )
    assert response.status_code == status.HTTP_201_CREATED, response.text
    return response.json()


def _describe(client, headers, base, query=""):
    response = client.post(
        f"{base}/query/describe{query}",
        headers=headers,
        json={**SPOT, "radius_m": 1000},
    )
    assert response.status_code == status.HTTP_200_OK, response.text
    return response.json()["layers"][0]


def test_upload_keeps_observed_at_and_entity_id(client, auth_headers):
    base = _stack(client, auth_headers)
    _upload(
        client,
        auth_headers,
        base,
        [{**SPOT, "value": 1, "name": "A", "observed_at": T2, "entity_id": "drone-7"}],
    )
    layer = _describe(client, auth_headers, base)
    assert layer["count"] == 1
    nearest = layer["nearest"][0]
    assert nearest["observed_at"].startswith("2026-12-07T12:00:00")
    assert nearest["entity_id"] == "drone-7"


def test_time_window_filters_facts(client, auth_headers):
    base = _stack(client, auth_headers)
    _upload(
        client,
        auth_headers,
        base,
        [
            {**SPOT, "observed_at": T1, "name": "t1"},
            {**SPOT, "observed_at": T2, "name": "t2"},
            {**SPOT, "observed_at": T3, "name": "t3"},
        ],
    )
    # No filter: every fact counts.
    assert _describe(client, auth_headers, base)["count"] == 3

    # A 30-minute window around T2 keeps only the T2 fact (T1, T3 are 2 h away).
    layer = _describe(client, auth_headers, base, f"?at={T2}&window_s=1800")
    assert layer["count"] == 1
    assert layer["nearest"][0]["observed_at"].startswith("2026-12-07T12:00:00")

    # A wider window (±3 h) keeps all three.
    assert (
        _describe(client, auth_headers, base, f"?at={T2}&window_s=10800")["count"] == 3
    )


def test_include_timeless(client, auth_headers):
    base = _stack(client, auth_headers)
    _upload(
        client,
        auth_headers,
        base,
        [
            {**SPOT, "name": "timeless"},  # no observed_at
            {**SPOT, "observed_at": T2, "name": "timed"},
        ],
    )
    # A window around T1 excludes the T2 fact; the timeless one is kept by default.
    layer = _describe(client, auth_headers, base, f"?at={T1}&window_s=60")
    assert layer["count"] == 1
    assert layer["nearest"][0]["observed_at"] is None

    # include_timeless=false drops the timeless fact too.
    layer = _describe(
        client, auth_headers, base, f"?at={T1}&window_s=60&include_timeless=false"
    )
    assert layer["count"] == 0


def test_stats_honour_the_window(client, auth_headers):
    base = _stack(client, auth_headers)
    _upload(
        client,
        auth_headers,
        base,
        [{**SPOT, "observed_at": T1}, {**SPOT, "observed_at": T3}],
    )
    # Default: both facts.
    stats = client.get(f"{base}/query/stats", headers=auth_headers).json()
    assert stats["layers"][0]["feature_count"] == 2
    # A window around T2 (±5 min) excludes both.
    stats = client.get(
        f"{base}/query/stats?at={T2}&window_s=300", headers=auth_headers
    ).json()
    assert stats["layers"][0]["feature_count"] == 0


def test_positions_latest_per_entity(client, auth_headers):
    base = _stack(client, auth_headers)
    _upload(
        client,
        auth_headers,
        base,
        [
            {"lat": 50.9780, "lon": 11.0290, "observed_at": T1, "entity_id": "car-1"},
            {"lat": 50.9800, "lon": 11.0300, "observed_at": T3, "entity_id": "car-1"},
            {"lat": 50.9790, "lon": 11.0310, "observed_at": T2, "entity_id": "car-2"},
            {
                "lat": 50.9785,
                "lon": 11.0295,
                "observed_at": T2,
            },  # no entity_id: skipped
        ],
        name="Fleet",
    )
    # No "at": the latest of each entity.
    data = client.get(f"{base}/query/positions", headers=auth_headers).json()
    by_entity = {p["entity_id"]: p for p in data["positions"]}
    assert set(by_entity) == {"car-1", "car-2"}
    assert by_entity["car-1"]["observed_at"].startswith("2026-12-07T14:00:00")  # T3
    assert by_entity["car-1"]["lat"] == 50.9800

    # As of T2: car-1's latest at or before T2 is its T1 point.
    data = client.get(f"{base}/query/positions?at={T2}", headers=auth_headers).json()
    by_entity = {p["entity_id"]: p for p in data["positions"]}
    assert by_entity["car-1"]["observed_at"].startswith("2026-12-07T10:00:00")  # T1
    assert by_entity["car-1"]["lat"] == 50.9780
    assert by_entity["car-2"]["observed_at"].startswith("2026-12-07T12:00:00")  # T2


def test_time_params_default_to_today(client, auth_headers):
    """Without the time params the answer is exactly as before (regression)."""
    base = _stack(client, auth_headers)
    _upload(client, auth_headers, base, [{**SPOT, "observed_at": T1}, {**SPOT}])
    assert _describe(client, auth_headers, base)["count"] == 2
