"""Pydantic schemas for request/response validation."""

from datetime import datetime, timezone
from typing import Annotated, Optional, List, Dict, Any
from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    FiniteFloat,
    computed_field,
    model_validator,
    validator,
)

from app.services import ingestion

# ============================================================================
# Authentication Schemas
# ============================================================================


class UserSignup(BaseModel):
    """User signup request."""

    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: str = Field(..., min_length=1, max_length=255)


class UserLogin(BaseModel):
    """User login request."""

    email: EmailStr
    password: str


class Token(BaseModel):
    """JWT token response."""

    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Token payload data."""

    user_id: Optional[str] = None


# ============================================================================
# User Schemas
# ============================================================================


class UserBase(BaseModel):
    """Base user schema."""

    email: EmailStr
    full_name: str


class UserResponse(UserBase):
    """User response schema."""

    id: str
    plan: str
    status: str
    is_verified: bool
    created_at: datetime
    last_login: Optional[datetime] = None

    class Config:
        from_attributes = True


class UserUpdate(BaseModel):
    """User update request."""

    full_name: Optional[str] = None
    email: Optional[EmailStr] = None


# ============================================================================
# Workspace Schemas
# ============================================================================


# H3 resolutions GeoQB accepts: 7 (cells about 2.4 km across) to 10 (about 130 m).
# Finer grids make every query much slower, coarser ones leave no cell center
# inside a small area.
MIN_RESOLUTION = 7
MAX_RESOLUTION = 10


class WorkspaceCreate(BaseModel):
    """Workspace creation request."""

    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None

    # Optional area shared by all layers of the workspace
    center_lat: Optional[float] = Field(None, ge=-90, le=90)
    center_lon: Optional[float] = Field(None, ge=-180, le=180)
    radius_km: Optional[float] = Field(None, gt=0)
    resolution: Optional[int] = Field(None, ge=MIN_RESOLUTION, le=MAX_RESOLUTION)

    @model_validator(mode="after")
    def validate_area(self):
        """An area needs center and radius together."""
        parts = [self.center_lat, self.center_lon, self.radius_km]
        if any(p is not None for p in parts) and not all(p is not None for p in parts):
            raise ValueError(
                "center_lat, center_lon and radius_km must be given together"
            )
        return self


class WorkspaceUpdate(BaseModel):
    """Workspace update request."""

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None


class WorkspaceResponse(BaseModel):
    """Workspace response schema."""

    id: str
    user_id: str
    name: str
    description: Optional[str]
    tigergraph_graphname: Optional[str]
    center_lat: Optional[float] = None
    center_lon: Optional[float] = None
    radius_km: Optional[float] = None
    resolution: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    layer_count: int = 0

    class Config:
        from_attributes = True


# ============================================================================
# Layer Schemas
# ============================================================================


BBOX_DESCRIPTION = (
    "[lat_min, lon_min, lat_max, lon_max]: latitude first, unlike GeoJSON"
)


def check_bbox(
    v: Optional[List[float]], allow_point: bool = False
) -> Optional[List[float]]:
    """
    A bounding box [lat_min, lon_min, lat_max, lon_max], latitude first.

    With allow_point a box without height or width passes too: an upload of a
    single point has one.
    """
    if v is None:
        return v
    if len(v) != 4:
        raise ValueError(
            "bbox must have exactly 4 coordinates [lat_min, lon_min, lat_max, lon_max]"
        )
    lat_min, lon_min, lat_max, lon_max = v
    lat_ok = lat_min <= lat_max if allow_point else lat_min < lat_max
    lon_ok = lon_min <= lon_max if allow_point else lon_min < lon_max
    if not (-90 <= lat_min and lat_max <= 90 and lat_ok):
        raise ValueError("Invalid latitude range")
    if not (-180 <= lon_min and lon_max <= 180 and lon_ok):
        raise ValueError("Invalid longitude range")
    return v


class LayerCreate(BaseModel):
    """Layer creation request."""

    name: str = Field(..., min_length=1, max_length=255)
    layer_type: str = Field(..., min_length=1, max_length=100)
    # Required for an OSM layer (enforced in create_layer); omitted for other sources.
    tags: Optional[Dict[str, str]] = Field(None, min_items=1)
    # May be omitted when the workspace defines an area
    bbox: Optional[List[float]] = Field(
        None, min_items=4, max_items=4, description=BBOX_DESCRIPTION
    )
    resolution: int = Field(default=9, ge=MIN_RESOLUTION, le=MAX_RESOLUTION)
    polarity: str = Field(default="positive", pattern="^(positive|negative)$")
    weight: float = Field(default=1.0, ge=0, le=100)
    reach_m: Optional[float] = Field(None, gt=0, le=10000)
    max_count: int = Field(default=3, ge=1, le=5)
    value_tag: Optional[str] = Field(None, pattern="^[A-Za-z0-9_:\\-]{1,64}$")
    # The Data Market connector that builds the layer; "osm" (default) uses `tags`.
    source: str = Field(default="osm", min_length=1, max_length=32)
    source_config: Optional[Dict[str, Any]] = None

    @validator("bbox")
    def validate_bbox(cls, v):
        """Validate bounding box coordinates."""
        return check_bbox(v)


class LayerUpdate(BaseModel):
    """Layer update request."""

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    tags: Optional[Dict[str, str]] = None
    bbox: Optional[List[float]] = Field(
        None, min_items=4, max_items=4, description=BBOX_DESCRIPTION
    )
    resolution: Optional[int] = Field(None, ge=MIN_RESOLUTION, le=MAX_RESOLUTION)
    polarity: Optional[str] = Field(None, pattern="^(positive|negative)$")
    weight: Optional[float] = Field(None, ge=0, le=100)
    reach_m: Optional[float] = Field(None, gt=0, le=10000)
    max_count: Optional[int] = Field(None, ge=1, le=5)
    value_tag: Optional[str] = Field(None, pattern="^[A-Za-z0-9_:\\-]{1,64}$")

    @validator("bbox")
    def validate_bbox(cls, v):
        """A layer's own bbox may be sent back; a new one is checked as on creation."""
        return check_bbox(v, allow_point=True)


