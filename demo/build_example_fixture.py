"""Build the offline fixture for the "learning-places-erfurt" example stack.

The example's layers are normally built from OpenStreetMap through the Overpass
API. Where Overpass cannot be reached (an offline demo, a locked-down network, a
rate-limited public server), the build would leave every layer empty. This script
bundles a small, real snapshot of central-Erfurt places so the example still
fills its map. ``app.services.overpass.fetch_osm_features`` falls back to the
snapshot only for the exact (tags, bbox) of this example and only when the live
fetch errors or returns nothing, so no other layer and no production deployment
is affected.

Data provenance
---------------
Cafés, libraries and public-transport stops come from the pyGeoQB GraphStudio
export under ``workspace/sample1d`` (real OpenStreetMap data for Erfurt,
aggregated to H3 resolution-9 cells, so each point sits at a cell center rather
than on the exact object). Community spaces are not in that export, so a small
set of sample points is placed at real central cells; they are marked as sample
data, not as individual OSM objects. The connector reports the layer's source as
"GeoQB bundled sample" so the provenance stays honest.

Run (from the repository root, with the API virtualenv)::

    geoqb-api/.venv/bin/python demo/build_example_fixture.py

It writes ``geoqb-api/app/data/example_fixture.json``. Re-run it when the
example's area or layers change (``tests/test_example_offline_fixture.py`` fails
until the snapshot is rebuilt).
"""

from __future__ import annotations

import csv
import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE = REPO_ROOT / "workspace" / "sample1d"
OUT = REPO_ROOT / "geoqb-api" / "app" / "data" / "example_fixture.json"
EXAMPLE_ID = "learning-places-erfurt"

# Importing the API package needs its settings; supply throwaway values so the
# import works outside a running API. None of them reach the network.
os.environ.setdefault("SECRET_KEY", "build-fixture-not-a-real-secret")
os.environ.setdefault("DATABASE_URL", "sqlite:///./build-fixture.db")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("TIGERGRAPH_HOST", "localhost")
os.environ.setdefault("TIGERGRAPH_USERNAME", "unused")
os.environ.setdefault("TIGERGRAPH_PASSWORD", "unused")

sys.path.insert(0, str(REPO_ROOT / "geoqb-api"))

from app import examples  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.services import overpass  # noqa: E402
from app.services.geo import bbox_from_center  # noqa: E402

# Which OSM tag values (pyGeoQB "osmtag" node ids) feed each example layer, and
# the representative tag to store on each bundled feature.
TAG_SOURCES = {
    "cafes": {"cafe": ("amenity", "cafe")},
    "libraries": {"library": ("amenity", "library")},
    "public_transport": {
        "station": ("railway", "station"),
        "halt": ("railway", "halt"),
        "tram_stop": ("railway", "tram_stop"),
        "stop_position": ("public_transport", "stop_position"),
        "platform": ("public_transport", "platform"),
    },
    # Not in the export; sampled from real central cells below.
    "community_spaces": {},
}
COMMUNITY_SAMPLE_COUNT = 6


