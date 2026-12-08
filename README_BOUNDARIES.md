# TPB boundaries: read this before any TPB-related spatial work

Last updated 2026-12-08. Owner: Haider Ali (Ali H. Kothawala), GMU.

## Project rule (standing, applies to all spatial work tied to the TPB)

1. **Analysis area = TPB Modeled Area** (layer 0 below), treated as one dissolved polygon. This work pairs with the TPB travel demand model downstream, so the model's footprint is the study area.
2. **Every spatial feature must fall inside the Modeled Area.** Drop features outside it, and report how many were dropped and which.
3. **Every feature carries a 1/0 flag `outside_tpb_member_area`**: `1` = the feature is NOT inside any TPB Member jurisdiction (layer 1), `0` = inside a member. Features with flag 1 are kept (they are inside the model) and reported separately.
4. **Report the difference in every TPB-related result**: counts of flag 0 vs flag 1 in the README, summary or a tab. A result that does not split them is incomplete.
5. Use the live services below, not local shapefiles. Record the retrieval date and feature counts with the result.

Suggested companion columns: `in_tpb_modeled_area` (1/0), `tpb_modeled_jurisdiction`, `tpb_member_jurisdiction`, `near_boundary_1km` (see Method).

## Authoritative sources (MWCOG, RTDC Boundaries MapServer)

| Layer | Name | Features | Query |
|---|---|---|---|
| 0 | Mapping Boundaries - TPB Modeled Area | 26 | https://gis.mwcog.org/wa/rest/services/RTDC/Boundaries/MapServer/0/query?outFields=*&where=1%3D1 |
| 1 | Mapping Boundaries - TPB Members | 22 | https://gis.mwcog.org/wa/rest/services/RTDC/Boundaries/MapServer/1/query?outFields=*&where=1%3D1 |

Checked 2026-12-08. Both layers are polygon, native **EPSG:2248** (NAD83 Maryland State Plane, US feet; ArcGIS wkid 102685). Machine-readable copy: `config/tpb_boundaries.json`.

- **Modeled Area (26)**: DC; Maryland: Montgomery, Prince George's, Charles, Frederick, Carroll, Howard, Anne Arundel, Calvert, St. Mary's; Virginia: Arlington, Fairfax County, Loudoun, Prince William, Stafford, Fauquier, Spotsylvania, King George, Clarke, cities of Alexandria, Fairfax, Falls Church, Manassas, Manassas Park, Fredericksburg; West Virginia: Jefferson.
- **Members (22)**: DC; Montgomery, Prince George's, Charles, Frederick counties; Arlington, Fairfax County, Loudoun, Prince William; cities of Alexandria, Fairfax, Falls Church, Manassas, Manassas Park; Maryland cities Takoma Park, Frederick, Gaithersburg, Rockville, College Park, Greenbelt, Laurel, Bowie.
- **In the Modeled Area but not a Member (flag 1)**: Carroll, Howard, Anne Arundel, Calvert, St. Mary's (MD); Stafford, Fauquier, Spotsylvania, King George, Fredericksburg, Clarke (VA); Jefferson (WV).
- The Members layer lists Maryland cities (for example Rockville, Frederick) next to their counties. In the point tests on 2026-12-08 a point inside such a city returned only the city name, so the city areas appear clipped out of the county polygon. Dissolve before any area or containment test.

## About the modeled area (context)

- The modeled area is larger than the COG member area, the TPB planning area, or the MSA.
- Its size is influenced by air quality conformity requirements.
- About 7 million people, 4 million jobs, 6,800 square miles.
- 22 jurisdictions, including DC, suburban Maryland, Northern Virginia and one county in West Virginia.
- Source: Mark S. Moran, Manager, Model Development, COG/TPB, "An Introduction to the TPB Travel Demand Forecasting Model", COG Cooperative Forecasting and Data Subcommittee, May 8, 2018 (file `coop_forec_subc_180508_tpb_tdfm_TemplateB_v5.pdf`).
- That 2018 count (22) is lower than the 26 polygons in layer 0 today. Treat the service as the current definition and the deck as background.

## Projection

- Boundaries are in EPSG:2248 (US feet). Feature points here are usually WGS84 lat/lon.
- Preferred test: send the WGS84 point with `inSR=4326` and `spatialRel=esriSpatialRelIntersects`. ArcGIS projects the point, so no boundary is reprojected or simplified locally.
- If you download polygons, request `outSR=4326`, and compute areas and lengths in EPSG:2248 or an equal-area CRS, never in degrees.

## Method and helper

`scripts/tpb_flag.py` flags points against both layers (stdlib only; needs network access to gis.mwcog.org):

```
python scripts/tpb_flag.py in.csv out.csv --lat lat --lon lon      # adds the flag columns
python scripts/tpb_flag.py --selftest                              # offline logic check
```

- `in_tpb_modeled_area` = 1 if layer 0 returns a polygon.
- `outside_tpb_member_area` = 1 if layer 1 returns no polygon.
- `near_boundary_1km` = 1 if repeating the test with a 1100 m distance returns a different set of polygons in either layer. LSR coordinates are rounded to 0.01 degree (about 1 km), so such points can change side. The flag also fires at borders between two members, so it over-flags on purpose.

## Legacy boundary (do not use for new TPB work)

Legacy warning: the Atlas repo's `config/ncr_boundary.json` (COG 24-agency footprint, `COG_24Agencies.shp`) is NOT a TPB boundary and differs from both layers above. Any output built on it (for example `cog_events_2019-07-08.csv`) covers the COG footprint, not the TPB Modeled Area. Do not copy it into this repo for TPB work.

## Log

- 2026-12-08: rule, sources and helper added. First application: `data/processed/NCEI_vs_LSR_flood_2019-07-08.xlsx` (6 of 72 join rows have flag 1: Howard 3, St. Mary's 3).