class LayerResponse(BaseModel):
    """Layer response schema."""

    id: str
    workspace_id: str
    name: str
    layer_type: str
    tags: Dict[str, Any]
    bbox: List[float]
    resolution: int
    polarity: str = "positive"
    weight: float = 1.0
    reach_m: Optional[float] = None
    max_count: int = 3
    value_tag: Optional[str] = None
    source: str = "osm"
    source_config: Optional[Dict[str, Any]] = None
    status: str
    error_message: Optional[str]
    feature_count: int
    ingestion_started_at: Optional[datetime]
    ingestion_completed_at: Optional[datetime]
    metadata: Optional[Dict[str, Any]] = Field(None, validation_alias="extra_metadata")
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def build_stopped(self) -> bool:
        """
        True if the layer is pending or processing but its build no longer
        runs: the API process that was to build it has stopped. Rebuild it
        with POST .../reingest.
        """
        return ingestion.build_stopped(self)

    class Config:
        from_attributes = True


# ============================================================================
# Layer Asset Schemas
# ============================================================================


class LayerAssetCreate(BaseModel):
    """A reusable layer definition: what to load and how it counts."""

    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=2000)
    topic: Optional[str] = Field(None, max_length=64)
    tags: Dict[str, str] = Field(..., min_items=1)
    polarity: str = Field(default="positive", pattern="^(positive|negative)$")
    weight: float = Field(default=1.0, ge=0, le=100)
    reach_m: Optional[float] = Field(None, gt=0, le=10000)
    max_count: int = Field(default=3, ge=1, le=5)
    value_tag: Optional[str] = Field(None, pattern="^[A-Za-z0-9_:\\-]{1,64}$")
    catalog_id: Optional[str] = Field(None, max_length=64)


class LayerAssetUpdate(BaseModel):
    """Fields left out stay as they are; reach_m and value_tag may be set to null."""

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=2000)
    topic: Optional[str] = Field(None, max_length=64)
    tags: Optional[Dict[str, str]] = Field(None, min_items=1)
    polarity: Optional[str] = Field(None, pattern="^(positive|negative)$")
    weight: Optional[float] = Field(None, ge=0, le=100)
    reach_m: Optional[float] = Field(None, gt=0, le=10000)
    max_count: Optional[int] = Field(None, ge=1, le=5)
    value_tag: Optional[str] = Field(None, pattern="^[A-Za-z0-9_:\\-]{1,64}$")


class LayerAssetUseResponse(BaseModel):
    """One layer built from an asset."""

    workspace_id: str
    workspace_name: str
    layer_id: str
    layer_name: str
    status: str
    feature_count: int
    asset_version: int
    # False whenever the layer's settings differ from the asset's definition:
    # the definition changed since (asset_version tells) or the layer was changed
    is_current: bool


class LayerAssetResponse(BaseModel):
    """A layer definition from the library and where it is used."""

    id: str
    name: str
    description: Optional[str]
    topic: Optional[str]
    tags: Dict[str, str]
    polarity: str
    weight: float
    reach_m: Optional[float]
    max_count: int
    value_tag: Optional[str]
    catalog_id: Optional[str]
    version: int
    source: str
    license: str
    created_at: datetime
    updated_at: datetime
    uses: List[LayerAssetUseResponse] = []


