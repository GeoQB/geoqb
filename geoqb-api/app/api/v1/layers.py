"""Layer management endpoints."""

import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session

from app.auth import get_current_active_user
from app.database import get_db
from datetime import datetime

from app.models import User, Workspace, Layer, LayerFeature, LayerStatus, UsageEvent
from app.schemas import (
    LayerCreate,
    LayerUpdate,
    LayerResponse,
    LayerUpload,
    check_bbox,
)
from app.services import connectors
from app.services.quota import check_layer_quota
from app.services.ingestion import ingest_layer_task
from app.services.geo import bbox_from_center, bbox_span_km, cell_of
from app.services.layer_preview import area_problem
from app.services.overpass import validate_tags
from app.config import get_settings

settings = get_settings()

router = APIRouter(tags=["layers"])


@router.post(
    "/{workspace_id}/layers",
    response_model=LayerResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_layer(
    workspace_id: str,
    layer_data: LayerCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Create a new layer in a workspace.

    This will start a background ingestion process to fetch and load OSM data.

    - **name**: Layer name
    - **layer_type**: Type (amenity, building, highway, etc.)
    - **tags**: OSM tags to filter (e.g., {"amenity": "hospital"})
    - **bbox**: Bounding box [lat_min, lon_min, lat_max, lon_max]. Optional when
      the workspace defines an area.
    - **resolution**: H3 resolution, 7 to 10 (default 9). The workspace resolution
      wins.
    - **polarity**: "positive" or "negative", used for scoring
    - **weight**: Weight of the layer in a score (default 1.0)
    - **reach_m**: Distance at which a feature stops counting. Short for everyday
      places, long for rare ones. Defaults to the reach given in a query.
    - **max_count**: How many of the nearest features count (default 3). Use 1
      when one is enough, e.g. a hospital.
    - **value_tag**: OSM tag whose number is the size of a feature, e.g.
      "capacity" or "beds". Used as capacity or attractiveness by the
      supply-and-demand queries. Features without it count as 1.
    """
    # Check if workspace exists and belongs to user
    workspace = (
        db.query(Workspace)
        .filter(Workspace.id == workspace_id, Workspace.user_id == current_user.id)
        .first()
    )

    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found"
        )

    # Check quota
    quota_ok, error_msg = check_layer_quota(db, current_user)
    if not quota_ok:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=error_msg)

    # "upload" marks layers made from uploaded points: they cannot be rebuilt
    if layer_data.layer_type == "upload":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="layer_type 'upload' is reserved for uploaded layers",
        )

    # Resolve the Data Market source; an unknown one has no connector to build it.
    source = layer_data.source or "osm"
    try:
        connector = connectors.get_connector(source)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"unknown source {source!r}",
        )

    # Validate the layer's query for its source: OSM tags become part of an Overpass
    # query, so they must be plain identifiers; another source checks its own config.
    try:
        if source == "osm":
            if not layer_data.tags:
                raise ValueError("an OSM layer needs 'tags'")
            validate_tags(layer_data.tags)
        else:
            connector.validate(layer_data.source_config or {})
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)
        )

    # The workspace area, if any, is the default for bbox and resolution
    has_area = workspace.center_lat is not None and workspace.radius_km is not None
    bbox = layer_data.bbox
    if bbox is None:
        if not has_area:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="bbox is required because the workspace has no area",
            )
        # Load a margin around the area: scores at the edge would otherwise be
        # too low because features just outside are missing.
        bbox = bbox_from_center(
            workspace.center_lat,
            workspace.center_lon,
            workspace.radius_km + settings.AREA_BUFFER_KM,
        )

    problem = area_problem(bbox)
    if problem:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=problem
        )

    resolution = layer_data.resolution
    if workspace.resolution is not None:
        resolution = workspace.resolution

    # Create layer
    layer = Layer(
        id=str(uuid.uuid4()),
        workspace_id=workspace_id,
        name=layer_data.name,
        layer_type=layer_data.layer_type,
        tags=layer_data.tags or {},
        bbox=bbox,
        resolution=resolution,
        polarity=layer_data.polarity,
        weight=layer_data.weight,
        reach_m=layer_data.reach_m,
        max_count=layer_data.max_count,
        value_tag=layer_data.value_tag,
        source=source,
        source_config=layer_data.source_config,
        status=LayerStatus.PENDING,
    )

    db.add(layer)

    # Track usage
    usage_event = UsageEvent(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        event_type="layer_created",
        resource_id=layer.id,
        quantity=1,
    )
    db.add(usage_event)

    db.commit()
    db.refresh(layer)

    # Start background ingestion
    background_tasks.add_task(ingest_layer_task, layer.id, db)

    return layer


@router.post(
    "/{workspace_id}/layers/upload",
    response_model=LayerResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_layer(
    workspace_id: str,
    data: LayerUpload,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Create a layer from your own points instead of OpenStreetMap.

    Use it for data OpenStreetMap does not have, above all demand: residents per
    block, customers, pupils. Each point has a position and a value. The layer
    is ready immediately.
    """
    workspace = (
        db.query(Workspace)
        .filter(Workspace.id == workspace_id, Workspace.user_id == current_user.id)
        .first()
    )
    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found"
        )

    quota_ok, error_msg = check_layer_quota(db, current_user)
    if not quota_ok:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=error_msg)

    lats = [f.lat for f in data.features]
    lons = [f.lon for f in data.features]
    bbox = [min(lats), min(lons), max(lats), max(lons)]
    max_span_km = 2 * (settings.MAX_RADIUS_KM + settings.AREA_BUFFER_KM) * 1.01
    height_km, width_km = bbox_span_km(bbox)
    if height_km > max_span_km or width_km > max_span_km:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"The points span {height_km:.0f} km x {width_km:.0f} km. "
                f"The limit is {max_span_km:.1f} km in each direction: a "
                f"{settings.MAX_RADIUS_KM:.0f} km radius plus the "
                f"{settings.AREA_BUFFER_KM:.0f} km data margin."
            ),
        )

    resolution = data.resolution
    if workspace.resolution is not None:
        resolution = workspace.resolution

    now = datetime.utcnow()
    layer = Layer(
        id=str(uuid.uuid4()),
        workspace_id=workspace_id,
        name=data.name,
        layer_type="upload",
        tags={},
        bbox=bbox,
        resolution=resolution,
        polarity=data.polarity,
        weight=data.weight,
        reach_m=data.reach_m,
        max_count=data.max_count,
        status=LayerStatus.COMPLETED,
        feature_count=len(data.features),
        ingestion_started_at=now,
        ingestion_completed_at=now,
    )
    db.add(layer)

    cells = set()
    for number, feature in enumerate(data.features, start=1):
        h3_index = cell_of(feature.lat, feature.lon, resolution)
        cells.add(h3_index)
        db.add(
            LayerFeature(
                layer_id=layer.id,
                osm_type="upload",
                osm_id=str(number),
                name=feature.name,
                lat=feature.lat,
                lon=feature.lon,
                h3_index=h3_index,
                value=feature.value,
                tags=None,
                observed_at=feature.observed_at,
                entity_id=feature.entity_id,
            )
        )

    layer.extra_metadata = {
        "source": data.source or "Uploaded data",
        "license": None,
        "fetched_at": now.isoformat(),
        "cell_count": len(cells),
        "h3_resolution": resolution,
        "value_unit": data.value_unit,
        "value_total": sum(f.value for f in data.features),
    }
    db.add(
        UsageEvent(
            id=str(uuid.uuid4()),
            user_id=current_user.id,
            event_type="layer_created",
            resource_id=layer.id,
            quantity=1,
        )
    )
    db.commit()
    db.refresh(layer)
    return layer


