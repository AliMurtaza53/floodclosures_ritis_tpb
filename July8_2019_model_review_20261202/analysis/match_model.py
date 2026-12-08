"""Retrieve directional model-link candidates and document a reproducible, conservative match classification."""
from prepare_evidence import *
from shapely.geometry import Point
from difflib import SequenceMatcher
from math import atan2,degrees

def cleanroad(s):
 s=str(s or '').upper().strip()
 for a,b in [('BOULEVARD','BLVD'),('HIGHWAY','HWY'),('PARKWAY','PKWY'),('AVENUE','AVE'),('STREET','ST'),('DRIVE','DR'),('ROAD','RD'),('LANE','LN'),('COURT','CT')]:s=re.sub(r'\b'+a+r'\b',b,s)
 return re.sub(r'[^A-Z0-9]','',s)
def route(s):
 s=str(s or '').upper().strip();m=re.search(r'\b(INTERSTATE|I|US|MD|VA|RT|SR)[\s.\-]*(\d+)(AL)?',s)
 return (('I' if m.group(1)=='INTERSTATE' else 'RT' if m.group(1)=='SR' else m.group(1))+m.group(2)+(m.group(3) or '')) if m else ''
def stated_dirs(r):
 d=str(r.direction or '').upper();loc=str(r.location or '').upper()
 out=set()
 for name,c in [('NORTH','N'),('SOUTH','S'),('EAST','E'),('WEST','W')]:
  if name in d:out.add(c)
 terminal=re.search(r'\((NB|SB|EB|WB)\)\s*$',loc)
 head=re.split(r'\bAT\b|\bPAST\b|\bPRIOR\b|\bBEFORE\b|\bBETWEEN\b|@',loc)[0]
 head_dirs={c for name,c in [('NORTH','N'),('SOUTH','S'),('EAST','E'),('WEST','W')] if re.search(r'\b'+name+r'\b',head)}
 if out:
  if terminal and terminal.group(1)[0] not in out:return '', 'conflicting source Direction and terminal location direction'
  return ''.join(sorted(out)), 'source Direction'
 if terminal and head_dirs and terminal.group(1)[0] not in head_dirs:return '', 'conflicting main-road and terminal location directions'
 if head_dirs:return ''.join(sorted(head_dirs)), 'main-road compass text in Location'
 # Compass direction at the end of state/local route number or a terminal (NB)/(WB) marker.
 m=re.search(r'\((NB|SB|EB|WB)\)\s*$',loc)
 if m:return m.group(1)[0],'terminal direction in Location'
 m=re.search(r'(?:RT\.?|VA|US|MD|I)[\s-]*\d+(N|S|E|W)(?:\b|\s|\()',loc)
 if m:return m.group(1),'route suffix in Location'
 both=re.search(r'\b(NORTH/SOUTH|SOUTH/NORTH|EAST/WEST|WEST/EAST)\b',loc)
 if both:return ('NS' if 'NORTH' in both.group() else 'EW'),'two directions in Location'
 if 'INNER LOOP' in loc or 'OUTER LOOP' in loc:return '', 'loop direction requires corridor interpretation'
 return '', 'unknown'
def geometry_bearing(line,point):
 p=line.project(point);a=line.interpolate(max(0,p-25));b=line.interpolate(min(line.length,p+25))
 bearing=(degrees(atan2(b.x-a.x,b.y-a.y))+360)%360
 return bearing
