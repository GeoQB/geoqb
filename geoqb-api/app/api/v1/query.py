"""Query endpoints over the layers of a workspace."""

import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth import get_current_active_user
from app.database import get_db
from app.models import Profile, UsageEvent, User, Workspace
from app.schemas import (
    DescribeRequest,
    HuffRequest,
    ProfileResponse,
    ProfileWrite,
    ScoreRequest,
    SupplyDemandRequest,
)
from app.services import query as query_service
from app.services import spatial_models
from app.services.geo import haversine_m
from app.services.quota import check_query_quota

router = APIRouter(tags=["query"])

SCORE_METHOD = (
    "Potential score between -1 and 1. Each layer contributes its nearest features "
    "(up to max_count, each counting half as much as the one before), faded with a "
    "Gaussian (sigma = reach_m / 3) that is cut to zero at reach_m. Layers are combined "
    "with signed weights: "
    "positive attracts, negative repels. Distances are straight lines."
)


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


def _charge_query(db: Session, user: User, workspace_id: str, kind: str) -> Workspace:
    """Check ownership and quota and record the query."""
    workspace = _get_workspace(db, user, workspace_id)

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
    return workspace


def _time_filter_params(
    at: Optional[datetime] = Query(
        default=None,
        description="As-of time (ISO 8601). Facts are filtered to a window around it.",
    ),
    window_s: int = Query(
        default=0,
        ge=0,
        description="Half-width in seconds: facts observed within at +/- window_s.",
    ),
    include_timeless: bool = Query(
        default=True,
        description="Also keep facts with no observation time (OSM, untimed uploads).",
    ),
) -> dict:
    """Parse the optional time-window filter; normalize the time to naive UTC."""
    if at is not None and at.tzinfo is not None:
        at = at.astimezone(timezone.utc).replace(tzinfo=None)
    return {"at": at, "window_s": window_s, "include_timeless": include_timeless}


def _prepare(
    db: Session,
    user: User,
    workspace_id: str,
    kind: str,
    at: Optional[datetime] = None,
    window_s: int = 0,
    include_timeless: bool = True,
):
    """Check ownership and quota, record the query and load the stack."""
    workspace = _charge_query(db, user, workspace_id, kind)
    indexes, notes = query_service.load_stack(
        db, workspace, at, window_s, include_timeless
    )
    return workspace, indexes, notes


def _profile_weights(
    db: Session, workspace: Workspace, name: Optional[str]
) -> Optional[Dict[str, float]]:
    """Weights of a named profile, or None when no profile was asked for."""
    if name is None:
        return None
    profile = (
        db.query(Profile)
        .filter(Profile.workspace_id == workspace.id, Profile.name == name)
        .first()
    )
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Profile '{name}' not found in this workspace",
        )
    return profile.weights


def _envelope(workspace: Workspace, indexes, notes, **payload) -> dict:
    """Common frame of every answer: the result plus where the data comes from."""
    return {
        "workspace_id": workspace.id,
        "workspace_name": workspace.name,
        **payload,
        "layers_not_ready": notes,
        "provenance": query_service.provenance(indexes),
    }


# ---------------------------------------------------------------------------
# Profiles
# ---------------------------------------------------------------------------


