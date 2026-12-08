"""Tests for the Data Market connector framework and the OSM connector.

The autouse ``fake_overpass`` fixture (conftest) backs ``overpass.fetch_osm_features``
with three fixed features, so these run without a network.
"""

import uuid
from datetime import datetime

import pytest

from app.models import Layer, LayerFeature, LayerStatus, User, Workspace
from app.services import connectors
from app.services.connectors import base
from app.services.connectors.base import Area, GeoFact, SourceConnector, get_connector
from app.services.connectors.osm import OSM_LICENSE, OSM_SOURCE, OSMConnector
from app.services.ingestion import ingest_layer_task

AREA = Area(bbox=[50.9, 11.0, 51.0, 11.1], resolution=9)
TAGS = {"amenity": "library"}


def test_registry_has_osm():
    assert "osm" in connectors.known_sources()
    connector = get_connector("osm")
    assert isinstance(connector, OSMConnector)
    assert connector.source == "osm"
    # A fresh instance each call, so concurrent builds never share provenance state.
    assert get_connector("osm") is not connector


def test_unknown_source_raises():
    with pytest.raises(ValueError):
        get_connector("does-not-exist")


def test_osm_connector_satisfies_the_protocol():
    assert isinstance(get_connector("osm"), SourceConnector)


def test_osm_connector_streams_geofacts():
    facts = list(get_connector("osm").stream_geofacts({"tags": TAGS}, AREA, None, None))
    assert len(facts) == 3
    first = facts[0]
    assert isinstance(first, GeoFact)
    assert (first.lat, first.lon) == (50.9780, 11.0290)
    assert first.source_type == "node"
    assert first.source_id == "1"
    assert first.name == "Stadtbibliothek"
    assert first.tags == {"amenity": "library", "name": "Stadtbibliothek"}
    # The third fixture feature has no name.
    assert facts[2].name is None
    # Defaults for the fields OSM does not set.
    assert first.value == 1.0
    assert first.observed_at is None
    assert first.source_ref is None


def test_osm_connector_provenance():
    connector = get_connector("osm")
    assert connector.provenance() == {}  # nothing streamed yet
    list(connector.stream_geofacts({"tags": TAGS}, AREA, None, None))
    prov = connector.provenance()
    assert prov["source"] == OSM_SOURCE
    assert prov["license"] == OSM_LICENSE
    assert prov["from_cache"] is False
    assert "fetched_at" in prov


def test_osm_connector_validate():
    connector = get_connector("osm")
    connector.validate({"tags": TAGS})  # a good config does not raise
    with pytest.raises(ValueError):
        connector.validate({"tags": {}})
    with pytest.raises(ValueError):
        connector.validate({})


def test_registry_dispatches_a_custom_connector():
    """Adding a source is registering a connector, not changing the build."""

    class FakeConnector:
        source = "fake"

        def __init__(self):
            self._prov = {}

        def validate(self, query):
            pass

        def stream_geofacts(self, query, area, window, db):
            self._prov = {
                "source": "Fake",
                "license": None,
                "fetched_at": None,
                "from_cache": False,
            }
            yield GeoFact(
                lat=1.0, lon=2.0, source_type="fake", source_id="x", value=0.5
            )

        def provenance(self):
            return dict(self._prov)

    connectors.register("fake", FakeConnector)
    try:
        connector = get_connector("fake")
        assert isinstance(connector, SourceConnector)
        facts = list(connector.stream_geofacts({}, AREA, None, None))
        assert len(facts) == 1 and facts[0].value == 0.5
        assert "fake" in connectors.known_sources()
    finally:
        base._REGISTRY.pop("fake", None)  # keep the global registry clean


