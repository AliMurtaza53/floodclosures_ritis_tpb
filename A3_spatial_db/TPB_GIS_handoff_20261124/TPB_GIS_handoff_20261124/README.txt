TPB GIS handoff - November 24, 2026

WHAT TO SEND
Send this complete folder or its zip. It contains native File Geodatabases that ArcGIS Pro can add directly.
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
   The 2,078-feature federal_flood_context is the exact displayed flood subset cached in the shared roadway/TRIP maps; 2,611 is its total
   record count including unlocated events. Do not spatially invent the remainder.
3. Hazard feeds briefing: hazard_briefing_display_points contains the exact 22,652 agency display points in its year slider.
   Its headline 172,423 is the crowdsourced total, not that map's point count. Points are rounded to four decimal places,
   have a year but no original event IDs or exact onset times. Use only to reproduce this map, not as a closure scenario.
4. Flood history: flood_history_links (1,588 links), flood_history_report_points (3,898 reports), and tpb_roads_with_flood_risk (105,336 links).
   Use seg_guid for the road-score join. Seven Fathom-informed scenario/year risk fields and the coastal/riverine and sea-level-rise fields
   are included from the cached service attributes. These are composite risk scores, not water depths or road-closure probabilities.
   A score of zero is not observed proof that a road never floods. The service attributes have 19 additional IDs without local base geometry;
   audit/risk_service_ids_without_local_geometry.csv preserves them. Add the live service for its complete current geometry if needed.
   flood_history_top_three_by_member.csv reproduces the original per-member table. Durations and hourly fields in these map layers are as shared.
5. TRIP projects: trip_assets_* holds the 26 mapped projects; trip_program_footprints_* covers 13 additional programs;
   trip_all_projects_register includes all 40, including the one listed-only bus-shelter project trip_013.
   Footprints show network/county coverage, not actual asset positions. Arrays such as footprint project IDs are JSON text.
   Review notes on the mapped projects are preserved. The 26 map projects and 18 register entries overlap by four; do not count 44 projects.

JULY 8, 2019: SEND AS EVIDENCE FOR SCENARIO DEVELOPMENT, NOT AS A VALIDATED LIST OF FULL ROAD CLOSURES
The original zip contents match the local July source/outputs byte-for-byte. The original saved flood table has 57 records;
the generic candidate file has 108 records and includes non-flood incidents. The saved notebook displays a different generic candidate count;
use the actual saved tables for reproduction, not that stale displayed count.
The original flood filter only keeps starts between midnight and 2 p.m. It omits five later flood records, including Canal Rd at 2:38 p.m.,
MD 5 at 2:38 p.m., Route 1701 at 6:56 p.m., MD 4 at 8:47 p.m. and MD 227 at 11:22 p.m.
The corrected extraction uses events overlapping the full July 8 local day and the TPB member boundary.
Same-day timing alone does not establish that every late report was caused by the morning flash-flood burst;
check the relevant weather narrative and affected time window when defining a single storm scenario.
All 62 selected agency records are standardized as Flood. The agency-specific categories tell a more nuanced story:
- 23 have a positive Max Lanes Closed count and are provided separately as reported_lane_closures. This is evidence of some lane restriction,
  not proof of all lanes/directions closed. One of these has Unknown Location and needs manual placement.
- 9 are flood reports with no lane-closure count.
- 27 Virginia reports have exactly the same 9:31 a.m. start stamp and no lane-closure count. Keep as a sensitivity/review set;
  do not assume 27 independent precisely timed closures or discard them as demonstrably false. Two other Weather reports begin at 9:28 a.m.
- 3 Maryland Weather Service Alert records provide warning evidence, not observed lane closures.
There are also 2,223 crowdsourced flood reports retained in a separate context layer; they are not additional confirmed closures.

THE ORIGINAL ERRORS THAT WERE CORRECTED
52 of the original 57 duration_min values are wrong because the notebook took just the first number in a duration string.
For example, 1 hour became 1 minute, and 12 hours 1 minute became 12 minutes. Corrected incident duration is end minus start;
the parsed duration label is preserved as a second check. The differences between timestamp and parsed label are no more than 2 minutes here.
The earlier explicit_closure_flag also treats any occurrence of lane or ramp as closure text. One Weather Service Alert at a ramp
therefore received that flag despite no lane-closure count. We do not carry that flag forward as confirmed closure status.
The original 57-row output has 19 explicit_closure_flag=true values; only 18 of those have positive Max Lanes Closed.
Open/Closed and Closed time refer to the incident record lifecycle; every one of the 62 has status Closed.
These fields do not by themselves establish roadway closure/reopening. Operator Notes in these exports is numeric, not the operator narrative.

HOW THE MODEL TEAM SHOULD USE THE JULY FILES
Start with tables/july2019_reported_lane_closures_for_review.csv or the corresponding 23-point geodatabase layer.
Use the 62-point layer as the full flood evidence envelope and assess the separate warning/batch/no-count classes explicitly.
Use raw direction, route, location and corrected local/UTC time fields; retain source_file and source_row to trace every record.
The CSV has blank model_from_node, model_to_node, capacity_change_percent and speed_change_mph fields intentionally:
the actual travel-demand network and a validated event-to-model-link crosswalk were not supplied for this handoff.
nearby_road_candidates contains up to five TPB road geometries within 200 feet (180 record/link pairs); these are distance candidates,
not accepted matches and not travel-demand network IDs. Some may be cross streets, parallel roads, ramps or bridge underpasses.
Verify reported road/direction, bridge deck vs road below, and affected stretch before choosing any model links.
Do not automatically set capacity to zero: total directional lane counts, closure extent, actual closure intervals and passability are unknown.
Decide partial-capacity reductions or full closures as explicit modeling assumptions and keep those separate from the observed incident evidence.
Merge overlapping reports on the same model link and direction; opposite directions are separate restrictions.
Hourly overlap CSV counts incident tickets active in each hour, not observed simultaneous road closures.

PRIOR VALIDATION MATERIAL FOUND
The saved July notebook includes an attempted match to 11 briefing examples; its saved output is zero matches.
A preexisting workbook has 69 incident rows, a NOAA comparison sheet and precipitation sheets; the briefing PDF includes a July 8 example.
These demonstrate that a validation exercise was started, not a completed event-by-event verified closure inventory.
The 64 preexisting NOAA July 8 flood/flash-flood narratives are included as independent storm context, not paired confirmed matches.
NOAA's EST-5 time convention is standard time: convert to UTC with -05:00, then to daylight time; do not relabel it as EDT.
The April 2026 future-scenario memo discusses depth-based assumptions rather than July observed closures. Its Day 2 prose says 3.3 feet
while its table says 3.3 inches. Resolve that discrepancy before borrowing its thresholds.
Audit files preserve the prior-source locations, saved notebook checks and this extraction's detailed findings.

VALIDATION OF THIS HANDOFF
The File Geodatabases were written and read back through GDAL/OpenFileGDB; feature counts, schema, coordinate systems and geometry were checked.
One self-intersection in the source City of Frederick polygon was repaired; its area change is less than 0.000001 square metre.
ArcGIS Pro is installed here but its license is not initialized, so no Pro project (.aprx) or layer package was created or certified in Pro.
The GIS team can add these standard geodatabases directly. Online service URLs are listed for layers which the original HTML loaded live.
