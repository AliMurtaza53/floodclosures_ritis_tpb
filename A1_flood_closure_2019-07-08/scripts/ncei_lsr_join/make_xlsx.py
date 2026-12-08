"""Write the workbook from build_workbook.py output. Run order: python3 -I build_workbook.py && python3 -I make_xlsx.py"""
import json, os, re
from collections import Counter
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "data", "processed")
T = json.load(open(os.path.join(OUT, "_tabs.json"), encoding="utf-8"))
S = json.load(open(os.path.join(OUT, "_stats.json"), encoding="utf-8"))
fj, cs, FJ, CS = T["fj"], T["cs"], T["FJ"], T["CS"]
conf = [r for r in cs if str(r["flag_spatial"]).startswith("COORD_CONFLICT")]
tdiff = [r for r in cs if str(r["flag_time_sync"]).startswith("TIME_DIFFERS")]
single = Counter(r["sources_present"] for r in cs)
def _n(x): return re.sub(r"\s*\(c\)|\bcounty\b|\bcity of\b|[.']", "", x.lower()).strip()
mism = [r for r in cs if _n(r["county"]) != _n(r["tpb_modeled_jurisdiction"])]
assert [r["event_key"] for r in mism] == ["J022", "J058"], mism
outm = [r for r in cs if r["outside_tpb_member_area"] == 1]
qc = S["qc"]; w5 = S["within5"]
ab = S["nAB"]