@router.put("/{workspace_id}/profiles/{name}", response_model=ProfileResponse)
async def write_profile(
    workspace_id: str,
    name: str,
    data: ProfileWrite,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Create or replace a profile: a named set of signed layer weights.

    A profile describes what matters to one group of people. Weights range from
    -10 (strongly repels) to 10 (strongly attracts). Layers left out are ignored
    when the profile is used.
    """
    workspace = _get_workspace(db, current_user, workspace_id)

    if not 1 <= len(name) <= 100:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Profile name must have 1 to 100 characters",
        )

    known = {layer.id for layer in workspace.layers}
    unknown = sorted(set(data.weights) - known)
    if unknown:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unknown layer ids in weights: {', '.join(unknown)}",
        )

    profile = (
        db.query(Profile)
        .filter(Profile.workspace_id == workspace.id, Profile.name == name)
        .first()
    )
    if profile:
        profile.weights = data.weights
        profile.description = data.description
    else:
        profile = Profile(
            id=str(uuid.uuid4()),
            workspace_id=workspace.id,
            name=name,
            description=data.description,
            weights=data.weights,
        )
        db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@router.get("/{workspace_id}/profiles", response_model=List[ProfileResponse])
async def list_profiles(
    workspace_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """List the profiles of a workspace."""
    workspace = _get_workspace(db, current_user, workspace_id)
    return db.query(Profile).filter(Profile.workspace_id == workspace.id).all()


@router.delete(
    "/{workspace_id}/profiles/{name}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_profile(
    workspace_id: str,
    name: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Delete a profile."""
    workspace = _get_workspace(db, current_user, workspace_id)
    profile = (
        db.query(Profile)
        .filter(Profile.workspace_id == workspace.id, Profile.name == name)
        .first()
    )
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found"
        )
    db.delete(profile)
    db.commit()
    return None


# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------


@router.post("/{workspace_id}/query/describe")
async def describe_location(
    workspace_id: str,
    request: DescribeRequest,
    time: dict = Depends(_time_filter_params),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    What is around a point?

    For every layer: how many features lie within radius_m, how far away the
    nearest one is, and the three nearest features.
    """
    workspace, indexes, notes = _prepare(
        db, current_user, workspace_id, "describe", **time
    )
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
    time: dict = Depends(_time_filter_params),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Score points between -1 and 1 and rank them.

    Uses the weights of the named profile if one is given, otherwise the weight
    and polarity of each layer.
    """
    workspace, indexes, notes = _prepare(
        db, current_user, workspace_id, "score", **time
    )
    weights = query_service.resolve_weights(
        indexes, _profile_weights(db, workspace, request.profile), request.weights
    )
    results = []
    for location in request.locations:
        result = query_service.score_location(
            indexes, location.lat, location.lon, request.reach_m, weights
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
        workspace,
        indexes,
        notes,
        method=SCORE_METHOD,
        profile=request.profile,
        weights=weights,
        default_reach_m=request.reach_m,
        locations=results,
    )


@router.get("/{workspace_id}/query/top-cells")
async def top_cells(
    workspace_id: str,
    limit: int = Query(default=10, ge=1, le=50),
    order: str = Query(default="best", pattern="^(best|worst)$"),
    reach_m: float = Query(default=1000, gt=0, le=10000),
    profile: Optional[str] = Query(default=None, description="Profile to score with"),
    layer_id: Optional[str] = Query(
        default=None, description="Rank by this layer only"
    ),
    time: dict = Depends(_time_filter_params),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Where is it best, or worst?

    Ranks the cells that hold a feature of any built layer (with layer_id: of
    that layer) and their neighbors, inside the workspace's area, by score and
    returns the top ones with their coordinates and the contribution of each
    layer. Cells farther from every feature are not ranked.
    """
    workspace, indexes, notes = _prepare(
        db, current_user, workspace_id, "top-cells", **time
    )
    selected = indexes
    if layer_id is not None:
        selected = [index for index in indexes if index.layer.id == layer_id]
        if not selected:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Layer not found or not built yet",
            )
    weights = query_service.resolve_weights(
        selected, _profile_weights(db, workspace, profile)
    )
    try:
        result = query_service.top_cells(
            workspace, selected, limit, order, reach_m, weights
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)
        )
    return _envelope(
        workspace,
        selected,
        notes,
        method=SCORE_METHOD,
        profile=profile,
        weights=weights,
        order=order,
        default_reach_m=reach_m,
        **result,
    )


@router.get("/{workspace_id}/query/potential-grid")
async def potential_grid(
    workspace_id: str,
    reach_m: float = Query(default=1000, gt=0, le=10000),
    profile: Optional[str] = Query(default=None, description="Profile to score with"),
    time: dict = Depends(_time_filter_params),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Every scorable cell with each layer's potential, for a soft overlay map.

    For every cell that holds a feature of any built layer and its neighbors inside
    the area: the H3 boundary and each layer's potential there (0 to 1), plus each
    layer's weight. The caller colours the cells by the score (the weighted mean of
    the potentials) and can toggle a layer off by dropping its term, with no further
    request. The time filter (at, window_s) limits the facts that count, so the
    overlay can show the potential at a moment.
    """
    workspace, indexes, notes = _prepare(
        db, current_user, workspace_id, "potential-grid", **time
    )
    weights = query_service.resolve_weights(
        indexes, _profile_weights(db, workspace, profile)
    )
    try:
        result = query_service.potential_grid(workspace, indexes, reach_m, weights)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)
        )
    return _envelope(
        workspace,
        indexes,
        notes,
        method=SCORE_METHOD,
        profile=profile,
        default_reach_m=reach_m,
        **result,
    )