@router.get("/{workspace_id}/layers", response_model=List[LayerResponse])
async def list_layers(
    workspace_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    List all layers in a workspace.
    """
    # Check workspace ownership
    workspace = (
        db.query(Workspace)
        .filter(Workspace.id == workspace_id, Workspace.user_id == current_user.id)
        .first()
    )

    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found"
        )

    layers = db.query(Layer).filter(Layer.workspace_id == workspace_id).all()

    return layers


@router.get("/{workspace_id}/layers/{layer_id}", response_model=LayerResponse)
async def get_layer(
    workspace_id: str,
    layer_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Get layer details by ID.
    """
    # Check workspace ownership
    workspace = (
        db.query(Workspace)
        .filter(Workspace.id == workspace_id, Workspace.user_id == current_user.id)
        .first()
    )

    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found"
        )

    layer = (
        db.query(Layer)
        .filter(Layer.id == layer_id, Layer.workspace_id == workspace_id)
        .first()
    )

    if not layer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Layer not found"
        )

    return layer


@router.patch("/{workspace_id}/layers/{layer_id}", response_model=LayerResponse)
async def update_layer(
    workspace_id: str,
    layer_id: str,
    layer_data: LayerUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Update layer details.

    Name, polarity, weight, reach_m and max_count take effect in the next query.

    Changing tags, bbox, resolution or value_tag does NOT load new data: the
    layer keeps its old features, which count as before, and
    "metadata.needs_rebuild" is set to true. Call the reingest endpoint to
    build it again with the new definition. Tags and bbox are checked as on
    creation. Uploaded layers cannot change tags, bbox, resolution or
    value_tag, and in a workspace with a resolution no layer can change it.
    """
    # Check workspace ownership
    workspace = (
        db.query(Workspace)
        .filter(Workspace.id == workspace_id, Workspace.user_id == current_user.id)
        .first()
    )

    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found"
        )

    layer = (
        db.query(Layer)
        .filter(Layer.id == layer_id, Layer.workspace_id == workspace_id)
        .first()
    )

    if not layer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Layer not found"
        )

    if layer_data.tags is not None:
        if layer.layer_type == "upload":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Uploaded layers have no tags. Upload the data again.",
            )
        try:
            validate_tags(layer_data.tags)
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)
            )
        if not layer_data.tags:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="A layer needs at least one tag",
            )

    # An upload's data comes from its points; there is nothing to build again.
    if layer.layer_type == "upload" and any(
        getattr(layer_data, name) is not None
        and getattr(layer_data, name) != getattr(layer, name)
        for name in ("bbox", "resolution", "value_tag")
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Uploaded layers cannot change bbox, resolution or value_tag. "
                "Upload the data again."
            ),
        )

    if (
        layer_data.resolution is not None
        and workspace.resolution is not None
        and layer_data.resolution != workspace.resolution
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "The workspace sets the resolution of all its layers to "
                f"{workspace.resolution}."
            ),
        )

    # The layer's own bbox, sent back unchanged, is no change. That of an upload
    # of one point has no height or width and would fail the check below.
    if layer_data.bbox is not None and layer_data.bbox != layer.bbox:
        try:
            check_bbox(layer_data.bbox)
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)
            )
        problem = area_problem(layer_data.bbox)
        if problem:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=problem
            )

    # What decides which data the layer holds, before the update
    built_from = (layer.tags, layer.bbox, layer.resolution, layer.value_tag)

    # Update fields
    if layer_data.name is not None:
        layer.name = layer_data.name
    if layer_data.tags is not None:
        layer.tags = layer_data.tags
    if layer_data.bbox is not None:
        layer.bbox = layer_data.bbox
    if layer_data.resolution is not None:
        layer.resolution = layer_data.resolution
    if layer_data.polarity is not None:
        layer.polarity = layer_data.polarity
    if layer_data.weight is not None:
        layer.weight = layer_data.weight
    # reach_m and value_tag can be cleared by sending null
    if "reach_m" in layer_data.model_fields_set:
        layer.reach_m = layer_data.reach_m
    if layer_data.max_count is not None:
        layer.max_count = layer_data.max_count
    if "value_tag" in layer_data.model_fields_set:
        layer.value_tag = layer_data.value_tag

    # The stored features still follow the old definition. Say so until the
    # layer is built again; a build replaces the metadata and clears the note.
    if built_from != (layer.tags, layer.bbox, layer.resolution, layer.value_tag):
        layer.extra_metadata = {
            **(layer.extra_metadata or {}),
            "needs_rebuild": True,
            "definition_changed_at": datetime.utcnow().isoformat(),
        }

    db.commit()
    db.refresh(layer)

    return layer


@router.delete(
    "/{workspace_id}/layers/{layer_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_layer(
    workspace_id: str,
    layer_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Delete a layer.

    This removes the layer and its features.
    """
    # Check workspace ownership
    workspace = (
        db.query(Workspace)
        .filter(Workspace.id == workspace_id, Workspace.user_id == current_user.id)
        .first()
    )

    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found"
        )

    layer = (
        db.query(Layer)
        .filter(Layer.id == layer_id, Layer.workspace_id == workspace_id)
        .first()
    )

    if not layer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Layer not found"
        )

    db.delete(layer)
    db.commit()

    return None


