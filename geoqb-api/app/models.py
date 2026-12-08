"""SQLAlchemy database models."""

from datetime import datetime
from sqlalchemy import (
    Float,
    Column,
    String,
    DateTime,
    Integer,
    Boolean,
    ForeignKey,
    JSON,
    Text,
    Enum as SQLEnum,
)
from sqlalchemy.orm import backref, relationship
import enum

from app.database import Base


class UserPlan(str, enum.Enum):
    """User subscription plans."""

    FREE = "free"
    PROFESSIONAL = "professional"
    BUSINESS = "business"
    ENTERPRISE = "enterprise"


class UserStatus(str, enum.Enum):
    """User account status."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"


class LayerStatus(str, enum.Enum):
    """Layer processing status."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class User(Base):
    """User account model."""

    __tablename__ = "users"

    id = Column(String(36), primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)

    plan = Column(SQLEnum(UserPlan), default=UserPlan.FREE, nullable=False)
    status = Column(SQLEnum(UserStatus), default=UserStatus.ACTIVE, nullable=False)

    is_verified = Column(Boolean, default=False)
    verification_token = Column(String(255), nullable=True)

    stripe_customer_id = Column(String(255), nullable=True)
    stripe_subscription_id = Column(String(255), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )
    last_login = Column(DateTime, nullable=True)

    # Relationships
    workspaces = relationship(
        "Workspace", back_populates="owner", cascade="all, delete-orphan"
    )
    usage_events = relationship(
        "UsageEvent", back_populates="user", cascade="all, delete-orphan"
    )


class Workspace(Base):
    """Workspace model for organizing layers."""

    __tablename__ = "workspaces"

    id = Column(String(36), primary_key=True, index=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)

    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)

    tigergraph_graphname = Column(String(255), nullable=True)

    # Optional area shared by all layers of this workspace ("stack")
    center_lat = Column(Float, nullable=True)
    center_lon = Column(Float, nullable=True)
    radius_km = Column(Float, nullable=True)
    resolution = Column(Integer, nullable=True)  # H3 resolution

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Relationships
    owner = relationship("User", back_populates="workspaces")
    layers = relationship(
        "Layer", back_populates="workspace", cascade="all, delete-orphan"
    )
    profiles = relationship(
        "Profile", back_populates="workspace", cascade="all, delete-orphan"
    )


class Layer(Base):
    """Layer definition model."""

    __tablename__ = "layers"

    id = Column(String(36), primary_key=True, index=True)
    workspace_id = Column(
        String(36), ForeignKey("workspaces.id"), nullable=False, index=True
    )

    name = Column(String(255), nullable=False)
    layer_type = Column(String(100), nullable=False)  # amenity, building, highway, etc.

    tags = Column(JSON, nullable=False)  # OSM tags as JSON
    bbox = Column(JSON, nullable=False)  # [lat_min, lon_min, lat_max, lon_max]
    resolution = Column(Integer, default=9, nullable=False)  # H3 resolution

    # How the layer counts in a score: "positive" raises it, "negative" lowers it
    polarity = Column(String(16), default="positive", nullable=False)
    weight = Column(Float, default=1.0, nullable=False)
    # Distance at which a feature stops counting; None uses the query's default
    reach_m = Column(Float, nullable=True)
    # How many of the nearest features count in a score
    max_count = Column(Integer, default=3, nullable=False)
    # OSM tag whose number becomes the value of a feature, e.g. "capacity"
    value_tag = Column(String(64), nullable=True)

    # Which Data Market connector builds this layer's facts. "osm" (the default)
    # fetches from Overpass using `tags`; another source carries its query in
    # `source_config`. See app/services/connectors.
    source = Column(String(32), default="osm", nullable=False)
    source_config = Column(JSON, nullable=True)

    status = Column(SQLEnum(LayerStatus), default=LayerStatus.PENDING, nullable=False)
    error_message = Column(Text, nullable=True)

    feature_count = Column(Integer, default=0)
    ingestion_started_at = Column(DateTime, nullable=True)
    ingestion_completed_at = Column(DateTime, nullable=True)

    extra_metadata = Column("metadata", JSON, nullable=True)  # Additional metadata

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Relationships
    workspace = relationship("Workspace", back_populates="layers")
    features = relationship(
        "LayerFeature", back_populates="layer", cascade="all, delete-orphan"
    )


