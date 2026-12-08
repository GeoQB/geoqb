"""Tests for the ER1 (onboarding.guide / aims-core) connector.

The ER1 service is faked at the httpx layer, so these run without a network.
"""

import json
import types
import uuid

import pytest

from app.models import Layer, LayerFeature, LayerStatus, User, Workspace
from app.services.connectors import er1
from app.services.connectors.base import Area, GeoFact
from app.services.ingestion import ingest_layer_task

AREA = Area(bbox=[50.9, 11.0, 51.0, 11.1], resolution=9)

ITEM_A = {
    "id": "m1",
    "lat": 50.978,
    "lon": 11.029,
    "relevance": 0.8,
    "title": "Promising lead",
    "url": "https://onboarding.guide/v2/memory/m1",
    "observed_at": "2026-12-07T10:00:00Z",
    "attributes": {"topic": "lead"},
}
ITEM_B = {  # nested location, relevance under "score", title from text
    "id": "m2",
    "location": {"latitude": 50.990, "longitude": 11.010},
    "score": 0.5,
    "text": "a longer free-text note that becomes the title " * 3,
}
ITEM_NO_COORD = {"id": "m3", "title": "no coordinates here"}
ITEM_OUTSIDE = {"id": "m4", "lat": 10.0, "lon": 10.0, "relevance": 1.0}


def _fake_settings(**over):
    base = dict(
        ER1_API_URL="https://onboarding.guide",
        ER1_API_KEY="",
        ER1_TIMEOUT_SECONDS=30,
        ER1_PAGE_SIZE=200,
        ER1_MAX_ITEMS=5000,
        ER1_MAX_PAGES=50,
    )
    base.update(over)
    return types.SimpleNamespace(**base)


def _install(monkeypatch, pages, settings=None):
    """Fake er1.httpx.Client with a scripted list of (status, payload) pages."""
    calls = []

    class FakeResponse:
        def __init__(self, status, payload):
            self.status_code = status
            self._payload = payload

        def json(self):
            if isinstance(self._payload, Exception):
                raise self._payload
            return self._payload

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, params=None, headers=None):
            calls.append({"url": url, "params": params, "headers": headers or {}})
            status, payload = pages[min(len(calls) - 1, len(pages) - 1)]
            return FakeResponse(status, payload)

    monkeypatch.setattr(er1.httpx, "Client", FakeClient)
    monkeypatch.setattr(er1, "get_settings", lambda: settings or _fake_settings())
    return calls


# --- adapter unit tests ---------------------------------------------------


def test_adapt_maps_fields():
    fact = er1._adapt(ITEM_A)
    assert isinstance(fact, GeoFact)
    assert (fact.lat, fact.lon) == (50.978, 11.029)
    assert fact.source_type == "er1"
    assert fact.source_id == "m1"
    assert fact.value == 0.8
    assert fact.name == "Promising lead"
    assert fact.source_ref == "https://onboarding.guide/v2/memory/m1"
    assert fact.observed_at.isoformat().startswith("2026-12-07T10:00:00")
    assert fact.tags == {"topic": "lead"}


def test_adapt_nested_location_and_defaults():
    fact = er1._adapt(ITEM_B)
    assert (fact.lat, fact.lon) == (50.990, 11.010)
    assert fact.value == 0.5  # from "score"
    assert fact.name and len(fact.name) <= 255  # derived from text
    assert fact.source_ref == "m2"  # no url -> falls back to the id
    assert fact.observed_at is None


def test_adapt_geojson_pair_and_relevance_default():
    fact = er1._adapt({"id": "g", "coordinates": [11.05, 50.95]})  # [lon, lat]
    assert (fact.lat, fact.lon) == (50.95, 11.05)
    assert fact.value == 1.0  # no relevance -> default


def test_adapt_without_coordinate_is_none():
    assert er1._adapt(ITEM_NO_COORD) is None


# --- connector / stream tests ---------------------------------------------


def test_validate_requires_ctx_id():
    connector = er1.ER1Connector()
    connector.validate({"ctx_id": "abc"})
    with pytest.raises(ValueError):
        connector.validate({})
    with pytest.raises(ValueError):
        connector.validate({"range": "week"})


