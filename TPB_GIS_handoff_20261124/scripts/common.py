from pathlib import Path
import json, re
import geopandas as gpd
import pandas as pd
import numpy as np
import pyogrio
from shapely import force_2d, make_valid

OUT = Path(__file__).resolve().parents[1]
ROOT = OUT.parent
SHARED = ROOT / 'TPB_RTRS_share/TPB_RTRS_Oct2026/maps'
REGIONAL = ROOT / 'rclosures/projectdata/external_raw/boundary/Regional_Boundaries.gdb'
for name in ['spatial','tables','audit','source_records','reference_figures']:
    (OUT/name).mkdir(exist_ok=True)
INVENTORY = []

def read_js(path, name=None):
    text = Path(path).read_text(encoding='utf-8-sig')
    if name:
        m = re.search(r'(?:const\s+|window\.)'+re.escape(name)+r'\s*=\s*',text)
        if not m: raise ValueError(f'{name} not found in {path}')
        text = text[m.end():]
    else:
        text = text[text.index('=')+1:]
    return json.JSONDecoder().raw_decode(text.lstrip())[0]

def from_fc(fc):
    return gpd.GeoDataFrame.from_features(fc.get('features',[]), crs=4326)

def normalize(df):
    df = df.copy()
    renames = {}
    used = set()
    for c in df.columns:
        if c=='geometry': continue
        new = re.sub(r'[^a-zA-Z0-9_]', '_', c).strip('_')[:60]
        if not new or new[0].isdigit(): new='f_'+new
        if new.lower() in ['objectid','fid','shape']: new='source_'+new.lower()
        base = new; n=1
        while new.lower() in used:
            n+=1; new=base+'_'+str(n)
        used.add(new.lower()); renames[c]=new
    df = df.rename(columns=renames)
    for c in df.columns:
        if c=='geometry': continue
        s=df[c]
        if pd.api.types.is_bool_dtype(s): df[c]=s.astype('Int32')
        elif pd.api.types.is_integer_dtype(s):
            if s.dropna().empty or (s.min()>=-2147483647 and s.max()<=2147483647): df[c]=s.astype('Int32')
            else: df[c]=s.astype('string')
        elif isinstance(s.dtype, pd.DatetimeTZDtype): df[c]=s.dt.strftime('%Y-%m-%dT%H:%M:%SZ')
        elif s.dtype=='object':
            df[c]=s.map(lambda v:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list,tuple)) else v)
            if df[c].dropna().map(type).nunique()>1: df[c]=df[c].astype('string')
    return df, renames

def write_layer(df, name, source, description, db='shared_maps.gdb'):
    dest=OUT/'spatial'/db
    isgeo=isinstance(df,gpd.GeoDataFrame) and 'geometry' in df
    repairs=0
    if isgeo:
        df=df.copy(); df.geometry=force_2d(df.geometry); df=df.to_crs(26918)
        bad=~df.geometry.is_valid
        repairs=int(bad.sum())
        if repairs:
            df.loc[bad,'geometry']=df.loc[bad,'geometry'].map(make_valid)
    data,rename=normalize(df)
    multi = isgeo and any(str(t).startswith('Multi') for t in data.geometry.geom_type.unique())
    pyogrio.write_dataframe(data, dest, layer=name, driver='OpenFileGDB', **({'promote_to_multi':True} if multi else {}))
    info=pyogrio.read_info(dest,layer=name)
    assert info['features']==len(data),(name,info['features'],len(data))
    rec={'database':db,'layer':name,'features':len(data),'geometry':info['geometry_type'],
         'coordinate_system':'EPSG:26918, NAD83 / UTM zone 18N (metres)' if isgeo else 'nonspatial table',
         'source':str(source),'description':description,'field_renames':rename,
         'geometry_repairs':repairs,
         'fields':{c:str(data[c].dtype) for c in data.columns if c!='geometry'}}
    INVENTORY.append(rec)
    print('WROTE',db,name,len(data),flush=True)
    return data

def save_inventory(filename):
    (OUT/'audit'/filename).write_text(json.dumps(INVENTORY,indent=2,ensure_ascii=False),encoding='utf-8')
