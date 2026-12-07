"""Query endpoints over the layers of a workspace."""
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth import get_current_active_user
from app.database import get_db
from app.models import UsageEvent, User, Workspace
from app.schemas import DescribeRequest, ScoreRequest
from app.services import query as query_service
from app.services.quota import check_query_quota

router = APIRouter(tags=["query"])


def _prepare(db: Session, user: User, workspace_id: str, kind: str):
    """Check ownership and quota, record the query and load the stack."""
    workspace = (
        db.query(Workspace)
        .filter(Workspace.id == workspace_id, Workspace.user_id == user.id)
        .first()
    )
    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found"
        )

    quota_ok, error_msg = check_query_quota(db, user)
    if not quota_ok:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=error_msg)

    db.add(
        UsageEvent(
            id=str(uuid.uuid4()),
            user_id=user.id,
            event_type="query_executed",
            resource_id=workspace.id,
            quantity=1,
            extra_metadata={"kind": kind},
        )
    )
    db.commit()

    indexes, notes = query_service.load_stack(db, workspace)
    return workspace, indexes, notes


def _envelope(workspace: Workspace, indexes, notes, **payload) -> dict:
    """Common frame of every answer: the result plus where the data comes from."""
    return {
        "workspace_id": workspace.id,
        "workspace_name": workspace.name,
        **payload,
        "layers_not_ready": notes,
        "provenance": query_service.provenance(indexes),
    }


@router.post("/{workspace_id}/query/describe")
async def describe_location(
    workspace_id: str,
    request: DescribeRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    What is around a point?

    For every layer: how many features lie within radius_m, how far away the
    nearest one is, and the three nearest features.
    """
    workspace, indexes, notes = _prepare(db, current_user, workspace_id, "describe")
    layers = query_service.describe_location(
        indexes, request.lat, request.lon, request.radius_m
    )
    return _envelope(
        workspace,
        indexes,
        notes,
        location={"lat": request.lat, "lon": request.lon},
        radius_m=request.radius_m,
        layers=layers,
    )


@router.post("/{workspace_id}/query/score")
async def score_locations(
    workspace_id: str,
    request: ScoreRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Score points between -1 and 1 and rank them.

    A layer contributes 1 when one of its features is at the point, falling
    linearly to 0 at reach_m. Positive layers add, negative layers subtract.
    """
    workspace, indexes, notes = _prepare(db, current_user, workspace_id, "score")
    results = []
    for location in request.locations:
        result = query_service.score_location(
            indexes, location.lat, location.lon, request.reach_m, request.weights
        )
        results.append(
            {
                "label": location.label,
                "lat": location.lat,
                "lon": location.lon,
                **result,
            }
        )
    results.sort(key=lambda item: item["score"], reverse=True)
    return _envelope(
        workspace, indexes, notes, reach_m=request.reach_m, locations=results
    )


@router.get("/{workspace_id}/query/top-cells")
async def top_cells(
    workspace_id: str,
    limit: int = Query(default=10, ge=1, le=50),
    order: str = Query(default="best", pattern="^(best|worst)$"),
    reach_m: float = Query(default=1000, gt=0, le=10000),
    layer_id: Optional[str] = Query(
        default=None, description="Rank by this layer only"
    ),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Where is it best, or worst?

    Ranks the H3 cells of the workspace by score and returns the top ones with
    their coordinates and the contribution of each layer.
    """
    workspace, indexes, notes = _prepare(db, current_user, workspace_id, "top-cells")
    selected = indexes
    if layer_id is not None:
        selected = [index for index in indexes if index.layer.id == layer_id]
        if not selected:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Layer not found or not built yet",
            )
    try:
        result = query_service.top_cells(workspace, selected, limit, order, reach_m)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)
        )
    return _envelope(workspace, selected, notes, order=order, reach_m=reach_m, **result)


@router.get("/{workspace_id}/query/stats")
async def stats(
    workspace_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    How much data is there, and how is it spread?

    For every layer: number of features, number of cells that hold a feature and
    the share of the area they cover. Low coverage can mean the topic is rare
    there or that OpenStreetMap is incomplete.
    """
    workspace, indexes, notes = _prepare(db, current_user, workspace_id, "stats")
    return _envelope(
        workspace,
        indexes,
        notes,
        layers=[query_service.layer_stats(index) for index in indexes],
    )
