"""The bundled offline snapshot that fills example stacks without Overpass.

See app/services/example_fixture.py and demo/build_example_fixture.py.
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import examples
from app.config import get_settings
from app.database import Base
from app.services import example_fixture, overpass
from app.services.connectors import osm
from app.services.connectors.base import Area
from app.services.geo import bbox_from_center

# conftest replaces fetch_osm_features with a fake in every test; keep the real one.
fetch_osm_features = overpass.fetch_osm_features

EXAMPLE_ID = "learning-places-erfurt"
# An element as Overpass returns it, for the "live data wins" case.
LIVE_ELEMENTS = [
    {
        "type": "node",
        "id": 42,
        "lat": 50.978,
        "lon": 11.029,
        "tags": {"amenity": "cafe", "name": "Live Café"},
    },
]


def example_layers():
    """(catalog_id, tags, bbox) for each layer of the example, exactly as the API
    builds them: the area plus the scoring buffer (app/api/v1/layers.py)."""
    example = examples.get(EXAMPLE_ID)
    area = example["area"]
    bbox = bbox_from_center(
        area["center_lat"],
        area["center_lon"],
        area["radius_km"] + get_settings().AREA_BUFFER_KM,
    )
    layers = []
    for item in example["layers"]:
        entry = examples.catalog_entry(item["catalog_id"])
        layers.append((item["catalog_id"], entry["tags"], bbox))
    return layers


def layer(catalog_id):
    for cid, tags, bbox in example_layers():
        if cid == catalog_id:
            return tags, bbox
    raise KeyError(catalog_id)


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()
    engine.dispose()


def test_fixture_covers_every_example_layer():
    """Drift guard: the snapshot has non-empty features under the exact cache key
    of every example layer. Rebuild it (demo/build_example_fixture.py) if the
    example's area, layers or the Overpass cache key ever change."""
    for cid, tags, bbox in example_layers():
        key = overpass._cache_key(tags, bbox)
        features = example_fixture.features_for(key)
        assert features, f"no bundled features for example layer {cid!r} (key {key})"
        for feature in features:
            assert {"lat", "lon", "tags"} <= feature.keys()


def test_error_falls_back_to_bundled_for_an_example_layer(db, monkeypatch):
    def unreachable(query):
        raise overpass.OverpassError("no server answered")

    monkeypatch.setattr(overpass, "_request", unreachable)
    tags, bbox = layer("cafes")
    result = fetch_osm_features(tags, bbox, db)
    assert result["bundled"] is True
    assert result["from_cache"] is False
    assert len(result["features"]) > 0


def test_error_still_propagates_for_a_non_example_layer(db, monkeypatch):
    def unreachable(query):
        raise overpass.OverpassError("no server answered")

    monkeypatch.setattr(overpass, "_request", unreachable)
    _, bbox = layer("cafes")  # example area, but a tag the snapshot does not hold
    with pytest.raises(overpass.OverpassError):
        fetch_osm_features({"amenity": "bench"}, bbox, db)


def test_empty_answer_falls_back_to_bundled_for_an_example_layer(db, monkeypatch):
    monkeypatch.setattr(overpass, "_request", lambda query: [])
    tags, bbox = layer("libraries")
    result = fetch_osm_features(tags, bbox, db)
    assert result["bundled"] is True
    assert len(result["features"]) > 0


def test_empty_answer_stays_empty_for_a_non_example_layer(db, monkeypatch):
    monkeypatch.setattr(overpass, "_request", lambda query: [])
    _, bbox = layer("cafes")
    result = fetch_osm_features({"amenity": "bench"}, bbox, db)
    assert result["bundled"] is False
    assert result["features"] == []


def test_live_data_wins_over_the_bundled_snapshot(db, monkeypatch):
    monkeypatch.setattr(overpass, "_request", lambda query: LIVE_ELEMENTS)
    tags, bbox = layer("cafes")
    result = fetch_osm_features(tags, bbox, db)
    assert result["bundled"] is False
    assert [f["osm_id"] for f in result["features"]] == ["42"]


def test_connector_marks_bundled_provenance(db, monkeypatch):
    def unreachable(query):
        raise overpass.OverpassError("no server answered")

    monkeypatch.setattr(overpass, "_request", unreachable)
    # Undo conftest's autouse fake so the connector runs the real fetch path.
    monkeypatch.setattr(overpass, "fetch_osm_features", fetch_osm_features)
    tags, bbox = layer("cafes")
    connector = osm.OSMConnector()
    facts = list(
        connector.stream_geofacts(
            {"tags": tags}, Area(bbox=bbox, resolution=9), None, db
        )
    )
    assert len(facts) > 0
    prov = connector.provenance()
    assert prov["bundled"] is True
    assert prov["source"] == osm.BUNDLED_SOURCE
