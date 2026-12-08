"""The Data Market: a common GeoFact and the source connectors that yield it.

A connector turns one source (OpenStreetMap today) into a stream of GeoFacts; the
build task maps each GeoFact to a LayerFeature. Adding a source is adding a connector,
not changing the build. Streaming is the native shape; a batch source (OSM) is a finite
stream. See docs/specs/data-market-connectors.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Dict, Iterator, List, Optional, Protocol, runtime_checkable

from sqlalchemy.orm import Session


@dataclass
class GeoFact:
    """One fact from a source, in the shape the build needs. Source-neutral.

    ``source_type``/``source_id`` are the fact's identity in its source; they map to
    ``LayerFeature.osm_type``/``osm_id`` (node/way/relation + id for OSM, the source
    name + item id otherwise). ``value`` is the feature's size/attractiveness: OSM
    leaves it at the default and the build reads the layer's ``value_tag`` from the
    tags, so OSM layers are unchanged. ``source_ref`` (a link back to the real context)
    is carried for future connectors; persisting it needs the column proposed in the
    Markt-Erkundung spec.
    """

    lat: float
    lon: float
    source_type: str
    source_id: str
    name: Optional[str] = None
    tags: Optional[dict] = None
    value: float = 1.0
    observed_at: Optional[datetime] = None
    entity_id: Optional[str] = None
    source_ref: Optional[str] = None


@dataclass
class Area:
    """The area a layer covers: the bounding box (with GeoQB's margin) and resolution."""

    bbox: List[float]  # [lat_min, lon_min, lat_max, lon_max]
    resolution: int  # H3 resolution


@dataclass
class TimeWindow:
    """An optional time window a connector may honour. OSM is timeless and ignores it."""

    at: datetime
    window_s: int = 0
    include_timeless: bool = True


@runtime_checkable
class SourceConnector(Protocol):
    """Yields GeoFacts for a layer.

    ``stream_geofacts`` returns an iterator: OSM yields a finite batch and completes,
    a streaming source yields as messages arrive. ``db`` is passed through because a
    connector may read or write the database (the OSM connector uses the Overpass
    cache); connectors that do not need it ignore it.
    """

    source: str

    def validate(self, query: dict) -> None:
        """Reject a bad layer query early. Raises ValueError on a bad config."""
        ...

    def stream_geofacts(
        self,
        query: dict,
        area: Area,
        window: Optional[TimeWindow],
        db: Session,
    ) -> Iterator[GeoFact]:
        """Yield the facts for this query and area, as they arrive."""
        ...

    def provenance(self) -> dict:
        """Describe the last stream: source, license, fetch time, counts."""
        ...


# source -> factory. A factory (not a shared instance) so that each build gets a fresh
# connector: provenance is per-build state, and concurrent builds must not share it.
_REGISTRY: Dict[str, Callable[[], SourceConnector]] = {}


def register(source: str, factory: Callable[[], SourceConnector]) -> None:
    """Register a connector factory under its source name."""
    _REGISTRY[source] = factory


def get_connector(source: str) -> SourceConnector:
    """A fresh connector for the source. Raises ValueError for an unknown source."""
    try:
        factory = _REGISTRY[source]
    except KeyError:
        raise ValueError(f"No connector for source {source!r}") from None
    return factory()


def known_sources() -> List[str]:
    """The registered source names, sorted."""
    return sorted(_REGISTRY)
