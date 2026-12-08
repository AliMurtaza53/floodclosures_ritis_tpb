"""Export the exact live-service filter used by the delivered Atlas. No authentication needed."""
from pathlib import Path
import json, re, time, urllib.parse, urllib.request

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parents[1] / 'source_records'
OUT.mkdir(exist_ok=True)
URL = 'https://services.arcgis.com/jIL9msH9OI208GCb/arcgis/rest/services/NOAA_Storm_Events_Database_1950-2021_v2/FeatureServer/0'
s = (ROOT / 'TPB_RTRS_share/TPB_RTRS_Oct2026/maps/02_hazard_memory_atlas/index.html').read_text(encoding='utf-8')
start = s.index('const cogBase'); stop = s.index('const filters', start)
where = '(' + ''.join(re.findall(r'"([^"\n]*)"', s[start:stop])) + ') AND YEAR >= 1996 AND YEAR <= 2024'
def get(params):
    for k in range(3):
        try:
            req = urllib.request.Request(URL + '/query?' + urllib.parse.urlencode(params), headers={'User-Agent':'TPB-GIS-handoff/1.0'})
            result = json.load(urllib.request.urlopen(req, timeout=100))
            if 'error' in result: raise RuntimeError(result['error'])
            return result
        except Exception:
            if k == 2: raise
            time.sleep(2)

count = get({'where':where, 'returnCountOnly':'true', 'f':'json'})['count']
features = []
while len(features) < count:
    page = get({'where':where,'outFields':'*','returnGeometry':'true','outSR':4326,
                'orderByFields':'OBJECTID','resultOffset':len(features),'resultRecordCount':1000,'f':'json'})
    rows = page.get('features',[])
    if not rows: raise RuntimeError('Unexpected empty service page')
    features.extend(rows)
    print(len(features), '/', count, flush=True)
assert len({f['attributes']['OBJECTID'] for f in features}) == count
(OUT/'atlas_storm_service_export.json').write_text(json.dumps({'source':URL,'where':where,'retrieved':'2026-11-24',
    'records':count,'features':features},ensure_ascii=False),encoding='utf-8')
print('Exported',count,'records; coordinates:',sum(bool(f.get('geometry')) for f in features))
