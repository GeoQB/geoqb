"""
Layer library: reusable layer definitions ("assets") and layer previews.

A layer of a workspace is built data for one area. An asset is the definition
behind it, kept on its own so that it can be named, described, previewed and
used in several workspaces.
"""

import uuid
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1 import layers as layers_api
from app.auth import get_current_active_user
from app.database import get_db
from app.models import Layer, LayerAsset, LayerAssetUse, UsageEvent, User, Workspace
from app.schemas import (
    LayerAssetAddToWorkspace,
    LayerAssetCreate,
    LayerAssetFromLayer,
    LayerAssetResponse,
    LayerAssetUpdate,
    LayerCreate,
    LayerPreviewRequest,
    LayerResponse,
)
from app.services import layer_preview, overpass
from app.services.connectors.osm import OSM_LICENSE, OSM_SOURCE

router = APIRouter(tags=["layer library"])

# The fields that make up a definition. A change to any of them is a new version.
DEFINITION_FIELDS = ("tags", "polarity", "weight", "reach_m", "max_count", "value_tag")
# The fields that decide which data is loaded; a change means building again.
DATA_FIELDS = ("tags", "value_tag")


def _check_tags(tags) -> None:
    try:
        overpass.validate_tags(tags)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)
        )


def _get_asset(db: Session, user: User, asset_id: str) -> LayerAsset:
    asset = (
        db.query(LayerAsset)
        .filter(LayerAsset.id == asset_id, LayerAsset.user_id == user.id)
        .first()
    )
    if not asset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Layer asset not found"
        )
    return asset


def _get_workspace(db: Session, user: User, workspace_id: str) -> Workspace:
    workspace = (
        db.query(Workspace)
        .filter(Workspace.id == workspace_id, Workspace.user_id == user.id)
        .first()
    )
    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found"
        )
    return workspace


def _get_layer(db: Session, workspace: Workspace, layer_id: str) -> Layer:
    layer = (
        db.query(Layer)
        .filter(Layer.id == layer_id, Layer.workspace_id == workspace.id)
        .first()
    )
    if not layer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Layer not found"
        )
    return layer


def _same_definition(asset: LayerAsset, layer: Layer) -> bool:
    return all(
        getattr(asset, name) == getattr(layer, name) for name in DEFINITION_FIELDS
    )


def _response(asset: LayerAsset) -> dict:
    uses = []
    for use in asset.uses:
        layer = use.layer
        if layer is None:
            continue
        uses.append(
            {
                "workspace_id": layer.workspace_id,
                "workspace_name": layer.workspace.name,
                "layer_id": layer.id,
                "layer_name": layer.name,
                "status": layer.status.value,
                "feature_count": layer.feature_count or 0,
                "asset_version": use.asset_version,
                "is_current": _same_definition(asset, layer),
            }
        )
    return {
        "id": asset.id,
        "name": asset.name,
        "description": asset.description,
        "topic": asset.topic,
        "tags": asset.tags,
        "polarity": asset.polarity,
        "weight": asset.weight,
        "reach_m": asset.reach_m,
        "max_count": asset.max_count,
        "value_tag": asset.value_tag,
        "catalog_id": asset.catalog_id,
        "version": asset.version,
        "source": OSM_SOURCE,
        "license": OSM_LICENSE,
        "created_at": asset.created_at,
        "updated_at": asset.updated_at,
        "uses": uses,
    }


# ---------------------------------------------------------------------------
# Preview
# ---------------------------------------------------------------------------


