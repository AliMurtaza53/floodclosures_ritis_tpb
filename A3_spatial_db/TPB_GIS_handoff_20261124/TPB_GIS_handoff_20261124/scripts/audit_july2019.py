"""Rebuild July 8 incident evidence from raw archived exports; do not infer full closure."""
from common import *
import hashlib

def parse_minutes(text):
    matches=re.findall(r'(\d+(?:\.\d+)?)\s*(days?|hours?|hrs?|minutes?|mins?|seconds?|secs?)',str(text).lower())
    return sum(float(n)*(1440 if u.startswith('day') else 60 if u.startswith(('hour','hr')) else 1/60 if u.startswith(('second','sec')) else 1) for n,u in matches) if matches else np.nan

def main():
    directory=ROOT/'rclosures/projectdata/july82019'
    raw=[]
    for f in sorted(directory.glob('*.csv')):
        x=pd.read_csv(f);x['source_file']=f.name;x['source_row']=np.arange(2,len(x)+2)
        x['case_id']=[f'{f.stem}_{n}' for n in x.source_row];raw.append(x)
    d=pd.concat(raw,ignore_index=True)
    for src,col in [('Start time','start'),('Closed time','end')]:
        d[col]=pd.to_datetime(d[src],format='mixed',errors='coerce',utc=True).dt.tz_convert('America/New_York')
    t0=pd.Timestamp('2019-07-08',tz='America/New_York'); t1=t0+pd.Timedelta(days=1)
    d['overlaps_day']=d.start.lt(t1)&(d.end.gt(t0)|d.end.isna())
    textcols=['Standardized Type','Agency-specific Type','Agency-specific Sub Type','Location','EDC Incident Type']
    text=d[textcols].fillna('').astype(str).agg(' '.join,axis=1).str.lower()
    d['flood_evidence']=text.str.contains(r'\bflood(?:ing|ed)?\b|\bhigh water\b|standing water|water over|ponding',regex=True)
    d['is_agency']=d.Agency.fillna('').str.upper().ne('WAZE')&d.Agency.notna()
    valid=d.Latitude.between(-90,90)&d.Longitude.between(-180,180)
    geom=gpd.GeoSeries(gpd.points_from_xy(d.Longitude,d.Latitude),crs=4326)
    b=gpd.read_file(REGIONAL,layer='TPBMember_Boundary').to_crs(4326)
    bound=force_2d(b.geometry).union_all()
    d['in_tpb']=valid&geom.intersects(bound)
    selection=d.overlaps_day&d.flood_evidence&d.in_tpb
    context=d.loc[selection&~d.is_agency].copy()
    a=d.loc[selection&d.is_agency].copy()
    a['start_local']=a.start.dt.strftime('%Y-%m-%dT%H:%M:%S%z')
    a['end_local']=a.end.dt.strftime('%Y-%m-%dT%H:%M:%S%z')
    a['start_utc']=a.start.dt.tz_convert('UTC').dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    a['end_utc']=a.end.dt.tz_convert('UTC').dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    a['incident_minutes']=(a.end-a.start).dt.total_seconds()/60
    a['duration_label_minutes']=a['Duration (Incident clearance time)'].map(parse_minutes)
    a['duration_difference_minutes']=a.incident_minutes-a.duration_label_minutes
    a['lane_count']=pd.to_numeric(a['Max Lanes Closed'],errors='coerce')
    a['lane_evidence']=a.lane_count.gt(0)
    a['alert_only']=a['Agency-specific Type'].fillna('').str.contains('weather service alert|warning|watch',case=False,regex=True)
    # Identify simultaneous stamps in the COMPLETE source sample (before region and subtype filters).
    agency_all=d[d.is_agency].copy(); agency_all['onset_minute']=agency_all.start.dt.floor('min')
    bulk=agency_all.groupby(['Agency','onset_minute']).size().rename('simultaneous_agency_reports')
    a['onset_minute']=a.start.dt.floor('min')
    a=a.join(bulk,on=['Agency','onset_minute'])
    a['batch_stamp_review']=a.simultaneous_agency_reports.ge(20)
    a['location_review']=a.Road.isna()|a.Location.fillna('').str.contains('unknown location',case=False)
    a['evidence_class']=np.select([a.alert_only,a.batch_stamp_review,a.lane_evidence],
        ['weather_alert','simultaneous_batch_review','reported_lane_closure'],default='flood_report_no_lane_count')
    a['full_road_closure_confirmed']=False
    a['model_link_match_status']='not matched to travel demand network'
    a['model_from_node']=pd.Series(index=a.index,dtype='string')
    a['model_to_node']=pd.Series(index=a.index,dtype='string')
    a['capacity_change_percent']=np.nan
    a['speed_change_mph']=np.nan
    a['closure_start_confirmed']=pd.Series(index=a.index,dtype='string')
    a['closure_end_confirmed']=pd.Series(index=a.index,dtype='string')
    a['time_interpretation']='incident ticket interval; road closure times not verified'
    a['record_status_interpretation']='Open/Closed=incident ticket status, not road passability'
    # Original output reconciliation, using original raw text and coordinates, not invented event IDs.
    original=pd.read_csv(directory/'outputs/july8_flood_related_dot_candidate_events.csv')
    keys=['Agency','Start time','Location','Latitude','Longitude']
    def keyset(frame): return {tuple(str(v) for v in row) for row in frame[keys].fillna('').itertuples(index=False,name=None)}
    oldkeys=keyset(original)
    a['in_original_flood_output']=[tuple(str(v) for v in row) in oldkeys for row in a[keys].fillna('').itertuples(index=False,name=None)]
    # Spatial membership: prefer the smallest jurisdiction at each point (city inside county).
    members=gpd.read_file(REGIONAL,layer='TPBMember').to_crs(26918)
    members.geometry=force_2d(members.geometry);members['member']=members.NAMELSAD.str.strip();members['area']=members.area
    ap=gpd.GeoDataFrame(a.copy(),geometry=gpd.points_from_xy(a.Longitude,a.Latitude),crs=4326).to_crs(26918)
    hit=gpd.sjoin(ap[['case_id','geometry']],members[['member','area','geometry']],how='left',predicate='intersects')
    hit=hit.sort_values(['case_id','area']).drop_duplicates('case_id').set_index('case_id')['member']
    a['member']=a.case_id.map(hit)
    # Nearby TPB network candidates are offered for inspection, never automatically as model-link closures.
    roads=gpd.read_parquet(ROOT/'rclosures/projectdata/external_raw/tpb_roads/tpb_roads_resilience.parquet')[['seg_guid','geometry']].to_crs(26918)
    names=pd.read_parquet(ROOT/'rclosures/overnight/ritis_flood/ref/road_flood_scores.parquet')[['seg_guid','name']]
    roads=roads.merge(names,on='seg_guid',how='left')
    near=gpd.sjoin(ap[['case_id','geometry']],roads,how='inner',predicate='dwithin',distance=60.96)
    road_geoms=gpd.GeoSeries(roads.geometry.loc[near.index_right].values,index=near.index,crs=26918)
    near['distance_m']=near.geometry.distance(road_geoms)
    near=near.sort_values(['case_id','distance_m','seg_guid']);near['candidate_order']=near.groupby('case_id').cumcount()+1
    near=near[near.candidate_order<=5]
    candidates=near.drop(columns=['geometry','index_right']).merge(a[['case_id','Road','Location','Direction','evidence_class']],on='case_id')
    candidates['match_interpretation']='distance candidate only; road name, direction, bridge level and limits require review'
    candidates.to_csv(OUT/'tables/july2019_nearby_road_candidates.csv',index=False)
    candlines=roads.merge(candidates,on=['seg_guid','name'],how='inner')
    write_layer(candlines,'nearby_road_candidates','TPB road network within 60.96 metres; up to 5 nearest per record',
        'Candidate links only, may be cross streets or opposite carriageways; not model network IDs.',db='july2019_evidence.gdb')
    a['nearby_tpb_segments']=a.case_id.map(near.groupby('case_id').size()).fillna(0).astype(int)
    drop=['start','end','onset_minute','overlaps_day','flood_evidence','is_agency','in_tpb']
    output=a.drop(columns=drop)
    output.to_csv(OUT/'tables/july2019_all_agency_flood_records.csv',index=False)
    lanes=output[output.evidence_class=='reported_lane_closure']
    lanes.to_csv(OUT/'tables/july2019_reported_lane_closures_for_review.csv',index=False)
    for subset,name,desc in [(output,'agency_flood_records','All agency flood-tagged or flood-text records active July 8 in TPB.'),
        (lanes,'reported_lane_closures','Positive Max Lanes Closed; not proof of full-road closure or correct model link.')]:
        g=gpd.GeoDataFrame(subset,geometry=gpd.points_from_xy(subset.Longitude,subset.Latitude),crs=4326)
        write_layer(g,name,directory,desc,db='july2019_evidence.gdb')
        if name=='agency_flood_records': g.to_file(OUT/'spatial/july2019_agency_flood_records.geojson',driver='GeoJSON')
    if len(context):
        context=context.drop(columns=['start','end'])
        write_layer(gpd.GeoDataFrame(context,geometry=gpd.points_from_xy(context.Longitude,context.Latitude),crs=4326),
            'crowdsourced_context',directory,'Crowdsourced flood reports; excluded from agency closure evidence.',db='july2019_evidence.gdb')
    # Explicit duration-error audit in the original exported rows.
    original['correct_incident_minutes']=(pd.to_datetime(original.closed_time,format='mixed',utc=True)-pd.to_datetime(original.start_time,format='mixed',utc=True)).dt.total_seconds()/60
    original['correct_label_minutes']=original['Duration (Incident clearance time)'].map(parse_minutes)
    original['duration_export_error']=original.duration_min.ne(original.correct_label_minutes)
    original.to_csv(OUT/'audit/july2019_original_output_duration_check.csv',index=False)
    # Preserve hourly ticket occupancy as reference, not observed closure occupancy.
    hourly=[]
    for hour in pd.date_range(t0,t1,freq='h',inclusive='left'):
        active=a.start.lt(hour+pd.Timedelta(hours=1))&a.end.gt(hour)
        hourly.append({'hour_local':hour.isoformat(),'active_flood_tickets':int(active.sum()),
            'active_lane_closure_tickets':int((active&a.evidence_class.eq('reported_lane_closure')).sum()),
            'meaning':'ticket overlap only; not confirmed road closure counts'})
    pd.DataFrame(hourly).to_csv(OUT/'tables/july2019_hourly_ticket_overlap.csv',index=False)
    summary={'raw_rows':len(d),'original_all_incident_candidates':len(pd.read_csv(directory/'outputs/july8_dot_candidate_events.csv')),
        'original_flood_candidates':len(original),'revised_agency_flood_records':len(a),
        'evidence_classes':a.evidence_class.value_counts().to_dict(),'new_records_beyond_original':int((~a.in_original_flood_output).sum()),
        'omitted_records':a.loc[~a.in_original_flood_output,['case_id','Agency','Road','Location','start_local']].to_dict('records'),
        'old_duration_errors':int(original.duration_export_error.sum()),'lane_evidence_records':len(lanes),
        'lane_evidence_location_review':int(lanes.location_review.sum()),'unknown_full_road_closures':len(a),
        'crowdsourced_context':len(context),'nearby_candidate_pairs':len(candidates),'source_event_id_available':False,
        'duration_discrepancy_gt_2min':int(a.duration_difference_minutes.abs().gt(2).sum()),
        'no_nearby_tpb_segment':int(a.nearby_tpb_segments.eq(0).sum()),'timezone':'America/New_York (UTC-04:00 on July 8, 2019)'}
    (OUT/'audit/july2019_findings.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf-8')
    save_inventory('july2019_layers.json')
    print(json.dumps(summary,indent=2,ensure_ascii=False))

if __name__=='__main__':main()