class Profile(Base):
    """A named set of signed layer weights, e.g. for a persona."""

    __tablename__ = "profiles"

    id = Column(String(36), primary_key=True, index=True)
    workspace_id = Column(
        String(36), ForeignKey("workspaces.id"), nullable=False, index=True
    )
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    # {layer_id: weight}; positive attracts, negative repels, 0 ignores the layer
    weights = Column(JSON, nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    workspace = relationship("Workspace", back_populates="profiles")


class LayerFeature(Base):
    """One OSM object of a layer, indexed on the H3 grid."""

    __tablename__ = "layer_features"

    id = Column(Integer, primary_key=True, autoincrement=True)
    layer_id = Column(String(36), ForeignKey("layers.id"), nullable=False, index=True)

    osm_type = Column(String(16), nullable=False)  # node, way, relation
    osm_id = Column(String(32), nullable=False)
    name = Column(String(255), nullable=True)
    lat = Column(Float, nullable=False)
    lon = Column(Float, nullable=False)
    h3_index = Column(String(16), nullable=False, index=True)
    # Size of the feature: capacity, attractiveness or number of people
    value = Column(Float, default=1.0, nullable=False)
    tags = Column(JSON, nullable=True)
    # When the fact was observed or valid (UTC); NULL for timeless facts (OSM, or
    # an upload without a time). Lets queries filter facts to a time window.
    observed_at = Column(DateTime, nullable=True)
    # The thing a fact is about across time (a vehicle, a drone, an asset), for
    # trajectories and the latest-position query.
    entity_id = Column(String(64), nullable=True, index=True)
    # A link back to the fact's real context for connector-sourced facts, e.g. the
    # URL of an ER1 memory item. NULL for OSM and uploaded facts.
    source_ref = Column(String(1024), nullable=True)

    layer = relationship("Layer", back_populates="features")


class OverpassCache(Base):
    """Cached Overpass responses, so repeated layer builds do not hit the service."""

    __tablename__ = "overpass_cache"

    cache_key = Column(String(64), primary_key=True)
    fetched_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    features = Column(JSON, nullable=False)


class UsageEvent(Base):
    """
    Usage tracking for billing and quotas.

    Events of type example_created also mark an account's copy of an example
    stack (resource_id is the workspace, metadata.example the example's id);
    the API finds the copy through them. Keep them while the workspace exists.
    """

    __tablename__ = "usage_events"

    id = Column(String(36), primary_key=True, index=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)

    event_type = Column(
        String(100), nullable=False
    )  # layer_created, query_executed, etc.
    resource_id = Column(String(255), nullable=True)  # Layer ID, workspace ID, etc.

    quantity = Column(Integer, default=1, nullable=False)
    extra_metadata = Column("metadata", JSON, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Relationships
    user = relationship("User", back_populates="usage_events")


class APIKey(Base):
    """API keys for programmatic access."""

    __tablename__ = "api_keys"

    id = Column(String(36), primary_key=True, index=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)

    key_hash = Column(String(255), nullable=False, unique=True, index=True)
    name = Column(String(255), nullable=False)

    is_active = Column(Boolean, default=True, nullable=False)
    last_used_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=True)


class LayerAsset(Base):
    """
    A reusable layer definition in a user's library.

    An asset says what a layer loads and how it counts, without an area. Adding
    it to a workspace creates a Layer that is built for that workspace's area.
    """

    __tablename__ = "layer_assets"

    id = Column(String(36), primary_key=True, index=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)

    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    topic = Column(String(64), nullable=True)

    tags = Column(JSON, nullable=False)
    polarity = Column(String(16), default="positive", nullable=False)
    weight = Column(Float, default=1.0, nullable=False)
    reach_m = Column(Float, nullable=True)
    max_count = Column(Integer, default=3, nullable=False)
    value_tag = Column(String(64), nullable=True)

    # Catalog entry the definition started from, if any
    catalog_id = Column(String(64), nullable=True)
    # Counts changes to the definition, so layers built from an older one show
    version = Column(Integer, default=1, nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    uses = relationship(
        "LayerAssetUse", back_populates="asset", cascade="all, delete-orphan"
    )


class LayerAssetUse(Base):
    """Which layer of a workspace was made from which version of an asset."""

    __tablename__ = "layer_asset_uses"

    # A separate table instead of columns on "layers": tables are created on
    # startup but never altered, so this works with existing databases.
    layer_id = Column(String(36), ForeignKey("layers.id"), primary_key=True)
    asset_id = Column(
        String(36), ForeignKey("layer_assets.id"), nullable=False, index=True
    )
    asset_version = Column(Integer, nullable=False)

    asset = relationship("LayerAsset", back_populates="uses")
    layer = relationship(
        "Layer",
        backref=backref("asset_use", uselist=False, cascade="all, delete-orphan"),
    )