def test_ingest_layer_task_builds_through_the_connector(test_db):
    """End-to-end regression: the build dispatches to the OSM connector and the
    written features and provenance are exactly what the direct Overpass path produced.
    """
    user = User(
        id=str(uuid.uuid4()),
        email="connectors@example.com",
        password_hash="x",
        full_name="Connector Test",
    )
    test_db.add(user)
    test_db.commit()
    workspace = Workspace(id=str(uuid.uuid4()), user_id=user.id, name="W")
    test_db.add(workspace)
    test_db.commit()
    layer = Layer(
        id=str(uuid.uuid4()),
        workspace_id=workspace.id,
        name="Libraries",
        layer_type="amenity",
        tags=TAGS,
        bbox=[50.9, 11.0, 51.0, 11.1],
        resolution=9,
    )
    test_db.add(layer)
    test_db.commit()

    ingest_layer_task(layer.id, test_db)

    test_db.refresh(layer)
    assert layer.status == LayerStatus.COMPLETED
    assert layer.feature_count == 3
    features = (
        test_db.query(LayerFeature).filter(LayerFeature.layer_id == layer.id).all()
    )
    assert {f.osm_id for f in features} == {"1", "2", "3"}
    assert all(f.osm_type in {"node", "way"} for f in features)
    assert layer.extra_metadata["source"] == OSM_SOURCE
    assert layer.extra_metadata["license"] == OSM_LICENSE
    assert layer.extra_metadata["from_cache"] is False
    assert layer.extra_metadata["h3_resolution"] == 9
    assert layer.extra_metadata["cell_count"] >= 1


class _FakeConnector:
    """A minimal non-OSM connector, for the source-dispatch tests."""

    source = "fake"

    def __init__(self):
        self._prov = {}

    def validate(self, query):
        pass

    def stream_geofacts(self, query, area, window, db):
        self._prov = {
            "source": "Fake source",
            "license": None,
            "fetched_at": datetime(2026, 1, 1, 12, 0, 0),
            "from_cache": False,
        }
        yield GeoFact(
            lat=50.98, lon=11.03, source_type="fake", source_id="f1", value=0.5
        )

    def provenance(self):
        return dict(self._prov)


def test_ingest_dispatches_by_layer_source(test_db):
    """The build uses the connector named by layer.source, not a hardcoded one."""
    connectors.register("fake", _FakeConnector)
    try:
        user = User(
            id=str(uuid.uuid4()),
            email="source@example.com",
            password_hash="x",
            full_name="Source Test",
        )
        test_db.add(user)
        test_db.commit()
        workspace = Workspace(id=str(uuid.uuid4()), user_id=user.id, name="W")
        test_db.add(workspace)
        test_db.commit()
        layer = Layer(
            id=str(uuid.uuid4()),
            workspace_id=workspace.id,
            name="Fake layer",
            layer_type="fake",
            tags={},
            bbox=[50.9, 11.0, 51.0, 11.1],
            resolution=9,
            source="fake",
            source_config={"topic": "demo"},
        )
        test_db.add(layer)
        test_db.commit()

        ingest_layer_task(layer.id, test_db)

        test_db.refresh(layer)
        assert layer.status == LayerStatus.COMPLETED
        assert layer.feature_count == 1
        feature = (
            test_db.query(LayerFeature).filter(LayerFeature.layer_id == layer.id).one()
        )
        assert feature.osm_type == "fake"
        assert feature.osm_id == "f1"
        assert layer.extra_metadata["source"] == "Fake source"
    finally:
        base._REGISTRY.pop("fake", None)


def _make_stack(client, auth_headers):
    response = client.post(
        "/api/v1/workspaces",
        headers=auth_headers,
        json={
            "name": "Source stack",
            "center_lat": 50.9787,
            "center_lon": 11.0328,
            "radius_km": 10,
            "resolution": 9,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_create_layer_defaults_to_osm(client, auth_headers):
    workspace_id = _make_stack(client, auth_headers)
    response = client.post(
        f"/api/v1/workspaces/{workspace_id}/layers",
        headers=auth_headers,
        json={
            "name": "Libraries",
            "layer_type": "amenity",
            "tags": {"amenity": "library"},
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["source"] == "osm"
    assert body["source_config"] is None


def test_create_layer_rejects_unknown_source(client, auth_headers):
    workspace_id = _make_stack(client, auth_headers)
    response = client.post(
        f"/api/v1/workspaces/{workspace_id}/layers",
        headers=auth_headers,
        json={
            "name": "Mystery",
            "layer_type": "amenity",
            "tags": {"amenity": "library"},
            "source": "bogus",
        },
    )
    assert response.status_code == 422
    assert "bogus" in response.json()["detail"]
