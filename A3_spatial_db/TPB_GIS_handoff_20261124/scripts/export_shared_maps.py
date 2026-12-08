"""Export the five delivered HTML maps to GIS layers. Reads the delivered files, not rebuilt HTML."""
from common import *
import shutil

def split_fc(fc,prefix,source,description,db='shared_maps.gdb'):
    groups={}
    for f in fc['features']:
        if not f.get('geometry'):continue
        kind=f['geometry']['type'].replace('Multi','').lower()
        groups.setdefault(kind,[]).append(f)
    for kind,feats in groups.items():
        write_layer(from_fc({'features':feats}),f'{prefix}_{kind}',source,description,db)

def main():
    p=SHARED/'04_flood_history_roadways'
    fc=read_js(p/'data_v3/flood_history_segments.js')
    write_layer(from_fc(fc),'flood_history_links',p/'data_v3/flood_history_segments.js',
        'Exact 1,588 features and rounded attributes embedded in delivered map; composite_score controls hollow purple outline.')
    pd.DataFrame([{'member':m['member'],'segments_with_reports':m['segments_with_reports'],**v}
        for m in fc['by_member'] for v in m['top']]).to_csv(OUT/'tables/flood_history_top_three_by_member.csv',index=False)
    fc=read_js(p/'data_v2/flood_reports.js')
    write_layer(from_fc(fc),'flood_history_report_points',p/'data_v2/flood_reports.js',
        'Exact 3,898 agency flood reports shown; reported points, not snapped to a model road or evidence of total closure.')
    fc=read_js(p/'data_v2/storm_events.js')
    write_layer(from_fc(fc),'federal_flood_context',p/'data_v2/storm_events.js',
        'Exact 2,078 located flood/flash-flood/heavy-rain/coastal records embedded in shared maps; 2,611 is source total, not point count.')
    # Use the full-resolution member boundaries for GIS; preserve the simplified displayed ones separately.
    for layer in ['TPBMember','TPBMember_Boundary','COG_Boundary']:
        g=gpd.read_file(REGIONAL,layer=layer);g.geometry=force_2d(g.geometry)
        write_layer(g,{'TPBMember':'tpb_members','TPBMember_Boundary':'tpb_outer_boundary','COG_Boundary':'legacy_cog_boundary'}[layer],
            f'{REGIONAL}/{layer}','Original reference polygons. In ArcGIS Pro turn off selection and popups for this layer.')
    write_layer(from_fc(read_js(p/'data_v2/tpb_members.js')['members']),'members_as_displayed',p/'data_v2/tpb_members.js',
        'Simplified polygons actually used by flood-history HTML, retained for exact visual reference.')
    # Every cached risk attribute joins by stable segment ID to the actual base geometry.
    roads=gpd.read_parquet(ROOT/'rclosures/projectdata/external_raw/tpb_roads/tpb_roads_resilience.parquet')
    scores=pd.read_parquet(ROOT/'rclosures/overnight/ritis_flood/ref/road_flood_scores.parquet')
    roads=roads.merge(scores,on='seg_guid',how='left',validate='one_to_one',suffixes=('_base',''))
    missing=scores[~scores.seg_guid.isin(roads.seg_guid)]
    missing.to_csv(OUT/'audit/risk_service_ids_without_local_geometry.csv',index=False)
    write_layer(roads,'tpb_roads_with_flood_risk','TPB cached roads parquet + road_flood_scores.parquet joined on seg_guid',
        'All local TPB links and cached Fathom-informed risk scores for seven scenario-year combinations plus coastal/riverine and sea-level rise. '
        '105,336 geometries; service cache has 105,355 IDs; 19 service-only IDs listed separately, geometry not invented.')
    # TRIP: capture embedded geometry, all project attributes, all area-program footprints and R flags.
    page=SHARED/'05_trip_projects/trip_projects_map_v2.html'
    mapped=read_js(page,'MAPPED');foot=read_js(page,'FOOTPRINTS');aw=read_js(page,'AREAWIDE')
    split_fc(mapped,'trip_assets',page,'Actual mapped asset positions/alignments. review field is the red R note requiring confirmation.')
    split_fc(foot,'trip_program_footprints',page,'Program coverage only; these geometries do not identify the exact assets being improved.')
    master=pd.read_csv(ROOT/'trip_projects/trip_projects_attributes.csv').set_index('project_uid')
    mp={f['properties']['project_uid']:f['properties'] for f in mapped['features']}
    ap={v['project_uid']:v for v in aw}
    records=[]
    for uid,row in master.iterrows():
        more=mp.get(uid,ap.get(uid,{}))
        records.append({'project_uid':uid,**row.to_dict(),**more,
            'spatial_representation':'asset_geometry' if uid in mp else 'program_footprint' if ap.get(uid,{}).get('outcome')=='proxy' else 'listed_only'})
    reg=pd.DataFrame(records)
    reg.to_csv(OUT/'tables/trip_all_40_projects.csv',index=False)
    write_layer(reg,'trip_all_projects_register','Original full project attributes + delivered HTML geometry/program classification',
        'All 40 unique project IDs: 26 asset geometries, 13 program footprints, 1 listed-only (trip_013 shelters).')
    # Roadway hazard briefing: its downloadable map points are compact display records (no event IDs or precise timestamps).
    p=SHARED/'03_roadway_hazard_briefing'
    events=read_js(p/'assets/events_by_year.js','EVENTS_BY_YEAR')
    labels=read_js(p/'assets/events_by_year.js','HAZARD_LABELS')
    rows=[]
    for year,pts in events.items():
        for i,(lat,lon,code,duration) in enumerate(pts,1):
            rows.append({'display_id':f'{year}_{i}','year':int(year),'latitude':lat,'longitude':lon,
                'hazard_code':code,'hazard':labels[code],'display_duration_hours':duration,
                'position_precision':'display rounded to 4 decimal degrees','record_role':'agency hazard briefing display point'})
    data=pd.DataFrame(rows)
    write_layer(gpd.GeoDataFrame(data,geometry=gpd.points_from_xy(data.longitude,data.latitude),crs=4326),
        'hazard_briefing_display_points',p/'assets/events_by_year.js',
        'Exact year-slider points from shared map. Display-rounded and stripped of event IDs, onset times and original narratives; unsuitable for closure inference.')
    summary=read_js(p/'assets/summary.js','BRIEFING_SUMMARY')
    (OUT/'source_records/briefing_summary_as_shared.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    # Atlas geolocations are estimated from narrative/zone centroids, not recorded thermometer/tide-gauge coordinates.
    p=SHARED/'02_hazard_memory_atlas'
    for file,layer,desc in [('coastal_flood_geolocated.js','atlas_coastal_geolocated',
        'Estimated coastal-flood point positions inferred from narratives/landmarks; preserve geocode_method/confidence.'),
        ('heat_geolocated.js','atlas_heat_zone_centroids','Heat placed at forecast-zone/jurisdiction centroids; not exact event locations.')]:
        write_layer(from_fc(read_js(p/file)),layer,p/file,desc)
    stats=read_js(p/'jurisdiction_stats.js')
    (OUT/'source_records/atlas_jurisdiction_statistics_as_shared.json').write_text(json.dumps(stats,indent=2),encoding='utf-8')
    # Live NOAA service used by the Atlas, queried with exactly the region/year filters in delivered page.
    service_path=OUT/'source_records/atlas_storm_service_export.json'
    service=json.loads(service_path.read_text(encoding='utf-8'))
    placed=[];unplaced=[]
    for f in service['features']:
        a=f['attributes'];g=f.get('geometry')
        if g and g.get('x') is not None and g.get('y') is not None:
            placed.append({'type':'Feature','properties':a,'geometry':{'type':'Point','coordinates':[g['x'],g['y']]}})
        else:unplaced.append(a)
    write_layer(from_fc({'features':placed}),'atlas_storm_reported_points',service['source'],
        'Live-service download 2026-11-24 using delivered Atlas region and 1996-2024 filters. Not a frozen October source. '
        'Do not add coastal/heat centroid records again without filtering original EVENT_TYPE; original no-geometry records remain in a table.')
    write_layer(pd.DataFrame(unplaced),'atlas_events_without_coordinates',service['source'],
        'All service records without geometry: retained as table, not given invented positions.')
    pd.DataFrame(unplaced).to_csv(OUT/'tables/atlas_events_without_coordinates.csv',index=False)
    # Climate panels are charts. Include original tabular inputs rather than pretending the images are rasters.
    climate=ROOT/'climate_explorer/data'
    annual=pd.read_csv(climate/'compiled_climate_data.csv')
    write_layer(annual,'climate_annual_values',climate/'compiled_climate_data.csv',
        'Annual observed, hindcast and projected heat/precipitation values; join Jurisdiction to member NAME. RCP 4.5/8.5 climate projections, not Fathom flood risk.')
    annual.to_csv(OUT/'tables/climate_annual_values.csv',index=False)
    for f in climate.glob('*-annual-*.csv'):
        dest=OUT/'source_records/climate_raw';dest.mkdir(exist_ok=True);shutil.copy2(f,dest/f.name)
    members=gpd.read_file(REGIONAL,layer='TPBMember')
    names=set(annual.Jurisdiction)
    lookup={name.split(',')[0].strip():name for name in names}
    members['Jurisdiction']=members.NAMELSAD.str.strip().map(lookup)
    # City/county labels in compiled table already match NAMELSAD; log any mismatch.
    cg=members[members.Jurisdiction.isin(names)].copy()
    assert len(cg)==7, 'All seven climate reporting geographies must match'
    write_layer(cg,'climate_reporting_geographies',REGIONAL,'The seven climate-chart jurisdictions; use equal weighting across jurisdictions for regional panel as in original script.')
    for index in ['01_climate_outlook','03_roadway_hazard_briefing']:
        for f in (SHARED/index).rglob('*.png'):
            dest=OUT/'reference_figures'/index;dest.mkdir(exist_ok=True);shutil.copy2(f,dest/f.name)
    shutil.copy2(ROOT/'climate_explorer/climate_pipeline_v4.py',OUT/'source_records/climate_plot_method.py')
    save_inventory('shared_map_layers.json')
    print('CLIMATE',names,'matched',set(cg.Jurisdiction))
    print('TRIP',reg.spatial_representation.value_counts().to_dict())
    print('RISK local roads',len(roads),'missing scores',int(roads['name'].isna().sum()),'unrepresented service IDs',len(missing))

if __name__=='__main__':main()
