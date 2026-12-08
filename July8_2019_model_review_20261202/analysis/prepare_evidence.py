"""Prepare auditable source records. No source category is converted into a confirmed closure."""
from pathlib import Path
import pandas as pd,numpy as np,geopandas as gpd,json,re,hashlib
from shapely import force_2d
from scipy.spatial import cKDTree

OUT=Path(__file__).resolve().parents[1];ROOT=OUT.parents[1]
TZ='America/New_York';DAY=pd.Timestamp('2019-07-08',tz=TZ)
PERIODS={'AM':(6,9),'MD':(9,15),'PM':(15,19),'NT':(19,30)}
def parse_time(s):return pd.to_datetime(s,format='mixed',errors='coerce',utc=True)
def minutes(text):
 m=re.findall(r'(\d+(?:\.\d+)?)\s*(days?|hours?|hrs?|minutes?|mins?|seconds?|secs?)',str(text).lower())
 return sum(float(n)*(1440 if u.startswith('day') else 60 if u.startswith(('hour','hr')) else 1/60 if u.startswith(('sec',)) else 1) for n,u in m) if m else np.nan
def point_gdf(d,lat='lat',lon='lon'):
 return gpd.GeoDataFrame(d.copy(),geometry=gpd.points_from_xy(d[lon],d[lat]),crs=4326).to_crs(26918)
def norm(s):return re.sub(r'[^A-Z0-9]','',str(s or '').upper())
def save_json(rows,file):
 def conv(x):
  if isinstance(x,(pd.Timestamp,)):return x.isoformat()
  if isinstance(x,np.integer):return int(x)
  if isinstance(x,np.floating):return float(x) if np.isfinite(x) else None
  return str(x)
 (OUT/'analysis'/file).write_text(json.dumps(rows,default=conv,ensure_ascii=False,allow_nan=True),encoding='utf-8')
def period_minutes(start,end,day=DAY):
 result={}
 for k,(a,b) in PERIODS.items():
  l=day+pd.Timedelta(hours=a);r=day+pd.Timedelta(hours=b)
  result[k]=max(0,(min(end,r)-max(start,l)).total_seconds()/60) if pd.notna(start) and pd.notna(end) else np.nan
 return result
