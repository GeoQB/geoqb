"""Tests for what an agent needs: API keys, catalog, building layers and queries."""

import pytest
from fastapi import status

from app.services import overpass, potential
from app.services.geo import bbox_from_center, bbox_span_km, haversine_m

ERFURT = {
    "center_lat": 50.9787,
    "center_lon": 11.0328,
    "radius_km": 10,
    "resolution": 9,
}


@pytest.fixture
def stack(client, auth_headers):
    """A workspace with an area and one built layer of three libraries."""
    response = client.post(
        "/api/v1/workspaces", headers=auth_headers, json={"name": "Erfurt", **ERFURT}
    )
    assert response.status_code == status.HTTP_201_CREATED
    workspace_id = response.json()["id"]

    response = client.post(
        f"/api/v1/workspaces/{workspace_id}/layers",
        headers=auth_headers,
        json={
            "name": "Libraries",
            "layer_type": "amenity",
            "tags": {"amenity": "library"},
        },
    )
    assert response.status_code == status.HTTP_201_CREATED
    return {"workspace_id": workspace_id, "layer_id": response.json()["id"]}


# ---------------------------------------------------------------------------
# API keys
# ---------------------------------------------------------------------------


def test_api_key_lifecycle(client, auth_headers):
    response = client.post(
        "/api/v1/api-keys", headers=auth_headers, json={"name": "agent"}
    )
    assert response.status_code == status.HTTP_201_CREATED
    created = response.json()
    assert created["key"].startswith("gqb_")

    # The key works in its own header and as a Bearer token
    for headers in (
        {"X-API-Key": created["key"]},
        {"Authorization": f"Bearer {created['key']}"},
    ):
        response = client.get("/api/v1/workspaces", headers=headers)
        assert response.status_code == status.HTTP_200_OK

    # Listing never returns the secret
    response = client.get("/api/v1/api-keys", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    assert len(response.json()) == 1
    assert "key" not in response.json()[0]
    assert response.json()[0]["last_used_at"] is not None

    # A revoked key stops working
    response = client.delete(f"/api/v1/api-keys/{created['id']}", headers=auth_headers)
    assert response.status_code == status.HTTP_204_NO_CONTENT
    response = client.get("/api/v1/workspaces", headers={"X-API-Key": created["key"]})
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_unknown_api_key_is_rejected(client):
    response = client.get("/api/v1/workspaces", headers={"X-API-Key": "gqb_nope"})
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


# ---------------------------------------------------------------------------
# Catalog
# ---------------------------------------------------------------------------


def test_catalog_search(client, auth_headers):
    response = client.get("/api/v1/catalog/tags?q=bibliothek", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "learning" in data["topics"]
    assert data["entries"][0]["tags"] == {"amenity": "library"}

    response = client.get("/api/v1/catalog/tags?topic=learning", headers=auth_headers)
    assert response.json()["count"] >= 5


def test_catalog_search_refuses_long_queries(client, auth_headers):
    # Each word of a query is looked up on its own: the limit keeps a request cheap
    query = "Bibliothek " * 9 + "x"
    assert len(query) == 100
    response = client.get(
        "/api/v1/catalog/tags", params={"q": query}, headers=auth_headers
    )
    assert response.status_code == status.HTTP_200_OK
    assert [entry["id"] for entry in response.json()["entries"]] == ["libraries"]

    response = client.get(
        "/api/v1/catalog/tags", params={"q": query + "y"}, headers=auth_headers
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


@pytest.mark.parametrize(
    "query, expected",
    [
        ("Bibliotheken", ["libraries"]),
        ("Stadtbibliothek", ["libraries"]),
        ("Haltestellen", ["public_transport"]),
        ("Universitäten", ["higher_education"]),
        ("Hotels", ["accommodation"]),
        ("Musikhochschule", ["higher_education"]),
        ("Industriegebiet", ["industry"]),
        ("Sportplatz", ["playgrounds_and_sports"]),
        ("bibli", ["libraries"]),
        ("public_transport", ["public_transport"]),
        # A keyword inside a longer word is not enough
        ("parking", []),
        ("Parkplatz", []),
        ("Sparkasse", []),
        ("Barrierefreiheit", []),
        # Each word counts, whether it is a whole word or a compound
        ("Bushaltestelle Bibliothek", ["libraries", "public_transport"]),
        ("Grundschule und Bibliothek", ["libraries", "schools"]),
        ("Stadtbibliothek und Park", ["libraries", "parks"]),
        ("Parkplatz und Bibliothek", ["libraries"]),
    ],
)
def test_catalog_search_prefers_whole_words(query, expected):
    from app.catalog import search

    assert [entry["id"] for entry in search(query)] == expected


def test_catalog_entries_are_valid_layer_definitions():
    from app.catalog import CATALOG
    from app.schemas import LayerAssetCreate, LayerCreate

    ids = [entry["id"] for entry in CATALOG]
    assert len(ids) == len(set(ids)), "catalog ids must be unique"
    for entry in CATALOG:
        overpass.validate_tags(entry["tags"])
        assert entry["polarity"] in ("positive", "negative")
        assert all(word == word.lower() for word in entry["keywords"]), entry["id"]
        # GET /catalog/tags passes these values to layer creation as they are
        definition = {
            "name": entry["label"],
            "tags": entry["tags"],
            "polarity": entry["polarity"],
            "reach_m": entry["reach_m"],
            "max_count": entry["max_count"],
            "value_tag": entry.get("value_tag"),
        }
        LayerCreate(layer_type=sorted(entry["tags"])[0], **definition)
        LayerAssetCreate(**definition)


# ---------------------------------------------------------------------------
# Building layers
# ---------------------------------------------------------------------------


def test_layer_uses_workspace_area_and_gets_built(
    client, auth_headers, stack, fake_overpass
):
    response = client.get(
        f"/api/v1/workspaces/{stack['workspace_id']}/layers", headers=auth_headers
    )
    layer = response.json()[0]
    assert layer["status"] == "completed"
    assert layer["feature_count"] == 3
    assert layer["resolution"] == 9
    assert layer["polarity"] == "positive"
    assert layer["metadata"]["cell_count"] == 3
    assert "OpenStreetMap" in layer["metadata"]["license"]

    # The bbox is the workspace area plus a 2 km margin, and was sent to Overpass
    expected = bbox_from_center(50.9787, 11.0328, 12)
    assert layer["bbox"] == expected
    assert fake_overpass[0] == {"tags": {"amenity": "library"}, "bbox": expected}


def test_reingest_does_not_duplicate_features(client, auth_headers, stack):
    base = f"/api/v1/workspaces/{stack['workspace_id']}"
    response = client.post(
        f"{base}/layers/{stack['layer_id']}/reingest", headers=auth_headers
    )
    assert response.status_code == status.HTTP_200_OK
    response = client.get(f"{base}/query/stats", headers=auth_headers)
    assert response.json()["layers"][0]["feature_count"] == 3


def test_layer_without_bbox_needs_workspace_area(client, auth_headers, test_workspace):
    response = client.post(
        f"/api/v1/workspaces/{test_workspace.id}/layers",
        headers=auth_headers,
        json={"name": "x", "layer_type": "amenity", "tags": {"amenity": "library"}},
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_area_limits(client, auth_headers, test_workspace):
    response = client.post(
        "/api/v1/workspaces",
        headers=auth_headers,
        json={"name": "Too big", **{**ERFURT, "radius_km": 500}},
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    response = client.post(
        f"/api/v1/workspaces/{test_workspace.id}/layers",
        headers=auth_headers,
        json={
            "name": "Too big",
            "layer_type": "amenity",
            "tags": {"amenity": "library"},
            "bbox": [47.0, 6.0, 55.0, 15.0],
        },
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_tags_that_could_alter_the_query_are_rejected(
    client, auth_headers, test_workspace
):
    response = client.post(
        f"/api/v1/workspaces/{test_workspace.id}/layers",
        headers=auth_headers,
        json={
            "name": "Injection",
            "layer_type": "amenity",
            "tags": {"amenity": 'library"];out;'},
            "bbox": [50.0, 8.0, 50.2, 8.3],
        },
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


@pytest.mark.parametrize(
    "value, accepted",
    [
        ("library", True),
        ("school|kindergarten", True),
        ("*", True),
        ("building:levels-x_1", True),
        # "*" means any value only on its own; inside a value it would match
        # literally and quietly find nothing
        ("school*", False),
        ("school|*", False),
        # Empty alternatives
        ("school|", False),
        ("|school", False),
        ("school||college", False),
        # Characters OpenStreetMap values may have but the query must not get
        ("Deutsche Post AG", False),
        ("coffee_shop;cake", False),
        ("Stadtbücherei", False),
        ("library\n", False),
        ("a" * 256, False),
    ],
)
def test_tag_values(value, accepted):
    if accepted:
        overpass.validate_tags({"amenity": value})
    else:
        with pytest.raises(ValueError):
            overpass.validate_tags({"amenity": value})
    with pytest.raises(ValueError):
        overpass.validate_tags({"amenity\n": "library"})


def test_failed_fetch_marks_layer_as_failed(client, auth_headers, monkeypatch):
    def broken_fetch(tags, bbox, db):
        raise overpass.OverpassError("Overpass is rate limiting requests.")

    monkeypatch.setattr(overpass, "fetch_osm_features", broken_fetch)

    response = client.post(
        "/api/v1/workspaces", headers=auth_headers, json={"name": "Erfurt", **ERFURT}
    )
    workspace_id = response.json()["id"]
    client.post(
        f"/api/v1/workspaces/{workspace_id}/layers",
        headers=auth_headers,
        json={"name": "L", "layer_type": "amenity", "tags": {"amenity": "library"}},
    )
    base = f"/api/v1/workspaces/{workspace_id}"
    layer = client.get(f"{base}/layers", headers=auth_headers).json()[0]
    assert layer["status"] == "failed"
    assert "rate limiting" in layer["error_message"]

    # Queries say clearly that the layer was left out, and that it will not be
    # built without a rebuild
    response = client.get(f"{base}/query/stats", headers=auth_headers)
    data = response.json()
    assert data["layers"] == []
    not_ready = data["layers_not_ready"][0]
    assert not_ready["status"] == "failed"
    assert "rate limiting" in not_ready["error_message"]
    assert not_ready["note"].startswith("Building this layer failed")
    assert "not built yet" not in not_ready["note"]


def test_layer_still_building_is_left_out(client, auth_headers, stack, test_db):
    from app.models import Layer, LayerStatus

    test_db.query(Layer).filter(Layer.id == stack["layer_id"]).update(
        {"status": LayerStatus.PROCESSING}
    )
    test_db.commit()

    response = client.get(
        f"/api/v1/workspaces/{stack['workspace_id']}/query/stats",
        headers=auth_headers,
    )
    data = response.json()
    assert data["layers"] == []
    assert data["layers_not_ready"] == [
        {
            "layer_id": stack["layer_id"],
            "name": "Libraries",
            "status": "processing",
            "note": "Layer is not built yet and was left out of this answer.",
            "error_message": None,
        }
    ]


# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------


def test_describe_location(client, auth_headers, stack):
    response = client.post(
        f"/api/v1/workspaces/{stack['workspace_id']}/query/describe",
        headers=auth_headers,
        json={"lat": 50.9780, "lon": 11.0300, "radius_m": 500},
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    layer = data["layers"][0]
    assert layer["count"] == 1
    assert layer["nearest"][0]["name"] == "Stadtbibliothek"
    assert layer["nearest_distance_m"] == round(
        haversine_m(50.9780, 11.0300, 50.9780, 11.0290)
    )
    assert layer["nearest"][0]["osm_url"] == "https://www.openstreetmap.org/node/1"
    assert data["provenance"]["layers"][0]["tags"] == {"amenity": "library"}


def test_score_ranks_locations(client, auth_headers, stack):
    response = client.post(
        f"/api/v1/workspaces/{stack['workspace_id']}/query/score",
        headers=auth_headers,
        json={
            "locations": [
                {"label": "far", "lat": 50.9000, "lon": 11.2000},
                {"label": "at the library", "lat": 50.9780, "lon": 11.0290},
                {"label": "500 m away", "lat": 50.9780, "lon": 11.0361},
            ],
            "reach_m": 1000,
        },
    )
    assert response.status_code == status.HTTP_200_OK
    locations = response.json()["locations"]
    assert [item["label"] for item in locations] == [
        "at the library",
        "500 m away",
        "far",
    ]
    # One library at the spot out of three that could count: 1 / (1 + 1/2 + 1/4)
    assert locations[0]["score"] == 0.571
    assert locations[0]["breakdown"][0]["potential"] == 0.571
    # At half the reach the Gaussian has dropped to about a third
    distance = haversine_m(50.9780, 11.0361, 50.9780, 11.0290)
    assert locations[1]["score"] == round(potential.decay(distance, 1000) / 1.75, 3)
    assert 0.15 < locations[1]["score"] < 0.2
    assert locations[2]["score"] == 0.0
    assert locations[2]["breakdown"][0]["nearest_distance_m"] is None


def test_negative_layer_lowers_the_score(client, auth_headers, stack):
    base = f"/api/v1/workspaces/{stack['workspace_id']}"
    client.post(
        f"{base}/layers",
        headers=auth_headers,
        json={
            "name": "Same places, negative",
            "layer_type": "amenity",
            "tags": {"amenity": "library"},
            "polarity": "negative",
            "weight": 3,
        },
    )
    response = client.post(
        f"{base}/query/score",
        headers=auth_headers,
        json={"locations": [{"lat": 50.9780, "lon": 11.0290}]},
    )
    # (+1 - 3) * 0.571 over a total weight of 4
    assert response.json()["locations"][0]["score"] == -0.286


def test_top_cells(client, auth_headers, stack):
    base = f"/api/v1/workspaces/{stack['workspace_id']}"
    response = client.get(f"{base}/query/top-cells?limit=5", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["resolution"] == 9
    # Three cells with a library, each with its six neighbors
    assert data["cells_evaluated"] == 21
    scores = [cell["score"] for cell in data["cells"]]
    assert len(scores) == 5
    assert scores == sorted(scores, reverse=True)
    assert scores[0] > 0.5

    worst = client.get(f"{base}/query/top-cells?order=worst", headers=auth_headers)
    assert worst.json()["cells"][0]["score"] <= scores[-1]


def test_stats(client, auth_headers, stack):
    response = client.get(
        f"/api/v1/workspaces/{stack['workspace_id']}/query/stats",
        headers=auth_headers,
    )
    layer = response.json()["layers"][0]
    assert layer["feature_count"] == 3
    assert layer["cells_with_features"] == 3
    assert 0 < layer["coverage"] < 0.01
    assert layer["top_values"] == [{"tag": "amenity=library", "count": 3}]


def test_queries_are_private(client, auth_headers, stack, test_db):
    from app.auth import create_access_token, get_password_hash
    from app.models import User
    import uuid

    other = User(
        id=str(uuid.uuid4()),
        email="other@example.com",
        password_hash=get_password_hash("otherpass123"),
        full_name="Other",
    )
    test_db.add(other)
    test_db.commit()
    headers = {"Authorization": f"Bearer {create_access_token({'sub': other.id})}"}

    response = client.get(
        f"/api/v1/workspaces/{stack['workspace_id']}/query/stats", headers=headers
    )
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_queries_count_against_the_quota(client, auth_headers, stack, monkeypatch):
    from app.services import quota

    monkeypatch.setattr(quota.settings, "FREE_PLAN_QUERY_LIMIT", 2)
    url = f"/api/v1/workspaces/{stack['workspace_id']}/query/stats"
    assert client.get(url, headers=auth_headers).status_code == status.HTTP_200_OK
    assert client.get(url, headers=auth_headers).status_code == status.HTTP_200_OK
    assert (
        client.get(url, headers=auth_headers).status_code == status.HTTP_403_FORBIDDEN
    )


# ---------------------------------------------------------------------------
# Overpass and geometry helpers
# ---------------------------------------------------------------------------


def test_build_query():
    query = overpass.build_query(
        {"amenity": "university|college", "leisure": "hackerspace", "shop": "*"},
        [50.0, 8.0, 50.2, 8.3],
    )
    assert 'nwr["amenity"~"^(university|college)$"](50.0,8.0,50.2,8.3);' in query
    assert 'nwr["leisure"="hackerspace"](50.0,8.0,50.2,8.3);' in query
    assert 'nwr["shop"](50.0,8.0,50.2,8.3);' in query
    assert query.endswith("out center tags;")


def test_parse_elements_uses_center_for_ways():
    features = overpass.parse_elements(
        [
            {"type": "node", "id": 1, "lat": 1.0, "lon": 2.0, "tags": {"name": "A"}},
            {"type": "way", "id": 2, "center": {"lat": 3.0, "lon": 4.0}},
            {"type": "relation", "id": 3},
        ]
    )
    assert [(f["osm_type"], f["lat"], f["lon"]) for f in features] == [
        ("node", 1.0, 2.0),
        ("way", 3.0, 4.0),
    ]
    assert features[0]["name"] == "A"
    assert features[1]["name"] is None


def test_bbox_from_center_has_the_requested_size():
    height_km, width_km = bbox_span_km(bbox_from_center(50.9787, 11.0328, 10))
    assert height_km == pytest.approx(20, abs=0.1)
    assert width_km == pytest.approx(20, abs=0.1)


class _FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def json(self):
        if self._payload is None:
            raise ValueError("not json")
        return self._payload


def test_request_falls_back_to_the_next_server(monkeypatch):
    monkeypatch.setattr(
        overpass.settings,
        "OVERPASS_URLS",
        ["https://a.example/api", "https://b.example/api"],
    )
    answers = {
        "https://a.example/api": _FakeResponse(
            text="<p><strong>Error</strong>: runtime error: open64 failed </p>"
        ),
        "https://b.example/api": _FakeResponse(payload={"elements": [{"id": 1}]}),
    }
    monkeypatch.setattr(overpass.httpx, "post", lambda url, **kwargs: answers[url])

    assert overpass._request("query") == [{"id": 1}]


def test_request_reports_every_server_that_failed(monkeypatch):
    monkeypatch.setattr(overpass.settings, "OVERPASS_ATTEMPTS", 2)
    monkeypatch.setattr(overpass.settings, "OVERPASS_RETRY_WAIT_SECONDS", 0)
    monkeypatch.setattr(
        overpass.settings,
        "OVERPASS_URLS",
        ["https://a.example/api", "https://b.example/api"],
    )
    answers = {
        "https://a.example/api": _FakeResponse(status_code=429),
        "https://b.example/api": _FakeResponse(
            payload={"elements": [], "remark": "runtime error: Query timed out"}
        ),
    }
    monkeypatch.setattr(overpass.httpx, "post", lambda url, **kwargs: answers[url])

    with pytest.raises(overpass.OverpassError) as error:
        overpass._request("query")
    assert "a.example: rate limited" in str(error.value)
    assert "b.example: runtime error: Query timed out" in str(error.value)


def test_request_retries_after_all_servers_failed(monkeypatch):
    monkeypatch.setattr(overpass.settings, "OVERPASS_URLS", ["https://a.example/api"])
    monkeypatch.setattr(overpass.settings, "OVERPASS_ATTEMPTS", 2)
    monkeypatch.setattr(overpass.settings, "OVERPASS_RETRY_WAIT_SECONDS", 0)
    answers = [_FakeResponse(status_code=504), _FakeResponse(payload={"elements": []})]
    monkeypatch.setattr(overpass.httpx, "post", lambda url, **kwargs: answers.pop(0))

    assert overpass._request("query") == []
    assert answers == []


# ---------------------------------------------------------------------------
# Potential score, profiles
# ---------------------------------------------------------------------------


def test_decay_is_gaussian_and_cut_at_the_reach():
    assert potential.decay(0, 1000) == 1.0
    assert potential.decay(1000, 1000) == 0.0
    assert potential.decay(2000, 1000) == 0.0
    # Half the influence at about 39 % of the reach
    assert potential.decay(392, 1000) == pytest.approx(0.5, abs=0.01)
    assert potential.decay(300, 1000) > potential.decay(600, 1000) > 0


def test_more_features_raise_the_potential_but_saturate():
    one = potential.layer_potential([0], 1000, 3)
    two = potential.layer_potential([0, 0], 1000, 3)
    three = potential.layer_potential([0, 0, 0], 1000, 3)
    ten = potential.layer_potential([0] * 10, 1000, 3)
    assert one < two < three == ten == 1.0
    # When one is enough, one gives the full potential
    assert potential.layer_potential([0], 1000, 1) == 1.0


def test_combine_respects_signs_and_ignores_zero_weights():
    assert potential.combine({"a": 1.0, "b": 1.0}, {"a": 5, "b": -5}) == 0.0
    assert potential.combine({"a": 1.0, "b": 0.0}, {"a": 5, "b": -5}) == 0.5
    assert potential.combine({"a": 1.0}, {"a": 0}) == 0.0


def test_layer_reach_and_max_count(client, auth_headers, stack):
    base = f"/api/v1/workspaces/{stack['workspace_id']}"
    response = client.patch(
        f"{base}/layers/{stack['layer_id']}",
        headers=auth_headers,
        json={"reach_m": 400, "max_count": 1},
    )
    assert response.json()["reach_m"] == 400
    assert response.json()["max_count"] == 1

    response = client.post(
        f"{base}/query/score",
        headers=auth_headers,
        json={
            "locations": [
                {"label": "at", "lat": 50.9780, "lon": 11.0290},
                {"label": "500 m", "lat": 50.9780, "lon": 11.0361},
            ]
        },
    )
    locations = response.json()["locations"]
    # One feature is enough for the full potential, and 500 m is out of reach
    assert locations[0]["score"] == 1.0
    assert locations[1]["score"] == 0.0
    assert locations[0]["breakdown"][0]["reach_m"] == 400


@pytest.fixture
def two_layer_stack(client, auth_headers, stack, monkeypatch):
    """Adds a second layer with a single feature far from the libraries."""
    from datetime import datetime

    def fetch(tags, bbox, db):
        return {
            "features": [
                {
                    "osm_type": "node",
                    "osm_id": "99",
                    "name": "Club",
                    "lat": 50.9600,
                    "lon": 11.0000,
                    "tags": {"amenity": "nightclub"},
                }
            ],
            "fetched_at": datetime(2026, 1, 1),
            "from_cache": False,
        }

    monkeypatch.setattr(overpass, "fetch_osm_features", fetch)
    response = client.post(
        f"/api/v1/workspaces/{stack['workspace_id']}/layers",
        headers=auth_headers,
        json={
            "name": "Nightlife",
            "layer_type": "amenity",
            "tags": {"amenity": "nightclub"},
            "max_count": 1,
        },
    )
    return {**stack, "club_layer_id": response.json()["id"]}


def test_profiles_change_the_ranking(client, auth_headers, two_layer_stack):
    ids = two_layer_stack
    base = f"/api/v1/workspaces/{ids['workspace_id']}"

    # The same layer attracts one group and repels the other
    for name, club_weight in (("young", 10), ("family", -10)):
        response = client.put(
            f"{base}/profiles/{name}",
            headers=auth_headers,
            json={"weights": {ids["layer_id"]: 5, ids["club_layer_id"]: club_weight}},
        )
        assert response.status_code == status.HTTP_200_OK

    assert len(client.get(f"{base}/profiles", headers=auth_headers).json()) == 2

    club = {"label": "club", "lat": 50.9600, "lon": 11.0000}
    scores = {}
    for name in ("young", "family"):
        response = client.post(
            f"{base}/query/score",
            headers=auth_headers,
            json={"locations": [club], "profile": name},
        )
        data = response.json()
        scores[name] = data["locations"][0]["score"]
        assert data["profile"] == name
    # Weight 10 of 15 with full potential, the libraries are out of reach
    assert scores == {"young": 0.667, "family": -0.667}

    best_for_young = client.get(
        f"{base}/query/top-cells?profile=young&limit=1", headers=auth_headers
    ).json()["cells"][0]
    worst_for_family = client.get(
        f"{base}/query/top-cells?profile=family&order=worst&limit=1",
        headers=auth_headers,
    ).json()["cells"][0]
    assert best_for_young["h3_index"] == worst_for_family["h3_index"]


def test_compare_profiles(client, auth_headers, two_layer_stack):
    ids = two_layer_stack
    base = f"/api/v1/workspaces/{ids['workspace_id']}"
    for name, club_weight in (("young", 10), ("family", -10)):
        client.put(
            f"{base}/profiles/{name}",
            headers=auth_headers,
            json={"weights": {ids["layer_id"]: 5, ids["club_layer_id"]: club_weight}},
        )

    response = client.get(
        f"{base}/query/compare-profiles?profile_a=young&profile_b=family&limit=3",
        headers=auth_headers,
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["cells_evaluated"] == 28
    # The cells top-cells ranks, not every cell of the 10 km area
    response = client.get(f"{base}/query/top-cells?limit=1", headers=auth_headers)
    assert response.json()["cells_evaluated"] == data["cells_evaluated"]
    assert data["max_absolute_difference"] > 1.0
    # Only cells near the club differ, and there "young" is always ahead
    assert len(data["cells_where_a_scores_higher"]) == 3
    assert data["cells_where_b_scores_higher"] == []
    top = data["cells_where_a_scores_higher"][0]
    assert top["score_a"] > 0 > top["score_b"]


def test_profile_validation(client, auth_headers, stack):
    base = f"/api/v1/workspaces/{stack['workspace_id']}"
    response = client.put(
        f"{base}/profiles/x", headers=auth_headers, json={"weights": {"nope": 1}}
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert "Unknown layer ids" in response.json()["detail"]

    response = client.put(
        f"{base}/profiles/x",
        headers=auth_headers,
        json={"weights": {stack["layer_id"]: 11}},
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    response = client.post(
        f"{base}/query/score",
        headers=auth_headers,
        json={"locations": [{"lat": 50.97, "lon": 11.03}], "profile": "missing"},
    )
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_cells_in_the_margin_are_not_ranked(client, auth_headers, monkeypatch):
    from datetime import datetime

    # One feature inside the 1 km area, one in the margin 1.7 km from the center
    features = [
        {
            "osm_type": "node",
            "osm_id": "1",
            "name": "in",
            "lat": 50.9787,
            "lon": 11.0328,
            "tags": {},
        },
        {
            "osm_type": "node",
            "osm_id": "2",
            "name": "out",
            "lat": 50.9940,
            "lon": 11.0328,
            "tags": {},
        },
    ]
    monkeypatch.setattr(
        overpass,
        "fetch_osm_features",
        lambda tags, bbox, db: {
            "features": features,
            "fetched_at": datetime(2026, 1, 1),
            "from_cache": False,
        },
    )
    response = client.post(
        "/api/v1/workspaces",
        headers=auth_headers,
        json={
            "name": "Small",
            "center_lat": 50.9787,
            "center_lon": 11.0328,
            "radius_km": 1,
            "resolution": 9,
        },
    )
    base = f"/api/v1/workspaces/{response.json()['id']}"
    client.post(
        f"{base}/layers",
        headers=auth_headers,
        json={"name": "L", "layer_type": "x", "tags": {"amenity": "library"}},
    )
    data = client.get(f"{base}/query/top-cells?limit=50", headers=auth_headers).json()
    # Only the feature inside the area and its neighbors are ranked ...
    assert data["cells_evaluated"] == 7
    # ... but the feature in the margin still counts for a point near the edge
    response = client.post(
        f"{base}/query/score",
        headers=auth_headers,
        json={"locations": [{"lat": 50.9870, "lon": 11.0328}], "reach_m": 1000},
    )
    assert response.json()["locations"][0]["breakdown"][0]["count_within_reach"] == 2