class LayerAssetAddToWorkspace(BaseModel):
    """Build a layer from an asset in a workspace."""

    workspace_id: str
    # Defaults to the asset's name
    name: Optional[str] = Field(None, min_length=1, max_length=255)


class LayerAssetFromLayer(BaseModel):
    """Keep the definition of an existing layer as an asset."""

    workspace_id: str
    layer_id: str
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=2000)
    topic: Optional[str] = Field(None, max_length=64)


class LayerPreviewRequest(BaseModel):
    """What would a layer with these tags contain?"""

    tags: Dict[str, str] = Field(..., min_items=1)
    value_tag: Optional[str] = Field(None, pattern="^[A-Za-z0-9_:\\-]{1,64}$")
    # The area: a workspace with an area, or an explicit bounding box
    workspace_id: Optional[str] = None
    bbox: Optional[List[float]] = Field(
        None, min_items=4, max_items=4, description=BBOX_DESCRIPTION
    )
    resolution: int = Field(default=9, ge=MIN_RESOLUTION, le=MAX_RESOLUTION)
    sample_size: int = Field(default=20, ge=0, le=100)
    max_points: int = Field(default=2000, ge=0, le=5000)


# ============================================================================
# Usage Schemas
# ============================================================================


class UsageStats(BaseModel):
    """Usage statistics response."""

    user_id: str
    plan: str
    current_period_start: datetime
    current_period_end: datetime
    layers_created: int
    layers_limit: int
    queries_executed: int
    queries_limit: int
    is_over_quota: bool


class UsageEventCreate(BaseModel):
    """Usage event creation."""

    event_type: str
    resource_id: Optional[str] = None
    quantity: int = 1
    metadata: Optional[Dict[str, Any]] = None


# ============================================================================
# API Key Schemas
# ============================================================================


class APIKeyCreate(BaseModel):
    """API key creation request."""

    name: str = Field(..., min_length=1, max_length=255)
    expires_in_days: Optional[int] = Field(None, ge=1, le=3650)


class APIKeyResponse(BaseModel):
    """API key without the secret."""

    id: str
    name: str
    is_active: bool
    last_used_at: Optional[datetime]
    created_at: datetime
    expires_at: Optional[datetime]

    class Config:
        from_attributes = True


class APIKeyCreated(APIKeyResponse):
    """API key including the secret. The secret is shown only once."""

    key: str


# ============================================================================
# Query Schemas
# ============================================================================


# Largest value of an uploaded point, largest attractiveness of a Huff candidate and
# largest absolute weight in a score request, so that sums and powers stay finite
MAX_VALUE = 1e9


class Location(BaseModel):
    """A point, optionally with a label to recognize it in the answer."""

    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    label: Optional[str] = Field(None, max_length=255)


class DescribeRequest(BaseModel):
    """What is around a point?"""

    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    radius_m: float = Field(default=1000, gt=0, le=10000)


class ScoreRequest(BaseModel):
    """Score one or more points."""

    locations: List[Location] = Field(..., min_items=1, max_items=50)
    # Reach for layers that do not define their own
    reach_m: float = Field(default=1000, gt=0, le=10000)
    # Name of a profile of this workspace whose weights to use
    profile: Optional[str] = None
    # Signed weights for this request only: {layer_id: weight}. Finite and bounded, so
    # that the sum of their absolute values stays finite: with two weights of 1e308
    # every score was 0.
    weights: Optional[
        Dict[str, Annotated[FiniteFloat, Field(ge=-MAX_VALUE, le=MAX_VALUE)]]
    ] = None


class UploadFeature(BaseModel):
    """One point of an uploaded layer."""

    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    # Bounded, so that the sum of up to 50 000 values stays a finite number
    value: FiniteFloat = Field(default=1.0, ge=0, le=MAX_VALUE)
    name: Optional[str] = Field(None, max_length=255)
    # When this point was observed or valid (UTC). Optional; absent means timeless.
    observed_at: Optional[datetime] = None
    # Identifies the thing this point is about across time (vehicle, drone, asset).
    entity_id: Optional[str] = Field(None, max_length=64)

    @validator("observed_at")
    def _observed_at_naive_utc(cls, value):
        # Store times as naive UTC, like the rest of the codebase, so a tz-aware
        # input compares correctly with stored observation times.
        if value is not None and value.tzinfo is not None:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value


