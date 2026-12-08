"""Layer ingestion: OpenStreetMap objects onto the H3 grid."""

import re
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models import Layer, LayerFeature, LayerStatus
from app.services import connectors
from app.services.geo import cell_of

# Builds run as background tasks of the API process that queued them, and die
# with it. A layer that is still pending or processing and was last changed
# before this process started was queued by an earlier process: nothing builds
# it any more. (With several API processes, one started later than another
# cannot tell the other's builds from stopped ones.)
PROCESS_STARTED_AT = datetime.utcnow()


def build_stopped(layer: Layer) -> bool:
    """
    True if the layer waits for a build that no longer runs. Takes a layer or
    a layer answer (LayerResponse), which reports it as build_stopped.
    """
    return (
        layer.status in (LayerStatus.PENDING, LayerStatus.PROCESSING)
        and layer.updated_at < PROCESS_STARTED_AT
    )


def feature_value(tags: Optional[dict], value_tag: Optional[str]) -> float:
    """
    Value of a feature: the number in the layer's value tag, otherwise 1.

    OSM values are free text ("120", "120 beds", "1,5"); anything that does not
    start with a positive number counts as 1.
    """
    if not value_tag or not tags:
        return 1.0
    match = re.match(r"\s*(\d+(?:[.,]\d+)?)", str(tags.get(value_tag, "")))
    if not match:
        return 1.0
    number = float(match.group(1).replace(",", "."))
    return number if number > 0 else 1.0


def ingest_layer_task(layer_id: str, db: Session):
    """
    Background task that builds a layer.

    Fetches the OSM objects matching the layer's tags and area, assigns each one
    to an H3 cell and stores them. The layer status reflects progress and errors.

    Args:
        layer_id: Layer ID to ingest
        db: Database session
    """
    layer = db.query(Layer).filter(Layer.id == layer_id).first()
    if not layer:
        return

    try:
        layer.status = LayerStatus.PROCESSING
        layer.ingestion_started_at = datetime.utcnow()
        layer.error_message = None
        db.commit()

        # Dispatch to the Data Market connector named by the layer's source.
        # OSM's query is its tags; another source carries its query in source_config.
        source = layer.source or "osm"
        connector = connectors.get_connector(source)
        area = connectors.Area(bbox=layer.bbox, resolution=layer.resolution)
        query = {"tags": layer.tags} if source == "osm" else (layer.source_config or {})

        # Replace earlier data so a re-ingest never leaves duplicates behind.
        db.query(LayerFeature).filter(LayerFeature.layer_id == layer.id).delete()

        cells = set()
        feature_count = 0
        for fact in connector.stream_geofacts(query, area, None, db):
            h3_index = cell_of(fact.lat, fact.lon, layer.resolution)
            cells.add(h3_index)
            db.add(
                LayerFeature(
                    layer_id=layer.id,
                    osm_type=fact.source_type,
                    osm_id=fact.source_id,
                    name=(fact.name or "")[:255] or None,
                    lat=fact.lat,
                    lon=fact.lon,
                    h3_index=h3_index,
                    # A value tag reads the size from the tags (OSM); otherwise the
                    # connector's own value is used (e.g. an ER1 relevance score).
                    value=(
                        feature_value(fact.tags, layer.value_tag)
                        if layer.value_tag
                        else fact.value
                    ),
                    tags=fact.tags,
                    observed_at=fact.observed_at,
                    entity_id=fact.entity_id,
                    source_ref=fact.source_ref,
                )
            )
            feature_count += 1

        provenance = connector.provenance()
        layer.status = LayerStatus.COMPLETED
        layer.feature_count = feature_count
        layer.ingestion_completed_at = datetime.utcnow()
        # Start from the connector's provenance (source, license, from_cache, and any
        # source-specific counts) and add the grid facts. fetched_at is a datetime;
        # store it as an ISO string so the metadata stays JSON-serialisable.
        metadata = dict(provenance)
        fetched_at = metadata.get("fetched_at")
        metadata["fetched_at"] = fetched_at.isoformat() if fetched_at else None
        metadata["cell_count"] = len(cells)
        metadata["h3_resolution"] = layer.resolution
        layer.extra_metadata = metadata
        db.commit()

    except Exception as e:
        db.rollback()
        layer.status = LayerStatus.FAILED
        layer.error_message = str(e)[:1000]
        layer.ingestion_completed_at = datetime.utcnow()
        db.commit()
