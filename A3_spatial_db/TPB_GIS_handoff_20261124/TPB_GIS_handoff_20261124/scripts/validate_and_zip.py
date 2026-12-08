"""Independent read-back checks and recipient ZIPs."""
from common import *
import hashlib,zipfile

def main():
    checks=[]
    inventories=[]
    for f in ['shared_map_layers.json','july2019_layers.json','july2019_context_layers.json']:
        inventories.extend(json.loads((OUT/'audit'/f).read_text(encoding='utf-8')))
    for item in inventories:
        path=OUT/'spatial'/item['database'];layer=item['layer']
        info=pyogrio.read_info(path,layer=layer)
        assert info['features']==item['features'],layer
        r={'database':item['database'],'layer':layer,'records':info['features'],'count_pass':True}
        if item['geometry']:
            g=gpd.read_file(path,layer=layer)
            r.update({'null_geometry':int(g.geometry.isna().sum()),'empty_geometry':int(g.geometry.is_empty.sum()),
                'invalid_geometry':int((~g.geometry.is_valid).sum()),'crs':g.crs.to_string()})
            assert r['invalid_geometry']==r['empty_geometry']==r['null_geometry']==0,layer
            assert g.crs.to_epsg()==26918,layer
            if layer=='tpb_roads_with_flood_risk':
                assert g.seg_guid.is_unique
                assert g.seg_guid.notna().all()
                assert g['fi_2020_riskscore'].between(0,3).all()
            if layer=='flood_history_links':
                assert int(g.closure_count.sum())==3898
                assert g.seg_guid.is_unique
                assert (g.composite_score>=g.closure_count).all()
                assert (g.composite_score<=g.closure_count*2).all()
        checks.append(r)
    # TRIP counts must reconcile by distinct project ID, not feature-part count.
    reg=pd.read_csv(OUT/'tables/trip_all_40_projects.csv')
    assert len(reg)==reg.project_uid.nunique()==40
    assert reg.spatial_representation.value_counts().to_dict()=={'asset_geometry':26,'program_footprint':13,'listed_only':1}
    # July evidential classes must reconcile and leave model-link modifications unknown.
    case=pd.read_csv(OUT/'tables/july2019_all_agency_flood_records.csv')
    assert len(case)==case.case_id.nunique()==62
    expected={'simultaneous_batch_review':27,'reported_lane_closure':23,'flood_report_no_lane_count':9,'weather_alert':3}
    assert case.evidence_class.value_counts().to_dict()==expected
    assert case.capacity_change_percent.isna().all() and case.model_from_node.isna().all()
    assert (case.incident_minutes>=0).all()
    assert not case.full_road_closure_confirmed.any()
    (OUT/'audit/readback_checks.json').write_text(json.dumps({'status':'passed','layers':checks,
        'trip_distinct_projects':40,'july_evidence_classes':expected},indent=2),encoding='utf-8')
    # Main GIS handoff ZIP. No environment dependencies, local caches or transient lock files.
    mainzip=OUT.parent/(OUT.name+'.zip')
    files=[f for f in OUT.rglob('*') if f.is_file() and '__pycache__' not in f.parts and not f.name.endswith('.lock')]
    manifest=[{'path':str(f.relative_to(OUT)),'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()} for f in files]
    pd.DataFrame(manifest).to_csv(OUT/'audit/package_file_hashes.csv',index=False)
    files=[f for f in OUT.rglob('*') if f.is_file() and '__pycache__' not in f.parts and not f.name.endswith('.lock')]
    with zipfile.ZipFile(mainzip,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for f in files:z.write(f,arcname=str(Path(OUT.name)/f.relative_to(OUT)))
    with zipfile.ZipFile(mainzip) as z: assert z.testzip() is None
    # Smaller evidence-only copy for the travel-demand model team.
    scenariozip=OUT.parent/'July8_2019_scenario_evidence_20261124.zip'
    with zipfile.ZipFile(scenariozip,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for f in files:
            rel=f.relative_to(OUT)
            if (rel.parts[0]=='spatial' and 'july2019' in str(rel)) or ('july2019' in f.name) or (
                rel.parts[0]=='source_records' and len(rel.parts)>1 and rel.parts[1].startswith('july2019')) or (
                f.name in ['README.txt','LAYER_INVENTORY.csv','FIELD_DICTIONARY.csv','ARCGIS_SYMBOLOGY.csv','SERVICE_CONNECTIONS.csv',
                           'prior_evidence_sources.json','prior_notebook_checks.json','existing_model_method.txt','existing_validation_slides_text.txt','readback_checks.json']):
                z.write(f,arcname=str(Path('July8_2019_scenario_evidence')/rel))
        z.writestr('July8_2019_scenario_evidence/START_HERE.txt',
            'This evidence-only subset contains spatial/july2019_evidence.gdb and July incident tables.\n'
            'Start with tables/july2019_reported_lane_closures_for_review.csv (23 reports) and the all-agency table (62 reports).\n'
            'Read the JULY 8, 2019 sections of README.txt before applying closures to a model.\n'
            'The README/inventory also describe shared_maps.gdb, which is included only in the full GIS handoff, not this smaller subset.\n')
    with zipfile.ZipFile(scenariozip) as z:assert z.testzip() is None
    for f in [mainzip,scenariozip]:print(str(f),round(f.stat().st_size/1e6,1),'MB')
    print('Passed:',len(checks),'geodatabase feature classes/tables; 40 TRIP projects; 62 classified July agency records')

if __name__=='__main__':main()
