"""Tests for the Data Market connector framework and the OSM connector.

The autouse ``fake_overpass`` fixture (conftest) backs ``overpass.fetch_osm_features``
with three fixed features, so these run without a network.
"""

import uuid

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