def main():
 inp=json.loads((OUT/'sources/input_workbook.json').read_text(encoding='utf-8'))
 a=pd.DataFrame(inp['Events from DOT_07082019']);a['case_id']=['DOT_'+str(i).zfill(3) for i in range(1,len(a)+1)]
 rename={'Agency':'agency','Standardized Type':'standardized_type','Agency-specific Type':'agency_type','Agency-specific Sub Type':'agency_subtype',
         'Start time':'original_start','Closed time':'original_closed','Location':'location','Road':'road','Direction':'direction',
         'County':'county_reported','State':'state_reported','Latitude':'lat','Longitude':'lon','Max Lanes Closed':'max_lanes_closed',
         'Open/Closed':'ticket_status','Operator Notes':'operator_note_count','Roadway Clearance Time':'roadway_clearance_text',
         'Duration (Incident clearance time)':'duration_text','Op. Center':'operating_center','Detection Source':'detection_source'}
 a=a.rename(columns=rename)
 a['state']=a.agency.map({'VADOT':'VA','MDDOT':'MD','DCDOT':'DC'})
 a['start_utc']=parse_time(a.original_start);a['closed_utc']=parse_time(a.original_closed)
 a['start_local']=a.start_utc.dt.tz_convert(TZ);a['closed_local']=a.closed_utc.dt.tz_convert(TZ)
 a['duration_minutes']=(a.closed_utc-a.start_utc).dt.total_seconds()/60
 a['duration_label_minutes']=a.duration_text.map(minutes)
 a['roadway_clearance_minutes']=a.roadway_clearance_text.map(minutes)
 a['max_lanes_closed']=pd.to_numeric(a.max_lanes_closed,errors='coerce')
 a['lane_evidence']=a.max_lanes_closed.gt(0)
 a['source_time_role']='incident ticket interval; road closure/reopening times unverified'
 for p in PERIODS:
  a[p+'_ticket_overlap_minutes']=[period_minutes(s,e)[p] for s,e in zip(a.start_local,a.closed_local)]
  a[p+'_ticket_overlap']=a[p+'_ticket_overlap_minutes'].gt(0)
 # Match all workbook rows to the richer historical source, not only the former 62-row regional subset.
 rich=pd.read_parquet(ROOT/'rclosures/overnight/ritis_flood/outputs/ritis_flood_events.parquet')
 rich['start_utc']=parse_time(rich.onset);rich=rich[rich.start_utc.between(DAY.tz_convert('UTC'),(DAY+pd.Timedelta(days=1)).tz_convert('UTC'))].copy()
 def makekey(lat,lon,t,agency):return f'{float(lat):.6f}|{float(lon):.6f}|{t.floor("min").isoformat()}|{agency}'
 amap={'VADOT':'VDOT','MDDOT':'MDOT_CHART','DCDOT':'DDOT_CAPTOP'}
 rich['key']=[makekey(lat,lon,t,agency) for lat,lon,t,agency in zip(rich.lat,rich.lon,rich.start_utc,rich.reporting_system)]
 a['key']=[makekey(lat,lon,t,amap[agency]) for lat,lon,t,agency in zip(a.lat,a.lon,a.start_utc,a.agency)]
 records=[]
 for _,x in a.iterrows():
  rr=rich[rich.key.eq(x.key)].copy()
  if len(rr)>1:
   rr=rr[rr.location_description.map(norm).eq(norm(x.location))]
  r=rr.iloc[0] if len(rr)==1 else None
  records.append({'case_id':x.case_id,'archive_id':r['id'] if r is not None else None,
   'archive_description':r['description'] if r is not None else None,
   'archive_updated':r['updated'] if r is not None else None,
   'archive_started':str(r['started']) if r is not None else None,
   'archive_ended':str(r['ended']) if r is not None else None,
   'archive_lanes_blocked':r['lanes_blocked'] if r is not None else None,
   'archive_link_status':'unique archive match' if r is not None else f'{len(rr)} possible archive matches'})
 a=a.drop(columns='key').merge(pd.DataFrame(records),on='case_id',validate='one_to_one')
 a['event_family']=a.archive_id.fillna(a.case_id).str.replace(r'-\d+$','',regex=True)
 a['site_key']=[f'{lat:.6f}|{lon:.6f}|{norm(r)}' for lat,lon,r in zip(a.lat,a.lon,a.road)]
 a['location_review']=a.location.fillna('').str.contains('Unknown Location',case=False)|a.road.isna()
 a['evidence_class']=np.select([a.agency_type.eq('Weather Service Alert'),a.agency_type.eq('Weather'),a.lane_evidence],
    ['Weather alert','Multi-location storm record','Reported lanes closed'],default='Flood report without lane count')
 # County/jurisdiction labels from polygons alongside source county text; never overwrite original geography.
 boundary=ROOT/'rclosures/projectdata/external_raw/boundary/Regional_Boundaries.gdb'
 members=gpd.read_file(boundary,layer='TPBMember').to_crs(26918);members.geometry=force_2d(members.geometry)
 members['area']=members.area
 geo=point_gdf(a);hit=gpd.sjoin(geo[['case_id','geometry']],members[['NAMELSAD','area','geometry']],how='left',predicate='intersects')
 hit=hit.sort_values('area').drop_duplicates('case_id').set_index('case_id')
 a['tpb_member']=a.case_id.map(hit.NAMELSAD).fillna('Outside TPB member area');a['inside_tpb']=a.tpb_member.ne('Outside TPB member area')
 # Waze: only explicit flood classifications, active during July 8; every retained source row remains available.
 frames=[]
 for f in sorted((ROOT/'rclosures/projectdata/july82019').glob('*.csv')):
  x=pd.read_csv(f);x['source_file']=f.name;x['source_row']=np.arange(2,len(x)+2);frames.append(x)
 w=pd.concat(frames,ignore_index=True);w=w[w.Agency.eq('Waze')].copy()
 w['start_utc']=parse_time(w['Start time']);w['closed_utc']=parse_time(w['Closed time'])
 flood=w['Standardized Type'].fillna('').str.contains('flood',case=False)|w['Agency-specific Sub Type'].fillna('').str.contains('flood|standing water|high water',case=False)
 w=w[flood&w.start_utc.lt((DAY+pd.Timedelta(days=1)).tz_convert('UTC'))&w.closed_utc.gt(DAY.tz_convert('UTC'))].copy()
 w=w.rename(columns=rename);w['waze_id']=['WAZE_'+str(i).zfill(4) for i in range(1,len(w)+1)]
 w['start_local']=w.start_utc.dt.tz_convert(TZ);w['closed_local']=w.closed_utc.dt.tz_convert(TZ)
 w['duration_minutes']=(w.closed_utc-w.start_utc).dt.total_seconds()/60
 w['source_time_role']='crowdsourced report lifecycle; no inferred roadway reopening'
 # Connected components using <=200 m and <=30 minutes between report starts. This is a report group, not independent drivers.
 wg=point_gdf(w);xy=np.c_[wg.geometry.x,wg.geometry.y];tree=cKDTree(xy);parent=list(range(len(w)))
 def find(i):
  while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
  return i
 times=w.start_utc.astype('int64').to_numpy()/1e9
 for i,j in tree.query_pairs(200):
  if abs(times[i]-times[j])<=1800:
   ri,rj=find(i),find(j)
   if ri!=rj:parent[max(ri,rj)]=min(ri,rj)
 roots=[find(i) for i in range(len(w))];groups={v:i+1 for i,v in enumerate(sorted(set(roots)))}
 w['report_group']=['WG_'+str(groups[v]).zfill(4) for v in roots]
 w['group_size']=w.report_group.map(w.report_group.value_counts())
 hit=gpd.sjoin(wg[['waze_id','geometry']],members[['NAMELSAD','area','geometry']],how='left',predicate='intersects')
 hit=hit.sort_values('area').drop_duplicates('waze_id').set_index('waze_id')
 w['tpb_member']=w.waze_id.map(hit.NAMELSAD).fillna('Outside TPB member area')
 # NOAA original NCEI timestamps: workbook BEGIN/END values are local standard time, not its derived epoch fields.
 n=pd.DataFrame(inp['NOAA_events_inCOG_2019-07-08'])
 n=n.rename(columns={'EVENT_ID':'noaa_id','EPISODE_ID':'episode_id','EVENT_TYPE':'event_type','BEGIN_LAT':'lat','BEGIN_LON':'lon',
   'END_LAT':'end_lat','END_LON':'end_lon','EVENT_NARRATIVE':'event_narrative','EPISODE_NARRATIVE':'episode_narrative',
   'CZ_NAME':'county_zone','CZ_TIMEZONE':'source_timezone','SOURCE':'reported_by','STATE':'state_name'})
 from datetime import timezone,timedelta
 fixed=timezone(timedelta(hours=-5))
 for c,target in [('BEGIN_DATE_TIME','start'),('END_DATE_TIME','end')]:
  naive=pd.to_datetime(n[c],errors='coerce');n[target+'_utc']=naive.dt.tz_localize(fixed).dt.tz_convert('UTC')
  n[target+'_local']=n[target+'_utc'].dt.tz_convert(TZ)
 n['source_time_role']='storm event interval and approximate location; no automatic road closure inference'
 n['explicit_closure_text']=n.event_narrative.fillna('').str.contains(r'\bclosed\b|\bclosure\b|all lanes blocked',case=False,regex=True)
 # Independently compare key NOAA fields to the raw NCEI 2019 archive.
 files=list((ROOT/'rclosures/projectdata/external_raw/noaa_stormevents').glob('*d2019*.csv.gz'))
 check=pd.read_csv(files[0],compression='gzip',low_memory=False);sub=check[check.EVENT_ID.isin(n.noaa_id)]
 n['raw_ncei_id_found']=n.noaa_id.isin(sub.EVENT_ID)
 raw_begin=sub.set_index('EVENT_ID').BEGIN_DATE_TIME
 n['raw_ncei_start_text']=n.noaa_id.map(raw_begin)
 # The supplied news verification labels are preserved, not upgraded by this processing.
 news=pd.read_csv(ROOT/'TPB_share_Dec/july_8_2019_dmv_flood_road_closures_v2.csv')
 news['source_status_role']='verification label supplied in user news file; not independently reverified here'
 for frame,name in [(a,'agency'),(w,'waze'),(n,'noaa'),(news,'news')]:
  frame.to_pickle(OUT/'analysis'/f'{name}.pkl')
  frame.to_csv(OUT/'outputs'/f'{name}_source_records.csv',index=False)
 stats={'agency_records':len(a),'agencies':a.agency.value_counts().to_dict(),'classes':a.evidence_class.value_counts().to_dict(),
  'in_tpb':int(a.inside_tpb.sum()),'unique_archive_matches':int(a.archive_id.notna().sum()),'noaa_records':len(n),
  'noaa_ids_in_raw_archive':int(n.raw_ncei_id_found.sum()),'waze_records':len(w),'waze_groups':w.report_group.nunique(),
  'news_records':len(news),'period_definition':PERIODS,'night_anchor':'July 8 19:00 through July 9 06:00 EDT',
  'noaa_timezone':'Fixed EST-5 source converted to UTC then EDT; ignore equal/incorrect derived epoch start-end fields',
  'waze_group_method':'Connected report starts within 200 m and 30 min; chained groups are not independent witnesses'}
 save_json(stats,'source_summary.json');print(json.dumps(stats,indent=2,default=str))
if __name__=='__main__':main()
