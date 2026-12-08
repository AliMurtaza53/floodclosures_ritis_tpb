from pathlib import Path
import json,pandas as pd,numpy as np,pyogrio,geopandas as gpd
P=Path(__file__).resolve().parents[1];D=P/'deliverables';G=D/'July8_2019_flood_evidence.gdb'
expected={'agency_reports_with_evidence':69,'noaa_storm_events':64,'waze_flood_reports':2390,'news_support_supplied_status':60,'news_all_supplied_records':72,'model_network_reference':52908,'agency_model_link_candidates':574,'candidate_link_period_review':2296}
checks=[]
assert set(expected)|{'TPB_member_boundaries','supporting_evidence_associations'} <= {x[0] for x in pyogrio.list_layers(G)},'Required layer missing'
for layer,geom in pyogrio.list_layers(G):
 d=pyogrio.read_dataframe(G,layer=layer)
 if layer in expected:assert len(d)==expected[layer],(layer,len(d))
 if geom:
  assert d.crs.to_epsg()==26918,(layer,d.crs)
  assert not d.geometry.isna().any(),layer
  assert not d.geometry.is_empty.any(),layer
  assert d.geometry.is_valid.all(),(layer,'invalid geometry')
 checks.append({'layer':layer,'rows':len(d),'geometry':geom,'valid':True})
agency=pyogrio.read_dataframe(G,layer='agency_reports_with_evidence');c=pyogrio.read_dataframe(G,layer='agency_model_link_candidates');m=pyogrio.read_dataframe(G,layer='model_network_reference');period=pyogrio.read_dataframe(G,layer='candidate_link_period_review');assoc=pyogrio.read_dataframe(G,layer='supporting_evidence_associations')
assert agency.case_id.nunique()==69
assert m.LinkID.nunique()==52908
assert set(c.case_id)<=set(agency.case_id)
assert set(c.model_link_id)<=set(m.LinkID)
assert set(assoc.case_id)<=set(agency.case_id)
assert period.verified_lanes_closed.isna().all()
assert period.scenario_remaining_lanes.isna().all()
assert not c.duplicated(['case_id','model_link_id']).any()
source=pd.read_pickle(P/'analysis/combined.pkl')
assert agency.set_index('case_id').match_category.to_dict()==source.set_index('case_id').match_category.to_dict()
assert all((source[p+'_ticket_overlap_minutes']>=0).all() for p in ['AM','MD','PM','NT'])
for p,maxm in [('AM',180),('MD',360),('PM',240),('NT',660)]:assert source[p+'_ticket_overlap_minutes'].le(maxm).all()
# Exact source event IDs remain resolvable from association records.
ids={'NOAA NCEI':set(pd.read_pickle(P/'analysis/noaa.pkl').noaa_id.astype(str)),'Waze':set(pd.read_pickle(P/'analysis/waze.pkl').waze_id),'Supplied news/LSR':set(pd.read_pickle(P/'analysis/news.pkl').record_id)}
for key,d in assoc.groupby('source'):
 assert set(d.evidence_id.astype(str))<=ids[key],key
result={'checks':checks,'join_keys_valid':True,'verified_scenario_parameters_left_null':True,'period_bounds_valid':True,'source_association_ids_valid':True}
(D/'spatial_validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))