def test_stream_pages_and_filters(monkeypatch):
    pages = [
        (200, {"items": [ITEM_A, ITEM_B], "next_offset": 2}),
        (200, {"items": [ITEM_NO_COORD, ITEM_OUTSIDE], "next_offset": None}),
    ]
    calls = _install(monkeypatch, pages)
    connector = er1.ER1Connector()
    facts = list(connector.stream_geofacts({"ctx_id": "ctx-1"}, AREA, None, None))

    assert [f.source_id for f in facts] == ["m1", "m2"]  # coord + in-area only
    assert len(calls) == 2  # it paged
    assert calls[0]["url"].endswith("/memory/ctx-1")
    assert calls[0]["params"]["offset"] == 0
    assert calls[1]["params"]["offset"] == 2
    prov = connector.provenance()
    assert prov["source"] == "ER1 (onboarding.guide)"
    assert prov["context"] == "ctx-1"
    assert prov["items_seen"] == 4
    assert prov["items_kept"] == 2
    assert prov["items_skipped"] == 2


def test_stream_sends_bearer_and_does_not_leak_key(monkeypatch):
    settings = _fake_settings(ER1_API_KEY="SECRET-TOKEN-123")
    calls = _install(
        monkeypatch, [(200, {"items": [ITEM_A], "next_offset": None})], settings
    )
    connector = er1.ER1Connector()
    list(connector.stream_geofacts({"ctx_id": "ctx-1"}, AREA, None, None))
    assert calls[0]["headers"]["Authorization"] == "Bearer SECRET-TOKEN-123"
    # The key must not surface in the provenance.
    assert "SECRET-TOKEN-123" not in json.dumps(connector.provenance(), default=str)


def test_stream_auth_error_raises(monkeypatch):
    _install(monkeypatch, [(401, {"error": "unauthorized"})])
    connector = er1.ER1Connector()
    with pytest.raises(er1.ER1Error):
        list(connector.stream_geofacts({"ctx_id": "ctx-1"}, AREA, None, None))


# --- end-to-end build -----------------------------------------------------


def _er1_layer(test_db, source_config):
    user = User(
        id=str(uuid.uuid4()),
        email=f"{uuid.uuid4().hex[:8]}@example.com",
        password_hash="x",
        full_name="ER1 Test",
    )
    test_db.add(user)
    test_db.commit()
    workspace = Workspace(id=str(uuid.uuid4()), user_id=user.id, name="W")
    test_db.add(workspace)
    test_db.commit()
    layer = Layer(
        id=str(uuid.uuid4()),
        workspace_id=workspace.id,
        name="ER1 memories",
        layer_type="er1",
        tags={},
        bbox=[50.9, 11.0, 51.0, 11.1],
        resolution=9,
        source="er1",
        source_config=source_config,
    )
    test_db.add(layer)
    test_db.commit()
    return layer


def test_ingest_er1_layer_end_to_end(monkeypatch, test_db):
    settings = _fake_settings(ER1_API_KEY="SECRET-TOKEN-123")
    _install(
        monkeypatch, [(200, {"items": [ITEM_A, ITEM_B], "next_offset": None})], settings
    )
    layer = _er1_layer(test_db, {"ctx_id": "ctx-1", "range": "month"})

    ingest_layer_task(layer.id, test_db)

    test_db.refresh(layer)
    assert layer.status == LayerStatus.COMPLETED
    assert layer.feature_count == 2
    features = {
        f.osm_id: f
        for f in test_db.query(LayerFeature).filter(LayerFeature.layer_id == layer.id)
    }
    assert set(features) == {"m1", "m2"}
    assert features["m1"].source_ref == "https://onboarding.guide/v2/memory/m1"
    assert features["m1"].value == 0.8  # relevance flows into value (no value_tag)
    assert features["m1"].observed_at.isoformat().startswith("2026-12-07T10:00:00")
    assert features["m1"].osm_type == "er1"
    assert layer.extra_metadata["source"] == "ER1 (onboarding.guide)"
    assert layer.extra_metadata["context"] == "ctx-1"
    # The API key never lands in stored data.
    assert "SECRET-TOKEN-123" not in json.dumps(layer.extra_metadata)


