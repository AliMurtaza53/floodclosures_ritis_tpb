from pathlib import Path
import pandas as pd,json,hashlib,shutil
OUT=Path(__file__).resolve().parents[1];ROOT=OUT.parents[1];D=OUT/'deliverables'
def sha(f):
 h=hashlib.sha256()
 with open(f,'rb') as stream:
  for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
 return h.hexdigest()
inp=json.loads((OUT/'sources/input_workbook.json').read_text(encoding='utf-8'))
inventory=[]
files=[Path(inp['source']['workbook']),ROOT/'TPB_share_Dec/july_8_2019_dmv_flood_road_closures_v2.csv',ROOT/'TPB_share_Dec/mwcog_tpb_travel_model_v2.3.78_user_guide_v5_full.pdf',ROOT/'rclosures/overnight/ritis_flood/outputs/ritis_flood_events.parquet']
files+=list((ROOT/'TPB_ArcGIS/tpb_MODEL_ROADS').glob('TRueShape2050.*'))+list((ROOT/'rclosures/projectdata/july82019').glob('*.csv'))+list((ROOT/'rclosures/projectdata/external_raw/noaa_stormevents').glob('*d2019*.csv.gz'))
files+=list((ROOT/'rclosures/projectdata/external_raw/boundary/Regional_Boundaries.gdb').glob('*'))
for f in files:
 if f.is_file():inventory.append({'source_path':str(f),'bytes':f.stat().st_size,'sha256':sha(f)})
pd.DataFrame(inventory).to_csv(D/'source_inventory.csv',index=False)
R=D/'reproduction';R.mkdir(exist_ok=True)
for f in (OUT/'analysis').glob('*.py'):shutil.copy2(f,R/f.name)
for f in (OUT/'analysis').glob('*.mjs'):
 if f.name=='build_workbook.mjs':shutil.copy2(f,R/f.name)
