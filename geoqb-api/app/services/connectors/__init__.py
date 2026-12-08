"""Data Market source connectors.

Importing this package registers the built-in connectors (so ``get_connector("osm")``
works without the caller importing each connector module).
"""

from app.services.connectors import er1 as _er1  # noqa: F401  (registers "er1")
from app.services.connectors import osm as _osm  # noqa: F401  (registers "osm")
from app.services.connectors.base import (
    Area,
    GeoFact,
    SourceConnector,
    TimeWindow,
    get_connector,
    known_sources,
    register,
)

__all__ = [
    "Area",
    "GeoFact",
    "SourceConnector",
    "TimeWindow",
    "get_connector",
    "known_sources",
    "register",
]