def load_cells(node_file: Path) -> dict:
    """h3 cell id -> (lat, lon) for every h3place node."""
    cells = {}
    with open(node_file, newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            if row.get("v_type") != "h3place":
                continue
            try:
                lat = float(row["Lat"] or row["lat"])
                lon = float(row["Lon"] or row["lon"])
            except (TypeError, ValueError):
                continue
            cells[row["Id"]] = (lat, lon)
    return cells


def load_tag_cells(edge_file: Path, cells: dict) -> dict:
    """osmtag value -> set of cell ids, from hasOSMTag edges."""
    tag_cells: dict = {}
    with open(edge_file, newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            if row.get("e_type") != "hasOSMTag":
                continue
            src, dst = row["Source"], row["Target"]
            sft, dtt = row.get("from_type"), row.get("to_type")
            if sft == "osmtag" and dtt == "h3place":
                tag, cell = src, dst
            elif dtt == "osmtag" and sft == "h3place":
                tag, cell = dst, src
            elif dst in cells and src not in cells:
                tag, cell = src, dst
            elif src in cells and dst not in cells:
                tag, cell = dst, src
            else:
                continue
            if cell in cells:
                tag_cells.setdefault(tag, set()).add(cell)
    return tag_cells


def in_bbox(lat: float, lon: float, bbox) -> bool:
    lat_min, lon_min, lat_max, lon_max = bbox
    return lat_min <= lat <= lat_max and lon_min <= lon <= lon_max


def feature(
    osm_id: str, key: str, value: str, lat: float, lon: float, name=None
) -> dict:
    """A bundled feature in the shape app.services.overpass.parse_elements yields."""
    return {
        "osm_type": "sample",  # not an individual OSM object; no osm.org link is made
        "osm_id": osm_id,
        "name": name,
        "lat": round(lat, 6),
        "lon": round(lon, 6),
        "tags": {key: value, **({"name": name} if name else {})},
    }


def main() -> None:
    settings = get_settings()
    example = examples.get(EXAMPLE_ID)
    if example is None:
        raise SystemExit(f"example {EXAMPLE_ID!r} not found")
    area = example["area"]
    # A layer's bbox is the workspace area plus the scoring buffer (layers.py).
    bbox = bbox_from_center(
        area["center_lat"],
        area["center_lon"],
        area["radius_km"] + settings.AREA_BUFFER_KM,
    )
    print(f"bbox = {bbox}")

    cells = load_cells(SAMPLE / "OSMLayers_Demo6a_9_OSM_tag_layer_node_list.csv")
    tag_cells = load_tag_cells(
        SAMPLE / "OSMLayers_Demo6a_9_OSM_tag_layer_edge_list.csv", cells
    )

    # Central cells (nearest the area center), for the community-spaces sample.
    clat, clon = area["center_lat"], area["center_lon"]
    central = sorted(
        (c for c, (la, lo) in cells.items() if in_bbox(la, lo, bbox)),
        key=lambda c: (cells[c][0] - clat) ** 2 + (cells[c][1] - clon) ** 2,
    )

    fixture = {
        "_about": (
            "Offline snapshot for the learning-places-erfurt example. Keyed by the "
            "Overpass cache key (sha256 of {tags, bbox}). Real OSM data (cafes, "
            "libraries, public transport) from workspace/sample1d, aggregated to H3 "
            "r9 cell centers; community spaces are sample points. Rebuild with "
            "demo/build_example_fixture.py."
        ),
        "example": EXAMPLE_ID,
        "layers": {},
    }

    for item in example["layers"]:
        cid = item["catalog_id"]
        entry = examples.catalog_entry(cid)
        tags = entry["tags"]
        key = overpass._cache_key(tags, bbox)
        feats = []
        seen = set()
        if cid == "community_spaces":
            for i, cell in enumerate(central[:COMMUNITY_SAMPLE_COUNT]):
                la, lo = cells[cell]
                feats.append(
                    feature(
                        f"sample/community_centre/{cell}",
                        "amenity",
                        "community_centre",
                        la,
                        lo,
                        name="Community space (sample)",
                    )
                )
        else:
            for osmtag, (k, v) in TAG_SOURCES[cid].items():
                for cell in sorted(tag_cells.get(osmtag, ())):
                    if cell in seen:
                        continue
                    la, lo = cells[cell]
                    if not in_bbox(la, lo, bbox):
                        continue
                    seen.add(cell)
                    feats.append(feature(f"sample/{osmtag}/{cell}", k, v, la, lo))
        fixture["layers"][key] = {
            "catalog_id": cid,
            "tags": tags,
            "feature_count": len(feats),
            "features": feats,
        }
        print(f"  {cid:18s} key={key[:12]}… features={len(feats)}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(fixture, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