R = [
("TITLE", "NCEI Storm Events vs NWS Local Storm Reports: flood records, July 8, 2019 (DC, MD, VA)"),
("Purpose", "Compare two official records of the same storm so they can be used as a cross-check and as a secondary validation layer for roadway closure and incident data (RITIS, Waze). The question: do the NWS Local Storm Reports (LSR) and NOAA NCEI Storm Events describe the same flood events, at the same times and places?"),
("Tabs", "README (this tab). Full_Join: a full outer join, one row per matched pair or per unmatched record, with the original fields of both sources side by side. Clean_Subset: the same rows reduced to the key fields (time in UTC and EDT, lat/lon, event type, description) plus match and quality flags."),
("SECTION", "DATA SOURCES"),
("LSR (Iowa Environmental Mesonet)", "Iowa State University IEM archive of NWS Local Storm Reports. Service: https://mesonet.agron.iastate.edu/geojson/lsr.php with sts=2019-07-07T00:00Z, ets=2019-07-10T00:00Z, wfos=LWX,PHI,AKQ,CTP. Kept: typetext FLOOD, FLASH FLOOD, COASTAL FLOOD, states DC, MD, VA. Retrieved 2026-12-08. Reports are preliminary field reports from emergency managers, police, fire, spotters, media and the public."),
("NCEI Storm Events (ArcGIS Living Atlas)", "NOAA NCEI Storm Events Database as hosted by Esri: https://services.arcgis.com/jIL9msH9OI208GCb/arcgis/rest/services/NOAA_Storm_Events_Database_1950-2021_v2/FeatureServer/0. Query: STATE in DC, MARYLAND, VIRGINIA; EVENT_TYPE in Flash Flood, Flood, Coastal Flood; YEAR 2019; MONTH_NAME July; Day 07 to 09. Retrieved 2026-12-08: one live query returned 72 rows with 20 fields (saved as ncei_live_2019-07-08.psv, every row hash-checked against the response). The project extract data/processed/cog_events_2019-07-08.csv (64 rows) is a prior export of the same layer and was only used as a cross-check: all 64 rows are identical to the live pull on all 20 fields. The other 8 live rows are outside that extract because they lie outside the project's old COG boundary (6 Maryland rows in Howard and St. Mary's) or on July 7 outside the project's one-day export (2 Virginia rows, Lynchburg and Appomattox). Those 2 July 7 rows are also outside the study window and the TPB Modeled Area, and are dropped."),
("Scope", "Window: 2019-07-08 05:00 UTC to 2019-07-09 05:00 UTC, which is July 8 in NCEI local standard time and also covers the whole EDT day. Both sources were pulled statewide for DC, MD, VA, then restricted to the TPB Modeled Area (see TPB BOUNDARY AND FLAGS). Event types: Flash Flood, Flood, Coastal Flood."),
("SECTION", "TIME SYNCHRONIZATION"),
("Rule used", "LSR valid time is UTC. NCEI BEGIN_DATE_TIME is local STANDARD time and every row has CZ_TIMEZONE = EST-5, with no daylight saving shift, so NCEI UTC = NCEI time + 5 hours and EDT = NCEI time + 1 hour. The NCEI Event_Start_DateTime epoch field is the same local clock read as if it were UTC (verified on all 72 rows), so it is NOT true UTC; add 5 hours."),
("Empirical check", f"Of the {ab} matched pairs with the same or strongly similar text, the time difference after the +5 h rule is within 5 minutes for {w5['5']}. If the NCEI offset were instead +3, +4, +6 or +7 hours, the number within 5 minutes would be {w5['3']}, {w5['4']}, {w5['6']} and {w5['7']}. So the EST-5 reading is confirmed by the data, not just by the documentation."),
("Other time evidence", "LSR remarks that quote clock times agree with the UTC stamps under UTC-4: Cameron Run '9:50 AM EDT' is stamped 13:50Z, Difficult Run '9:00 AM EDT' is 13:00Z, Accotink '10:05 AM EDT' is 14:05Z. NCEI narratives quote EST (for example Great Mills crest '6 PM EST'), consistent with the +5 rule. Typical trap: converting NCEI with UTC-4 or LSR with UTC-5 shifts times by 1 hour."),
("Batch times", "Many Fairfax closure LSRs share 14:15Z (10:15 EDT). That is the time the report was logged, not the onset. NCEI copies these as 09:15 EST."),
("Day field", "NCEI Day does not always equal the begin date: two events that begin 08-JUL carry Day = 09 (they end on the 9th). Do not filter on Day alone. A check for Day 10 to 15 found no events that begin July 5 to 9, so the pull is complete for July 8 begins."),
("SECTION", "PROJECTION AND GEOMETRY CHECK"),
("Result", "No projection problem. The ArcGIS layer is natively WGS84 (EPSG:4326), geometryType esriGeometryPoint. Queried with outSR=4326 and with the default, the point geometry equals BEGIN_LAT / BEGIN_LON to about 1e-13 degrees on all 72 rows, so attribute coordinates are safe to use directly. LSR lat/lon are WGS84 decimal degrees rounded to 2 decimals (about 1 km), so distances below about 1 km between sources are rounding, not disagreement. (If you request geometry from ArcGIS without outSR in another tool, check that the service has not been served in Web Mercator.)"),
("Coordinate conflicts", f"{len(conf)} matched pairs have points more than 8 km apart. They are flagged COORD_CONFLICT and kept with the NCEI point; the LSR point is given in coord_precision_note. Examples: Falling Creek Rd washout, NCEI places it at Fairland, the LSR at Gaithersburg, about 23 km apart; Gallahan Rd closure, NCEI at Ft Washington Forest, the LSR at Upper Marlboro, about 22 km apart. Text and time are identical, only the point differs. I could not tell which point is right, so verify before spatial use."),
("SECTION", "TPB BOUNDARY AND FLAGS"),
("Rule", "Per project rule (README_BOUNDARIES.md): analysis area is the TPB Modeled Area, because this work feeds the TPB travel demand model. Every spatial feature must fall inside the dissolved Modeled Area. Each record also carries a 1/0 flag, outside_tpb_member_area: 1 = the point is NOT inside any TPB Member jurisdiction, 0 = inside a member. The modeled area is larger than the member area, so flag 1 rows are kept (they are inside the model) but must be reported separately."),
("Authoritative layers", "MWCOG RTDC Boundaries MapServer: layer 0 'Mapping Boundaries - TPB Modeled Area' (26 county and city polygons) https://gis.mwcog.org/wa/rest/services/RTDC/Boundaries/MapServer/0 ; layer 1 'Mapping Boundaries - TPB Members' (22 polygons) https://gis.mwcog.org/wa/rest/services/RTDC/Boundaries/MapServer/1 . Both are natively EPSG:2248 (NAD83 Maryland State Plane, US feet; wkid 102685). The earlier COG_24Agencies footprint (config/ncr_boundary.json) is not used here."),
("Method", "Each point was tested server side: the WGS84 point (inSR 4326) is sent to each layer with spatialRel intersects, so ArcGIS reprojects the point and no boundary geometry is reprojected or simplified locally. Results are in tpb_flags_2019-07-08.psv. A second test with a 1.1 km distance, matching LSR rounding of 0.01 degree, sets near_boundary_1km = 1 when either layer returns a different set of polygons, so the in/out result could change under coordinate rounding. It also fires at borders between two member jurisdictions, so it over-flags on purpose."),
("Result", f"{S['nM']+S['n_only']+S['l_only']} join rows kept, 0 dropped for being outside the Modeled Area after pairing ({S['exN']} NCEI, {S['exL']} LSR). Before pairing, the 2 July 7 Virginia NCEI rows are outside both the window and the Modeled Area. {S['outm']} rows are outside the TPB Members area (outside_tpb_member_area = 1: {', '.join(S['outm_names'])}); the other {S['nM']+S['n_only']+S['l_only']-S['outm']} rows are inside a member jurisdiction (0). near_boundary_1km = 1 on {S['near']} rows."),
("Boundary findings", f"1) One matched pair ({', '.join(S['lsr_outside_modeled'])}) has an LSR point at 39.72, -77.39 that falls just outside the Modeled Area (on the Maryland-Pennsylvania line, an effect of 2-decimal rounding), while the NCEI point of the same event is inside. The row is kept on the NCEI point and column tpb_sources_disagree = 1. 2) {len(mism)} rows have a county label that differs from the polygon the point falls in: {', '.join(r['event_key'] + ' (' + r['county'] + ' label, ' + r['tpb_modeled_jurisdiction'] + ' polygon)' for r in mism)}. J058 is Sykesville, on the Carroll-Howard line (River Road along the South Branch Patapsco). J022 is the New Alexandria stormwater pump station, labeled City of Alexandria by NCEI but located in Fairfax County. Use the polygon for TPB reporting and the label only as a hint. 3) The 6 outside-member rows are all inside the Modeled Area; none is only in an LSR report."),
("Model area note", "The TPB travel model area is larger than the COG member area, the TPB planning area or the MSA; its size is shaped by air quality conformity requirements. It covers about 7 million people, 4 million jobs and 6,800 square miles, and 22 jurisdictions including DC, suburban Maryland, Northern Virginia and one county in West Virginia. Source: Mark S. Moran, An Introduction to the TPB Travel Demand Forecasting Model, COG Cooperative Forecasting and Data Subcommittee, May 8, 2018 (file coop_forec_subc_180508_tpb_tdfm_TemplateB_v5.pdf). That 2018 deck counts 22 jurisdictions while layer 0 holds 26 polygons today; use the service as the current definition."),
("SECTION", "GEOLOCATION (COASTAL FLOOD)"),
("Existing code", "Yes, evidence exists in the project folder: scripts/geolocate_coastal_flood.py, config/potomac_gazetteer.json and outputs data/processed/coastal_flood_geolocated.csv and .geojson. It geolocates zone-coded NCEI Coastal Flood events from narrative landmarks and tide gauges, with a zone shoreline fallback. I did not write a second geolocation step, and no geolocated tab was added."),
("Applied to July 8, 2019", "There is nothing to geolocate for this date. NCEI has no Coastal Flood event in DC, MD or VA on July 8, 2019 (the 2019 Coastal Flood records for these states are in January, August to December; the project file's 2019 rows are all October). The LSR feed has no COASTAL FLOOD, storm surge or tide report for the date either. All "+str(S['nN'])+" NCEI and "+str(S['nL'])+" LSR records already carry point coordinates (NCEI CZ_TYPE = C, county-coded)."),
("SECTION", "FINDINGS ON DATA SIMILARITY"),
("Overlap", f"{S['nL']} LSR flood reports and {S['nN']} NCEI flood events in scope. {S['nM']} pairs matched one to one: {S['nM']} of {S['nN']} NCEI events ({100*S['nM']//S['nN']}%) and {S['nM']} of {S['nL']} LSRs ({100*S['nM']//S['nL']}%). {single['NCEI only']} NCEI events and {single['LSR only']} LSRs have no counterpart."),
("Match quality", f"A identical text: {qc.get('A_identical_text',0)}. B strong (same event, text similarity 0.45 or more, time within 15 min): {qc.get('B_strong',0)}. E gauge same stream (stream gauge reports, narrative differs): {qc.get('E_gauge_same_stream',0)}. D weak (time and place only): {qc.get('D_weak_time_space_only',0)}. All {S['nM']} pairs agree on event type (Flash Flood or Flood) and on county."),
("Interpretation", f"Most NCEI flash flood and flood events for this storm are NWS-entered copies or edits of the LSRs, so the two sources are not independent: {qc.get('A_identical_text',0)} pairs have word-for-word identical text and the same minute. Use them together as one NWS record, not as two confirmations. They differ mainly in (1) precision: NCEI points are 4 decimals and sometimes snapped to a named place, LSR points are 2 decimals; median offset between matched points is {S['med']:.2f} km; (2) stream gauge reports: NCEI records the flood-stage crossing time, the LSR often logs the later observation, so times differ by minutes to hours; (3) a few NCEI-only gauge crest rows and a few LSR-only reports."),
("Time differences", f"{len(tdiff)} matched pairs have a time gap over 15 minutes (flagged TIME_DIFFERS in Clean_Subset). All are stream gauge events, where the event begin and the report time legitimately differ."),
("Use for validation", "These are event reports, not closure records. Roads described as closed, impassable or washed out (about 45 rows by text search for closed, impassable, washout) are the useful ones for checking RITIS and Waze; gauge and rescue rows give timing context. Both sources are under-reporting: a missing report does not mean a road was open."),
("SECTION", "MATCHING METHOD AND FLAGS"),
("Method", "Candidate pairs: text token similarity (Jaccard on road and place words) with distance and time. Accepted if within 8 km and similarity 0.45 or more, or within 5 km and 120 min and similarity 0.25 or more, or similarity 0.6 or more within 15 min up to 50 km, or a stream gauge pair sharing a stream name. One to one greedy assignment by score, with a bonus for the same county. Thresholds are judgment calls; review the D and E rows."),
("Flags (Clean_Subset)", "sources_present: LSR+NCEI, NCEI only, LSR only. match_quality: A, B, C, D, E as above. dt_min_ncei_minus_lsr: minutes, after converting NCEI to UTC. flag_time_sync: OK (within 15 min), TIME_DIFFERS_xmin, or NA_single_source. flag_spatial: <=1km, <=3km, <=8km, COORD_CONFLICT_xkm, or NA_single_source. text_similarity: 0 to 1. outside_tpb_member_area: 1 = not inside any TPB Member jurisdiction (still inside the Modeled Area), 0 = inside a member. tpb_modeled_jurisdiction and tpb_member_jurisdiction: polygon names from the two MWCOG layers. near_boundary_1km: 1 = a polygon edge lies within 1.1 km. tpb_sources_disagree: 1 when the LSR and NCEI points of a pair fall on different sides of a TPB boundary."),
("Clean_Subset columns", "begin_utc / begin_edt: event time (NCEI begin converted per the rule above, or LSR valid time). lat/lon: NCEI BEGIN_LAT/LON when NCEI exists, otherwise LSR lat/lon (see coord_source, coord_precision_note). description: NCEI narrative, or LSR remark when LSR only. reporter: NCEI SOURCE or LSR source."),
("Caveats", "1) NCEI fields retrieved for the 8 extra rows are the 20 columns listed in Full_Join, not all 50. 2) The project's old extract used the COG 24-agency footprint; this workbook uses the TPB Modeled Area, which adds Howard and St. Mary's (and Carroll by label). Those rows carry outside_tpb_member_area = 1. 3) LSRs were pulled for four WFOs; events in other WFO areas (for example RNK) are not in the LSR side. 4) Stream gauge rows are not road closures. 5) Window is UTC based, so reports after 05:00 UTC on July 9 are out."),
("Scripts", "scripts/ncei_lsr_join/ncei_lsr_join.py (loaders, time rule, helpers), build_workbook.py (join, TPB flags, self-checks), make_xlsx.py (this file). Inputs in data/raw_pulls/2019-07-08/ (lsr, ncei_live, tpb_flags). Data checksums were verified against the browser pulls."),
]