def test_ingest_er1_auth_failure_marks_failed(monkeypatch, test_db):
    _install(monkeypatch, [(401, {"error": "nope"})])
    layer = _er1_layer(test_db, {"ctx_id": "ctx-1"})

    ingest_layer_task(layer.id, test_db)

    test_db.refresh(layer)
    assert layer.status == LayerStatus.FAILED
    assert "ER1" in (layer.error_message or "")


# --- create endpoint ------------------------------------------------------


def test_create_er1_layer_without_tags(client, auth_headers, monkeypatch):
    from app.api.v1 import layers as layers_api

    monkeypatch.setattr(layers_api, "ingest_layer_task", lambda *a, **k: None)
    ws = client.post(
        "/api/v1/workspaces",
        headers=auth_headers,
        json={
            "name": "ER1 stack",
            "center_lat": 50.9787,
            "center_lon": 11.0328,
            "radius_km": 10,
        },
    ).json()
    response = client.post(
        f"/api/v1/workspaces/{ws['id']}/layers",
        headers=auth_headers,
        json={
            "name": "Context memories",
            "layer_type": "er1",
            "source": "er1",
            "source_config": {"ctx_id": "ctx-1", "range": "week"},
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["source"] == "er1"
    assert body["source_config"] == {"ctx_id": "ctx-1", "range": "week"}


def test_create_er1_layer_needs_ctx_id(client, auth_headers, monkeypatch):
    from app.api.v1 import layers as layers_api

    monkeypatch.setattr(layers_api, "ingest_layer_task", lambda *a, **k: None)
    ws = client.post(
        "/api/v1/workspaces",
        headers=auth_headers,
        json={
            "name": "ER1 stack",
            "center_lat": 50.9787,
            "center_lon": 11.0328,
            "radius_km": 10,
        },
    ).json()
    response = client.post(
        f"/api/v1/workspaces/{ws['id']}/layers",
        headers=auth_headers,
        json={"name": "Bad", "layer_type": "er1", "source": "er1"},
    )
    assert response.status_code == 422
    assert "ctx_id" in response.json()["detail"]


def test_create_osm_layer_without_tags_rejected(client, auth_headers, monkeypatch):
    from app.api.v1 import layers as layers_api

    monkeypatch.setattr(layers_api, "ingest_layer_task", lambda *a, **k: None)
    ws = client.post(
        "/api/v1/workspaces",
        headers=auth_headers,
        json={
            "name": "OSM stack",
            "center_lat": 50.9787,
            "center_lon": 11.0328,
            "radius_km": 10,
        },
    ).json()
    response = client.post(
        f"/api/v1/workspaces/{ws['id']}/layers",
        headers=auth_headers,
        json={"name": "No tags", "layer_type": "amenity"},
    )
    assert response.status_code == 422


# --- hardening added after the adversarial review -------------------------


def test_adapt_relevance_zero_stays_zero_and_negative_clamped():
    base = {"lat": 50.95, "lon": 11.05}
    assert er1._adapt({**base, "id": "z", "relevance": 0}).value == 0.0
    assert er1._adapt({**base, "id": "n", "relevance": -0.5}).value == 0.0
    assert er1._adapt({**base, "id": "p", "relevance": 0.9}).value == 0.9


def test_first_skips_empty_string_alias():
    fact = er1._adapt(
        {"id": "e", "lat": 50.95, "lon": 11.05, "url": "", "link": "https://er1/x"}
    )
    assert fact.source_ref == "https://er1/x"  # an empty url must not shadow link


def test_validate_rejects_injection_ctx_id():
    connector = er1.ER1Connector()
    connector.validate({"ctx_id": "ok-123.4_5"})  # a clean id is fine
    for bad in ("x/../y", "a?b=1", "a%2Fb", "a b", "", "a" * 129):
        with pytest.raises(ValueError):
            connector.validate({"ctx_id": bad})


def test_stream_ctx_id_is_one_path_segment(monkeypatch):
    calls = _install(monkeypatch, [(200, {"items": [ITEM_A], "next_offset": None})])
    list(er1.ER1Connector().stream_geofacts({"ctx_id": "ctx.1-2"}, AREA, None, None))
    assert calls[0]["url"] == "https://onboarding.guide/memory/ctx.1-2"


def test_stream_terminates_on_non_advancing_offset(monkeypatch):
    # The server keeps pointing at offset 1; the loop must still stop.
    pages = [
        (200, {"items": [ITEM_A], "next_offset": 1}),
        (200, {"items": [ITEM_B], "next_offset": 1}),
    ]
    calls = _install(monkeypatch, pages)
    facts = list(er1.ER1Connector().stream_geofacts({"ctx_id": "c"}, AREA, None, None))
    assert len(calls) == 2  # stopped once offset did not advance past 1
    assert [f.source_id for f in facts] == ["m1", "m2"]


def test_stream_dedups_by_source_id(monkeypatch):
    pages = [
        (200, {"items": [ITEM_A], "next_offset": 1}),
        (200, {"items": [ITEM_A], "next_offset": None}),  # the same id m1 again
    ]
    _install(monkeypatch, pages)
    connector = er1.ER1Connector()
    facts = list(connector.stream_geofacts({"ctx_id": "c"}, AREA, None, None))
    assert [f.source_id for f in facts] == ["m1"]
    assert connector.provenance()["duplicates"] == 1


def test_stream_respects_max_pages(monkeypatch):
    settings = _fake_settings(ER1_MAX_PAGES=2)

    def item(i):
        return {"id": f"x{i}", "lat": 50.95, "lon": 11.05, "relevance": 1.0}

    pages = [
        (200, {"items": [item(0)], "next_offset": 1}),
        (200, {"items": [item(1)], "next_offset": 2}),
        (200, {"items": [item(2)], "next_offset": 3}),
    ]
    calls = _install(monkeypatch, pages, settings)
    connector = er1.ER1Connector()
    list(connector.stream_geofacts({"ctx_id": "c"}, AREA, None, None))
    assert len(calls) == 2  # capped at ER1_MAX_PAGES
    assert connector.provenance()["truncated"] is True


# --- the real aims-core memory shape (sanitized), confirmed against a live context ---

ER1_MEMORY_NOGEO = {
    "id": "mem-nogeo",
    "context_id": "ctx",
    "created_at": "2026-12-08T05:00:26Z",
    "description": "Process step: deposited files on a branch.",
    "transcript": "Process step: deposited files on a branch.",
    "tags": ["process-step", "pipeline:task", "project:demo"],
    "location_lat": 0.0,
    "location_lon": 0.0,
    "type": "process-step",
    "media_type": "mixed",
}
ER1_MEMORY_GEO = {
    "id": "mem-geo",
    "context_id": "ctx",
    "created_at": "2026-12-07T09:30:00Z",
    "description": "Field note near the city library.",
    "tags": ["observation", "topic:library"],
    "location_lat": 50.978,
    "location_lon": 11.029,
    "type": "observation",
}


def test_adapt_real_aimscore_shape():
    # A non-geo process memory (location_lat/lon == 0) is not a fact.
    assert er1._adapt(ER1_MEMORY_NOGEO) is None
    # A geo-located memory maps using aims-core's real field names.
    f = er1._adapt(ER1_MEMORY_GEO)
    assert (f.lat, f.lon) == (50.978, 11.029)
    assert f.source_type == "er1"
    assert f.source_id == "mem-geo"
    assert f.source_ref == "mem-geo"  # no url field -> the id
    assert f.name == "Field note near the city library."  # from description
    assert f.observed_at.isoformat().startswith("2026-12-07T09:30:00")
    assert f.tags == {"tags": ["observation", "topic:library"]}
    assert f.value == 1.0  # aims-core memories carry no relevance -> default


def test_stream_real_memories_key_skips_null_island(monkeypatch):
    page = {
        "context_id": "ctx",
        "limit": 3,
        "memories": [ER1_MEMORY_NOGEO, ER1_MEMORY_GEO],
        "next_offset": None,
    }
    _install(monkeypatch, [(200, page)])
    conn = er1.ER1Connector()
    facts = list(conn.stream_geofacts({"ctx_id": "ctx"}, AREA, None, None))
    assert [f.source_id for f in facts] == ["mem-geo"]  # the (0,0) memory is skipped
    prov = conn.provenance()
    assert prov["items_seen"] == 2
    assert prov["items_kept"] == 1
    assert prov["items_skipped"] == 1
