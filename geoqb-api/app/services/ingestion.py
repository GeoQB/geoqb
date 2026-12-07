"""Layer ingestion: OpenStreetMap objects onto the H3 grid."""
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Layer, LayerFeature, LayerStatus
from app.services import overpass
from app.services.geo import cell_of

OSM_SOURCE = "OpenStreetMap via Overpass API"
OSM_LICENSE = "Open Database License (ODbL), © OpenStreetMap contributors"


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

        result = overpass.fetch_osm_features(layer.tags, layer.bbox, db)

        # Replace earlier data so a re-ingest never leaves duplicates behind.
        db.query(LayerFeature).filter(LayerFeature.layer_id == layer.id).delete()

        cells = set()
        for feature in result["features"]:
            h3_index = cell_of(feature["lat"], feature["lon"], layer.resolution)
            cells.add(h3_index)
            db.add(
                LayerFeature(
                    layer_id=layer.id,
                    osm_type=feature["osm_type"],
                    osm_id=feature["osm_id"],
                    name=(feature.get("name") or "")[:255] or None,
                    lat=feature["lat"],
                    lon=feature["lon"],
                    h3_index=h3_index,
                    tags=feature.get("tags"),
                )
            )

        layer.status = LayerStatus.COMPLETED
        layer.feature_count = len(result["features"])
        layer.ingestion_completed_at = datetime.utcnow()
        layer.extra_metadata = {
            "source": OSM_SOURCE,
            "license": OSM_LICENSE,
            "fetched_at": result["fetched_at"].isoformat(),
            "from_cache": result["from_cache"],
            "cell_count": len(cells),
            "h3_resolution": layer.resolution,
        }
        db.commit()

    except Exception as e:
        db.rollback()
        layer.status = LayerStatus.FAILED
        layer.error_message = str(e)[:1000]
        layer.ingestion_completed_at = datetime.utcnow()
        db.commit()
