"""Small geospatial helpers shared by ingestion and queries."""

import math
from typing import List, Tuple

import h3

EARTH_RADIUS_M = 6_371_000.0
KM_PER_DEGREE_LAT = 111.32


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two points in meters."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = phi2 - phi1
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def bbox_from_center(lat: float, lon: float, radius_km: float) -> List[float]:
    """Bounding box [lat_min, lon_min, lat_max, lon_max] around a center point."""
    dlat = radius_km / KM_PER_DEGREE_LAT
    dlon = radius_km / (KM_PER_DEGREE_LAT * max(math.cos(math.radians(lat)), 0.01))
    return [
        round(lat - dlat, 6),
        round(lon - dlon, 6),
        round(lat + dlat, 6),
        round(lon + dlon, 6),
    ]


def bbox_span_km(bbox: List[float]) -> Tuple[float, float]:
    """Height and width of a bounding box in kilometers."""
    lat_min, lon_min, lat_max, lon_max = bbox
    mid_lat = (lat_min + lat_max) / 2
    height = (lat_max - lat_min) * KM_PER_DEGREE_LAT
    width = (lon_max - lon_min) * KM_PER_DEGREE_LAT * math.cos(math.radians(mid_lat))
    return height, width


def cell_of(lat: float, lon: float, resolution: int) -> str:
    """H3 cell that contains a point."""
    return h3.latlng_to_cell(lat, lon, resolution)


def cell_center(cell: str) -> Tuple[float, float]:
    """Center of an H3 cell as (lat, lon)."""
    lat, lon = h3.cell_to_latlng(cell)
    return lat, lon


def cells_within(cell: str, distance_m: float) -> List[str]:
    """All cells whose area can contain a point within distance_m of the given cell."""
    resolution = h3.get_resolution(cell)
    edge_m = h3.average_hexagon_edge_length(resolution, unit="m")
    # Neighboring cell centers are about edge * sqrt(3) apart; add one ring as margin.
    rings = int(math.ceil(distance_m / (edge_m * math.sqrt(3)))) + 1
    return list(h3.grid_disk(cell, rings))


def cell_area_km2(resolution: int) -> float:
    """Average area of one H3 cell in square kilometers."""
    return h3.average_hexagon_area(resolution, unit="km^2")
