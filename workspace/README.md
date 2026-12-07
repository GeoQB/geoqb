# Sample workspace

Example output of [pyGeoQB](../pyGeoQB/), the original 2022 library, added to the repository in April 2022. It shows
what pyGeoQB's layer extraction produces: OpenStreetMap places and H3 cells as a graph, ready
to load into TigerGraph or NetworkX.

**The GeoQB API, the MCP server, the dashboard and the demo do not use these files.** They are
kept as a reference for pyGeoQB and its graph format.

## Files

All files are in [`sample1d/`](sample1d/) and come from the layer stack `OSMLayers_Demo6a`
at H3 resolution 9. CSV files are tab-separated.

| File | Content |
|---|---|
| `…_Erfurt_POS_node_list.csv`, `…_Erfurt_POS_edge_list.csv`, `…_Erfurt_POS_data.json` | Positive layers within 15 km of Erfurt, e.g. leisure, transport and services (playgrounds, parks, platforms, places of worship) |
| `…_Erfurt_NEG_node_list.csv`, `…_Erfurt_NEG_edge_list.csv`, `…_Erfurt_NEG_data.json` | Negative layers within 15 km of Erfurt (industrial land use, trunk and primary roads, fast food, aeroways) |
| `…_tag_layer_node_list.csv`, `…_tag_layer_edge_list.csv`, `…_tag_layer_data.json` | All layers of the stack for several German cities (among them Berlin, Hamburg, Chemnitz, Erfurt, Kiel, Lübeck, Halle), plus a population value for 12 843 of the cells. Such a value is not the population of the cell; see below and [Sources and licenses](#sources-and-licenses). The JSON file is about 60 MB. |

Graph structure:

- **Nodes** (`v_type`): `h3place` (an H3 cell, with its center), `osmplace` (an OpenStreetMap
  object, identified by its URL), `osmtag` (a tag) and `fact`. There is a single `fact` node,
  `demographics.population` (source `data4good.population`); the population values are on the
  `observed_at` edges.
- **Edges** (`e_type`): `located_on_h3_cell` (place to cell), `hasOSMTag` (tag to cell, with
  a count) and `observed_at` (cell to the population fact, with year and value).
- Edges are undirected, and each one is listed twice, once per direction: the edge list of the
  whole stack has 200 832 rows for 100 416 edges. Drop the mirrored rows before you count
  edges or build a directed graph.
- Each population value (`attributes.value` on `observed_at`, year 2019) is the Data for Good
  estimate for a single point of the source grid inside the cell (the last one read), not the
  population of the cell. The values range from 0 to about 10; do not add them up or compare
  them as populations of cells.
- `attributes.layer_id` names the layer, e.g. `Leisure_POS_amenity around (Erfurt) radius=15.0`.
- Ignore `attributes.res` on `located_on_h3_cell`: it is an unset default (6). The cells are
  resolution 9, as their H3 ids show; one `h3place` node lacks its attributes (resolution 6,
  `Lat` and `Lon` 0).
- `…_data.json` holds the same graph in the JSON form TigerGraph returns.

The files were added on 11 April 2022, in the same commit as the version of
`pyGeoQB/examples/test_szenario_1d.py` that wrote to `workspace/sample1d/`. That version
exported the whole graph with `geoqb_tg.getFullGraph2` (the files of the whole stack) and the
Erfurt layers with `geoqb_tg.getLayer` (the Erfurt files; `gql extract` uses the same
function). The data date was not recorded.

## Sources and licenses

- **OpenStreetMap.** Places, tags and their positions are derived from OpenStreetMap data,
  © OpenStreetMap contributors, available under the
  [Open Database License (ODbL)](https://www.openstreetmap.org/copyright). These files are a
  derived database under the ODbL: if you publish them or something made from them, credit
  OpenStreetMap and keep the derived data under the ODbL.
- **Population.** The `demographics.population` values (12 843 `observed_at` edges, each
  listed twice, in `…_tag_layer_edge_list.csv` and `…_tag_layer_data.json`) come from Meta's
  Data for Good program: the dataset
  [Germany: High Resolution Population Density Maps + Demographic Estimates](https://data.humdata.org/dataset/germany-high-resolution-population-density-maps-demographic-estimates)
  on the Humanitarian Data Exchange (HDX), file `population_deu_2019-07-01.csv.zip`, loaded by
  pyGeoQB's `data4good` module. HDX has listed the dataset under "Creative Commons Attribution
  International (CC BY)" since 2019, and its license page links that license to
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The dataset asks to be cited as:

  > Facebook Connectivity Lab and Center for International Earth Science Information Network -
  > CIESIN - Columbia University. 2016. High Resolution Settlement Layer (HRSL). Source imagery
  > for HRSL © 2016 DigitalGlobe.

  The citation also asks for the date of access, which was not recorded; the files were added
  to this repository in April 2022. The values were changed: pyGeoQB assigned the points of
  the file to H3 cells at resolution 9 and kept the value of one point per cell, so a value is
  not the population of its cell. If you reuse them, keep this credit, the license link and
  this note on the changes.
- The H3 cell ids are computed with [H3](https://h3geo.org/) (Apache License 2.0).

The data reflects OpenStreetMap as of April 2022 or earlier and is not updated.