wb = Workbook()
ws = wb.active; ws.title = "README"
ws.column_dimensions["A"].width = 30; ws.column_dimensions["B"].width = 140
row = 1
for k, v in R:
    if k == "TITLE":
        ws.cell(row, 1, v).font = Font(bold=True, size=14); row += 2; continue
    if k == "SECTION":
        c = ws.cell(row, 1, v); c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="1F4E78")
        ws.cell(row, 2).fill = PatternFill("solid", fgColor="1F4E78"); row += 1; continue
    ws.cell(row, 1, k).font = Font(bold=True)
    ws.cell(row, 1).alignment = Alignment(vertical="top", wrap_text=True)
    c = ws.cell(row, 2, v); c.alignment = Alignment(vertical="top", wrap_text=True)
    ws.row_dimensions[row].height = max(15, 15 * (len(v) // 125 + 1))
    row += 1

def sheet(name, cols, rows, widths):
    s = wb.create_sheet(name)
    s.append(cols)
    for c in s[1]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="1F4E78"); c.alignment = Alignment(wrap_text=True, vertical="top")
    for r in rows:
        s.append([r.get(c) for c in cols])
    s.freeze_panes = "B2"; s.auto_filter.ref = s.dimensions
    for i, c in enumerate(cols, 1):
        s.column_dimensions[get_column_letter(i)].width = widths.get(c, 14)
    return s

wide = {"lsr_remark": 60, "ncei_narrative": 60, "description": 70, "coord_precision_note": 40, "lsr_place": 22, "ncei_begin_location": 22, "match_quality": 28, "flag_time_sync": 22,
        "flag_spatial": 20, "lsr_product_id": 34, "place": 22, "county": 16, "begin_utc": 17, "begin_edt": 17, "lsr_valid_utc": 17, "lsr_valid_edt": 17, "ncei_begin_utc": 17,
        "ncei_begin_edt": 17, "ncei_end_utc": 17, "ncei_begin_local_est": 19, "match_status": 14}
sheet("Full_Join", FJ, fj, wide)
sheet("Clean_Subset", CS, cs, wide)
for s in (wb["Full_Join"], wb["Clean_Subset"]):
    for r in s.iter_rows(min_row=2):
        for c in r:
            if isinstance(c.value, str) and len(c.value) > 70: c.alignment = Alignment(wrap_text=False)
path = os.path.join(OUT, "NCEI_vs_LSR_flood_2019-07-08.xlsx")
wb.save(path)

# self-check: reload and verify
from openpyxl import load_workbook
w2 = load_workbook(path)
assert w2.sheetnames == ["README", "Full_Join", "Clean_Subset"]
assert w2["Full_Join"].max_row - 1 == len(fj) == w2["Clean_Subset"].max_row - 1 == len(cs)
txt = " ".join(str(c.value) for ws_ in w2 for r in ws_.iter_rows() for c in r if c.value is not None)
assert not re.search("[–—]", txt), "dash found"
print("ok", path, len(fj), "rows;", dict(single), "conflicts", [(r["event_key"], r["flag_spatial"]) for r in conf], "time-differs", len(tdiff))
