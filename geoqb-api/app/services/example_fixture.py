"""Bundled offline data for example stacks.

The example stacks (``app/examples.py``) build their layers from OpenStreetMap
through the Overpass API. Where Overpass cannot be reached — an offline demo, a
locked-down network, a rate-limited public server — the build would leave every
layer empty. This module serves a small bundled snapshot of the example's places
instead, so the map still fills.

The snapshot (``app/data/example_fixture.json``) is keyed by the Overpass cache
key (``overpass._cache_key``: a hash of the layer's exact tags and bounding box).
A lookup can therefore only match a layer whose tags and area are exactly an
example's; every other layer misses and fetches live as usual. Rebuild the
snapshot with ``demo/build_example_fixture.py``.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import List, Optional

_FIXTURE_PATH = Path(__file__).resolve().parent.parent / "data" / "example_fixture.json"


@lru_cache(maxsize=1)
def _layers() -> dict:
    """The snapshot's layers, keyed by cache key; empty if the file is missing."""
    try:
        data = json.loads(_FIXTURE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    layers = data.get("layers")
    return layers if isinstance(layers, dict) else {}


def features_for(cache_key: str) -> Optional[List[dict]]:
    """
    Bundled OSM-shaped features for an Overpass cache key, or None if not bundled.

    Returns fresh copies (features and their tags), so neither a caller nor the
    Overpass cache can mutate the shared snapshot.
    """
    entry = _layers().get(cache_key)
    if not entry:
        return None
    features = entry.get("features") or []
    return [{**f, "tags": dict(f.get("tags") or {})} for f in features]
