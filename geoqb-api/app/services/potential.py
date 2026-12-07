"""
Potential of a location: a gravity-based accessibility measure.

Every feature of a layer acts as a source whose influence fades with distance.
The potential of a layer at a point combines its nearest features; the score of
the point is the weighted sum over all layers, where the sign of a weight says
whether the layer attracts or repels.

The method follows the potential indicators used in accessibility research
(Hansen 1959) with a Gaussian impedance function and a cap on the number of
features counted per layer, so that sheer density cannot dominate.
"""

import math
from typing import Dict, List, Optional, Sequence

DEFAULT_REACH_M = 1000.0
DEFAULT_MAX_COUNT = 3

# The Gaussian is scaled so that the influence has faded to about 1 % at the
# reach, and is cut to zero beyond it. It is at one half at about 39 % of the reach.
_SIGMA_FRACTION = 1.0 / 3.0


def decay(distance_m: float, reach_m: float) -> float:
    """Influence of a feature at a distance, between 1 (at the spot) and 0."""
    if distance_m >= reach_m:
        return 0.0
    sigma = reach_m * _SIGMA_FRACTION
    return math.exp(-0.5 * (distance_m / sigma) ** 2)


def rank_weights(max_count: int) -> List[float]:
    """Weights of the nearest, second nearest, ... feature: 1, 1/2, 1/4, ..."""
    return [0.5**rank for rank in range(max(1, max_count))]


def layer_potential(
    distances_m: Sequence[float], reach_m: float, max_count: int
) -> float:
    """
    Potential of one layer at a point, between 0 and 1.

    The nearest max_count features count, each one half as much as the one
    before. The result is 1 only when that many features are right at the point.

    Args:
        distances_m: Distances to the features within reach, in any order.
        reach_m: Distance at which a feature stops counting.
        max_count: How many features count at most.
    """
    weights = rank_weights(max_count)
    nearest = sorted(distances_m)[: len(weights)]
    total = sum(w * decay(d, reach_m) for w, d in zip(weights, nearest))
    return total / sum(weights)


def combine(potentials: Dict[str, float], weights: Dict[str, float]) -> float:
    """
    Score between -1 and 1 from layer potentials and signed weights.

    Layers with weight 0 are ignored. A score of 0 means that attracting and
    repelling layers balance out, or that nothing is within reach.
    """
    total_weight = sum(abs(weights.get(key, 0.0)) for key in potentials)
    if total_weight == 0:
        return 0.0
    total = sum(weights.get(key, 0.0) * value for key, value in potentials.items())
    return total / total_weight


def pearson(xs: Sequence[float], ys: Sequence[float]) -> Optional[float]:
    """Correlation of two equally long series, or None if one of them is constant."""
    n = len(xs)
    if n < 2:
        return None
    mean_x, mean_y = sum(xs) / n, sum(ys) / n
    var_x = sum((x - mean_x) ** 2 for x in xs)
    var_y = sum((y - mean_y) ** 2 for y in ys)
    if var_x == 0 or var_y == 0:
        return None
    cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    return cov / math.sqrt(var_x * var_y)