@router.post("/layer-preview")
def preview_layer(
    data: LayerPreviewRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    What would a layer with these tags contain? Nothing is built.

    Give the area as **workspace_id** (the workspace must have an area) or as
    **bbox**. The answer has the number of features, how many H3 cells they
    fall into, the most frequent tag values, a sample of features and a
    thinned-out list of points for a map.

    A preview does not count against the layer or the query quota. It sends the
    same Overpass request as a build and stores the answer in the shared cache,
    so building the layer afterwards does not ask Overpass again. The first
    preview of a tag set can take as long as a build; later ones answer at once.
    Each preview is also stored as a usage event (layer_previewed) with the
    user, the workspace and the tags.
    """
    _check_tags(data.tags)

    resolution = data.resolution
    bbox = data.bbox
    if data.workspace_id is not None:
        workspace = _get_workspace(db, current_user, data.workspace_id)
        if workspace.resolution is not None:
            resolution = workspace.resolution
        if bbox is None:
            bbox = layer_preview.workspace_bbox(workspace)
    if bbox is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Give a bbox or a workspace_id of a workspace that has an area",
        )
    lat_min, lon_min, lat_max, lon_max = bbox
    if not (-90 <= lat_min < lat_max <= 90 and -180 <= lon_min < lon_max <= 180):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="bbox must be [lat_min, lon_min, lat_max, lon_max]",
        )
    problem = layer_preview.area_problem(bbox)
    if problem:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=problem
        )

    try:
        result = layer_preview.preview_layer(
            db,
            tags=data.tags,
            bbox=bbox,
            resolution=resolution,
            value_tag=data.value_tag,
            sample_size=data.sample_size,
            max_points=data.max_points,
        )
    except overpass.OverpassError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e)[:1000]
        )

    db.add(
        UsageEvent(
            id=str(uuid.uuid4()),
            user_id=current_user.id,
            event_type="layer_previewed",
            resource_id=data.workspace_id,
            quantity=1,
            extra_metadata={"tags": data.tags, "from_cache": result["from_cache"]},
        )
    )
    db.commit()
    return result


# ---------------------------------------------------------------------------
# Assets
# ---------------------------------------------------------------------------


@router.get("/layer-assets", response_model=List[LayerAssetResponse])
async def list_assets(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """All layer definitions in the user's library, with the layers built from them."""
    assets = (
        db.query(LayerAsset)
        .filter(LayerAsset.user_id == current_user.id)
        .order_by(LayerAsset.name)
        .all()
    )
    return [_response(asset) for asset in assets]


@router.post(
    "/layer-assets",
    response_model=LayerAssetResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_asset(
    data: LayerAssetCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Save a layer definition to the library. Nothing is loaded yet.

    The fields mean the same as in layer creation; there is no area, because
    the area comes from the workspace the asset is added to.
    """
    _check_tags(data.tags)
    asset = LayerAsset(id=str(uuid.uuid4()), user_id=current_user.id, version=1)
    for name, value in data.model_dump().items():
        setattr(asset, name, value)
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return _response(asset)


@router.post(
    "/layer-assets/from-layer",
    response_model=LayerAssetResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_asset_from_layer(
    data: LayerAssetFromLayer,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Keep the definition of an existing layer as an asset, e.g. one an agent
    built and that turned out useful. The layer is recorded as a use of it.
    """
    workspace = _get_workspace(db, current_user, data.workspace_id)
    layer = _get_layer(db, workspace, data.layer_id)
    if layer.layer_type == "upload" or not layer.tags:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Uploaded layers have no definition that could be reused",
        )
    if layer.asset_use is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This layer already belongs to an asset",
        )
    asset = LayerAsset(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        name=data.name or layer.name,
        description=data.description,
        topic=data.topic,
        version=1,
    )
    for name in DEFINITION_FIELDS:
        setattr(asset, name, getattr(layer, name))
    db.add(asset)
    db.add(LayerAssetUse(layer_id=layer.id, asset_id=asset.id, asset_version=1))
    db.commit()
    db.refresh(asset)
    return _response(asset)


@router.get("/layer-assets/{asset_id}", response_model=LayerAssetResponse)
async def get_asset(
    asset_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """One layer definition and the layers built from it."""
    return _response(_get_asset(db, current_user, asset_id))


@router.patch("/layer-assets/{asset_id}", response_model=LayerAssetResponse)
async def update_asset(
    asset_id: str,
    data: LayerAssetUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Change a layer definition.

    Layers already built from it are NOT changed: each shows "is_current":
    false until the new definition is applied to it with the apply endpoint.
    A change to the definition (anything but name, description and topic)
    raises the version.
    """
    asset = _get_asset(db, current_user, asset_id)
    changes = data.model_dump(exclude_unset=True)
    for name in ("name", "tags", "polarity", "weight", "max_count"):
        if name in changes and changes[name] is None:
            del changes[name]
    if "tags" in changes:
        _check_tags(changes["tags"])

    before = tuple(getattr(asset, name) for name in DEFINITION_FIELDS)
    for name, value in changes.items():
        setattr(asset, name, value)
    if before != tuple(getattr(asset, name) for name in DEFINITION_FIELDS):
        asset.version += 1

    db.commit()
    db.refresh(asset)
    return _response(asset)


@router.delete("/layer-assets/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_asset(
    asset_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Remove a definition from the library. Layers built from it stay."""
    db.delete(_get_asset(db, current_user, asset_id))
    db.commit()
    return None


@router.post(
    "/layer-assets/{asset_id}/layers",
    response_model=LayerResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_asset_to_workspace(
    asset_id: str,
    data: LayerAssetAddToWorkspace,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Build a layer from an asset in a workspace.

    Same as layer creation with the asset's definition: it counts against the
    layer quota and starts a build for the workspace's area.
    """
    asset = _get_asset(db, current_user, asset_id)
    layer = await layers_api.create_layer(
        data.workspace_id,
        LayerCreate(
            name=data.name or asset.name,
            layer_type=sorted(asset.tags)[0],
            tags=asset.tags,
            polarity=asset.polarity,
            weight=asset.weight,
            reach_m=asset.reach_m,
            max_count=asset.max_count,
            value_tag=asset.value_tag,
        ),
        background_tasks,
        current_user,
        db,
    )
    db.add(
        LayerAssetUse(layer_id=layer.id, asset_id=asset.id, asset_version=asset.version)
    )
    db.commit()
    db.refresh(layer)
    return layer


@router.post(
    "/layer-assets/{asset_id}/apply/{workspace_id}/{layer_id}",
    response_model=LayerResponse,
)
async def apply_asset_to_layer(
    asset_id: str,
    workspace_id: str,
    layer_id: str,
    background_tasks: BackgroundTasks,
    rebuild: Optional[bool] = None,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Bring a layer up to the asset's current definition.

    Polarity, weight, reach_m and max_count take effect at once. If the tags or
    the value tag differ, the layer is built again, unless **rebuild** is false;
    then it keeps its old data and is marked with "metadata.needs_rebuild". A
    layer that carries this mark from an earlier change is built again too.
    """
    asset = _get_asset(db, current_user, asset_id)
    workspace = _get_workspace(db, current_user, workspace_id)
    layer = _get_layer(db, workspace, layer_id)
    if layer.layer_type == "upload":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Uploaded layers cannot take a definition",
        )
    if layer.asset_use is not None and layer.asset_use.asset_id != asset.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This layer belongs to another asset",
        )

    data_changed = any(
        getattr(asset, name) != getattr(layer, name) for name in DATA_FIELDS
    )
    # Its data may already be older than its definition, e.g. after an earlier
    # apply with rebuild=false or a change of its tags
    waits_for_rebuild = bool((layer.extra_metadata or {}).get("needs_rebuild"))
    for name in DEFINITION_FIELDS:
        setattr(layer, name, getattr(asset, name))
    if layer.asset_use is None:
        db.add(
            LayerAssetUse(
                layer_id=layer.id, asset_id=asset.id, asset_version=asset.version
            )
        )
    else:
        layer.asset_use.asset_version = asset.version
    if data_changed:
        layer.extra_metadata = {**(layer.extra_metadata or {}), "needs_rebuild": True}
    db.commit()

    if (data_changed or waits_for_rebuild) and rebuild is not False:
        return await layers_api.reingest_layer(
            workspace_id, layer_id, background_tasks, current_user, db
        )
    db.refresh(layer)
    return layer
