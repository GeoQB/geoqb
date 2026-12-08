"""ER1 connector: a context's memory items from onboarding.guide (aims-core).

GeoQB reads the memory items of an ER1 **context** and turns the geo-located ones
into facts, each keeping a link back to its ER1 item (``source_ref``). This realises
the Markt-Erkundung spec's personal-fact path.

Transport (the real aims-core API, confirmed from its OpenAPI):
``GET {base}/memory/{ctx_id}?limit=&offset=&range=`` — paged with ``limit``/``offset``,
the response carrying ``next_offset`` (null on the last page), a ``range`` window
(e.g. ``week``/``month``), and Bearer auth. ``base`` is always the ``ER1_API_URL``
setting, never the layer's ``source_config`` (the key rides along as a Bearer header,
so a per-layer URL would leak it); the key is ``ER1_API_KEY``.

The memory-item fields are read by key with aliases. Confirmed against a live context,
aims-core items carry ``location_lat``/``location_lon`` (``0, 0`` when unset),
``created_at``, ``description``/``transcript`` and a ``tags`` list, and no relevance
score — so most memories are non-geo, and their geo-relevance comes from the extraction
layer, not this connector. An item without a usable coordinate, or one outside the
layer's area, is skipped and counted in the provenance.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Iterator, Optional
from urllib.parse import quote

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.services.connectors.base import Area, GeoFact, TimeWindow, register

ER1_SOURCE = "ER1 (onboarding.guide)"

# A context id is interpolated into the request path, so it must not carry path or
# query syntax ('/', '?', '%', ...). Validated at create time and before each fetch.
_CTX_ID = re.compile(r"[A-Za-z0-9._-]{1,128}")


class ER1Error(Exception):
    """Raised when the ER1 service cannot answer a request."""


def _first(data: dict, keys):
    """The first present value among ``keys``; None and empty/blank strings are skipped
    (so an empty higher-priority alias does not shadow a real lower one)."""
    if not isinstance(data, dict):
        return None
    for key in keys:
        value = data.get(key)
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        return value
    return None


def _coordinate(item: dict):
    """A ``(lat, lon)`` from a memory item, or None.

    Accepts aims-core's flat ``location_lat``/``location_lon`` (and ``lat``/``lon``
    aliases), a nested ``location``/``geo`` object, or a GeoJSON ``[lon, lat]`` pair.
    aims-core stores ``(0, 0)`` for a memory with no location, which is treated as unset.
    """
    lat = _first(item, ("location_lat", "lat", "latitude"))
    lon = _first(item, ("location_lon", "lon", "lng", "longitude"))
    if lat is None or lon is None:
        location = _first(
            item, ("location", "geo", "coordinates", "coordinate", "position")
        )
        if isinstance(location, dict):
            lat = _first(location, ("lat", "latitude"))
            lon = _first(location, ("lon", "lng", "longitude"))
        elif isinstance(location, (list, tuple)) and len(location) == 2:
            lon, lat = location  # GeoJSON order is [lon, lat]
    if lat is None or lon is None:
        return None
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return None
    if lat == 0.0 and lon == 0.0:  # aims-core's "no location"
        return None
    return lat, lon


def _parse_time(value) -> Optional[datetime]:
    """An ISO-8601 string to a naive UTC datetime (as the API stores times)."""
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _adapt(item: dict) -> Optional[GeoFact]:
    """Map one memory item to a GeoFact, or None when it has no coordinate."""
    coordinate = _coordinate(item)
    if coordinate is None:
        return None
    lat, lon = coordinate

    item_id = _first(item, ("id", "memory_id", "doc_id", "uuid"))
    relevance = _first(item, ("relevance", "score", "relevance_score"))
    try:
        value = float(relevance) if relevance is not None else 1.0
    except (TypeError, ValueError):
        value = 1.0
    # For ER1, value IS the relevance, where 0 means "not relevant" — keep it (unlike
    # OSM's value_tag where a missing size defaults to 1). Only clamp negatives.
    if value < 0:
        value = 0.0

    title = _first(item, ("title", "name", "summary", "headline"))
    if not title:
        text = _first(item, ("text", "content", "description", "transcript"))
        title = str(text)[:120] if text else None

    url = _first(item, ("url", "link", "permalink"))
    observed_at = _parse_time(
        _first(item, ("observed_at", "timestamp", "created_at", "date", "time"))
    )
    attributes = _first(item, ("attributes", "metadata", "tags"))
    if isinstance(attributes, dict):
        tags = attributes
    elif isinstance(attributes, list):
        tags = {"tags": attributes}  # aims-core returns tags as a list of strings
    else:
        tags = None

    source_id = str(item_id) if item_id is not None else f"{lat:.6f},{lon:.6f}"
    source_ref = str(url) if url else (str(item_id) if item_id is not None else None)
    return GeoFact(
        lat=lat,
        lon=lon,
        source_type="er1",
        source_id=source_id,
        name=(str(title)[:255] if title else None),
        tags=tags,
        value=value,
        observed_at=observed_at,
        source_ref=source_ref,
    )


def _items_and_next(payload):
    """The item list and the next offset from a memory-list response."""
    if isinstance(payload, list):
        return payload, None
    if isinstance(payload, dict):
        items = _first(payload, ("items", "memories", "results", "data", "entries"))
        if not isinstance(items, list):
            items = []
        return items, _first(payload, ("next_offset", "nextOffset"))
    return [], None


def _in_area(lat: float, lon: float, bbox) -> bool:
    """Whether a point is inside [lat_min, lon_min, lat_max, lon_max]."""
    if not bbox or len(bbox) != 4:
        return True
    return bbox[0] <= lat <= bbox[2] and bbox[1] <= lon <= bbox[3]


class ER1Connector:
    """Streams a context's geo-located memory items as GeoFacts."""

    source = "er1"

    def __init__(self) -> None:
        self._provenance: dict = {}

    def validate(self, query: dict) -> None:
        ctx_id = query.get("ctx_id") if isinstance(query, dict) else None
        if not ctx_id or not isinstance(ctx_id, str) or not _CTX_ID.fullmatch(ctx_id):
            raise ValueError(
                "an ER1 layer needs a 'ctx_id' in source_config "
                "(letters, digits, '.', '_' or '-', up to 128 characters)"
            )

    def stream_geofacts(
        self,
        query: dict,
        area: Area,
        window: Optional[TimeWindow],
        db: Session,
    ) -> Iterator[GeoFact]:
        settings = get_settings()
        # Validate here too: re-ingest builds a layer without going through create.
        self.validate(query)
        ctx_id = query["ctx_id"]
        time_range = query.get("range", "week")
        # The base URL is a server setting, never from the layer's source_config: the
        # API key is attached as a Bearer header, so a per-layer URL would let any user
        # send the shared key to a host they control. Dev points ER1_API_URL at a local
        # instance (e.g. http://localhost:8081). ctx_id is encoded as one path segment.
        base = str(settings.ER1_API_URL).rstrip("/")
        path = f"{base}/memory/{quote(ctx_id, safe='')}"
        limit = min(int(query.get("limit") or settings.ER1_PAGE_SIZE), 1000)
        max_items = settings.ER1_MAX_ITEMS
        max_pages = settings.ER1_MAX_PAGES

        headers = {}
        if settings.ER1_API_KEY:
            headers["Authorization"] = f"Bearer {settings.ER1_API_KEY}"

        seen = kept = skipped = duplicates = pages = 0
        seen_ids: set = set()
        truncated = False
        fetched_at: Optional[datetime] = None
        offset = 0
        with httpx.Client(
            timeout=httpx.Timeout(settings.ER1_TIMEOUT_SECONDS)
        ) as client:
            while True:
                try:
                    response = client.get(
                        path,
                        params={"limit": limit, "offset": offset, "range": time_range},
                        headers=headers,
                    )
                except httpx.HTTPError as exc:
                    raise ER1Error(f"ER1 request failed: {type(exc).__name__}") from exc

                if response.status_code in (401, 403):
                    raise ER1Error("ER1 rejected the request; check ER1_API_KEY")
                if response.status_code != 200:
                    raise ER1Error(f"ER1 returned status {response.status_code}")
                try:
                    payload = response.json()
                except ValueError as exc:
                    raise ER1Error("ER1 returned a non-JSON response") from exc

                if fetched_at is None:
                    fetched_at = datetime.utcnow()
                pages += 1
                items, next_offset = _items_and_next(payload)
                stop = False
                for item in items:
                    seen += 1
                    fact = _adapt(item)
                    if fact is None or not _in_area(fact.lat, fact.lon, area.bbox):
                        skipped += 1
                        continue
                    if fact.source_id in seen_ids:  # the same item across pages
                        duplicates += 1
                        continue
                    seen_ids.add(fact.source_id)
                    kept += 1
                    yield fact
                    if kept >= max_items:
                        stop = truncated = True
                        break
                if stop or not next_offset:
                    break
                # Only follow a strictly larger offset, and never past max_pages: this
                # guarantees termination even if the server keeps pointing at the same
                # page or every item on a page is skipped.
                try:
                    nxt = int(next_offset)
                except (TypeError, ValueError):
                    break
                if nxt <= offset:
                    break
                if pages >= max_pages:
                    truncated = True
                    break
                offset = nxt

        self._provenance = {
            "source": ER1_SOURCE,
            "license": None,
            "fetched_at": fetched_at or datetime.utcnow(),
            "from_cache": False,
            "context": ctx_id,
            "items_seen": seen,
            "items_kept": kept,
            "items_skipped": skipped,
            "duplicates": duplicates,
            "pages": pages,
            "truncated": truncated,
        }

    def provenance(self) -> dict:
        return dict(self._provenance)


register("er1", ER1Connector)
