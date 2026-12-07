"""
Supply-and-demand models over two layers.

Two-step floating catchment area (2SFCA, Luo & Wang 2003) relates the capacity of
facilities to the population that can reach them. The Huff model (Huff 1963)
estimates which facility people choose when several compete.

Both need a demand layer: features whose value is a number of people (or any
other measure of demand). Demand is aggregated to H3 cells and treated as
sitting at the cell centers. Distances are straight lines.
"""

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional

from app.services import potential
from app.services.geo import cell_center, cell_of, haversine_m

# Below this distance a facility is treated as "right here"; avoids division by
# zero in the Huff model and absurd probabilities for a facility next door.
MIN_DISTANCE_M = 100.0


@dataclass
class DemandCell:
    h3_index: str
    lat: float
    lon: float
    demand: float


def aggregate_demand(index, resolution: int) -> List[DemandCell]:
    """Sum the values of a layer's features per H3 cell."""
    totals: Dict[str, float] = {}
    for features in index.by_cell.values():
        for feature in features:
            cell = cell_of(feature.lat, feature.lon, resolution)
            totals[cell] = totals.get(cell, 0.0) + float(feature.value or 0.0)
    cells = []
    for cell, demand in sorted(totals.items()):
        if demand > 0:
            lat, lon = cell_center(cell)
            cells.append(DemandCell(cell, lat, lon, demand))
    return cells


def decay_function(kind: str, catchment_m: float) -> Callable[[float], float]:
    """Weight of a distance inside the catchment: "step" or "gaussian"."""
    if kind == "step":
        return lambda distance: 1.0 if distance <= catchment_m else 0.0
    return lambda distance: potential.decay(distance, catchment_m)


def _site(feature) -> dict:
    return {
        "name": feature.name,
        "lat": feature.lat,
        "lon": feature.lon,
        "osm_url": (
            f"https://www.openstreetmap.org/{feature.osm_type}/{feature.osm_id}"
            if feature.osm_type != "upload"
            else None
        ),
    }


# ---------------------------------------------------------------------------
# Two-step floating catchment area
# ---------------------------------------------------------------------------


def two_step_fca(
    supply_index,
    demand_cells: List[DemandCell],
    catchment_m: float,
    decay: str,
    limit: int,
) -> dict:
    """
    Accessibility of supply relative to demand.

    Step 1: for every facility, divide its capacity by the demand within its
    catchment. Step 2: for every demand cell, add up these ratios over the
    facilities within reach. The result is capacity per unit of demand, e.g.
    doctors per resident; a cell with no facility in reach gets 0.
    """
    weight = decay_function(decay, catchment_m)

    # Step 1: supply-to-demand ratio of each facility
    reach: Dict[int, List] = {}  # facility id -> [(demand cell position, weight)]
    facilities = {}
    for position, cell in enumerate(demand_cells):
        for distance, feature in supply_index.nearby(cell.lat, cell.lon, catchment_m):
            w = weight(distance)
            if w > 0:
                facilities[feature.id] = feature
                reach.setdefault(feature.id, []).append((position, w))

    all_features = [f for features in supply_index.by_cell.values() for f in features]
    ratios: Dict[int, float] = {}
    sites = []
    for feature in all_features:
        served = reach.get(feature.id, [])
        demand_in_catchment = sum(demand_cells[p].demand * w for p, w in served)
        capacity = float(feature.value or 0.0)
        ratio = capacity / demand_in_catchment if demand_in_catchment > 0 else None
        if ratio is not None:
            ratios[feature.id] = ratio
        sites.append(
            {
                **_site(feature),
                "capacity": capacity,
                "demand_in_catchment": round(demand_in_catchment, 1),
                "capacity_per_demand": round(ratio, 6) if ratio is not None else None,
            }
        )

    # Step 2: accessibility of each demand cell
    access = [0.0] * len(demand_cells)
    for feature_id, served in reach.items():
        ratio = ratios.get(feature_id)
        if ratio is None:
            continue
        for position, w in served:
            access[position] += ratio * w

    total_demand = sum(cell.demand for cell in demand_cells)
    total_capacity = sum(float(f.value or 0.0) for f in all_features)
    without_access = sum(cell.demand for cell, a in zip(demand_cells, access) if a == 0)
    weighted_mean = (
        sum(cell.demand * a for cell, a in zip(demand_cells, access)) / total_demand
        if total_demand > 0
        else None
    )

    def cell_row(position: int) -> dict:
        cell = demand_cells[position]
        return {
            "h3_index": cell.h3_index,
            "lat": round(cell.lat, 6),
            "lon": round(cell.lon, 6),
            "demand": round(cell.demand, 1),
            "accessibility": round(access[position], 6),
        }

    order = range(len(demand_cells))
    # Underserved: lowest accessibility first, larger demand first among equals
    underserved = sorted(order, key=lambda p: (access[p], -demand_cells[p].demand))
    best = sorted(order, key=lambda p: -access[p])

    # Facilities under the most pressure: least capacity per unit of demand
    loaded = sorted(
        (s for s in sites if s["capacity_per_demand"] is not None),
        key=lambda s: s["capacity_per_demand"],
    )

    return {
        "summary": {
            "facilities": len(all_features),
            "total_capacity": round(total_capacity, 1),
            "demand_cells": len(demand_cells),
            "total_demand": round(total_demand, 1),
            "capacity_per_demand_overall": (
                round(total_capacity / total_demand, 6) if total_demand > 0 else None
            ),
            "mean_accessibility": (
                round(weighted_mean, 6) if weighted_mean is not None else None
            ),
            "share_of_demand_without_access": (
                round(without_access / total_demand, 4) if total_demand > 0 else None
            ),
        },
        "underserved_cells": [cell_row(p) for p in underserved[:limit]],
        "best_served_cells": [cell_row(p) for p in best[:limit]],
        "facilities_under_most_pressure": loaded[:limit],
        "facilities_without_demand_in_reach": sum(
            1 for s in sites if s["capacity_per_demand"] is None
        ),
    }


