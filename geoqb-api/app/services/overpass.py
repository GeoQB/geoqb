"""Fetch OpenStreetMap objects from an Overpass API endpoint."""

import hashlib
import json
import re
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import OverpassCache
from app.services import example_fixture

settings = get_settings()

# Tags end up inside an Overpass QL string, so only a conservative character set is
# allowed. A value is "*" (any value) or plain values separated by "|", e.g.
# {"amenity": "school|kindergarten"}; a "*" inside a value would match literally.
_KEY_PATTERN = re.compile(r"[A-Za-z0-9_:\-]{1,64}")
_PLAIN_VALUE = r"[A-Za-z0-9_:\-]+"
_VALUE_PATTERN = re.compile(rf"\*|{_PLAIN_VALUE}(\|{_PLAIN_VALUE})*")
_MAX_VALUE_LENGTH = 255


# One Overpass request at a time per process: public servers ban clients that
# query in parallel. Held by fetch_osm_features from the cache check to the
# cache write, so that two requests for the same answer do not both ask.
_request_lock = threading.Lock()


class OverpassError(Exception):
    """Raised when the Overpass service cannot answer a request."""


def validate_tags(tags: Dict[str, str]) -> None:
    """Reject tag keys or values that are not plain OSM identifiers."""
    for key, value in tags.items():
        if not _KEY_PATTERN.fullmatch(key):
            raise ValueError(f"Invalid OSM tag key: {key!r}")
        if len(value) > _MAX_VALUE_LENGTH or not _VALUE_PATTERN.fullmatch(value):
            raise ValueError(f"Invalid OSM tag value for {key!r}: {value!r}")


def build_query(tags: Dict[str, str], bbox: List[float]) -> str:
    """
    Build an Overpass QL query for all objects that match any of the tags.

    Args:
        tags: OSM tags. "*" matches any value, "a|b" matches either value.
        bbox: [lat_min, lon_min, lat_max, lon_max]
    """
    validate_tags(tags)
    area = ",".join(str(float(v)) for v in bbox)
    statements = []
    for key, value in sorted(tags.items()):
        if value == "*":
            selector = f'["{key}"]'
        elif "|" in value:
            selector = f'["{key}"~"^({value})$"]'
        else:
            selector = f'["{key}"="{value}"]'
        statements.append(f"  nwr{selector}({area});")
    body = "\n".join(statements)
    timeout = settings.OVERPASS_TIMEOUT_SECONDS
    return f"[out:json][timeout:{timeout}];\n(\n{body}\n);\nout center tags;"


def parse_elements(elements: List[dict]) -> List[dict]:
    """Reduce Overpass elements to the fields GeoQB stores."""
    features = []
    for element in elements:
        # Nodes carry their position directly, ways and relations a computed center.
        position = element if "lat" in element else element.get("center")
        if not position or "lat" not in position or "lon" not in position:
            continue
        tags = element.get("tags") or {}
        features.append(
            {
                "osm_type": element.get("type", "node"),
                "osm_id": str(element.get("id")),
                "name": (tags.get("name") or None),
                "lat": float(position["lat"]),
                "lon": float(position["lon"]),
                "tags": tags,
            }
        )
    return features


def _server_error(text: str) -> str:
    """Pull the message out of the HTML error page Overpass sends."""
    match = re.search(r"Error</strong>:\s*(.*?)\s*</p>", text, re.DOTALL)
    return match.group(1)[:200] if match else "unreadable answer"


def _request(query: str) -> List[dict]:
    """
    Send a query to the configured Overpass servers, one after the other.

    Public servers are overloaded or down from time to time, so a failure moves
    on to the next one, and the whole list is tried again after a pause.
    Raises OverpassError when none of them answers. The caller holds
    _request_lock.
    """
    timeout = httpx.Timeout(settings.OVERPASS_TIMEOUT_SECONDS + 10, connect=10)
    problems: List[str] = []

    for attempt in range(settings.OVERPASS_ATTEMPTS):
        if attempt > 0:
            time.sleep(settings.OVERPASS_RETRY_WAIT_SECONDS)
        problems = []
        for url in settings.OVERPASS_URLS:
            elements, problem = _ask(url, query, timeout)
            if problem is None:
                return elements
            problems.append(problem)

    raise OverpassError(
        "No Overpass server could answer the request. " + "; ".join(problems)
    )