for f in ['memo_content.json','source_summary.json','model_matching_summary.json']:shutil.copy2(OUT/'analysis'/f,R/f)
shutil.copy2(OUT/'sources/input_workbook.json',R/'input_workbook.json')
a=pd.read_pickle(OUT/'analysis/combined.pkl')
a.groupby(['state','tpb_member']).agg(records=('case_id','size'),distinct_coordinate_road_sites=('site_key','nunique'),positive_maximum_lane_reports=('lane_evidence','sum')).reset_index().to_csv(D/'reporting_group_and_location_jurisdiction.csv',index=False)
README='''JULY 8, 2019 FLOOD EVIDENCE AND MODEL-LINK CANDIDATES
Prepared December 2, 2026. This folder is self-contained for review in Excel and ArcGIS Pro.

START HERE
1. Read July8_2019_evidence_memo.pdf (three-page findings and methods).
2. Open July8_2019_flood_evidence.xlsx. Its five sheets are agency reports (69), NOAA (64), Waze (2390), Combined evidence (69 agency-anchored rows), and Model link mapping (574 candidate pairs plus 7 explicitly unmatched rows).
3. In ArcGIS Pro, Add Data > browse July8_2019_flood_evidence.gdb. No HTML files, online services, source-path connections or scripts are needed to view these data. Do not rename or separate individual files inside the .gdb directory.

GEODATABASE CONTENTS
agency_reports_with_evidence: 69 source points with derived fields, matching categories and supporting evidence IDs.
noaa_storm_events: 64 approximate event points; original end coordinates and narratives retained.
waze_flood_reports: 2390 retained explicit flood reports; report lifecycle does not establish closure duration.
news_support_supplied_status: 60 supplied news records with coordinates, original status, time precision and URLs.
news_all_supplied_records: all 72 supplied news records, including 12 without coordinates. Those 12 are not assigned invented point locations and do not enter spatial candidate matching.
model_network_reference: 52908 supplied model links in a common projected CRS; original LinkID/ANode/BNode attributes retained. This includes connectors and future-coded links for reference.
agency_model_link_candidates: 574 case/link pairs, one geometry per candidate pair. A model link can appear repeatedly for different agency cases. These are alternatives, not 574 accepted closures.
candidate_link_period_review: 2296 rows, one candidate pair per AM/MD/PM/NT period. Verified lanes closed and scenario remaining lanes are NULL deliberately.
supporting_evidence_associations: candidate evidence links, with distance, association and time rules.
TPB_member_boundaries: jurisdiction reference only. Turn off selectable status in ArcGIS Pro's List By Selection if it interferes with road selection. One source City of Frederick ring self-intersection was repaired on the output copy with make_valid; area change is negligible and no agency point membership changed (boundary_geometry_repairs.json). Source geometry is unchanged.
Spatial CRS is NAD83 / UTM zone 18N (EPSG:26918), units metres. Original input CRS and IDs are preserved by source provenance and model fields. Timestamps in geodatabase attributes are ISO strings with offsets so ArcGIS does not silently reinterpret them. Excel dates display EDT wall-clock times; archived timestamp strings retain their original offsets/precision.

JOIN KEYS AND IMPORTANT FIELD MEANINGS
case_id joins agency points, candidate links, association records and period records. It is a stable ID within this extraction; source_excel_row maps it to the specified worksheet.
noaa_id identifies NOAA EVENT_ID, not a distinct independent witness. episode_id may group many events.
waze_id identifies a retained input row. report_group uses connected starts within 200 m and 30 minutes; groups can chain and are not unique observers.
news record_id links to supplied_news_ids. Preserve verification_status and use_in_validation; they are supplied labels, not reverified certifications from this analysis.
model_link_id matches model_network_reference.LinkID. A/B node IDs and geometries identify direction. Duplicate A/B pairs exist, so LinkID is the primary network identifier. ArcGIS OBJECTID/FID is not a portable join key.
state is a REPORTING SYSTEM GROUP derived from VADOT/MDDOT/DCDOT, not the physical location state. county_reported/state_reported are uncorrected source text. tpb_member is the smallest intersecting supplied member polygon, preferring city polygons by area; inside_tpb flags the 63 in-region and 6 out-of-region source records.
start_local/closed_local are incident ticket start/end, not verified road closure/reopening. Original workbook resolution is one minute; archive_started/updated/ended preserve finer source timestamps. Event-family IDs are inferred from the archived expanded-record naming convention, not certified independent event IDs.
max_lanes_closed is the positive maximum reported in the specified worksheet. archive_lanes_blocked is a different archived field. All 27 positive maxima conflict with that other field; do not overwrite either or assume zero means no flooding.
best_model_* fields are DIAGNOSTIC, including for unresolved cases. preferred_candidate_ids is blank if no supported candidate. Multiple candidate IDs remain alternatives; no unique match is implied. Match category addresses geographic support only, not closure validity.
rank_cost/candidate_order are matching diagnostics, not hazard scores or closure rankings. support_rank is an internal category ordering, not statistical confidence.
model_am_lanes/model_pm_lanes use AMLane/PMLane; midday/night use OPLane. Restriction code 9 means closed/transit-only in the guide. FType=0 centroid placeholders (including 7-lane values) are excluded from candidate matching.
Future NetYear/ProjectID coding is retained as supplied and flagged. No 2019 network reconstruction is inferred.

MATCHING AND TIME RULES
Eligible candidates: LType H and FType 1..6, 31751 links. Retrieve within 500 m; retain up to 12 comparison candidates per case. Strong: direct route/street + compatible local tangent direction + distance <=60.96 m. Provisional: direct name <=150 m with unresolved direction/offset, or nearby-name hints <=150 m. A hint is not a certified route-to-street crosswalk. Virginia RT/VA prefixes are normalized only within Virginia for identical route numbers. I-95/I-495 mismatches may be concurrency; they are left unresolved rather than declared spatial errors.
Local tangent uses A-to-B geometry around the point projection. Reciprocal reversed-node geometries and node endpoint consistency are checked; raw N/R and one-way codes are not assumed to encode compass direction. Endpoint checks for every retained candidate are in model_geometry_endpoint_check.csv. Road curvature, ramps, intersections, parallel roads and unknown source direction still require inspection.
Period windows are July 8 AM06-09, MD09-15, PM15-19, NT19 through July9 06 EDT. Half-open interval intersection in minutes; touching a boundary alone is not overlap. NT includes the next morning by model-day convention. Period counts are records touching a period, not peak simultaneous closures. Full closing dates are retained, including July9/11.
NOAA source EST-5 is fixed UTC-5, converted to EDT. All 64 original begin and end timestamps match raw NCEI. Derived spreadsheet epoch start/end fields were ignored. Match window +/-60 min, distance <=1 km or same-road narrative candidate <=5 km. Nearby-weather-only matches are distinct from same-road candidates. NOAA point/end point geometry is approximate; narratives may describe multiple places.
Waze reports must explicitly identify flooding and overlap July8. Primary agency matches: <=200 m, report lifecycle overlap +/-30 min; <=500 m shown as sensitivity only. Same-road candidates are distinguished from road-unverified proximity. Neither group size nor reliability/confidence is used as independent witness count, lane closure evidence or reopening evidence.
News: only July8 first-documentation dates with supplied coordinates enter candidate associations; <=500 m or road-name candidate <=5 km. Dates and matching names do not reconcile a precise closure interval. All original news, including later damage/repair, nongeocoded or unverified entries, remain in the separate CSV and complete geodatabase table. LSR-derived stories and NCEI may reuse the same underlying observation; no independence is assumed.
Road names for evidence associations can use reported roads, diagnostic model names or nearby reference hints; therefore every association is a candidate and can be a false match. Source IDs, distances and text are supplied for adjudication. No evidence source overwrites agency ticket times automatically.

SCENARIO USE
This package supports review and evidence tracing. Confirm location/stretch, directional movement, actual restriction interval and affected lanes before coding capacity. A point cannot establish the entire flooded link length. Do not sum duplicate directional/family entries or different data sources as independent closures. Missing verified lane parameters are blank, not zero. Absence of NOAA/Waze/news is not proof a road was open. Use only inside_tpb cases for a strictly TPB-bound scenario unless the modeler explicitly includes external links.

REPRODUCTION AND PROVENANCE
Source inventory contains exact paths, byte sizes and SHA-256 hashes of workbook, agency archive, Waze exports, NCEI archive, news CSV, model shapefile components, boundary files and guide. Source files are unchanged. Reproduction scripts reflect this machine's folder layout, Python GIS packages and bundled spreadsheet/document runtime; relocate paths before running elsewhere. Viewing final outputs does not require those environments. The five-sheet workbook is authored with @oai/artifact-tool; Python is used for source extraction/GIS analysis and read-back validation. Memo is also available as an editable Page: https://chatgpt.com/space/page_a14e1c2943b88191957dcbaf036a7769
'''
(D/'README_START_HERE.txt').write_text(README,encoding='utf-8')
cols=[]
for name in ['agency','noaa','waze','news','model_link_candidates','combined']:
 d=pd.read_pickle(OUT/'analysis'/f'{name}.pkl')
 for col in d.columns:cols.append({'dataset':name,'field':col,'pandas_type':str(d[col].dtype),'non_null_rows':int(d[col].notna().sum()),'rows':len(d)})
pd.DataFrame(cols).to_csv(D/'field_inventory.csv',index=False)
print('README, source hashes and reproduction files completed:',len(inventory),'source files')
