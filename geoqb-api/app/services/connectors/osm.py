"""OpenStreetMap connector: today's Overpass fetch, as a Data Market source.

This is the first source connector. It wraps the existing Overpass fetch so the build
task no longer calls Overpass directly; behaviour for OSM layers is unchanged.
"""

from __future__ import annotations

from typing import Iterator, Optional

from sqlalchemy.orm import Session

from app.services import overpass
from app.services.connectors.base import Area, GeoFact, TimeWindow, register

# Provenance text, unchanged from the build task it moved out of.
OSM_SOURCE = "OpenStreetMap via Overpass API"
OSM_LICENSE = "Open Database License (ODbL), © OpenStreetMap contributors"
# Used when a layer is filled from the bundled offline snapshot (example stacks
# where Overpass is unreachable); see app/services/example_fixture.py.
BUNDLED_SOURCE = "GeoQB bundled sample (OpenStreetMap data for Erfurt)"


class OSMConnector:
    """Batch source: fetch the OSM objects matching the layer's tags, one GeoFact each."""

    source = "osm"

    def __init__(self) -> None:
        self._provenance: dict = {}

    def validate(self, query: dict) -> None:
        tags = query.get("tags")
        if not isinstance(tags, dict) or not tags:
            raise ValueError("an OSM layer needs a non-empty 'tags' mapping")

    def stream_geofacts(
        self,
        query: dict,
        area: Area,
        window: Optional[TimeWindow],
        db: Session,
    ) -> Iterator[GeoFact]:
        # overpass.fetch_osm_features is called through the module on purpose: the
        # tests replace that attribute with a fake, and the cache needs the session.
        # OSM facts are timeless, so the time window does not apply.
        result = overpass.fetch_osm_features(query["tags"], area.bbox, db)
        bundled = result.get("bundled", False)
        self._provenance = {
            "source": BUNDLED_SOURCE if bundled else OSM_SOURCE,
            "license": OSM_LICENSE,
            "fetched_at": result["fetched_at"],
            "from_cache": result["from_cache"],
            "bundled": bundled,
        }
        for feature in result["features"]:
            yield GeoFact(
                lat=feature["lat"],
                lon=feature["lon"],
                source_type=feature["osm_type"],
                source_id=feature["osm_id"],
                name=feature.get("name"),
                tags=feature.get("tags"),
            )

    def provenance(self) -> dict:
        return dict(self._provenance)


register("osm", OSMConnector)
