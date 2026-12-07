"""Queries over the layers of a workspace ("stack")."""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import h3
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
from app.services.ingestion import OSM_LICENSE, OSM_SOURCE

DEFAULT_RESOLUTION = 9
MAX_CANDIDATE_CELLS = 50_000


@dataclass
class LayerIndex:
    """Features of one completed layer, grouped by H3 cell for fast lookups."""

    layer: Layer
    by_cell: Dict[str, List[LayerFeature]] = field(default_factory=dict)

    @property
    def sign(self) -> int:
        return -1 if self.layer.polarity == "negative" else 1

    def nearby(self, lat: float, lon: float, radius_m: float):
        """Yield (distance_m, feature) for features within radius_m of a point."""
        cell = cell_of(lat, lon, self.layer.resolution)
        for candidate in cells_within(cell, radius_m):
            for feature in self.by_cell.get(candidate, ()):
                distance = haversine_m(lat, lon, feature.lat, feature.lon)
                if distance <= radius_m:
                    yield distance, feature


def load_stack(
    db: Session, workspace: Workspace
) -> Tuple[List[LayerIndex], List[dict]]:
    """
    Load all completed layers of a workspace.

    Returns:
        The usable layers and a list of notes about layers that are not ready.
    """
    indexes: List[LayerIndex] = []
    notes: List[dict] = []
    layers = db.query(Layer).filter(Layer.workspace_id == workspace.id).all()

    for layer in layers:
        if layer.status != LayerStatus.COMPLETED:
            notes.append(
                {
                    "layer_id": layer.id,
                    "name": layer.name,
                    "status": layer.status.value,
                    "note": "Layer is not built yet and was left out of this answer.",
                    "error_message": layer.error_message,
                }
            )
            continue
        by_cell: Dict[str, List[LayerFeature]] = defaultdict(list)
        features = db.query(LayerFeature).filter(LayerFeature.layer_id == layer.id)
        for feature in features:
            by_cell[feature.h3_index].append(feature)
        indexes.append(LayerIndex(layer=layer, by_cell=dict(by_cell)))

    return indexes, notes


def provenance(indexes: List[LayerIndex]) -> dict:
    """Where the data behind an answer comes from."""
    return {
        "source": OSM_SOURCE,
        "license": OSM_LICENSE,
        "layers": [
            {
                "layer_id": index.layer.id,
                "name": index.layer.name,
                "tags": index.layer.tags,
                "fetched_at": (index.layer.extra_metadata or {}).get("fetched_at"),
            }
            for index in indexes
        ],
    }


def _feature_summary(distance: float, feature: LayerFeature) -> dict:
    return {
        "name": feature.name,
        "distance_m": round(distance),
        "lat": feature.lat,
        "lon": feature.lon,
        "osm_url": f"https://www.openstreetmap.org/{feature.osm_type}/{feature.osm_id}",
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


def score_location(
    indexes: List[LayerIndex],
    lat: float,
    lon: float,
    reach_m: float,
    weights: Optional[Dict[str, float]] = None,
) -> dict:
    """
    Score a point between -1 and 1.

    Each layer contributes its proximity: 1 when a feature is right at the point,
    falling linearly to 0 at reach_m. Positive layers add, negative layers
    subtract, each scaled by its weight.
    """
    weights = weights or {}
    total_weight = 0.0
    total = 0.0
    breakdown = []

    for index in indexes:
        weight = float(weights.get(index.layer.id, index.layer.weight))
        distances = [d for d, _ in index.nearby(lat, lon, reach_m)]
        nearest = min(distances) if distances else None
        proximity = 0.0 if nearest is None else max(0.0, 1.0 - nearest / reach_m)
        contribution = index.sign * weight * proximity
        total_weight += abs(weight)
        total += contribution
        breakdown.append(
            {
                "layer_id": index.layer.id,
                "name": index.layer.name,
                "polarity": index.layer.polarity,
                "weight": weight,
                "nearest_distance_m": round(nearest) if nearest is not None else None,
                "count_within_reach": len(distances),
                "proximity": round(proximity, 3),
                "contribution": round(contribution, 3),
            }
        )

    score = total / total_weight if total_weight > 0 else 0.0
    return {"score": round(score, 3), "breakdown": breakdown}


def stack_resolution(workspace: Workspace, indexes: List[LayerIndex]) -> int:
    """The H3 resolution used to compare cells across a stack."""
    if workspace.resolution is not None:
        return workspace.resolution
    if indexes:
        counts = Counter(index.layer.resolution for index in indexes)
        return counts.most_common(1)[0][0]
    return DEFAULT_RESOLUTION


def top_cells(
    workspace: Workspace,
    indexes: List[LayerIndex],
    limit: int,
    order: str,
    reach_m: float,
    weights: Optional[Dict[str, float]] = None,
) -> dict:
    """Rank the cells of a stack by score."""
    resolution = stack_resolution(workspace, indexes)

    # Candidates are the cells that hold a feature of any layer plus their direct
    # neighbors, since the best spot is often next to a feature rather than on it.
    candidates = set()
    for index in indexes:
        for features in index.by_cell.values():
            for feature in features:
                cell = cell_of(feature.lat, feature.lon, resolution)
                candidates.update(h3.grid_disk(cell, 1))

    if len(candidates) > MAX_CANDIDATE_CELLS:
        raise ValueError(
            f"The stack covers {len(candidates)} cells, more than the limit of "
            f"{MAX_CANDIDATE_CELLS}. Use a smaller area or a coarser resolution."
        )

    scored = []
    for cell in candidates:
        lat, lon = cell_center(cell)
        result = score_location(indexes, lat, lon, reach_m, weights)
        scored.append((result["score"], cell, lat, lon, result["breakdown"]))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=(order == "best"))

    return {
        "resolution": resolution,
        "cells_evaluated": len(candidates),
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


def layer_stats(index: LayerIndex, top_values: int = 5) -> dict:
    """Size and spatial coverage of one layer."""
    layer = index.layer
    feature_count = sum(len(features) for features in index.by_cell.values())
    cell_count = len(index.by_cell)

    height_km, width_km = bbox_span_km(layer.bbox)
    cells_in_area = max(
        1, round(height_km * width_km / cell_area_km2(layer.resolution))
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
        "tags": layer.tags,
        "resolution": layer.resolution,
        "feature_count": feature_count,
        "cells_with_features": cell_count,
        "cells_in_area": cells_in_area,
        "coverage": round(min(1.0, cell_count / cells_in_area), 4),
        "top_values": [
            {"tag": tag, "count": count}
            for tag, count in values.most_common(top_values)
        ],
    }