@router.get("/{workspace_id}/query/compare-profiles")
async def compare_profiles(
    workspace_id: str,
    profile_a: str = Query(..., description="Name of the first profile"),
    profile_b: str = Query(..., description="Name of the second profile"),
    limit: int = Query(default=5, ge=1, le=25),
    reach_m: float = Query(default=1000, gt=0, le=10000),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Where do two profiles disagree?

    Scores the same cells as top-cells (the cells that hold a feature of any
    built layer, and their neighbors, inside the workspace's area) with both
    profiles. Returns how similar the two sets of scores are (correlation and
    differences over these cells) and the cells each profile favors most over
    the other.
    """
    workspace, indexes, notes = _prepare(
        db, current_user, workspace_id, "compare-profiles"
    )
    weights_a = query_service.resolve_weights(
        indexes, _profile_weights(db, workspace, profile_a)
    )
    weights_b = query_service.resolve_weights(
        indexes, _profile_weights(db, workspace, profile_b)
    )
    try:
        result = query_service.compare_profiles(
            workspace, indexes, weights_a, weights_b, limit, reach_m
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)
        )
    return _envelope(
        workspace,
        indexes,
        notes,
        method=SCORE_METHOD,
        profile_a={"name": profile_a, "weights": weights_a},
        profile_b={"name": profile_b, "weights": weights_b},
        default_reach_m=reach_m,
        **result,
    )


def _layer_index(indexes, layer_id: str, role: str):
    """A built layer of the stack by id, or a clear error."""
    for index in indexes:
        if index.layer.id == layer_id:
            return index
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"The {role} layer was not found or is not built yet",
    )


def _demand(workspace: Workspace, indexes, demand_index):
    resolution = query_service.stack_resolution(workspace, indexes)
    cells = spatial_models.aggregate_demand(demand_index, resolution)
    # Layers are loaded with a margin around the area so that supply near the
    # edge is complete. Demand in that margin is left out: its own supply
    # farther out is not loaded, so it would wrongly count as underserved.
    if workspace.center_lat is not None and workspace.radius_km is not None:
        radius_m = workspace.radius_km * 1000
        cells = [
            cell
            for cell in cells
            if haversine_m(
                workspace.center_lat, workspace.center_lon, cell.lat, cell.lon
            )
            <= radius_m
        ]
    if not cells:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The demand layer holds no demand",
        )
    return cells


@router.post("/{workspace_id}/query/supply-demand")
async def supply_demand(
    workspace_id: str,
    request: SupplyDemandRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Is there enough supply for the demand, and where is it short?

    Two-step floating catchment area (2SFCA). The value of a supply feature is
    its capacity, the value of a demand feature the number of people. Returns a
    summary, the most underserved and the best served demand cells and the
    facilities under most pressure, up to **limit** of each; the other cells
    are not listed. Accessibility is capacity per unit of demand.

    A facility's demand_in_catchment is the demand within its catchment,
    weighted by the decay: with "gaussian" it is less than the demand within
    catchment_m, with "step" it is that demand. Its capacity_per_demand is the
    capacity divided by this value.
    """
    workspace, indexes, notes = _prepare(
        db, current_user, workspace_id, "supply-demand"
    )
    supply = _layer_index(indexes, request.supply_layer_id, "supply")
    demand = _layer_index(indexes, request.demand_layer_id, "demand")
    result = spatial_models.two_step_fca(
        supply,
        _demand(workspace, indexes, demand),
        request.catchment_m,
        request.decay,
        request.limit,
    )
    return _envelope(
        workspace,
        [supply, demand],
        notes,
        method=(
            "Two-step floating catchment area (Luo & Wang 2003). Accessibility is "
            "capacity per unit of demand. Demand is aggregated to H3 cells; "
            "distances are straight lines."
        ),
        catchment_m=request.catchment_m,
        decay=request.decay,
        **result,
    )


@router.post("/{workspace_id}/query/huff")
async def huff(
    workspace_id: str,
    request: HuffRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Who wins which share of the demand, and what would a new site capture?

    Huff model. The value of a store feature is its attractiveness. People
    choose a store with a probability that rises with attractiveness and falls
    with distance. With a candidate site the answer shows its expected share
    and which existing stores it takes demand from.

    With a candidate the model runs twice. **summary** and **stores** describe
    the market without the candidate. **candidate** (expected demand, market
    share, rank, newly served demand) and the choices under **locations**
    describe the market with it; in **takes_most_from** a store's demand with
    the candidate is demand_before minus demand_lost.
    """
    workspace, indexes, notes = _prepare(db, current_user, workspace_id, "huff")
    stores = _layer_index(indexes, request.store_layer_id, "store")
    demand = _layer_index(indexes, request.demand_layer_id, "demand")
    result = spatial_models.huff(
        stores,
        _demand(workspace, indexes, demand),
        request.alpha,
        request.beta,
        request.max_distance_m,
        request.limit,
        candidate=request.candidate.model_dump() if request.candidate else None,
        locations=(
            [location.model_dump() for location in request.locations]
            if request.locations
            else None
        ),
    )
    return _envelope(
        workspace,
        [stores, demand],
        notes,
        method=(
            "Huff model (Huff 1963): probability of choosing a store is "
            "attractiveness^alpha / max(distance, 100 m)^beta, normalized over the stores "
            "within max_distance_m. The exponents are assumptions unless "
            "calibrated against observed behavior. Distances are straight lines."
        ),
        alpha=request.alpha,
        beta=request.beta,
        max_distance_m=request.max_distance_m,
        **result,
    )


@router.get("/{workspace_id}/query/stats")
async def stats(
    workspace_id: str,
    time: dict = Depends(_time_filter_params),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    How much data is there, and how is it spread?

    For every layer: number of features, number of cells that hold a feature and
    the share of the loaded box (the area and its margin) they cover. Low
    coverage can mean the topic is rare there or that OpenStreetMap is
    incomplete.
    """
    workspace, indexes, notes = _prepare(
        db, current_user, workspace_id, "stats", **time
    )
    return _envelope(
        workspace,
        indexes,
        notes,
        layers=[query_service.layer_stats(index) for index in indexes],
    )


@router.get("/{workspace_id}/query/positions")
async def positions(
    workspace_id: str,
    layer_id: Optional[str] = Query(
        default=None, description="Only facts of this layer"
    ),
    at: Optional[datetime] = Query(
        default=None, description="As of this time (ISO 8601); default is the latest"
    ),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    The latest position of each entity, as of a time.

    For fact layers whose points carry an entity_id and observation times (an
    uploaded fleet or set of assets): returns one point per entity_id, the most
    recent one at or before `at` (or the latest overall when `at` is omitted).
    Points without an entity_id are left out.
    """
    workspace = _charge_query(db, current_user, workspace_id, "positions")
    if at is not None and at.tzinfo is not None:
        at = at.astimezone(timezone.utc).replace(tzinfo=None)
    return {
        "workspace_id": workspace.id,
        "workspace_name": workspace.name,
        "at": at.isoformat() if at else None,
        "positions": query_service.latest_positions(db, workspace, layer_id, at),
    }
