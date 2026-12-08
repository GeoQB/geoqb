"""Queries over the layers of a workspace ("stack")."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

import h3
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models import Layer, LayerFeature, LayerStatus, Workspace
from app.services.geo import (
    bbox_span_km,
    cell_area_km2,
    cell_center,
    cell_of,
    cells_within,
    haversine_m,
)
from app.services import potential
from app.services.connectors.osm import OSM_LICENSE, OSM_SOURCE

DEFAULT_RESOLUTION = 9
MAX_CANDIDATE_CELLS = 50_000


@dataclass
class LayerIndex:
    """Features of one completed layer, grouped by H3 cell for fast lookups."""

    layer: Layer
    by_cell: Dict[str, List[LayerFeature]] = field(default_factory=dict)
    # Resolution of the stored cells. It differs from layer.resolution after a
    # change that is not built yet; until then the stored features count.
    resolution: int = field(init=False)

    def __post_init__(self):
        first = next(iter(self.by_cell), None)
        self.resolution = (
            h3.get_resolution(first) if first is not None else self.layer.resolution
        )

    @property
    def sign(self) -> int:
        return -1 if self.layer.polarity == "negative" else 1

    def nearby(self, lat: float, lon: float, radius_m: float):
        """Yield (distance_m, feature) for features within radius_m of a point."""
        cell = cell_of(lat, lon, self.resolution)
        for candidate in cells_within(cell, radius_m):
            for feature in self.by_cell.get(candidate, ()):
                distance = haversine_m(lat, lon, feature.lat, feature.lon)
                if distance <= radius_m:
                    yield distance, feature


NOT_BUILT_NOTE = "Layer is not built yet and was left out of this answer."
FAILED_NOTE = (
    "Building this layer failed (see error_message), so it was left out of this "
    "answer. It stays out until a rebuild succeeds: rebuild it, or remove it and "
    "add it again."
)


def load_stack(
    db: Session,
    workspace: Workspace,
    at: Optional[datetime] = None,
    window_s: int = 0,
    include_timeless: bool = True,
) -> Tuple[List[LayerIndex], List[dict]]:
    """
    Load all completed layers of a workspace.

    With ``at`` set, only facts observed within ``[at - window_s, at + window_s]``
    are loaded; ``include_timeless`` keeps facts with no observation time (OSM and
    untimed uploads). Without ``at`` every fact is loaded (the default).

    Returns:
        The usable layers and a list of notes about layers that are not ready.
    """
    indexes: List[LayerIndex] = []
    notes: List[dict] = []
    layers = db.query(Layer).filter(Layer.workspace_id == workspace.id).all()

    for layer in layers:
        if layer.status != LayerStatus.COMPLETED:
            failed = layer.status == LayerStatus.FAILED
            notes.append(
                {
                    "layer_id": layer.id,
                    "name": layer.name,
                    "status": layer.status.value,
                    "note": FAILED_NOTE if failed else NOT_BUILT_NOTE,
                    "error_message": layer.error_message,
                }
            )
            continue
        by_cell: Dict[str, List[LayerFeature]] = defaultdict(list)
        features = _time_filter(
            db.query(LayerFeature).filter(LayerFeature.layer_id == layer.id),
            at,
            window_s,
            include_timeless,
        )
        for feature in features:
            by_cell[feature.h3_index].append(feature)
        indexes.append(LayerIndex(layer=layer, by_cell=dict(by_cell)))

    return indexes, notes


def provenance(indexes: List[LayerIndex]) -> dict:
    """
    Where the data behind an answer comes from.

    needs_rebuild is true for a layer whose tags, bbox, resolution or value tag
    changed after its data was fetched: the answer used the old data, while name
    and tags already show the new definition.
    """
    layers = []
    for index in indexes:
        metadata = index.layer.extra_metadata or {}
        layers.append(
            {
                "layer_id": index.layer.id,
                "name": index.layer.name,
                "tags": index.layer.tags,
                "source": metadata.get("source", OSM_SOURCE),
                "license": metadata.get("license", OSM_LICENSE),
                "fetched_at": metadata.get("fetched_at"),
                "needs_rebuild": bool(metadata.get("needs_rebuild")),
            }
        )
    uses_osm = any(layer["source"] == OSM_SOURCE for layer in layers)
    return {
        "source": OSM_SOURCE if uses_osm else None,
        "license": OSM_LICENSE if uses_osm else None,
        "layers": layers,
    }


def _time_filter(query, at, window_s, include_timeless):
    """Narrow a LayerFeature query to facts observed within at +/- window_s."""
    if at is None:
        return query
    lo = at - timedelta(seconds=window_s)
    hi = at + timedelta(seconds=window_s)
    window = (LayerFeature.observed_at >= lo) & (LayerFeature.observed_at <= hi)
    if include_timeless:
        return query.filter(or_(window, LayerFeature.observed_at.is_(None)))
    return query.filter(window)


def _later(a: LayerFeature, b: LayerFeature) -> bool:
    """True if fact a is more recent than b; a missing time sorts earliest."""
    return (a.observed_at or datetime.min, a.id) > (b.observed_at or datetime.min, b.id)


def latest_positions(
    db: Session,
    workspace: Workspace,
    layer_id: Optional[str] = None,
    at: Optional[datetime] = None,
) -> List[dict]:
    """
    The most recent fact of each entity (by entity_id), as of ``at`` (or the
    latest overall when ``at`` is None). Facts without an entity_id are skipped.
    """
    layers = db.query(Layer).filter(
        Layer.workspace_id == workspace.id, Layer.status == LayerStatus.COMPLETED
    )
    if layer_id is not None:
        layers = layers.filter(Layer.id == layer_id)
    layer_ids = [layer.id for layer in layers]
    if not layer_ids:
        return []

    query = db.query(LayerFeature).filter(
        LayerFeature.layer_id.in_(layer_ids),
        LayerFeature.entity_id.isnot(None),
    )
    if at is not None:
        query = query.filter(
            or_(LayerFeature.observed_at <= at, LayerFeature.observed_at.is_(None))
        )

    latest: Dict[str, LayerFeature] = {}
    for feature in query:
        current = latest.get(feature.entity_id)
        if current is None or _later(feature, current):
            latest[feature.entity_id] = feature

    return [
        {
            "entity_id": feature.entity_id,
            "lat": feature.lat,
            "lon": feature.lon,
            "observed_at": (
                feature.observed_at.isoformat() if feature.observed_at else None
            ),
            "name": feature.name,
            "value": feature.value,
            "tags": feature.tags,
        }
        for feature in sorted(latest.values(), key=lambda f: f.entity_id)
    ]


def _feature_summary(distance: float, feature: LayerFeature) -> dict:
    return {
        "name": feature.name,
        "distance_m": round(distance),
        "lat": feature.lat,
        "lon": feature.lon,
        "observed_at": (
            feature.observed_at.isoformat() if feature.observed_at else None
        ),
        "entity_id": feature.entity_id,
        "source_ref": feature.source_ref,
        "osm_url": (
            f"https://www.openstreetmap.org/{feature.osm_type}/{feature.osm_id}"
            if feature.osm_type in ("node", "way", "relation")
            else None
        ),
    }


def describe_location(
    indexes: List[LayerIndex], lat: float, lon: float, radius_m: float, nearest: int = 3
) -> List[dict]:
    """What each layer offers around a point."""
    result = []
    for index in indexes:
        hits = sorted(index.nearby(lat, lon, radius_m), key=lambda hit: hit[0])
        result.append(
            {
                "layer_id": index.layer.id,
                "name": index.layer.name,
                "polarity": index.layer.polarity,
                "count": len(hits),
                "nearest_distance_m": round(hits[0][0]) if hits else None,
                "nearest": [_feature_summary(d, f) for d, f in hits[:nearest]],
            }
        )
    return result


def resolve_weights(
    indexes: List[LayerIndex],
    profile_weights: Optional[Dict[str, float]] = None,
    overrides: Optional[Dict[str, float]] = None,
) -> Dict[str, float]:
    """
    Signed weight of every layer for one query.

    Without a profile a layer counts with its own weight and polarity. A profile
    replaces all of them: layers it does not mention get weight 0. Overrides
    apply on top, for single layers.
    """
    if profile_weights is not None:
        weights = {
            index.layer.id: float(profile_weights.get(index.layer.id, 0.0))
            for index in indexes
        }
    else:
        weights = {
            index.layer.id: index.sign * float(index.layer.weight) for index in indexes
        }
    for layer_id, weight in (overrides or {}).items():
        if layer_id in weights:
            weights[layer_id] = float(weight)
    return weights


def score_location(
    indexes: List[LayerIndex],
    lat: float,
    lon: float,
    default_reach_m: float,
    weights: Dict[str, float],
) -> dict:
    """
    Score a point between -1 and 1.

    See app.services.potential for the method. Layers with weight 0 are skipped.
    """
    potentials: Dict[str, float] = {}
    breakdown = []

    for index in indexes:
        weight = weights.get(index.layer.id, 0.0)
        if weight == 0:
            continue
        reach_m = index.layer.reach_m or default_reach_m
        distances = [d for d, _ in index.nearby(lat, lon, reach_m)]
        value = potential.layer_potential(distances, reach_m, index.layer.max_count)
        potentials[index.layer.id] = value
        breakdown.append(
            {
                "layer_id": index.layer.id,
                "name": index.layer.name,
                "weight": weight,
                "reach_m": reach_m,
                "nearest_distance_m": round(min(distances)) if distances else None,
                "count_within_reach": len(distances),
                "potential": round(value, 3),
                "contribution": round(weight * value, 3),
            }
        )

    score = potential.combine(potentials, weights)
    return {"score": round(score, 3), "breakdown": breakdown}


def stack_resolution(workspace: Workspace, indexes: List[LayerIndex]) -> int:
    """The H3 resolution used to compare cells across a stack."""
    if workspace.resolution is not None:
        return workspace.resolution
    if indexes:
        counts = Counter(index.resolution for index in indexes)
        return counts.most_common(1)[0][0]
    return DEFAULT_RESOLUTION


def candidate_cells(workspace: Workspace, indexes: List[LayerIndex]) -> List[str]:
    """
    The cells of a stack that are worth scoring.

    These are the cells that hold a feature of any layer plus their direct
    neighbors, since the best spot is often next to a feature rather than on it.
    Cells in the margin outside the workspace area are left out: data there is
    only loaded to make scores near the edge correct.
    """
    resolution = stack_resolution(workspace, indexes)
    cells = set()
    for index in indexes:
        for features in index.by_cell.values():
            for feature in features:
                cell = cell_of(feature.lat, feature.lon, resolution)
                cells.update(h3.grid_disk(cell, 1))

    if workspace.center_lat is not None and workspace.radius_km is not None:
        radius_m = workspace.radius_km * 1000
        cells = {
            cell
            for cell in cells
            if haversine_m(
                workspace.center_lat, workspace.center_lon, *cell_center(cell)
            )
            <= radius_m
        }

    if len(cells) > MAX_CANDIDATE_CELLS:
        raise ValueError(
            f"The stack covers {len(cells)} cells, more than the limit of "
            f"{MAX_CANDIDATE_CELLS}. Use a smaller area or a coarser resolution."
        )
    return sorted(cells)


def potential_grid(
    workspace: Workspace,
    indexes: List[LayerIndex],
    default_reach_m: float,
    weights: Dict[str, float],
) -> dict:
    """
    Every scorable cell with each built layer's potential, for a soft overlay map.

    One entry per candidate cell: its H3 boundary and, for every built layer, that
    layer's potential there (0 to 1). The caller combines them into a score with the
    layer weights; toggling a layer off is dropping its term, so the map recomputes
    client-side from this one answer.
    """
    cells = candidate_cells(workspace, indexes)

    out = []
    for cell in cells:
        lat, lon = cell_center(cell)
        potentials = {}
        for index in indexes:
            reach_m = index.layer.reach_m or default_reach_m
            distances = [d for d, _ in index.nearby(lat, lon, reach_m)]
            potentials[index.layer.id] = round(
                potential.layer_potential(distances, reach_m, index.layer.max_count), 4
            )
        out.append(
            {
                "h3_index": cell,
                "lat": round(lat, 6),
                "lon": round(lon, 6),
                "boundary": [
                    [round(la, 6), round(lo, 6)] for la, lo in h3.cell_to_boundary(cell)
                ],
                "potentials": potentials,
            }
        )

    return {
        "resolution": stack_resolution(workspace, indexes),
        "cells_evaluated": len(cells),
        "layers": [
            {
                "layer_id": index.layer.id,
                "name": index.layer.name,
                "weight": weights.get(index.layer.id, 0.0),
            }
            for index in indexes
        ],
        "cells": out,
    }


def top_cells(
    workspace: Workspace,
    indexes: List[LayerIndex],
    limit: int,
    order: str,
    default_reach_m: float,
    weights: Dict[str, float],
) -> dict:
    """Rank the cells of a stack by score."""
    cells = candidate_cells(workspace, indexes)

    scored = []
    for cell in cells:
        lat, lon = cell_center(cell)
        result = score_location(indexes, lat, lon, default_reach_m, weights)
        scored.append((result["score"], cell, lat, lon, result["breakdown"]))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=(order == "best"))

    return {
        "resolution": stack_resolution(workspace, indexes),
        "cells_evaluated": len(cells),
        "cells": [
            {
                "h3_index": cell,
                "lat": round(lat, 6),
                "lon": round(lon, 6),
                "score": score,
                "breakdown": breakdown,
            }
            for score, cell, lat, lon, breakdown in scored[:limit]
        ],
    }


def compare_profiles(
    workspace: Workspace,
    indexes: List[LayerIndex],
    weights_a: Dict[str, float],
    weights_b: Dict[str, float],
    limit: int,
    default_reach_m: float,
) -> dict:
    """
    Where two sets of weights disagree.

    Scores the candidate cells (as top_cells does) with both and reports how
    similar the two sets of scores are and which cells each one favors most
    over the other.
    """
    cells = candidate_cells(workspace, indexes)

    rows = []
    for cell in cells:
        lat, lon = cell_center(cell)
        score_a = score_location(indexes, lat, lon, default_reach_m, weights_a)["score"]
        score_b = score_location(indexes, lat, lon, default_reach_m, weights_b)["score"]
        rows.append((score_a - score_b, cell, lat, lon, score_a, score_b))

    def cell_row(row) -> dict:
        difference, cell, lat, lon, score_a, score_b = row
        return {
            "h3_index": cell,
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "score_a": score_a,
            "score_b": score_b,
            "difference": round(difference, 3),
        }

    rows.sort(key=lambda row: (row[0], row[1]))
    favors_b = [cell_row(row) for row in rows[:limit] if row[0] < 0]
    favors_a = [cell_row(row) for row in reversed(rows[-limit:]) if row[0] > 0]

    differences = [abs(row[0]) for row in rows]
    correlation = potential.pearson([row[4] for row in rows], [row[5] for row in rows])

    return {
        "cells_evaluated": len(rows),
        "mean_absolute_difference": (
            round(sum(differences) / len(differences), 3) if differences else None
        ),
        "max_absolute_difference": round(max(differences), 3) if differences else None,
        "correlation": round(correlation, 3) if correlation is not None else None,
        "cells_where_a_scores_higher": favors_a,
        "cells_where_b_scores_higher": favors_b,
    }


def layer_stats(index: LayerIndex, top_values: int = 5) -> dict:
    """Size and spatial coverage of one layer."""
    layer = index.layer
    feature_count = sum(len(features) for features in index.by_cell.values())
    cell_count = len(index.by_cell)

    height_km, width_km = bbox_span_km(layer.bbox)
    cells_in_area = max(
        1, round(height_km * width_km / cell_area_km2(index.resolution))
    )

    # Which values of the requested tag keys actually occur
    values: Counter = Counter()
    for features in index.by_cell.values():
        for feature in features:
            for key in layer.tags:
                value = (feature.tags or {}).get(key)
                if value:
                    values[f"{key}={value}"] += 1

    return {
        "layer_id": layer.id,
        "name": layer.name,
        "polarity": layer.polarity,
        "weight": layer.weight,
        "reach_m": layer.reach_m,
        "max_count": layer.max_count,
        "tags": layer.tags,
        "resolution": index.resolution,
        "feature_count": feature_count,
        "cells_with_features": cell_count,
        "cells_in_area": cells_in_area,
        "coverage": round(min(1.0, cell_count / cells_in_area), 4),
        "top_values": [
            {"tag": tag, "count": count}
            for tag, count in values.most_common(top_values)
        ],
    }