def _ask(url: str, query: str, timeout: httpx.Timeout):
    """Query one server. Returns (elements, None) or (None, what went wrong)."""
    host = url.split("/")[2]
    try:
        response = httpx.post(url, data={"data": query}, timeout=timeout)
    except httpx.HTTPError as exc:
        return None, f"{host}: {type(exc).__name__}"

    if response.status_code == 429:
        return None, f"{host}: rate limited"
    if response.status_code != 200:
        return None, f"{host}: status {response.status_code}"

    try:
        payload = response.json()
    except ValueError:
        # Overpass reports errors as an HTML page with status 200
        return None, f"{host}: {_server_error(response.text)}"

    # A timeout or memory limit inside Overpass yields a partial answer
    remark = payload.get("remark")
    if remark:
        return None, f"{host}: {str(remark)[:200]}"

    return payload.get("elements", []), None


def _cache_key(tags: Dict[str, str], bbox: List[float]) -> str:
    payload = json.dumps({"tags": tags, "bbox": bbox}, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _cached_answer(db: Session, key: str) -> Optional[dict]:
    """The cached answer for a key, if there is one younger than the cache TTL."""
    # Read the row from the database, not from the session: another request
    # may have stored a newer answer since this session last saw it.
    cached = (
        db.query(OverpassCache)
        .filter(OverpassCache.cache_key == key)
        .populate_existing()
        .first()
    )
    max_age = timedelta(hours=settings.OVERPASS_CACHE_TTL_HOURS)
    if cached and datetime.utcnow() - cached.fetched_at < max_age:
        return {
            "features": cached.features,
            "fetched_at": cached.fetched_at,
            "from_cache": True,
        }
    return None


def fetch_osm_features(tags: Dict[str, str], bbox: List[float], db: Session) -> dict:
    """
    Return the OSM objects matching the tags inside the bounding box.

    Answers are cached per tag set and area, because the public Overpass service
    is shared and rate limited.

    Returns:
        {"features": [...], "fetched_at": datetime, "from_cache": bool}
    """
    key = _cache_key(tags, bbox)
    answer = _cached_answer(db, key)
    if answer is not None:
        return answer

    with _request_lock:
        # A build or preview of the same tags and area may have stored the
        # answer while this request waited for the lock.
        answer = _cached_answer(db, key)
        if answer is not None:
            return answer

        # Live Overpass is the source of truth. Only where it cannot deliver —
        # it errors (unreachable, rate limited) or answers with nothing — does an
        # example stack fall back to its bundled snapshot, so its map still fills
        # offline. The snapshot is keyed by this exact cache key, so only a
        # snapshotted example layer can match; every other layer behaves as before
        # (an error propagates and fails the build; an empty answer is cached).
        try:
            elements = _request(build_query(tags, bbox))
        except OverpassError:
            fallback = example_fixture.features_for(key)
            if fallback is None:
                raise
            return _bundled_answer(fallback)

        features = parse_elements(elements)
        if not features:
            fallback = example_fixture.features_for(key)
            if fallback is not None:
                return _bundled_answer(fallback)

        fetched_at = datetime.utcnow()
        # Insert the answer, or replace an expired one
        db.merge(OverpassCache(cache_key=key, fetched_at=fetched_at, features=features))
        db.commit()

    return {
        "features": features,
        "fetched_at": fetched_at,
        "from_cache": False,
        "bundled": False,
    }


def _bundled_answer(features: List[dict]) -> dict:
    """A fetch result served from the bundled example snapshot (not cached, so a
    deployment that can reach Overpass picks up live data on the next build)."""
    return {
        "features": features,
        "fetched_at": datetime.utcnow(),
        "from_cache": False,
        "bundled": True,
    }
