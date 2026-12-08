"""Candidate evidence associations, with disclosed distance/time tests and no automatic closure inference."""
from match_model import *
def road_aliases(r):
 out=[]
 for name in [r.get('road',''),r.get('reference_street_hint',''),r.get('best_model_road','')]:
  if pd.isna(name):continue
  raw=re.sub(r'\([^)]*\)','',str(name));parts=[raw]
  if ' - ' in raw:parts+=raw.split(' - ')[1:]
  for s in parts:
   key=cleanroad(s)
   if len(key)>=5 or route(s):out.append(key)
 return sorted(set(out))
def mentions(aliases,text):
 key=cleanroad(text)
 return any(x and x in key for x in aliases)
def main():
 a=pd.read_pickle(OUT/'analysis/agency_matched.pkl');w=pd.read_pickle(OUT/'analysis/waze.pkl');n=pd.read_pickle(OUT/'analysis/noaa.pkl');news=pd.read_pickle(OUT/'analysis/news.pkl')
 ag=point_gdf(a);wg=point_gdf(w);ng=point_gdf(n);newsgeo=point_gdf(news)
 tree=cKDTree(np.c_[wg.geometry.x,wg.geometry.y]);edges=[];merged=[]
 for idx,r in a.iterrows():
  point=ag.geometry.iloc[idx];aliases=road_aliases(r)
  matches=[]
  for j,q in n.iterrows():
   dist=float(point.distance(ng.geometry.iloc[j]));same=mentions(aliases,q.event_narrative)
   temporal=q.start_local<=r.closed_local+pd.Timedelta(hours=1) and q.end_local>=r.start_local-pd.Timedelta(hours=1)
   if temporal and (dist<=1000 or (same and dist<=5000)):
    kind='Same-road narrative candidate' if same else 'Nearby weather context only'
    matches.append((str(int(q.noaa_id)),kind,dist,bool(q.explicit_closure_text)))
    edges.append({'case_id':r.case_id,'source':'NOAA NCEI','evidence_id':str(int(q.noaa_id)),'distance_m':round(dist,1),
      'association':kind,'closure_language':bool(q.explicit_closure_text),'time_rule':'event interval overlap with ticket +/-60 min',
      'independence':'May share LSR/agency/media origin with other sources; SOURCE and narrative must be checked',
      'source_text':q.event_narrative,'source_status':q.reported_by})
  wnear=[]
  for j in tree.query_ball_point([point.x,point.y],500):
   q=w.iloc[j];dist=float(point.distance(wg.geometry.iloc[j]))
   overlap=q.start_local<=r.closed_local+pd.Timedelta(minutes=30) and q.closed_local>=r.start_local-pd.Timedelta(minutes=30)
   if not overlap:continue
   same=mentions(aliases,q.road)
   kind='Nearby same-road crowd report' if same else 'Nearby crowd report; road unverified'
   wnear.append((q.waze_id,q.report_group,dist,same))
   edges.append({'case_id':r.case_id,'source':'Waze','evidence_id':q.waze_id,'distance_m':round(dist,1),
    'association':kind,'closure_language':False,'time_rule':'report lifecycle overlap with ticket +/-30 min',
    'independence':'Repeated crowd reports; report_group counts are not distinct witnesses','source_text':q.road,'source_status':q.report_group})
  newsmatches=[]
  for j,q in news.iterrows():
   if pd.isna(q.lat) or pd.isna(q.lon):continue
   dist=float(point.distance(newsgeo.geometry.iloc[j]));same=mentions(aliases,str(q.road_name)+' '+str(q.location))
   # Date-only news rows are kept as date-precision evidence; do not invent a midnight closure onset.
   first=str(q.first_documented_edt)
   if not first.startswith('2019-07-08'):continue
   if dist<=500 or (same and dist<=5000):
    may_noaa=('lsr' in str(q.source_urls).lower() or 'nws' in str(q.first_documented_basis).lower())
    status=str(q.verification_status);use=str(q.use_in_validation)
    kind='Same-road supplied news candidate' if same else 'Nearby supplied news; road unverified'
    newsmatches.append((str(q.record_id),status,use,may_noaa,same))
    edges.append({'case_id':r.case_id,'source':'Supplied news/LSR','evidence_id':q.record_id,'distance_m':round(dist,1),
      'association':kind,'closure_language':str(q.record_class).startswith('CLOSURE'),
      'time_rule':'July 8 first-documentation date; date-only precision retained',
      'independence':'Potential LSR/NCEI duplicate' if may_noaa else 'Source independence not established',
      'source_text':q.first_documented_basis,'source_status':status+'; use='+use})
  rr=r.to_dict()
  rr.update({'noaa_same_road_ids':' | '.join(x[0] for x in matches if x[1]=='Same-road narrative candidate'),
    'noaa_same_road_count':sum(x[1]=='Same-road narrative candidate' for x in matches),
    'noaa_context_only_ids':' | '.join(x[0] for x in matches if x[1]!='Same-road narrative candidate'),
    'noaa_same_road_closure_text_ids':' | '.join(x[0] for x in matches if x[1]=='Same-road narrative candidate' and x[3]),
    'waze_within_200m':sum(x[2]<=200 for x in wnear),'waze_within_500m':len(wnear),
    'waze_same_road_200m':sum(x[2]<=200 and x[3] for x in wnear),
    'waze_groups_200m':len({x[1] for x in wnear if x[2]<=200}),
    'waze_report_ids_200m':' | '.join(x[0] for x in sorted(wnear,key=lambda z:z[0]) if x[2]<=200),
    'supplied_news_ids':' | '.join(x[0] for x in newsmatches),
    'supplied_news_statuses':' | '.join(x[0]+':'+x[1]+' (use='+x[2]+')' for x in newsmatches),
    'news_possible_noaa_origin':' | '.join(x[0] for x in newsmatches if x[3]),
    'news_same_road_use_yes':' | '.join(x[0] for x in newsmatches if x[4] and x[2]=='yes'),
    'evidence_interpretation':'Associations are candidate corroboration. No automatic extension/replacement of the agency ticket interval.',
    'confirmed_closure_start':None,'confirmed_reopening_time':None,'confirmed_lanes_closed':None,
    'next_review':'Confirm road stretch, period-specific lane restriction and actual reopening from source logs or independently verified reports'})
  merged.append(rr)
 combined=pd.DataFrame(merged);edge=pd.DataFrame(edges)
 combined.to_pickle(OUT/'analysis/combined.pkl');edge.to_pickle(OUT/'analysis/evidence_associations.pkl')
 combined.to_csv(OUT/'outputs/combined_evidence.csv',index=False);edge.to_csv(OUT/'outputs/evidence_associations.csv',index=False)
 # All source rows stay in source worksheets, even if no association was found.
 report=[]
 for state,s in combined.groupby('state'):
  report.append({'state':state,'agency_records':len(s),'event_families':s.event_family.nunique(),'distinct_sites':s.site_key.nunique(),
   'reported_lane_records':int(s.lane_evidence.sum()),'storm_records':int(s.evidence_class.eq('Multi-location storm record').sum()),
   'weather_alerts':int(s.evidence_class.eq('Weather alert').sum()),'without_lane_count':int(s.max_lanes_closed.isna().sum()),
   'strong_model_candidates':int(s.match_category.str.startswith('Strong').sum()),'provisional_model_candidates':int(s.match_category.str.startswith('Provisional').sum()),
   'unresolved_model_records':int((~s.match_category.str.startswith(('Strong','Provisional'))).sum()),
   'same_road_noaa_candidates':int(s.noaa_same_road_count.gt(0).sum()),'waze_within_200m':int(s.waze_within_200m.gt(0).sum()),
   'news_same_road_use_yes':int(s.news_same_road_use_yes.ne('').sum()),
   'first_ticket_start':str(s.start_local.min()),'last_ticket_close':str(s.closed_local.max())})
 pd.DataFrame(report).to_csv(OUT/'outputs/state_summary.csv',index=False)
 period=[]
 for state,s in combined.groupby('state'):
  for name in PERIODS:
   active=s[name+'_ticket_overlap_minutes'].gt(0);lanes=active&s.lane_evidence
   period.append({'state':state,'period':name,'all_active_tickets':int(active.sum()),'active_lane_report_tickets':int(lanes.sum()),
       'active_storm_tickets':int((active&s.evidence_class.eq('Multi-location storm record')).sum()),
       'active_alert_tickets':int((active&s.evidence_class.eq('Weather alert')).sum()),
       'lane_report_ticket_minutes':round(s.loc[lanes,name+'_ticket_overlap_minutes'].sum(),1),
       'meaning':'overlap with incident tickets, not verified simultaneous roadway closures'})
 pd.DataFrame(period).to_csv(OUT/'outputs/period_summary.csv',index=False)
 # Full calendar-day distribution to show July 9/11 batch closings instead of pooling clock times.
 groups=combined.groupby(['state','closed_local'],dropna=False).agg(records=('case_id','size'),families=('event_family','nunique'),sites=('site_key','nunique')).reset_index()
 groups.to_csv(OUT/'outputs/closing_groups_with_dates.csv',index=False)
 print(pd.DataFrame(report).to_string(index=False));print(pd.DataFrame(period).to_string(index=False))
if __name__=='__main__':main()
