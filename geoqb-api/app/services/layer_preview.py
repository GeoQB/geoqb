"""
Preview of a layer: what would these tags give in this area?

A preview answers from the same Overpass request a build would send, so that a
preview followed by a build costs one request, and it stores nothing but the
shared response cache.
"""

from collections import Counter
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Workspace
from app.services import overpass
from app.services.geo import bbox_from_center, bbox_span_km, cell_area_km2, cell_of
from app.services.connectors.osm import OSM_LICENSE, OSM_SOURCE
from app.services.ingestion import feature_value

settings = get_settings()


def workspace_bbox(workspace: Workspace) -> Optional[List[float]]:
    """
    The bounding box a layer of this workspace is built for, or None when the
    workspace has no area.

    Must stay the same as in layer creation: the Overpass cache is keyed by
    tags and bounding box.
    """
    if workspace.center_lat is None or workspace.radius_km is None:
        return None
    return bbox_from_center(
        workspace.center_lat,
        workspace.center_lon,
        workspace.radius_km + settings.AREA_BUFFER_KM,
    )


def area_problem(bbox: List[float]) -> Optional[str]:
    """Why a bounding box is too large to load, or None when it is fine."""
    max_span_km = 2 * (settings.MAX_RADIUS_KM + settings.AREA_BUFFER_KM) * 1.01
    height_km, width_km = bbox_span_km(bbox)
    if height_km > max_span_km or width_km > max_span_km:
        return (
            f"The area is {height_km:.0f} km x {width_km:.0f} km. "
            f"The limit is {max_span_km:.1f} km in each direction: a "
            f"{settings.MAX_RADIUS_KM:.0f} km radius plus the "
            f"{settings.AREA_BUFFER_KM:.0f} km data margin."
        )
    return None


def _evenly(items: list, limit: int) -> list:
    """At most `limit` items, spread over the whole list."""
    if limit <= 0:
        return []
    if len(items) <= limit:
        return items
    step = len(items) / limit
    return [items[int(i * step)] for i in range(limit)]


def preview_layer(
    db: Session,
    tags: Dict[str, str],
    bbox: List[float],
    resolution: int,
    value_tag: Optional[str] = None,
    sample_size: int = 20,
    max_points: int = 2000,
) -> dict:
    """
    Summarize the OSM objects a layer with these tags would hold.

    The answer stays small however many objects match: counts, the most
    frequent tag values, a sample of objects and a thinned-out list of points
    for a map.

    Raises:
        ValueError: for tags that are not plain OSM identifiers.
        overpass.OverpassError: when no Overpass server answers.
    """
    overpass.validate_tags(tags)
    result = overpass.fetch_osm_features(tags, bbox, db)
    features = result["features"]

    cells = set()
    values: Counter = Counter()
    per_key: Counter = Counter()
    named = 0
    with_value = 0
    value_total = 0.0
    for feature in features:
        cells.add(cell_of(feature["lat"], feature["lon"], resolution))
        feature_tags = feature.get("tags") or {}
        if feature.get("name"):
            named += 1
        for key in tags:
            found = feature_tags.get(key)
            if found:
                values[f"{key}={found}"] += 1
                per_key[key] += 1
        if value_tag and value_tag in feature_tags:
            with_value += 1
        value_total += feature_value(feature_tags, value_tag)

    height_km, width_km = bbox_span_km(bbox)
    cells_in_area = max(1, round(height_km * width_km / cell_area_km2(resolution)))

    # Named objects tell a reader more about what the tags catch
    ordered = sorted(features, key=lambda f: not f.get("name"))
    sample = [
        {
            "osm_type": f["osm_type"],
            "osm_id": f["osm_id"],
            "name": f.get("name"),
            "lat": f["lat"],
            "lon": f["lon"],
            "value": feature_value(f.get("tags"), value_tag),
            "matched": {
                key: (f.get("tags") or {}).get(key)
                for key in tags
                if (f.get("tags") or {}).get(key)
            },
        }
        for f in ordered[:sample_size]
    ]
    points = [
        [round(f["lat"], 5), round(f["lon"], 5)] for f in _evenly(features, max_points)
    ]

    return {
        "tags": tags,
        "bbox": bbox,
        "resolution": resolution,
        "feature_count": len(features),
        "named_count": named,
        "cells_with_features": len(cells),
        "cells_in_area": cells_in_area,
        "coverage": round(min(1.0, len(cells) / cells_in_area), 4),
        "top_values": [
            {"tag": tag, "count": count} for tag, count in values.most_common(10)
        ],
        # Features per requested key; a key with 0 adds nothing to the layer
        "features_per_key": {key: per_key.get(key, 0) for key in tags},
        "value_tag": value_tag,
        "features_with_value": with_value if value_tag else None,
        "value_total": round(value_total, 2) if value_tag else None,
        "sample": sample,
        "points": points,
        "points_complete": len(points) == len(features),
        "source": OSM_SOURCE,
        "license": OSM_LICENSE,
        "fetched_at": result["fetched_at"].isoformat(),
        "from_cache": result["from_cache"],
    }
