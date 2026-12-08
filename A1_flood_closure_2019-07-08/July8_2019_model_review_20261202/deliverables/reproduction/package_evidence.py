from prepare_evidence import *
from shapely.geometry import LineString
from shapely import make_valid
import pyogrio,shutil
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.spatial.distance import pdist

def safe(x):
 if x is None:return None
 if isinstance(x,(pd.Timestamp,)):return x.isoformat()
 if isinstance(x,(np.integer,)):return int(x)
 if isinstance(x,(np.bool_,)):return bool(x)
 if isinstance(x,(np.floating,float)):return float(x) if np.isfinite(x) else None
 if isinstance(x,(list,tuple)):return [safe(z) for z in x]
 if pd.isna(x):return None
 return x

def main():
 a=pd.read_pickle(OUT/'analysis/combined.pkl');n=pd.read_pickle(OUT/'analysis/noaa.pkl');w=pd.read_pickle(OUT/'analysis/waze.pkl');news=pd.read_pickle(OUT/'analysis/news.pkl');c=pd.read_pickle(OUT/'analysis/model_link_candidates.pkl')
 dest=OUT/'deliverables';dest.mkdir(exist_ok=True)
 # Check the original, fixed-EST NOAA begin AND end fields against the raw national archive.
 raw=pd.read_csv(next((ROOT/'rclosures/projectdata/external_raw/noaa_stormevents').glob('*d2019*.csv.gz')),low_memory=False).set_index('EVENT_ID')
 for key,target in [('BEGIN_DATE_TIME','start'),('END_DATE_TIME','end')]:
  parsed=pd.to_datetime(n.noaa_id.map(raw[key]),format='%d-%b-%y %H:%M:%S',errors='coerce')
  n['raw_ncei_'+target+'_matches']=parsed.eq(pd.to_datetime(n[key]))
 n.to_pickle(OUT/'analysis/noaa.pkl')
 a['maximum_lane_count_conflicts_with_archive']=a.lane_evidence & a.max_lanes_closed.ne(a.archive_lanes_blocked)
 a['maximum_lane_count_exceeds_best_model']=a.lane_evidence & (a.max_lanes_closed.gt(a.best_model_am_lanes)|a.max_lanes_closed.gt(a.best_model_md_lanes)|a.max_lanes_closed.gt(a.best_model_pm_lanes))
 a['news_source_urls']=a.supplied_news_ids.fillna('').map(lambda ids:' | '.join(dict.fromkeys(str(news.set_index('record_id').loc[i,'source_urls']) for i in ids.split(' | ') if i in set(news.record_id))))
 a.to_pickle(OUT/'analysis/combined.pkl')
 a.to_csv(dest/'combined_evidence_full.csv',index=False)
 for d,name in [(n,'noaa_source_records'),(w,'waze_source_records'),(news,'news_support_with_supplied_verification'),(c,'model_link_candidates')]:d.to_csv(dest/(name+'.csv'),index=False)
 shutil.copy2(OUT/'outputs/agency_source_records.csv',dest/'agency_source_records.csv')
 for name in ['state_summary','period_summary','closing_groups_with_dates','evidence_associations']:
  shutil.copy2(OUT/'outputs'/f'{name}.csv',dest/f'{name}.csv')
 # Never silently replace unknown scenario parameters with zero or a reported ticket maximum.
 periods=[]
 for r in c.itertuples():
  for p in PERIODS:
   periods.append({'case_id':r.case_id,'model_link_id':r.model_link_id,'period':p,'date':'2019-07-08','ticket_overlap_minutes':getattr(r,p+'_ticket_overlap_minutes'),
    'baseline_model_lanes':getattr(r,'model_'+p.lower()+'_lanes'),'baseline_model_limit_code':getattr(r,'model_'+p.lower()+'_limit'),
    'reported_maximum_lanes_closed':r.reported_max_lanes_closed,'verified_lanes_closed':None,'scenario_remaining_lanes':None,
    'match_category':r.match_category,'use_for_capacity_change':'Not approved: closure timing, direction and lane interpretation require verification'})
 period=pd.DataFrame(periods);period.to_csv(dest/'candidate_link_period_review.csv',index=False)
 # Exactly five worksheets; all supplied news is retained separately and linked from sheet 4.
 common=['case_id','source_excel_row','agency','state','tpb_member','inside_tpb','road','direction','location','lat','lon','start_local','closed_local','duration_minutes','max_lanes_closed','evidence_class','event_family','archive_id','archive_description','archive_lanes_blocked','maximum_lane_count_conflicts_with_archive']+[p+'_ticket_overlap_minutes' for p in PERIODS]
 agency_cols=[x for x in common if x in a]+['county_reported','state_reported','archive_started','archive_updated','archive_ended','roadway_clearance_text','duration_text','operator_note_count']
 noaa_cols=['noaa_id','episode_id','source_excel_row','state_name','county_zone','event_type','lat','lon','end_lat','end_lon','BEGIN_DATE_TIME','END_DATE_TIME','source_timezone','start_local','end_local','reported_by','explicit_closure_text','event_narrative','episode_narrative','raw_ncei_start_matches','raw_ncei_end_matches','source_time_role']
 waze_cols=['waze_id','source_file','source_row','agency_subtype','road','direction','location','lat','lon','start_local','closed_local','duration_minutes','report_group','group_size','tpb_member','Reliability Score','Confidence Score','User Report Rating','source_time_role']
 merged_cols=['case_id','agency','state','tpb_member','inside_tpb','road','direction','location','start_local','closed_local','evidence_class','max_lanes_closed','archive_lanes_blocked','maximum_lane_count_conflicts_with_archive']+[p+'_ticket_overlap_minutes' for p in PERIODS]+['match_category','preferred_candidate_ids','best_model_road','best_distance_m','reported_compass_directions','direction_basis','ambiguous_nearby_supported_links','maximum_lane_count_exceeds_best_model','noaa_same_road_ids','noaa_context_only_ids','waze_within_200m','waze_within_500m','waze_same_road_200m','waze_groups_200m','waze_report_ids_200m','supplied_news_ids','supplied_news_statuses','news_possible_noaa_origin','news_same_road_use_yes','news_source_urls','confirmed_closure_start','confirmed_reopening_time','confirmed_lanes_closed','next_review']
 # Include explicitly unmatched rows so every case has a place on the mapping worksheet.
 missing=a.loc[~a.case_id.isin(c.case_id),['case_id','match_category']]
 mapping=pd.concat([c,missing],ignore_index=True)
 sheets=[]
 for name,d,cols in [('Agency reports',a,agency_cols),('NOAA storm events',n,noaa_cols),('Waze flood reports',w,waze_cols),('Combined evidence',a,merged_cols),('Model link mapping',mapping,list(mapping.columns))]:
  headers=[]
  for k in cols:
   label=k.replace('_',' ').replace('local','EDT').strip()
   special={'case_id':'Agency record ID','noaa_id':'NOAA event ID','waze_id':'Waze report ID','source_excel_row':'Original Excel row','state':'Reporting agency group (VA/MD/DC)','tpb_member':'TPB member at point','inside_tpb':'Inside TPB member area','max_lanes_closed':'Reported maximum lanes closed (unverified)','archive_lanes_blocked':'Archived lanes blocked (different field)','closed_local':'Ticket closed EDT','start_local':'Report start EDT','end_local':'Storm event end EDT','best_model_road':'Diagnostic best model road','preferred_candidate_ids':'Supported model link candidates','rank_cost':'Candidate comparison cost (not a risk score)'}
   if name=='NOAA storm events' and k=='start_local':label='Storm event start EDT'
   else:label=special.get(k,label[0].upper()+label[1:])
   headers.append(label)
  rows=[[safe(x) for x in r] for r in d[cols].itertuples(index=False,name=None)]
  sheets.append({'name':name,'columns':cols,'headers':headers,'rows':rows})
 (OUT/'analysis/workbook_data.json').write_text(json.dumps(sheets,ensure_ascii=False,allow_nan=False),encoding='utf-8')
 # Native ArcGIS Pro file geodatabase, with original model link IDs retained as attributes.
 gdb=dest/'July8_2019_flood_evidence.gdb'
 existing={r[0] for r in pyogrio.list_layers(gdb)} if gdb.exists() else set()
 def write(d,layer):
  if layer in existing and layer not in {'agency_reports_with_evidence','agency_model_link_candidates','candidate_link_period_review','supporting_evidence_associations','TPB_member_boundaries'}:return
  d=d.copy()
  for key in d.columns:
   if key=='geometry':continue
   if pd.api.types.is_datetime64_any_dtype(d[key]):d[key]=d[key].map(lambda z:None if pd.isna(z) else z.isoformat())
   elif d[key].dtype=='object':d[key]=d[key].map(lambda z:None if z is None or (not isinstance(z,(list,tuple,dict)) and pd.isna(z)) else str(z))
   if len(key)>62: d=d.rename(columns={key:key[:62]})
  geom_options={}
  if isinstance(d,gpd.GeoDataFrame) and d.geom_type.isin(['LineString','MultiLineString']).all():geom_options={'geometry_type':'MultiLineString','promote_to_multi':True}
  if isinstance(d,gpd.GeoDataFrame) and d.geom_type.isin(['Polygon','MultiPolygon']).all():geom_options={'geometry_type':'MultiPolygon','promote_to_multi':True}
  pyogrio.write_dataframe(d,gdb,layer=layer,driver='OpenFileGDB',**geom_options)
 write(point_gdf(a),'agency_reports_with_evidence')
 write(point_gdf(n),'noaa_storm_events')
 write(point_gdf(w),'waze_flood_reports')
 validnews=news[pd.to_numeric(news.lat,errors='coerce').notna()&pd.to_numeric(news.lon,errors='coerce').notna()]
 write(point_gdf(validnews),'news_support_supplied_status')
 write(news,'news_all_supplied_records')
 model=gpd.read_file(ROOT/'TPB_ArcGIS/tpb_MODEL_ROADS/TRueShape2050.shp').to_crs(26918)
 model['eligible_road_candidate']=model.FType.between(1,6)&model.LType.eq('H')
 write(model.rename(columns={'OBJECTID':'source_object_id'}),'model_network_reference')
 selected=model.set_index('LinkID').geometry
 matchgeo=gpd.GeoDataFrame(c,geometry=[selected.loc[int(i)] for i in c.model_link_id],crs=26918)
 write(matchgeo,'agency_model_link_candidates')
 write(period,'candidate_link_period_review')
 write(pd.read_pickle(OUT/'analysis/evidence_associations.pkl'),'supporting_evidence_associations')
 bounds=gpd.read_file(ROOT/'rclosures/projectdata/external_raw/boundary/Regional_Boundaries.gdb',layer='TPBMember').to_crs(26918)
 bounds.geometry=force_2d(bounds.geometry)
 bad=~bounds.is_valid
 repairs=[]
 for i in bounds.index[bad]:
  original=bounds.loc[i,'geometry'];fixed=make_valid(original)
  assert fixed.geom_type in ['Polygon','MultiPolygon']
  pts=point_gdf(a).geometry
  assert all(original.intersects(p)==fixed.intersects(p) for p in pts)
  repairs.append({'member':bounds.loc[i,'NAMELSAD'],'original_area_m2':original.area,'repaired_area_m2':fixed.area,'agency_membership_changed':False})
  bounds.loc[i,'geometry']=fixed
 (dest/'boundary_geometry_repairs.json').write_text(json.dumps(repairs,indent=2),encoding='utf-8')
 write(bounds,'TPB_member_boundaries')
 # Summary checks and honest clustering diagnostics, not tests of flood causation.
 batch=a[a.event_family.isin(['VDOT_WXNO3622748-07082019','VDOT_WXNO3622749-07082019'])]
 spatial=[]
 for close,s in batch.groupby('closed_local'):
  sites=point_gdf(s.drop_duplicates('site_key'));diam=pdist(np.array([[p.x,p.y] for p in sites.geometry])).max()/1000 if len(sites)>1 else 0
  spatial.append({'ticket_closed_EDT':str(close),'records':len(s),'sites':len(sites),'max_site_separation_km':round(diam,2)})
 pd.DataFrame(spatial).to_csv(dest/'Virginia_0931_closing_batches_spatial.csv',index=False)
 stats={'agency':len(a),'VA':int(a.state.eq('VA').sum()),'MD':int(a.state.eq('MD').sum()),'DC':int(a.state.eq('DC').sum()),'TPB_inside':int(a.inside_tpb.sum()),'TPB_outside':int((~a.inside_tpb).sum()),'positive_lane_reports':int(a.lane_evidence.sum()),'lane_count_archive_conflicts':int(a.maximum_lane_count_conflicts_with_archive.sum()),'lane_count_exceeds_diagnostic_model':int(a.maximum_lane_count_exceeds_best_model.sum()),'strong_geographic_candidates':int(a.match_category.str.startswith('Strong').sum()),'provisional_candidates':int(a.match_category.str.startswith('Provisional').sum()),'unresolved_or_rejected':int((~a.match_category.str.startswith(('Strong','Provisional'))).sum()),'ambiguous_cases':int(a.ambiguous_nearby_supported_links.fillna(False).sum()),'NOAA':len(n),'NOAA_start_matches_raw':int(n.raw_ncei_start_matches.sum()),'NOAA_end_matches_raw':int(n.raw_ncei_end_matches.sum()),'Waze':len(w),'Waze_report_groups':w.report_group.nunique(),'news':len(news),'mapping_pairs':len(c),'mapping_sheet_rows':len(mapping),'model_reference_links':len(model)}
 (dest/'validation_counts.json').write_text(json.dumps(stats,indent=2),encoding='utf-8')
 # Shareable scientific figure showing ticket activity by class through the complete July 8 day.
 fig,axes=plt.subplots(3,1,figsize=(10,7),sharex=True)
 colors={'Reported lanes closed':'#673d99','Multi-location storm record':'#b897d1','Flood report without lane count':'#8e969e','Weather alert':'#d9d9d9'}
 ts=pd.date_range(DAY,DAY+pd.Timedelta(days=1),freq='5min',inclusive='left')
 for ax,state in zip(axes,['VA','MD','DC']):
  sub=a[a.state.eq(state)];ys=[]
  for cls in colors:ys.append([int(((sub.start_local<=t)&(sub.closed_local>t)&sub.evidence_class.eq(cls)).sum()) for t in ts])
  ax.stackplot([t.hour+t.minute/60 for t in ts],ys,colors=list(colors.values()),labels=list(colors));ax.set_ylabel(state+' tickets');ax.grid(alpha=.2)
  for h in [6,9,15,19]:ax.axvline(h,color='#333333',lw=.7,alpha=.5)
 axes[0].legend(loc='upper left',fontsize=8,ncol=2);axes[-1].set(xlim=(0,24),xticks=range(0,25,3),xlabel='July 8, 2019, local daylight time (EDT)')
 fig.suptitle('Active incident tickets are not verified simultaneous road closures',fontsize=13);fig.tight_layout();fig.savefig(dest/'ticket_activity_by_state.png',dpi=180);plt.close(fig)
 print(json.dumps(stats,indent=2));print('GDB layers:',pyogrio.list_layers(gdb).tolist())

if __name__=='__main__':main()
