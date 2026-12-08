"""Trace July 8, 2019 09:31 rows to rich archive IDs and inspect spatial/time grouping."""
from pathlib import Path
import json,re
import pandas as pd,numpy as np,geopandas as gpd
from shapely import force_2d
from scipy.spatial.distance import pdist
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.lines import Line2D
from zoneinfo import ZoneInfo

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
source=next((ROOT/'TPB_share_Dec').rglob('july2019_all_agency_flood_records.csv'))
case=pd.read_csv(source);case=case[case.evidence_class.eq('simultaneous_batch_review')].copy()
rich_path=ROOT/'rclosures/overnight/ritis_flood/outputs/ritis_flood_events.parquet'
r=pd.read_parquet(rich_path)
t=pd.to_datetime(r.onset,utc=True)
r=r[r.reporting_system.eq('VDOT')&t.dt.floor('min').eq(pd.Timestamp('2019-07-08 13:31',tz='UTC'))].copy()
assert len(case)==len(r)==27
def loc(s):return re.sub(r'\s+',' ',str(s)).strip().upper()
case['key']=[(round(lat,6),round(lon,6),loc(name)) for lat,lon,name in zip(case.Latitude,case.Longitude,case.Location)]
r['key']=[(round(lat,6),round(lon,6),loc(name)) for lat,lon,name in zip(r.lat,r.lon,r.location_description)]
cols=['key','id','onset','end','started','ended','closed','cleared','created','updated','description',
      'event_type','event_subtype','agency_event_type','ritis_type','ritis_subtype','lanes_blocked']
r=r[cols].rename(columns={c:'archive_'+c for c in cols if c!='key'})
case=case.merge(r,on='key',how='left',validate='one_to_one')
assert case.archive_id.notna().all()
case=case.drop(columns='key')
case['parent_id_pattern']=case.archive_id.str.replace(r'-\d+$','',regex=True)
case['archive_start_local']=pd.to_datetime(case.archive_onset,utc=True).dt.tz_convert('America/New_York')
case['archive_close_local']=pd.to_datetime(case.archive_closed,utc=True).dt.tz_convert('America/New_York')
case['archive_updated_local']=pd.to_datetime(case.archive_updated,utc=True).dt.tz_convert('America/New_York')
case['minutes_update_to_archive_close']=(case.archive_close_local-case.archive_updated_local).dt.total_seconds()/60
g=gpd.GeoDataFrame(case,geometry=gpd.points_from_xy(case.Longitude,case.Latitude),crs=4326).to_crs(26918)
members=gpd.read_file(ROOT/'rclosures/projectdata/external_raw/boundary/Regional_Boundaries.gdb',layer='TPBMember').to_crs(26918)
members.geometry=force_2d(members.geometry)
hit=gpd.sjoin(g[['case_id','geometry']],members[['NAMELSAD','geometry']],how='left',predicate='within')
county=hit[hit.NAMELSAD.isin(['Fairfax County','Loudoun County'])].set_index('case_id').NAMELSAD
case['point_county']=case.case_id.map(county)
case['county_text_conflict']=~case.apply(lambda x:str(x['County']).replace(' (County)','') in str(x.point_county),axis=1)
sites=[]
for (lat,lon,road),s in case.groupby(['Latitude','Longitude','Road']):
    sites.append({'latitude':lat,'longitude':lon,'road':road,'county':s.point_county.iloc[0],'records':len(s),
      'parent_id_pattern':s.parent_id_pattern.iloc[0],
      'first_close_local':s.archive_close_local.min().isoformat(),'last_close_local':s.archive_close_local.max().isoformat(),
      'distinct_close_groups':s.end_local.nunique(),
      'close_times_local':' | '.join(sorted(set(s.end_local))),
      'location_directions':' | '.join(s.Location),'source_case_ids':' | '.join(s.case_id)})
