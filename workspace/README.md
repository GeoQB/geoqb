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
| `…_tag_layer_node_list.csv`, `…_tag_layer_edge_list.csv`, `…_tag_layer_data.json` | All layers of the stack for several German cities (among them Berlin, Hamburg, Chemnitz, Erfurt, Kiel, Lübeck, Halle), plus a population value per H3 cell (`demographics.population`, source `data4good.population`; see [Sources and licenses](#sources-and-licenses)). The JSON file is about 60 MB. |

Graph structure:

- **Nodes** (`v_type`): `h3place` (an H3 cell, with its center), `osmplace` (an OpenStreetMap
  object, identified by its URL), `osmtag` (a tag) and `fact` (a population value).
- **Edges** (`e_type`): `located_on_h3_cell` (place to cell), `hasOSMTag` (tag to cell, with
  a count) and `observed_at` (population fact to cell, with year and value).
- `attributes.layer_id` names the layer, e.g. `Leisure_POS_amenity around (Erfurt) radius=15.0`.
- `…_data.json` holds the same graph in the JSON form TigerGraph returns.

The files were written by pyGeoQB's layer extraction (`gql extract`, see
[`pyGeoQB/README.md`](../pyGeoQB/README.md)). The exact command and data date were not
recorded.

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
