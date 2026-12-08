"""Create inventories, source evidence, symbology guide and handoff notes."""
from common import *
import shutil,hashlib,zipfile,xml.etree.ElementTree as ET

def main():
    # Author's preexisting corroborating storm records, kept distinct from the incident-export evidence.
    od=Path(r'C:\Users\akothaw\OneDrive - George Mason University - O365 Production\Research\MWCOG\OneDrive_1_9-9-2026')
    case_source=od/'Road Closure Analysis/Step0_RITISreview/archive/cog_events_2019-07-08_NOAA.csv'
    n=pd.read_csv(case_source)
    n['time_note']='NOAA EST-5 values are standard time; convert with UTC-05:00 then to EDT. Do not simply relabel as EDT.'
    write_layer(gpd.GeoDataFrame(n,geometry=gpd.points_from_xy(n.BEGIN_LON,n.BEGIN_LAT),crs=4326),
        'federal_storm_context_july8',case_source,
        '64 preexisting July 8 NOAA flood/flash-flood narratives. Independent weather corroboration; not a row-by-row validation of incident locations or closure duration.',db='july2019_evidence.gdb')
    n.to_csv(OUT/'tables/july2019_federal_storm_context.csv',index=False)
    closure=n[n.EVENT_NARRATIVE.fillna('').str.contains(r'\bclosed\b|\bclosure\b',case=False,regex=True)]
    closure.to_csv(OUT/'audit/july2019_weather_narratives_mentioning_closures.csv',index=False)
    save_inventory('july2019_context_layers.json')
    # Keep exact raw July source rows and selected old outputs for traceability.
    directory=ROOT/'rclosures/projectdata/july82019'
    raw=OUT/'source_records/july2019_raw';raw.mkdir(exist_ok=True)
    for f in directory.glob('*.csv'):shutil.copy2(f,raw/f.name)
    old=OUT/'source_records/july2019_original_outputs';old.mkdir(exist_ok=True)
    for name in ['july8_dot_candidate_events.csv','july8_flood_related_dot_candidate_events.csv','candidate_type_crosstab.csv']:
        shutil.copy2(directory/'outputs'/name,old/name)
    notebook=ROOT/'rclosures/rclosures/notebooks/03_july8_2019_case_study.ipynb'
    nb=json.loads(notebook.read_text(encoding='utf-8'))
    evidence=[]
    for i,c in enumerate(nb['cells']):
        code=''.join(c.get('source',[]))
        out=[]
        for o in c.get('outputs',[]):
            text=''.join(o.get('text',[])) or ''.join(o.get('data',{}).get('text/plain',[]))
            if text:out.append(text[:6000])
        if any(x in code for x in ['slide_matches','flood_terms','duration_min','primary_window','COG Boundary','Slide Text Match']):
            evidence.append({'cell':i,'source':code,'saved_text_outputs':out})
    (OUT/'audit/prior_notebook_checks.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
    shutil.copy2(ROOT/'rclosures/rclosures/scripts/build_july8_case_notebook.py',OUT/'source_records/prior_july_notebook_method.py')
    references=[
      {'purpose':'Preexisting incident review workbook','source':str(od/'Road Closure Analysis/Step0_RITISreview/RITIS_SampleFloodEvents.xlsx'),
       'finding':'69 incident rows on sheet 2; separate NOAA records and precipitation sheets. No completed per-incident confirmation field identified.'},
      {'purpose':'Preexisting briefing slides','source':str(od/'Road Closure Analysis/Step0_RITISreview/PasteventsForValidation_2019.pdf'),
       'finding':'44-page briefing; page 20 contains July 8, 2019 example. No completed incident-by-incident validation checklist identified.'},
      {'purpose':'Modeling methodology','source':str(od/'Inland Flooding TDM/TPB Inland Flooding TDM Analysis_Methodology Memo_04.14.2026 (1).docx'),
       'finding':'Future 2050 depth-based assumptions, not observed July 2019 closure validation. Text says Day 2 threshold 3.3 feet but table prints 3.3 inches; resolve before reusing.'},
      {'purpose':'Backup identity','source':r'C:\Users\akothaw\OneDrive - George Mason University - O365 Production\BACKUPS\rclosures (1).zip',
       'finding':'All 12 files under projectdata/july82019 were byte-identical to the local rclosures/projectdata/july82019 copy on 2026-11-24.'}]
    (OUT/'audit/prior_evidence_sources.json').write_text(json.dumps(references,indent=2),encoding='utf-8')
    rows=[]
    for inv in ['shared_map_layers.json','july2019_layers.json','july2019_context_layers.json']:
        rows.extend(json.loads((OUT/'audit'/inv).read_text(encoding='utf-8')))
    pd.DataFrame([{k:r[k] for k in ['database','layer','features','geometry','coordinate_system','source','description']} for r in rows]).to_csv(OUT/'LAYER_INVENTORY.csv',index=False)
    fields=[{'database':r['database'],'layer':r['layer'],'field':field,'type':typ,
        'source_field':next((old for old,new in r['field_renames'].items() if new==field),field)} for r in rows for field,typ in r['fields'].items()]
    pd.DataFrame(fields).to_csv(OUT/'FIELD_DICTIONARY.csv',index=False)
    sym=[
      {'map':'Road flooding risk','layer':'tpb_roads_with_flood_risk','field':'fi_2020_riskscore (default); other fi_*_riskscore fields for scenarios',
       'classes':'0 hidden; 0.01-1.99 low; 2.00-2.49 medium; 2.50-3.00 high','colors':'#3A960D; #E59800; #A80000','style':'1.5-point road line'},
      {'map':'Road flood history','layer':'flood_history_links','field':'composite_score','classes':'1;2-3;4-6;7-14;15+',
       'colors':'#C5B3E6;#9E86D0;#7A5BB8;#56379A;#2F1660','style':'6-point purple stroke + 3-point white central stroke; draw risk roads above; same symbol-layer order as HTML'},
      {'map':'TRIP','layer':'trip_assets_linestring; trip_assets_point','field':'phase','classes':'Feasibility & Planning Study;Inspection & Assessment;Engineering & Design;Construction & Capital Rehab',
       'colors':'#1F5A85;#3A6F58;#9A6B16;#8A5438','style':'lines by phase; small 70%-opaque points with dark outline; review field contains R caveat'},
      {'map':'TRIP programs','layer':'trip_program_footprints_*','field':'footprint','classes':'coverage only','colors':'brown dashed outline','style':'Very light polygon fill or no fill. Never interpret as exact project assets.'},
      {'map':'Reference boundaries','layer':'tpb_members;tpb_outer_boundary','field':'NAME','classes':'none','colors':'#6B5B95;#3F2F6B',
       'style':'No polygon fill; disable selection in Contents > List By Selection; exclude from popups.'},
      {'map':'July evidence','layer':'agency_flood_records','field':'evidence_class','classes':'reported_lane_closure;flood_report_no_lane_count;simultaneous_batch_review;weather_alert',
       'colors':'#A80000;#E59800;#6B5B95;#5B6770','style':'Reported incident locations; symbolize evidence separately. Do not draw as confirmed closed links.'}]
    pd.DataFrame(sym).to_csv(OUT/'ARCGIS_SYMBOLOGY.csv',index=False)
    service=[
      {'map':'Atlas','purpose':'Live all-hazard Storm Events source','url':'https://services.arcgis.com/jIL9msH9OI208GCb/arcgis/rest/services/NOAA_Storm_Events_Database_1950-2021_v2/FeatureServer/0'},
      {'map':'Road flooding risk','purpose':'Original full road risk source with all scenario fields','url':'https://gis.mwcog.org/wa/rest/services/Hosted/Resilience_Map/FeatureServer/2'},
      {'map':'Inland flood zones','purpose':'Live reference flood-hazard polygons used by shared HTML','url':'https://gis.mwcog.org/wa/rest/services/Hosted/Inland_Flooding/FeatureServer/0'},
      {'map':'Independent July event evidence','purpose':'Official monthly storm narratives; confirms road closures in region, not individual agency match','url':'https://www.weather.gov/media/lwx/stormdata/2019/July2019.pdf'},
      {'map':'Climate outlook','purpose':'Climate Explorer source of annual jurisdiction data','url':'https://crt-climate-explorer.nemac.org/'}]
    pd.DataFrame(service).to_csv(OUT/'SERVICE_CONNECTIONS.csv',index=False)
    README='''TPB GIS handoff - November 24, 2026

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
'''
    (OUT/'README.txt').write_text(README,encoding='utf-8')
    # Hash the exact delivered map/data sources so the recipient can see which snapshot was used.
    manifest=[]
    for f in sorted(SHARED.rglob('*')):
        if f.is_file():manifest.append({'relative_path':str(f.relative_to(SHARED)),'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()})
    pd.DataFrame(manifest).to_csv(OUT/'audit/shared_html_source_hashes.csv',index=False)
    print('Metadata written; July weather narratives mentioning closures:',len(closure))

if __name__=='__main__':main()