def compass(bearing):return ['N','NE','E','SE','S','SW','W','NW'][int((bearing+22.5)//45)%8]
def agrees(bearing,dirs):
 if not dirs:return None
 angles={'N':0,'E':90,'S':180,'W':270}
 delta=min(abs((bearing-angles[d]+180)%360-180) for d in dirs)
 return True if delta<=67.5 else False if delta>=112.5 else None
def main():
 a=pd.read_pickle(OUT/'analysis/agency.pkl')
 m=gpd.read_file(ROOT/'TPB_ArcGIS/tpb_MODEL_ROADS/TRueShape2050.shp').to_crs(26918)
 # Guide facility types 0=centroid; 1..6 physical highway types. LType H narrows out transit-only geometry.
 eligible=m.FType.between(1,6)&m.LType.eq('H')
 roads=m[eligible].copy();excluded=m[~eligible]
 print('Road links eligible:',len(roads),'excluded connectors/transit/unclassified:',len(excluded),flush=True)
 # Reciprocal logical links should reverse both node IDs and geometry endpoints.
 pairs={(int(r.ANode),int(r.BNode)):r for r in roads.itertuples()}
 reciprocal_ok={}
 for r in roads.itertuples():
  other=pairs.get((int(r.BNode),int(r.ANode)))
  reciprocal_ok[r.LinkID]=bool(other is not None and Point(r.geometry.coords[0]).distance(Point(other.geometry.coords[-1]))<1 and Point(r.geometry.coords[-1]).distance(Point(other.geometry.coords[0]))<1)
 roads['reciprocal_geometry_check']=roads.LinkID.map(reciprocal_ok)
 # Nearby named reference-road hints help read numeric Virginia routes. They do not certify route equivalence.
 ref=gpd.read_parquet(ROOT/'rclosures/projectdata/external_raw/tpb_roads/tpb_roads_resilience.parquet')[['seg_guid','geometry']].to_crs(26918)
 names=pd.read_parquet(ROOT/'rclosures/overnight/ritis_flood/ref/road_flood_scores.parquet')[['seg_guid','name']]
 ref=ref.merge(names,on='seg_guid',how='left')
 ag=point_gdf(a)
 near=gpd.sjoin_nearest(ag[['case_id','geometry']],ref,how='left',max_distance=100,distance_col='reference_distance_m')
 near=near.sort_values(['case_id','reference_distance_m']).drop_duplicates('case_id').set_index('case_id')
 a['reference_street_hint']=a.case_id.map(near['name']);a['reference_hint_distance_m']=a.case_id.map(near.reference_distance_m)
 directions=[stated_dirs(r) for r in a.itertuples()];a['reported_compass_directions']=[x[0] for x in directions];a['direction_basis']=[x[1] for x in directions]
 # Candidate retrieval radius is deliberately generous and disclosed. It is not an acceptance radius.
 c=gpd.sjoin(ag[['case_id','geometry']],roads,how='inner',predicate='dwithin',distance=500)
 rg=gpd.GeoSeries(roads.geometry.loc[c.index_right].values,index=c.index,crs=26918)
 c['distance_m']=c.geometry.distance(rg)
 attrs=a.set_index('case_id')
 records=[]
 for (_,r),line in zip(c.iterrows(),rg):
  ev=attrs.loc[r.case_id];name=str(r.StreetName or '');rr=route(ev.road);nr=route(name)
  # Virginia secondary routes are written RT in the incident export and VA in this network.
  # Equivalence is state-specific and requires the same route number; a nearby name is insufficient.
  if ev.state=='VA':
   rr=re.sub(r'^RT(?=\d)','VA',rr);nr=re.sub(r'^RT(?=\d)','VA',nr)
  direct=bool(rr and nr and rr==nr)
  # I-95/I-495 concurrency in the map name can contain multiple route numbers.
  routes={route(x) for x in re.findall(r'(?:INTERSTATE|I|US|MD|VA|RT|SR)[\s.\-]*\d+(?:AL)?',name.upper())}
  direct=direct or bool(rr and rr in routes)
  source_name=cleanroad(ev.road);model_name=cleanroad(name);hint=cleanroad(ev.reference_street_hint)
  textmatch=bool(source_name and model_name and len(source_name)>4 and (source_name in model_name or model_name in source_name)) and not rr
  hintmatch=bool(hint and model_name and len(hint)>4 and (hint in model_name or model_name in hint))
  bearing=geometry_bearing(line,r.geometry);direction=agrees(bearing,ev.reported_compass_directions)
  is_ramp=int(r.FType)==6 or 'RAMP' in name.upper()
  requested_ramp=bool(re.search(r'\bRAMP\b',str(ev.location).upper()))
  unsupported_ramp=is_ramp and not requested_ramp
  roadconflict=bool(rr and nr and rr!=nr and not direct)
  name_support='reported route' if direct else 'reported street' if textmatch else 'nearby reference street hint' if hintmatch else 'distance only'
  penalty=(0 if direct or textmatch else 60 if hintmatch else 250)+(200 if direction is False else 0)+(200 if roadconflict else 0)+(180 if unsupported_ramp else 0)
  rec={'case_id':r.case_id,'model_link_id':int(r.LinkID),'model_a_node':int(r.ANode),'model_b_node':int(r.BNode),
   'model_street_name':name,'distance_m':round(r.distance_m,2),'name_support':name_support,'reference_hint':ev.reference_street_hint,
   'reference_hint_distance_m':ev.reference_hint_distance_m,'reported_route':rr,'model_route':nr,'route_conflict':roadconflict,
   'reported_direction':ev.reported_compass_directions,'model_heading_degrees':round(bearing,1),'model_compass_heading':compass(bearing),
   'direction_agrees':direction,'direction_basis':ev.direction_basis,'reciprocal_geometry_check':r.reciprocal_geometry_check,
   'travel_direction_code':r.TravelDire,'oneway_code':int(r.Oneway),'facility_type':int(r.FType),'model_jurisdiction_code':int(r.JUR),
   'network_year':int(r.NetYear),'project_id':r.ProjectID,'model_am_lanes':int(r.AMLane),'model_md_lanes':int(r.OPLane),
   'model_pm_lanes':int(r.PMLane),'model_nt_lanes':int(r.OPLane),'model_am_limit':int(r.AMLimit),
   'model_md_limit':int(r.OPLimit),'model_pm_limit':int(r.PMLimit),'model_nt_limit':int(r.OPLimit),
   'rank_cost':float(r.distance_m+penalty),'reported_max_lanes_closed':ev.max_lanes_closed,
   'post_2017_project_code':int(r.NetYear)>2017,'ramp_review':unsupported_ramp,'source_location_review':bool(ev.location_review)}
  # Disclosed descriptive match categories; these are not statistical probabilities.
  if ev.location_review: status='Unresolved: source location unknown'
  elif roadconflict:status='Unresolved: route number or concurrency'
  elif direction is False:status='Rejected: opposite direction'
  elif unsupported_ramp:status='Review: ramp versus reported road'
  elif r.distance_m<=60.96 and (direct or textmatch) and direction is True:status='Strong candidate: route/street and direction'
  elif r.distance_m<=60.96 and hintmatch and direction is True:status='Provisional: reference-name and direction'
  elif r.distance_m<=150 and (direct or textmatch):status='Provisional: route/street; direction or offset unresolved'
  elif r.distance_m<=150 and hintmatch:status='Provisional: reference-name; direction or offset unresolved'
  else:status='Unresolved: spatial candidate only'
  rec['match_category']=status
  rec['closure_verified']=False
  rec['affected_segment_limits']='point-associated link only; full affected road stretch unverified'
  for period in PERIODS:
   rec[period+'_ticket_overlap_minutes']=ev[period+'_ticket_overlap_minutes']
   rec[period+'_model_closed_or_transit_only']=rec['model_'+period.lower()+'_limit']==9
   rec[period+'_lane_count_exceeds_model']=pd.notna(ev.max_lanes_closed) and ev.max_lanes_closed>rec['model_'+period.lower()+'_lanes']
   rec[period+'_verified_lanes_closed']=np.nan
  records.append(rec)
 links=pd.DataFrame(records)
 links=links.sort_values(['case_id','rank_cost','distance_m','model_link_id']);links['candidate_order']=links.groupby('case_id').cumcount()+1
 # Preserve up to 12 candidates to inspect intersections and reciprocal directions; never silently select one for each record.
 links=links[links.candidate_order<=12].copy()
 status_rank={'Strong candidate: route/street and direction':0,'Provisional: reference-name and direction':1,
  'Provisional: route/street; direction or offset unresolved':2,'Provisional: reference-name; direction or offset unresolved':3}
 links['support_rank']=links.match_category.map(status_rank).fillna(9)
 best=[]
 for ev in a.itertuples():
  cand=links[links.case_id.eq(ev.case_id)].sort_values(['support_rank','rank_cost'])
  if cand.empty:
   best.append({'case_id':ev.case_id,'best_model_link_id':None,'match_category':'Unresolved: no eligible road within 500 m','preferred_candidate_ids':'','supported_candidates':0})
   continue
  valid=cand[cand.support_rank.lt(9)];top=cand.iloc[0]
  # Equal-support adjacent/reciprocal links remain alternatives, with number explicitly reported.
  pool=valid[valid.support_rank.eq(valid.support_rank.min())&valid.distance_m.le(valid.distance_m.min()+30)] if len(valid) else cand.head(0)
  best.append({'case_id':ev.case_id,'best_model_link_id':int(top.model_link_id),'best_model_road':top.model_street_name,
   'best_distance_m':top.distance_m,'match_category':top.match_category,'preferred_candidate_ids':' | '.join(pool.model_link_id.astype(str)),
   'supported_candidates':len(valid),'ambiguous_nearby_supported_links':len(pool)>1,
   'best_model_am_lanes':top.model_am_lanes,'best_model_md_lanes':top.model_md_lanes,'best_model_pm_lanes':top.model_pm_lanes,
   'best_model_nt_lanes':top.model_nt_lanes,'best_model_heading':top.model_compass_heading,
   'best_candidate_post_2017':bool(top.post_2017_project_code)})
 a=a.merge(pd.DataFrame(best),on='case_id')
 links.to_pickle(OUT/'analysis/model_link_candidates.pkl');a.to_pickle(OUT/'analysis/agency_matched.pkl')
 links.to_csv(OUT/'outputs/model_link_candidates.csv',index=False)
 selected=roads[roads.LinkID.isin(links.model_link_id)].copy();selected.to_pickle(OUT/'analysis/model_geometries.pkl')
 # Save raw network metadata, excluded link summary and precise definitions, including the undocumented direction codes.
 info={'links_total':len(m),'eligible_physical_road_links':len(roads),'excluded_link_types':len(excluded),
   'match_categories':a.match_category.value_counts().to_dict(),'source_points_with_multiple_supported_candidates':int(a.ambiguous_nearby_supported_links.fillna(False).sum()),
   'candidate_pairs':len(links),'reciprocal_geometry_checks_passed':int(roads.reciprocal_geometry_check.sum()),
   'direction_method':'A-to-B line tangent at point projection; reciprocal A/B geometry check. N/R are retained, not interpreted as compass directions.',
   'lane_fields':'AM=AMLane, PM=PMLane, MD/NT=OPLane (guide tables 23-24). 7-lane centroid placeholders excluded with FType=0.',
   'guide_pages_pdf':[44,124,125,131,226],'candidate_radius_metres':500,'close_offset_metres':60.96,
   'provisional_offset_metres':150,'note':'Strong/provisional describe geometric evidence only, not confirmed flooding, closure duration or capacity reductions.'}
 save_json(info,'model_matching_summary.json');print(json.dumps(info,indent=2))
 print(a[['case_id','state','road','reference_street_hint','best_model_road','best_distance_m','match_category']].to_string(index=False))
if __name__=='__main__':main()