class LayerUpload(BaseModel):
    """A layer from your own data instead of OpenStreetMap."""

    name: str = Field(..., min_length=1, max_length=255)
    features: List[UploadFeature] = Field(..., min_items=1, max_items=50000)
    # What the values mean, e.g. "residents" or "beds"
    value_unit: Optional[str] = Field(None, max_length=64)
    source: Optional[str] = Field(None, max_length=255)
    resolution: int = Field(default=9, ge=MIN_RESOLUTION, le=MAX_RESOLUTION)
    polarity: str = Field(default="positive", pattern="^(positive|negative)$")
    weight: float = Field(default=1.0, ge=0, le=100)
    reach_m: Optional[float] = Field(None, gt=0, le=10000)
    max_count: int = Field(default=3, ge=1, le=5)


class SupplyDemandRequest(BaseModel):
    """Two-step floating catchment area."""

    supply_layer_id: str
    demand_layer_id: str
    catchment_m: float = Field(default=1500, gt=0, le=10000)
    decay: str = Field(default="gaussian", pattern="^(gaussian|step)$")
    limit: int = Field(default=10, ge=1, le=50)


class HuffCandidate(BaseModel):
    """A site that does not exist yet."""

    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    # Bounded, so that attractiveness ** alpha stays a finite number
    attractiveness: FiniteFloat = Field(default=1.0, gt=0, le=MAX_VALUE)
    label: Optional[str] = Field(None, max_length=255)


class HuffRequest(BaseModel):
    """Huff model of competing facilities."""

    store_layer_id: str
    demand_layer_id: str
    # Exponent of attractiveness and of distance
    alpha: float = Field(default=1.0, ge=0, le=5)
    beta: float = Field(default=2.0, ge=0, le=5)
    max_distance_m: float = Field(default=5000, gt=0, le=10000)
    candidate: Optional[HuffCandidate] = None
    locations: Optional[List[Location]] = Field(None, max_items=20)
    limit: int = Field(default=10, ge=1, le=50)


class ProfileWrite(BaseModel):
    """Create or replace a profile."""

    description: Optional[str] = None
    # {layer_id: weight between -10 and 10}; layers left out get weight 0
    weights: Dict[str, float] = Field(..., min_items=1)

    @validator("weights")
    def validate_weights(cls, v):
        """Weights are limited to the range of the original GeoQB profiles."""
        for layer_id, weight in v.items():
            if not -10 <= weight <= 10:
                raise ValueError(f"Weight for {layer_id} must be between -10 and 10")
        return v


class ProfileResponse(BaseModel):
    """A profile."""

    name: str
    description: Optional[str]
    weights: Dict[str, float]
    updated_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# Example Schemas
# ============================================================================


class ExampleLayer(BaseModel):
    """A layer of an example: a catalog entry with its settings."""

    catalog_id: str
    name: str
    # Why the layer is part of the example
    role: str
    tags: Dict[str, str]
    polarity: str
    reach_m: Optional[float]
    max_count: int


class ExampleProfile(BaseModel):
    """A profile of an example, with weights by catalog id."""

    name: str
    description: str
    weights: Dict[str, float]


class ExampleQuestion(BaseModel):
    """A question the example answers, and the query with its arguments."""

    question: str
    # stats, top-cells, describe or score
    query: str
    arguments: Dict[str, Any]


class ExampleResponse(BaseModel):
    """A ready-made stack that can be set up in your account."""

    id: str
    name: str
    summary: str
    description: str
    center_lat: float
    center_lon: float
    radius_km: float
    resolution: int
    layers: List[ExampleLayer]
    profiles: List[ExampleProfile]
    questions: List[ExampleQuestion]
    # Your copy of the example, or null
    workspace_id: Optional[str] = None


class ExampleSetupResponse(BaseModel):
    """The stack of an example in your account."""

    # False when the account already had the example; nothing was created then
    created: bool
    example: ExampleResponse
    workspace: WorkspaceResponse
    layers: List[LayerResponse]
    profiles: List[ProfileResponse]


# ============================================================================
# Analysis Schemas
# ============================================================================


class AnalysisRequest(BaseModel):
    """Analysis request schema."""

    layer_ids: List[str] = Field(..., min_items=1)
    analysis_type: str = Field(
        ..., pattern="^(accessibility|clustering|shortest_path|network)$"
    )
    parameters: Dict[str, Any] = Field(default_factory=dict)


class AnalysisResponse(BaseModel):
    """Analysis response schema."""

    analysis_id: str
    status: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


# ============================================================================
# Error Schemas
# ============================================================================


class ErrorResponse(BaseModel):
    """Standard error response."""

    detail: str
    error_code: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
