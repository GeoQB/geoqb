# Methods

How GeoQB turns OpenStreetMap objects and uploaded points into the numbers its queries return.
Read this before you interpret a score, an accessibility value or a market share.

Everything here describes the code in `geoqb-api/app/services/` (`overpass.py`, `ingestion.py`,
`potential.py`, `query.py`, `spatial_models.py`) and the catalog in `geoqb-api/app/catalog.py`.
The tests in `geoqb-api/tests/test_agent_flow.py` and `test_spatial_models.py` check the
behavior described here. If this document and the code disagree, the code is right and this
document has a bug.

Terms such as layer, stack, profile and feature value are explained in [Concepts](CONCEPTS.md).

- [1. From OpenStreetMap to features](#1-from-openstreetmap-to-features)
- [2. Potential score](#2-potential-score)
- [3. Ranking cells: top-cells and compare-profiles](#3-ranking-cells-top-cells-and-compare-profiles)
- [4. Describe and stats](#4-describe-and-stats)
- [5. Supply and demand: two-step floating catchment area](#5-supply-and-demand-two-step-floating-catchment-area)
- [6. Market shares: Huff model](#6-market-shares-huff-model)
- [7. Limitations](#7-limitations)
- [8. References](#8-references)

## 1. From OpenStreetMap to features

### Query

A layer is defined by OpenStreetMap tags and an area. GeoQB sends one Overpass QL query that
selects every node, way and relation (`nwr`) in the bounding box that matches **any** of the
tags:

| Tag value | Matches |
|---|---|
| `"library"` | exactly `library` |
| `"school\|kindergarten"` | either value (anchored regular expression `^(school\|kindergarten)$`) |
| `"*"` | any value, as long as the key is present |

Keys and values are checked against a conservative character set before they become part of
the query (`validate_tags` in `overpass.py`); anything else is rejected with status 422. A key
may hold letters, digits, `_`, `:` and `-` (up to 64 characters), a value the same characters,
`|` between alternatives, or `*` alone for any value (up to 255 characters). Spaces, dots,
slashes, semicolons and letters with accents or umlauts are rejected, so values such as an
operator's name (`Deutsche Post AG`), `Stadtbücherei` or `coffee_shop;cake` cannot be selected.
Matching is exact and case-sensitive. `*` counts only as a whole value; a value with `*`
inside (`school*`, `school|*`) or with an empty alternative (`school|`) is rejected with 422.

The query ends with `out center tags`, so every way and relation is reduced to **one point**:
the center of its bounding box as computed by Overpass. A park, an industrial area or a
motorway segment therefore counts as a single point. Section [7](#7-limitations) explains what
that means for results.

### Servers, retries and cache

- The servers in `OVERPASS_URLS` are tried in order. A server counts as failed on a network
  error, a status other than 200, an answer that is not JSON (Overpass reports errors as an
  HTML page with status 200) or a `remark` in the answer (a timeout or memory limit inside
  Overpass, which means the answer is incomplete).
- When all servers failed, the whole list is tried again after `OVERPASS_RETRY_WAIT_SECONDS`,
  up to `OVERPASS_ATTEMPTS` rounds in total. Then the layer is marked `failed` with an error
  message that names every server and what went wrong.
- Only one Overpass request runs at a time per API process, because public servers ban
  clients that query in parallel.
- Answers are cached in the database for `OVERPASS_CACHE_TTL_HOURS` (24 hours by default),
  keyed by the exact tag set and bounding box. A second layer with the same tags and area, or
  a rebuild (`reingest`) within that time, gets the cached answer and does not contact
  Overpass, so it does not pick up recent OpenStreetMap edits either.

### Features and H3 cells

Each matched object becomes a **feature** with OSM type and id, name, latitude, longitude,
all its tags, a value and the [H3](https://h3geo.org/) cell that contains its point at the
layer's resolution. Rebuilding a layer replaces its features; it never adds duplicates.

The **value** of a feature (`feature_value` in `ingestion.py`):

- For an OpenStreetMap layer with a `value_tag` (for example `capacity`, `beds` or
  `building:levels`): the number at the start of that tag's text. `"120"`, `"120 beds"` and
  `"1,5"` give 120, 120 and 1.5. A missing tag, text that does not start with a number, or a
  number of 0 or less gives **1**.
- For an OpenStreetMap layer without a `value_tag`: always 1.
- For an uploaded layer: the `value` given for each point (0 or more, default 1).

Values are used only by the supply-and-demand and market-share models. The potential score
ignores them.

### Area and margin

A workspace can define an area: a center and a radius of at most `MAX_RADIUS_KM` (25 km). A
layer added to such a workspace without its own bounding box loads the square around the
center with half-side **radius + `AREA_BUFFER_KM`** (2 km by default). The part of the square
outside the circle is **the margin**: 2 km wide at the sides and (radius + 2 km) · √2 −
radius in the corners, 3.7 km for a 2 km radius and 5.3 km for 6 km. For small areas most of
the loaded square is margin: 80 % of it for a 2 km radius, 56 % for 6 km and 33 % for 25 km.
How much of the data lies there depends on where the places are: in the 2 km stack of
[Getting started](GETTING_STARTED.md#4-supply-demand-and-competition), 29 of the 67
supermarkets do. The margin exists so that places near the edge of the area see the features
just outside it; without it their scores would be too low (the edge effect; see Van Meter et
al. 2010 in the references).

Features in the margin are used as neighbors, but cells in the margin are not ranked by
top-cells and compare-profiles (see [section 3](#3-ranking-cells-top-cells-and-compare-profiles)),
and demand in the margin is left out of supply-demand and huff (sections
[5](#5-supply-and-demand-two-step-floating-catchment-area) and [6](#6-market-shares-huff-model)).
A layer created with its own `bbox` gets no margin.

`score` and `describe` accept any point and do not warn about points outside the area. Data
exists only in the loaded square, so a point whose reach or radius extends beyond the square
gets counts and potentials that can be too low (and a score that is too high where a repelling
layer is cut off), and a point farther than the reach outside the square gets 0, with nothing
in `layers_not_ready`. Points in the margin are scored correctly as long as their reach stays
inside the square. A huff candidate outside the area competes only for the demand inside it.
Keep score locations, describe points, huff candidates and huff locations inside the area.

The area check allows a bounding box of at most 2 × (`MAX_RADIUS_KM` + `AREA_BUFFER_KM`) in
each direction, plus 1 %.

## 2. Potential score

The score of a place answers "how good is this spot, given what matters?" It is a
gravity-based accessibility measure in the tradition of Hansen (1959): every feature of a
layer is a source of influence that fades with distance.

### Distance decay

For a feature at straight-line (great-circle) distance *d* from the place and a layer reach
*r*:

```
decay(d) = exp(-½ · (d / σ)²)   with σ = r / 3,   for d < r
decay(d) = 0                                      for d ≥ r
```

| Distance | Influence |
|---|---|
| 0 | 1 |
| 0.39 · r | 0.5 |
| r (just before the cut) | about 0.011 |
| r and beyond | 0 |

The reach *r* is the layer's `reach_m`. A layer without one uses the `reach_m` of the query
(1000 m by default, at most 10 000 m). The catalog suggests a reach per kind of place, for
example 500 m for cafés and 2500 m for universities.

### Potential of one layer

Only the nearest `max_count` features within reach count (1 to 5, default 3). The nearest
counts fully, the second half, the third a quarter, and so on. The sum is divided by the sum
of those rank weights, so the potential lies between 0 and 1:

```
potential = Σ_k (½)^k · decay(d_k)  /  Σ_k (½)^k      k = 0 … max_count − 1, nearest first
```

Consequences:

- The potential is 1 only when `max_count` features are right at the place.
- One feature right at the place gives 1 / (1 + ½ + ¼) = **0.571** when `max_count` is 3, and
  1.0 when `max_count` is 1.
- More features than `max_count` do not raise the potential further. Density saturates on
  purpose, so that a street with forty cafés does not outweigh everything else.
- Fewer than `max_count` features within reach count as zeros in the empty ranks. That is why
  a single feature can never give more than 0.571 when `max_count` is 3.

### Combining layers

Each layer gets a signed weight *w*. The score is

```
score = Σ w · potential  /  Σ |w|        over the layers with w ≠ 0
```

The score lies between −1 and 1. It is 1 only when every layer with a non-zero weight attracts
and has the full potential; it is 0 when nothing is within reach or when attracting and
repelling layers cancel out. Each repelling layer lowers the best possible score to the sum
of the attracting weights divided by Σ |w|: 0.5 for +1 and −1, 0.33 for +1 and −2, even where
no repelling feature is within reach. Compare scores only within one set of weights. Profiles
with different repelling weights have different best possible scores, which also shifts the
differences that `compare-profiles` reports; its correlation is not affected. A score of 0
for "nothing nearby" and a score of 0 for "good and bad in balance" look the same; the
per-layer `breakdown` of `score` and `top-cells` answers tells them apart (`compare-profiles`
has none; check single cells with `score`).

Where the weights come from:

| Query | Weights |
|---|---|
| no profile | The layer's `weight` (0 to 100), negative if the layer's `polarity` is `negative`. |
| with `profile` | The profile's weights (−10 to 10). **Layers the profile does not list get 0** and drop out, whatever their own weight and polarity. |
| score with `weights` | Replaces, for this request only, the weight from either of the above for each layer named. The value is used as it is: the layer's polarity is not applied, so a repelling layer needs a negative value (for example −2). Values run from −1 000 000 000 to 1 000 000 000, so that their sum stays a finite number (422 otherwise). Ids of layers that are not built are ignored. |
| top-cells with `layer_id` | Only that layer. The score is its potential, negative if its weight is negative; the size of the weight does not matter. With weight 0, or with a profile that does not list the layer, every cell scores 0. |

Only layers with status `completed` take part. Layers that are still building or failed are
left out and listed under `layers_not_ready` in the answer. Because the score is normalized
by the weights of the layers that take part, the same place can get a different score once a
missing layer is built.

Scores and potentials are rounded to three decimals in answers.

## 3. Ranking cells: top-cells and compare-profiles

`top-cells` scores places on the H3 grid and returns the best or worst ones.

1. **Resolution.** The stack's resolution if the workspace has one, otherwise the most common
   resolution among its built layers, otherwise 9.
2. **Candidate cells.** Every cell that holds a feature of any built layer (or of the layer
   given in `layer_id`), plus the ring of six cells around it, because the best spot is often
   next to a feature rather than on it. Cells farther from every feature are not scored, even
   where a layer with a long reach would give them a score above 0. With resolution 9 the ring
   reaches roughly 300 to 500 m beyond each feature.
3. **Clipping.** If the workspace has an area, only cells whose center lies within the radius
   are kept; cells in the margin are dropped. Without an area nothing is clipped.
4. **Limit.** More than 50 000 candidate cells is refused with status 422; use a smaller area
   or a coarser resolution.
5. **Scoring.** Each candidate is scored at its cell center as in [section 2](#2-potential-score).
   Ties are broken by cell id, so the order is stable.

`order=worst` ranks the same candidate cells. It lists the worst places near the mapped
features, not the worst places of the area: cells farther from every feature are never
listed, although they score 0 with attracting layers and are often the real gaps. With
`layer_id` the candidates come from that layer alone. In the stack of
[Getting started](GETTING_STARTED.md#3-query-the-stack), `order=worst&layer_id=<libraries>`
reports 0.468 as the worst cell, while three cells in the area have no library within reach
and score 0. Ranking a repelling layer alone with `order=best` lists the least affected cells
next to its features, not the places free of it. To find gaps, score chosen points with
`score`, or use `supply-demand`.

`compare-profiles` scores the same candidate cells with two profiles. It reports the mean and
maximum absolute difference, the Pearson correlation of the two sets of scores (`null` when
one set is constant or fewer than two cells are scored) and the cells where each profile
scores most above the other. Its cells carry `score_a`, `score_b` and `difference`, without a
breakdown.

## 4. Describe and stats

`describe` lists, for every built layer, the number of features within `radius_m` of a point
(default 1000 m), the distance to the nearest one and the three nearest with name and
OpenStreetMap link. It applies no weights and no decay.

`stats` reports per layer the number of features, the number of cells holding at least one,
and a **coverage** share: cells with features divided by the approximate number of cells in
the layer's bounding box (bounding-box area / average H3 cell area, margin included), capped
at 1. It also lists the most frequent values of the requested tag keys. Low coverage can mean
the topic is rare there or that OpenStreetMap is incomplete; GeoQB cannot tell which. For an
uploaded layer the bounding box is the extent of its points, without margin, so its coverage
says little: a single point gives 1.0.

## 5. Supply and demand: two-step floating catchment area

`supply-demand` asks whether there is enough supply for the demand and where it is short. It
implements the two-step floating catchment area method (2SFCA) of Luo & Wang (2003).

Inputs:

- a **supply layer**: facilities, each with a capacity *S_j* (its feature value; 1 when
  unknown, so the result reads "facilities per unit of demand"). A facility with capacity 0,
  possible in uploads, adds nothing, so cells that only it serves count as without access;
- a **demand layer**: points with a number of people or another measure of demand. The values
  are summed per H3 cell at the stack's resolution, and each cell's demand *D_k* is placed at
  the cell center. Cells with no demand are dropped. If the workspace has an area, cells whose
  center lies outside the radius are dropped too (see below);
- a catchment distance *c* (`catchment_m`, default 1500 m, at most 10 000 m);
- a decay: `step` (weight 1 up to *c*, 0 beyond, the original 2SFCA) or `gaussian` (default:
  the same Gaussian as in [section 2](#2-potential-score) with reach *c*).

Distances are straight lines from demand-cell centers to facilities.

```
Step 1, per facility j:     R_j = S_j / Σ_k w(d_kj) · D_k       over demand cells k within c
Step 2, per demand cell i:  A_i = Σ_j w(d_ij) · R_j             over facilities j within c
```

The same weight function *w* is used in both steps. *A_i* is capacity per unit of demand, for
example doctors per resident; multiply by 1000 for "per 1000 people". A cell with no facility
within the catchment gets 0. Because both steps use the same weights, the demand-weighted sum
of accessibility equals the total capacity of the facilities that have demand in reach
(a test checks this).

The answer contains:

| Field | Meaning |
|---|---|
| `summary.facilities`, `summary.total_capacity` | all facilities of the supply layer, those in the margin included |
| `summary.capacity_per_demand_overall` | total capacity / total demand, ignoring distance. The capacity includes the margin, the demand does not (see below), so the ratio overstates the area's supply, most for small areas: in the 2 km stack of [Getting started](GETTING_STARTED.md#4-supply-demand-and-competition) only 38 of the 67 supermarkets lie inside the area, and 0.016341 would be 0.009268 with those alone. Compare `mean_accessibility` instead. |
| `summary.mean_accessibility` | demand-weighted mean of *A_i* |
| `summary.share_of_demand_without_access` | share of demand in cells with *A_i* = 0 |
| `underserved_cells` | lowest *A_i* first, larger demand first among equals |
| `best_served_cells` | highest *A_i* first. Both lists hold at most `limit` cells (at most 50); the demand cells between them are not returned. |
| `facilities_under_most_pressure` | lowest *R_j* first: the most demand per unit of capacity, with `capacity`, `demand_in_catchment` and `capacity_per_demand` (*R_j*) |
| `facilities_under_most_pressure[].demand_in_catchment` | Σ_k w(d_kj) · D_k, the denominator of *R_j*: the demand within the catchment, weighted by the decay as in step 1. With `step` it equals the demand within `catchment_m`. With `gaussian` it is much smaller, and it can rank the facilities differently: for the pharmacies in the recorded Erfurt report (catchment 1000 m) it is 2.8 to 4.2 times smaller. |
| `facilities_without_demand_in_reach` | the number of facilities with no demand cell within the catchment; they have no *R_j*. Facilities in the margin whose demand lies outside the area count here too. |

**Demand is limited to the workspace area.** Facilities in the margin count as supply,
but demand in the margin is left out: the facilities that serve it from farther out are not
loaded, so it would wrongly look underserved. Facilities in the margin therefore only carry
the demand from inside the area, and their *R_j* is higher than it would be with all their
demand. A workspace without an area keeps all demand. If no demand is left, the query answers
422 ("The demand layer holds no demand").

## 6. Market shares: Huff model

`huff` estimates which share of the demand each of several competing places wins, following
Huff (1963). A person in demand cell *i* chooses place *j* with probability

```
U_ij = A_j^α / max(d_ij, 100 m)^β
P_ij = U_ij / Σ_l U_il          over the places l within max_distance_m of cell i
```

- *A_j* is the attractiveness: the feature value of the place (1 when unknown). Values are
  never negative. A place with value 0, possible in uploads, has no pull when *α* > 0, and
  demand whose places in reach all have value 0 is reported in
  `demand_without_store_in_reach`.
- *α* (`alpha`, 0 to 5, default 1) says how much attractiveness matters; 0 ignores it.
- *β* (`beta`, 0 to 5, default 2) says how strongly distance deters.
- Distances below 100 m are raised to 100 m, so that a place next door does not get an
  absurdly high probability and the formula never divides by zero.
- Places farther than `max_distance_m` (default 5000 m, at most 10 000 m) are not considered.
  Demand with no place in reach is reported as `demand_without_store_in_reach`.

Demand is aggregated to H3 cell centers and limited to the workspace area exactly as in
[section 5](#5-supply-and-demand-two-step-floating-catchment-area). Stores in the margin compete
for it, and `summary.stores` counts them too. The expected demand of place *j* is
Σ_i D_i · P_ij, and its `market_share` is that divided by the demand that has at least one
place in reach.

With a `candidate` (a place that does not exist yet, with its own attractiveness) the model
runs twice, without and with it, and reports what the candidate would capture, its rank, the
demand it would newly reach and the five places that would lose the most. With `locations`
the answer lists the five most likely choices from each given point.

The two runs end up in different parts of the answer. `summary` and `stores` describe today's
market, without the candidate. `candidate` (`expected_demand`, `market_share`,
`rank_among_stores`, `newly_served_demand`) and the choices under `locations` describe the
market with it. So the candidate's share does not add up with the listed shares, and its rank
counts the stores as they would be with the candidate open. In `takes_most_from`, each store
has its demand without the candidate (`demand_before`, the value under `stores`) and its loss;
its demand with the candidate is `demand_before` − `demand_lost`.

α and β are assumptions unless they are calibrated against observed behavior. The defaults are
common starting values, not measured ones.

## 7. Limitations

Keep these in mind whenever you present a result.

- **Straight-line distances.** All distances are great-circle distances. Rivers, railways,
  motorways without crossings, one-way streets, slopes and the transit network are ignored.
  A place 400 m away across a river can be 2 km away on foot.
- **Objects are points.** Ways and relations count at the center of their bounding box. A
  large park is "near" only around its middle, and a long road or industrial area is near
  only around its center, which understates negative layers such as `major_roads` and
  `industry`.
- **One place, several objects.** OpenStreetMap often maps one place as several objects that
  all match the tags: a stop as stop positions and platforms, a school as a building and its
  grounds. Each object is a feature, so `describe` counts more objects than places, a single
  stop can fill `max_count`, and capacity counts several times when such a layer is the
  supply. In the Erfurt demo the public transport layer holds 1384 features for 380 stop
  names; the stop "Stedten" alone is four of them.
- **Demand sits at cell centers.** supply-demand and huff move demand to the center of its H3
  cell, by up to about 200 m at resolution 9, 530 m at 8 and 1.4 km at 7. Keep the catchment
  and `max_distance_m` well above that, and use resolution 9 or finer.
- **OpenStreetMap completeness varies** by place and by category. Shops and amenities in
  German cities are often well mapped, other categories and rural areas less so; see
  Brückner et al. (2021) for retail in Germany. A missing feature is not proof that nothing
  is there. Check `stats` before you trust a layer.
- **Building levels are not population.** The catalog's `residential_buildings` layer counts
  each residential building with its `building:levels`, or 1 where OpenStreetMap has none. It
  is a rough stand-in for where people live. For real conclusions upload population data, for
  example a census grid, as a demand layer.
- **Capacities are mostly missing.** OpenStreetMap rarely carries `capacity` or `beds`, so
  most facilities count as 1 and 2SFCA measures facilities per person, not places per person.
- **Weights, reaches and exponents are assumptions.** Profile weights, the catalog's reaches
  and `max_count` values, the Gaussian decay and the Huff exponents are judgment calls. They
  are not calibrated against behavior. Results show what follows from the assumptions; they
  are not forecasts. Say which profile, reaches and parameters you used.
- **Edge of the data.** The margin removes most of the edge effect for the potential score,
  but not for layers with a reach above 2 km. For supply-demand and huff, demand in the margin
  is left out, so a facility near the edge of the area carries less demand than it really
  serves, and cells near the edge get too high an accessibility: in the 6 km Erfurt demo up to
  twice the value computed with the margin's demand. With a catchment or `max_distance_m`
  above 2 km the supply near the edge is incomplete as well, and huff's default
  `max_distance_m` is 5000 m (sections
  [5](#5-supply-and-demand-two-step-floating-catchment-area) and
  [6](#6-market-shares-huff-model)).
- **Data age.** Answers come from the Overpass server at build time, cached for up to 24
  hours. Each answer's `provenance` block gives `fetched_at`: when GeoQB received the answer
  from Overpass, in UTC. A layer built from the cache carries that earlier time, up to 24 hours
  before the build; the build time is the layer's `ingestion_completed_at`. Neither is the age
  of the OpenStreetMap data, and public Overpass servers can lag behind OpenStreetMap.

## 8. References

Gravity-based accessibility and impedance functions:

- Hansen, W. G. (1959). How Accessibility Shapes Land Use. *Journal of the American Institute
  of Planners* 25(2), 73–76. The origin of gravity-based (potential) accessibility.
- Geurs, K. T., & van Wee, B. (2004). Accessibility evaluation of land-use and transport
  strategies: review and research directions. *Journal of Transport Geography* 12, 127–140.
  The standard review of accessibility measures.
- Vale, D. S., & Pereira, M. (2017). The influence of the impedance function on gravity-based
  pedestrian accessibility measures. *Environment and Planning B* 44(4), 740–763.

Supply and demand, competition:

- Luo, W., & Wang, F. (2003). Measures of spatial accessibility to health care in a GIS
  environment. *Environment and Planning B* 30(6), 865–884. The original 2SFCA.
- Huff, D. L. (1963). A Probabilistic Analysis of Shopping Center Trade Areas. *Land
  Economics* 39(1), 81–90.

Edge effects, data quality and related indices:

- Van Meter, E. M., Lawson, A. B., Colabianchi, N., Nichols, M., Hibbert, J., Porter, D. E.,
  & Liese, A. D. (2010). An evaluation of edge effects in nutritional accessibility and
  availability measures: a simulation study. *International Journal of Health Geographics*
  9:40. https://doi.org/10.1186/1476-072X-9-40. Shows how measures computed near the boundary
  of a study area are biased when facilities outside it are missing; the reason for GeoQB's
  margin.
- Brückner, J., Schott, M., Zipf, A., & Lautenbach, S. (2021). Assessing shop completeness in
  OpenStreetMap for two federal states in Germany. *AGILE: GIScience Series* 2, 20.
  https://doi.org/10.5194/agile-giss-2-20-2021. Estimates per district how complete
  OpenStreetMap's retail stores are, and finds that it differs between districts.
- Daras, K., Green, M. A., Davies, A., Barr, B., & Singleton, A. (2019). Open data on
  health-related neighbourhood features in Great Britain. *Scientific Data* 6:107.
  https://doi.org/10.1038/s41597-019-0114-6. The AHAH index: health-promoting and
  health-harming features in one index, with network distances over OpenStreetMap; the same
  idea as positive and negative layers in one score.

Practice in Germany and comparable tools:

- Grohmann, J. (2026). *Distanzgewichtete Erreichbarkeitsanalysen: Weiterentwicklung und Nutzen
  des regionalen Bevölkerungspotenzials.* BBSR-Online-Publikation 23/2026. Bonn: Bundesinstitut
  für Bau-, Stadt- und Raumforschung. https://doi.org/10.58007/560g-ax67. The German federal
  agency's distance-weighted population potential, with an exponential distance weighting set
  by a half-value distance (German).
- Bundesinstitut für Bau-, Stadt- und Raumforschung (Hrsg.) (2019). *Methodische
  Weiterentwicklungen der Erreichbarkeitsanalysen des BBSR.* BBSR-Online-Publikation 09/2019.
  Bonn. Prepared by Spiekermann & Wegener (B. Schwarze, K. Spiekermann) with Bergische
  Universität Wuppertal and FBS Forschungsbüro Scheiner. Describes types of accessibility indicators, including potential accessibility (German).
  https://epflicht.ulb.uni-bonn.de/download/pdf/509015
- Plan4Better: GOAT documentation, "Heatmap – Gravity".
  https://goat.plan4better.de/docs/toolbox/accessibility_indicators/gravity. An open tool that
  computes gravity-based accessibility on an H3 grid, with Gaussian, linear, exponential, power
  and cumulative impedance functions, over street and transit networks rather than straight
  lines.

The entries for Hansen, Geurs & van Wee, Vale & Pereira, Luo & Wang and Huff are bibliographic
entries. Their full texts were not re-read for this document. They are cited for the role
commonly acknowledged for them (the origin of potential accessibility, a standard review, the
first 2SFCA, the Huff model), and no specific result from them is used. The other entries
were read.
