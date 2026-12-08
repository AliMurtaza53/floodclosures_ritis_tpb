TPB GIS handoff - November 24, 2026

This zip contains native File Geodatabases that ArcGIS Pro can add directly.
No Python installation or HTML conversion is required to use the geodatabases.
The original October 2026 HTML presentation files have not been altered.

OPEN IN ARCGIS PRO
Unzip first. Add a Folder Connection to this folder, then expand spatial/shared_maps.gdb and spatial/july2019_evidence.gdb.
Add the feature classes listed in LAYER_INVENTORY.csv. Nonspatial geodatabase tables can also be added.
Coordinates of all feature classes are NAD83 / UTM zone 18N (EPSG:26918), in metres; raw longitude/latitude are retained where available.
FIELD_DICTIONARY.csv records original field names and normalized GIS names.
ARCGIS_SYMBOLOGY.csv documents the colors, score breaks and hollow road symbol.
Set boundary polygons to no fill, disable their selection in Contents > List By Selection, and turn off their popups.

THE FIVE SHARED MAPS
1. Climate outlook: climate_annual_values + climate_reporting_geographies. The original page contains charts, not a flood raster.
   Annual input tables and figure images are included. Regional panels average the seven jurisdiction means equally, not by area/population.
   Climate scenarios are RCP 4.5/8.5; do not relabel them SSP scenarios.
2. Hazard Memory Atlas: atlas_storm_reported_points plus atlas_coastal_geolocated and atlas_heat_zone_centroids.
   The general service download was retrieved November 24, 2026 with the shared page's exact 1996-2024 jurisdiction filter;
   unlike the embedded local files, it is not a frozen October extract. There are 11,652 records, 7,144 with source geometry and
   4,508 without coordinates, kept in atlas_events_without_coordinates. Estimated coastal/heat locations replace, not add to,
   matching original event IDs. Use EVENT_ID to avoid double-counting. Heat centroids are approximate; coastal geocodes retain confidence fields.
   The 2,078-feature federal_flood_context is the exact displayed flood subset cached in the shared roadway/TRIP maps; 2,611 is its total record count including unlocated events. 
3. Hazard feeds briefing: hazard_briefing_display_points contains the exact 22,652 agency display points in its year slider.
   Its headline 172,423 is the crowdsourced total, not that map's point count. Points are rounded to four decimal places,
   have a year but no original event IDs or exact onset times. Use only to reproduce this map, not as a closure scenario.
4. Flood history: flood_history_links (1,588 links), flood_history_report_points (3,898 reports), and tpb_roads_with_flood_risk (105,336 links). Use seg_guid for the road-score join. Seven Fathom-informed scenario/year risk fields and the coastal/riverine and sea-level-rise fields are included from the cached service attributes. These are composite risk scores, not water depths or road-closure probabilities.  A score of zero is not observed proof that a road never floods. The service attributes have 19 additional IDs without local base geometry; audit/risk_service_ids_without_local_geometry.csv preserves them. Add the live service for its complete current geometry if needed. flood_history_top_three_by_member.csv reproduces the original per-member table. Durations and hourly fields in these map layers are as shared.
5. TRIP projects: trip_assets_* holds the 26 mapped projects; trip_program_footprints_* covers 13 additional programs;
   trip_all_projects_register includes all 40, including the one listed-only bus-shelter project trip_013.
   Footprints show network/county coverage, not actual asset positions. Arrays such as footprint project IDs are JSON text.
   Review notes on the mapped projects are preserved. The 26 map projects and 18 register entries overlap by four; do not count 44 projects.

JULY 8, 2019: THE SEMI-VALIDATED DATA AND A SHORT MEMO BEING SHARED SEPARATELY.