# ---------------------------------------------------------------------------
# Huff model
# ---------------------------------------------------------------------------


def _huff_utility(attractiveness: float, distance_m: float, alpha: float, beta: float):
    distance = max(distance_m, MIN_DISTANCE_M)
    return (max(attractiveness, 0.0) ** alpha) / (distance**beta)


def _choices(
    store_index,
    lat: float,
    lon: float,
    alpha: float,
    beta: float,
    max_distance_m: float,
    candidate: Optional[dict],
) -> Dict:
    """Probability of choosing each store from one point. Keys are feature ids."""
    utilities = {}
    for distance, feature in store_index.nearby(lat, lon, max_distance_m):
        utilities[feature.id] = _huff_utility(
            float(feature.value or 0.0), distance, alpha, beta
        )
    if candidate is not None:
        distance = haversine_m(lat, lon, candidate["lat"], candidate["lon"])
        if distance <= max_distance_m:
            utilities["candidate"] = _huff_utility(
                candidate["attractiveness"], distance, alpha, beta
            )
    total = sum(utilities.values())
    if total <= 0:
        return {}
    return {key: utility / total for key, utility in utilities.items()}


def _market(
    store_index,
    demand_cells: List[DemandCell],
    alpha: float,
    beta: float,
    max_distance_m: float,
    candidate: Optional[dict],
):
    """Expected demand per store, and the demand no store can reach."""
    expected: Dict = {}
    unserved = 0.0
    for cell in demand_cells:
        shares = _choices(
            store_index, cell.lat, cell.lon, alpha, beta, max_distance_m, candidate
        )
        if not shares:
            unserved += cell.demand
            continue
        for key, probability in shares.items():
            expected[key] = expected.get(key, 0.0) + cell.demand * probability
    return expected, unserved


def huff(
    store_index,
    demand_cells: List[DemandCell],
    alpha: float,
    beta: float,
    max_distance_m: float,
    limit: int,
    candidate: Optional[dict] = None,
    locations: Optional[List[dict]] = None,
) -> dict:
    """
    Expected market shares of competing facilities.

    A person at a place chooses store j with probability
    A_j^alpha / d_j^beta, divided by the sum of that over all stores in reach.
    A_j is the attractiveness (the feature value), d_j the distance. Summing
    over all demand gives the expected demand of each store.

    With a candidate, the model is run with and without it to show what the
    new site would capture and from whom.
    """
    features = {f.id: f for features in store_index.by_cell.values() for f in features}
    total_demand = sum(cell.demand for cell in demand_cells)

    baseline, unserved = _market(
        store_index, demand_cells, alpha, beta, max_distance_m, None
    )
    served = total_demand - unserved

    def store_row(feature_id, expected: float, total: float) -> dict:
        feature = features[feature_id]
        return {
            **_site(feature),
            "attractiveness": float(feature.value or 0.0),
            "expected_demand": round(expected, 1),
            "market_share": round(expected / total, 4) if total > 0 else None,
        }

    ranked = sorted(baseline.items(), key=lambda item: -item[1])
    result = {
        "summary": {
            "stores": len(features),
            "demand_cells": len(demand_cells),
            "total_demand": round(total_demand, 1),
            "demand_without_store_in_reach": round(unserved, 1),
        },
        "stores": [store_row(fid, exp, served) for fid, exp in ranked[:limit]],
    }

    if candidate is not None:
        scenario, unserved_after = _market(
            store_index, demand_cells, alpha, beta, max_distance_m, candidate
        )
        served_after = total_demand - unserved_after
        captured = scenario.get("candidate", 0.0)
        losses = sorted(
            (
                (fid, baseline.get(fid, 0.0) - scenario.get(fid, 0.0))
                for fid in baseline
            ),
            key=lambda item: -item[1],
        )
        result["candidate"] = {
            "label": candidate.get("label"),
            "lat": candidate["lat"],
            "lon": candidate["lon"],
            "attractiveness": candidate["attractiveness"],
            "expected_demand": round(captured, 1),
            "market_share": (
                round(captured / served_after, 4) if served_after > 0 else None
            ),
            "rank_among_stores": 1
            + sum(
                1
                for fid, exp in scenario.items()
                if fid != "candidate" and exp > captured
            ),
            "newly_served_demand": round(unserved - unserved_after, 1),
            "takes_most_from": [
                {
                    **_site(features[fid]),
                    "demand_before": round(baseline[fid], 1),
                    "demand_lost": round(loss, 1),
                    "share_lost": (
                        round(loss / baseline[fid], 4) if baseline[fid] else None
                    ),
                }
                for fid, loss in losses[:5]
                if loss > 0
            ],
        }

    if locations:
        result["locations"] = []
        for location in locations:
            shares = _choices(
                store_index,
                location["lat"],
                location["lon"],
                alpha,
                beta,
                max_distance_m,
                candidate,
            )
            ranked_shares = sorted(shares.items(), key=lambda item: -item[1])[:5]
            result["locations"].append(
                {
                    "label": location.get("label"),
                    "lat": location["lat"],
                    "lon": location["lon"],
                    "stores_in_reach": len(shares),
                    "most_likely": [
                        {
                            "name": (
                                candidate.get("label") or "candidate"
                                if key == "candidate"
                                else features[key].name
                            ),
                            "is_candidate": key == "candidate",
                            "probability": round(probability, 4),
                        }
                        for key, probability in ranked_shares
                    ],
                }
            )

    return result
