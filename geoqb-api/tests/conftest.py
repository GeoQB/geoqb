"""Pytest configuration and fixtures."""

import os

# Settings are read at import time, so provide test values before importing the app.
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production-use-0123456789")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("TIGERGRAPH_HOST", "localhost")
os.environ.setdefault("TIGERGRAPH_USERNAME", "tigergraph")
os.environ.setdefault("TIGERGRAPH_PASSWORD", "tigergraph")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.main import app  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.models import User, UserPlan, UserStatus  # noqa: E402
from app.auth import get_password_hash  # noqa: E402
import uuid  # noqa: E402

# Create in-memory SQLite database for testing
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# A small, fixed set of OSM objects around Erfurt, returned instead of calling
# the Overpass service. Tests must not depend on the network.
FAKE_OSM_FEATURES = [
    {
        "osm_type": "node",
        "osm_id": "1",
        "name": "Stadtbibliothek",
        "lat": 50.9780,
        "lon": 11.0290,
        "tags": {"amenity": "library", "name": "Stadtbibliothek"},
    },
    {
        "osm_type": "way",
        "osm_id": "2",
        "name": "Universitätsbibliothek",
        "lat": 50.9905,
        "lon": 11.0105,
        "tags": {"amenity": "library", "name": "Universitätsbibliothek"},
    },
    {
        "osm_type": "node",
        "osm_id": "3",
        "name": None,
        "lat": 50.9400,
        "lon": 11.0600,
        "tags": {"amenity": "library"},
    },
]


@pytest.fixture(autouse=True)
def fake_overpass(monkeypatch):
    """Replace the Overpass call with fixed data and record the requests."""
    from datetime import datetime
    from app.services import overpass

    calls = []

    def fake_fetch(tags, bbox, db):
        calls.append({"tags": tags, "bbox": bbox})
        return {
            "features": FAKE_OSM_FEATURES,
            "fetched_at": datetime(2026, 1, 1, 12, 0, 0),
            "from_cache": False,
        }

    monkeypatch.setattr(overpass, "fetch_osm_features", fake_fetch)
    return calls


@pytest.fixture(scope="function")
def test_db():
    """Create a fresh database for each test."""
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(test_db):
    """Create a test client with database override."""

    def override_get_db():
        try:
            yield test_db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def test_user(test_db):
    """Create a test user."""
    user = User(
        id=str(uuid.uuid4()),
        email="test@example.com",
        password_hash=get_password_hash("testpassword123"),
        full_name="Test User",
        plan=UserPlan.FREE,
        status=UserStatus.ACTIVE,
        is_verified=True,
    )
    test_db.add(user)
    test_db.commit()
    test_db.refresh(user)
    return user


@pytest.fixture
def auth_headers(client, test_user):
    """Get authentication headers for test user."""
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "test@example.com", "password": "testpassword123"},
    )
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def test_workspace(test_db, test_user):
    """Create a test workspace."""
    from app.models import Workspace

    workspace = Workspace(
        id=str(uuid.uuid4()),
        user_id=test_user.id,
        name="Test Workspace",
        description="A test workspace",
        tigergraph_graphname="test_graph",
    )
    test_db.add(workspace)
    test_db.commit()
    test_db.refresh(workspace)
    return workspace


@pytest.fixture
def test_layer(test_db, test_workspace):
    """Create a test layer."""
    from app.models import Layer, LayerStatus

    layer = Layer(
        id=str(uuid.uuid4()),
        workspace_id=test_workspace.id,
        name="Test Layer",
        layer_type="amenity",
        tags={"amenity": "hospital"},
        bbox=[50.0, 8.0, 50.2, 8.3],
        resolution=9,
        status=LayerStatus.COMPLETED,
        feature_count=10,
    )
    test_db.add(layer)
    test_db.commit()
    test_db.refresh(layer)
    return layer