@router.post("/{workspace_id}/layers/{layer_id}/reingest", response_model=LayerResponse)
async def reingest_layer(
    workspace_id: str,
    layer_id: str,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Trigger re-ingestion of layer data.

    This fetches the OpenStreetMap data again (or takes it from the cache) and
    rebuilds the layer's features.
    """
    # Check workspace ownership
    workspace = (
        db.query(Workspace)
        .filter(Workspace.id == workspace_id, Workspace.user_id == current_user.id)
        .first()
    )

    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found"
        )

    layer = (
        db.query(Layer)
        .filter(Layer.id == layer_id, Layer.workspace_id == workspace_id)
        .first()
    )

    if not layer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Layer not found"
        )

    if layer.layer_type == "upload":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Uploaded layers cannot be re-ingested. Upload the data again.",
        )

    # Reset layer status. Bump updated_at explicitly: a layer that is already
    # pending because its build stopped when the API was restarted keeps its
    # old timestamp otherwise, since the status does not change, and would still
    # count as a stopped build (see ingestion.build_stopped).
    layer.status = LayerStatus.PENDING
    layer.error_message = None
    layer.feature_count = 0
    layer.ingestion_started_at = None
    layer.ingestion_completed_at = None
    layer.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(layer)

    # Start background ingestion
    background_tasks.add_task(ingest_layer_task, layer.id, db)

    return layer