sites=pd.DataFrame(sites).sort_values(['county','latitude'],ascending=[False,False]).reset_index(drop=True)
sites['site_id']=np.arange(1,len(sites)+1)
case=case.merge(sites[['latitude','longitude','road','site_id']],left_on=['Latitude','Longitude','Road'],right_on=['latitude','longitude','road'],how='left')
case.to_csv(OUT/'27_reports_with_archive_ids.csv',index=False)
sites.to_csv(OUT/'14_distinct_sites.csv',index=False)
geo=gpd.GeoDataFrame(sites,geometry=gpd.points_from_xy(sites.longitude,sites.latitude),crs=4326)
geo.to_file(OUT/'14_distinct_sites.geojson',driver='GeoJSON')
gc=gpd.GeoDataFrame(case.drop(columns=['latitude','longitude']),geometry=gpd.points_from_xy(case.Longitude,case.Latitude),crs=4326)
for c in gc.columns:
    if c!='geometry' and (isinstance(gc[c].dtype,pd.DatetimeTZDtype) or pd.api.types.is_datetime64_any_dtype(gc[c])):
        gc[c]=gc[c].astype('string')
gc.to_file(OUT/'27_report_points_enriched.geojson',driver='GeoJSON')
close=[]
for end,s in case.groupby('end_local'):
    p=gpd.GeoSeries(gpd.points_from_xy(s.Longitude,s.Latitude),crs=4326).to_crs(26918)
    xy=np.unique(np.c_[p.x,p.y],axis=0)
    close.append({'closed_local':end,'records':len(s),'sites':len(xy),
       'maximum_site_separation_km':round(pdist(xy).max()/1000,3) if len(xy)>1 else 0,
       'routes':' | '.join(s.Road.unique()),'archive_updated_times':' | '.join(sorted(set(s.archive_updated_local.astype(str))))})
pd.DataFrame(close).to_csv(OUT/'closing_groups_with_full_dates.csv',index=False)
pg=geo.to_crs(26918);xy=np.c_[pg.geometry.x,pg.geometry.y]
summary={'source_case_csv':str(source),'rich_archive':str(rich_path),'records':len(case),'distinct_sites':len(sites),
    'pairs':int(sites.records.eq(2).sum()),'same_close_pairs':int((sites.records.eq(2)&sites.distinct_close_groups.eq(1)).sum()),
    'split_close_pairs':int((sites.records.eq(2)&sites.distinct_close_groups.eq(2)).sum()),
    'maximum_site_separation_km':float(pdist(xy).max()/1000),
    'geometric_counties':case.point_county.value_counts().to_dict(),
    'county_text_conflicts':int(case.county_text_conflict.sum()),
    'parent_patterns':case.groupby('parent_id_pattern').agg(records=('case_id','size'),start=('archive_start_local','first'),description=('archive_description','first')).reset_index().to_dict('records'),
    'raw_ended_populated':int(case.archive_ended.notna().sum()),'raw_cleared_populated':int(case.archive_cleared.notna().sum()),
    'positive_lane_counts':int(case.lane_count.gt(0).sum()),
    'note':'Parent relationship is inferred from shared archive ID prefixes and exact second-level start times; obtain source audit history to confirm system semantics.'}
(OUT/'findings.json').write_text(json.dumps(summary,indent=2,default=str),encoding='utf-8')

# Static figure: spatial extent and separate source timestamp endpoints, no invented road geometry.
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10})
fig,(ax,tm)=plt.subplots(1,2,figsize=(15,9),gridspec_kw={'width_ratios':[1,1.2]})
fig.subplots_adjust(left=.055,right=.98,bottom=.14,top=.85,wspace=.25)
fig.suptitle('27 records trace to two weather-event ID families at 14 locations',x=.055,ha='left',y=.98,fontsize=18,fontweight='bold')
fig.text(.055,.935,'July 8, 2019 · Virginia archive · Fairfax: 23 rows at 09:31:20; Loudoun: 4 rows at 09:31:49 · all times Eastern daylight time',fontsize=10)
colors={8:'#9a6b16',9:'#1f5a85',11:'#633b87'}
for _,row in members.iterrows():
    if row.NAMELSAD in ['Fairfax County','Loudoun County','Arlington County','City of Alexandria','City of Fairfax','City Falls Church']:
        gpd.GeoSeries([row.geometry],crs=26918).plot(ax=ax,color='#f5f5f2',edgecolor='#b1b4b7',linewidth=.7)
