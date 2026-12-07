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
| `…_tag_layer_node_list.csv`, `…_tag_layer_edge_list.csv`, `…_tag_layer_data.json` | All layers of the stack for several German cities (among them Berlin, Hamburg, Chemnitz, Erfurt, Kiel, Lübeck, Halle), plus population values per H3 cell (`demographics.population`, source `data4good.population`). The JSON file is about 60 MB. |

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
- **Population.** The `demographics.population` values come from the high-resolution
  population density maps of Meta's Data for Good program, loaded by pyGeoQB's
  `data4good` module. Check the license and attribution on the dataset's page before you
  reuse them; they were not recorded with the files.
- The H3 cell ids are computed with [H3](https://h3geo.org/) (Apache License 2.0).

The data reflects OpenStreetMap as of April 2022 or earlier and is not updated.
