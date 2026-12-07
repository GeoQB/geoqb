"""Tests for the Overpass answer cache that builds and previews share."""

import threading
import time
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import OverpassCache
from app.services import overpass

# conftest replaces fetch_osm_features with a fake in every test; keep the real one.
fetch_osm_features = overpass.fetch_osm_features

TAGS = {"amenity": "library"}
BBOX = [50.942768, 10.975729, 51.014632, 11.089871]
ELEMENTS = [
    {
        "type": "node",
        "id": 1,
        "lat": 50.978,
        "lon": 11.029,
        "tags": {"amenity": "library", "name": "Stadtbibliothek"},
    }
]


@pytest.fixture
def sessions(tmp_path):
    """Sessions on a database file, so that two threads can use it at once."""
    engine = create_engine(
        f"sqlite:///{tmp_path / 'cache.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine)
    engine.dispose()


@pytest.fixture
def server(monkeypatch):
    """A slow Overpass server that records the queries it gets."""
    queries = []
    asked = threading.Event()

    def ask(url, query, timeout):
        queries.append(query)
        asked.set()
        time.sleep(0.5)
        return ELEMENTS, None

    monkeypatch.setattr(overpass.settings, "OVERPASS_URLS", ["https://a.example/api"])
    monkeypatch.setattr(overpass, "_ask", ask)
    return queries, asked


def test_second_request_is_answered_from_the_cache(sessions, server):
    queries, _ = server
    db = sessions()
    first = fetch_osm_features(TAGS, BBOX, db)
    second = fetch_osm_features(TAGS, BBOX, db)
    db.close()

    assert len(queries) == 1
    assert first["from_cache"] is False
    assert second["from_cache"] is True
    assert second["features"] == first["features"]
    assert second["fetched_at"] == first["fetched_at"]


def test_expired_answer_is_fetched_again_and_replaced(sessions, server):
    queries, _ = server
    db = sessions()
    # Naive UTC like the column's values, without the deprecated datetime.utcnow().
    old = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=25)
    db.add(
        OverpassCache(
            cache_key=overpass._cache_key(TAGS, BBOX), fetched_at=old, features=[]
        )
    )
    db.commit()

    result = fetch_osm_features(TAGS, BBOX, db)

    assert len(queries) == 1
    assert result["from_cache"] is False
    rows = db.query(OverpassCache).all()
    assert len(rows) == 1
    assert rows[0].fetched_at > old
    assert len(rows[0].features) == 1
    db.close()


def test_simultaneous_requests_for_the_same_answer_ask_once(sessions, server):
    """A preview and a build of the same uncached tags and area at the same time."""
    queries, asked = server
    results, errors = {}, {}

    def run(name):
        db = sessions()
        try:
            results[name] = fetch_osm_features(TAGS, BBOX, db)
        except Exception as error:
            errors[name] = error
        finally:
            db.close()

    preview = threading.Thread(target=run, args=("preview",))
    preview.start()
    # The build starts while the preview is waiting for Overpass
    assert asked.wait(5)
    build = threading.Thread(target=run, args=("build",))
    build.start()
    preview.join(10)
    build.join(10)

    assert errors == {}
    assert len(queries) == 1
    assert results["preview"]["from_cache"] is False
    assert results["build"]["from_cache"] is True
    assert results["build"]["features"] == results["preview"]["features"]
