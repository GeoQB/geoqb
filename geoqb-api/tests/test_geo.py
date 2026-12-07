"""Tests for the geometry helpers behind every distance query."""

import math

import h3
import pytest

from app.services.geo import EARTH_RADIUS_M, cell_of, cells_within, haversine_m


def destination(lat: float, lon: float, bearing_deg: float, distance_m: float):
    """The point at a distance and bearing from a start point, on a sphere."""
    phi, lam = math.radians(lat), math.radians(lon)
    theta, delta = math.radians(bearing_deg), distance_m / EARTH_RADIUS_M
    phi2 = math.asin(
        math.sin(phi) * math.cos(delta)
        + math.cos(phi) * math.sin(delta) * math.cos(theta)
    )
    lam2 = lam + math.atan2(
        math.sin(theta) * math.sin(delta) * math.cos(phi),
        math.cos(delta) - math.sin(phi) * math.sin(phi2),
    )
    return math.degrees(phi2), math.degrees(lam2)


def points_in_cell(cell: str):
    """The cell's center and a point close to each of its corners."""
    center = h3.cell_to_latlng(cell)
    yield center
    for corner in h3.cell_to_boundary(cell):
        yield (
            center[0] + 0.95 * (corner[0] - center[0]),
            center[1] + 0.95 * (corner[1] - center[1]),
        )


@pytest.mark.parametrize(
    "place, resolution, distance_m",
    [
        ((53.5511, 9.9937), 9, 10_000),  # Hamburg, the longest reach
        ((50.9787, 11.0328), 9, 10_000),  # Erfurt
        ((59.9139, 10.7522), 9, 5_000),  # Oslo, smaller cells; huff's default
        ((59.9139, 10.7522), 10, 1_000),  # Oslo, the default reach
    ],
)
def test_cells_within_cover_the_whole_distance(place, resolution, distance_m):
    cell = cell_of(*place, resolution)
    covered = set(cells_within(cell, distance_m))
    for lat, lon in points_in_cell(cell):
        for bearing in range(0, 360, 2):
            target = destination(lat, lon, bearing, distance_m * 0.999)
            assert haversine_m(lat, lon, *target) < distance_m
            assert cell_of(*target, resolution) in covered, (lat, lon, bearing)