for _,s in geo.iterrows():
    pt=gpd.GeoSeries([s.geometry],crs=4326).to_crs(26918).iloc[0]
    day=pd.Timestamp(s.last_close_local).day
    ax.scatter(pt.x,pt.y,s=160,facecolor=colors[day],edgecolor='white',linewidth=1,zorder=5)
    if s.site_id in [3,6]:
        offset=(14,15) if s.site_id==3 else (14,-17)
        ax.annotate(str(s.site_id),(pt.x,pt.y),xytext=offset,textcoords='offset points',fontsize=9,
            color='#333333',fontweight='bold',arrowprops={'arrowstyle':'-','color':'#555555','lw':.6},zorder=7)
    else:
        ax.text(pt.x,pt.y,str(s.site_id),color='white',ha='center',va='center',fontsize=8,fontweight='bold',zorder=6)
ax.set_xlim(pg.total_bounds[0]-6000,pg.total_bounds[2]+6000);ax.set_ylim(pg.total_bounds[1]-5000,pg.total_bounds[3]+5000)
ax.set_title('14 locations; maximum separation 57.4 km\nColor indicates latest archive closing date at each site',loc='left',fontsize=11)
ax.set_xlabel('Easting (km; NAD83 / UTM zone 18N)');ax.set_ylabel('Northing (km; NAD83 / UTM zone 18N)')
from matplotlib.ticker import FuncFormatter
ax.xaxis.set_major_formatter(FuncFormatter(lambda v,pos:f'{v/1000:.0f}'));ax.yaxis.set_major_formatter(FuncFormatter(lambda v,pos:f'{v/1000:.0f}'))
ax.grid(alpha=.15)
tz=ZoneInfo('America/New_York');start=pd.Timestamp('2019-07-08 09:31',tz=tz)
for y,(_,s) in enumerate(sites.iterrows()):
    subset=case[case.site_id.eq(s.site_id)]
    ends=sorted(set(subset.archive_close_local))
    tm.plot([start.to_pydatetime(),max(ends).to_pydatetime()],[y,y],color='#d8d8d8',lw=2)
    for end in ends:tm.scatter(end.to_pydatetime(),y,s=45,color=colors[end.day],zorder=4)
tm.set_yticks(range(len(sites)),[f'{s.site_id:02d}  {s.road} ({s.records} '+('row)' if s.records==1 else 'rows)') for s in sites.itertuples()]);tm.invert_yaxis()
tm.set_xlim(pd.Timestamp('2019-07-08 06:00',tz=tz),pd.Timestamp('2019-07-11 22:00',tz=tz))
tm.set_xticks([pd.Timestamp(s,tz=tz) for s in ['2019-07-08 12:00','2019-07-09','2019-07-10','2019-07-11']],['Jul 8 noon','Jul 9','Jul 10','Jul 11'])
tm.xaxis.set_minor_locator(mdates.HourLocator(byhour=[12],tz=tz));tm.grid(axis='x',alpha=.2)
tm.set_title('Archive closing endpoints (not verified road reopening)',loc='left',fontsize=11)
tm.set_xlabel('Date in July 2019 (Eastern daylight time)');tm.set_ylabel('Site number, reported route and record count')
fig.legend(handles=[Line2D([0],[0],marker='o',color='none',markerfacecolor=c,label=f'Archive close: July {day}',markersize=7) for day,c in colors.items()],
           loc='lower left',bbox_to_anchor=(.05,.055),frameon=False,ncol=3)
fig.text(.055,.027,'Source: original July export matched 1:1 to RITIS weather archive IDs. Opposite-direction rows share coordinates; 11 of 13 pairs share closing time.',fontsize=9,color='#555555')
fig.savefig(OUT/'spatial_and_timing_pattern.png',dpi=180)
print(json.dumps(summary,indent=2,default=str))
