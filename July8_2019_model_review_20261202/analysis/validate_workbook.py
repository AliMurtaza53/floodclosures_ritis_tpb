from pathlib import Path
import json,openpyxl
P=Path(__file__).resolve().parents[1];file=P/'deliverables/July8_2019_flood_evidence.xlsx'
w=openpyxl.load_workbook(file,read_only=True,data_only=False)
expected={'Agency reports':69,'NOAA storm events':64,'Waze flood reports':2390,'Combined evidence':69,'Model link mapping':581}
specs={d['name']:d for d in json.loads((P/'analysis/workbook_data.json').read_text(encoding='utf-8'))}
assert w.sheetnames==list(expected)
results=[]
for name,count in expected.items():
 s=w[name];rows=list(s.values)
 assert len(rows)==count+1,(name,len(rows))
 assert len(set(rows[0]))==len(rows[0]),('duplicate header',name)
 assert not any(isinstance(x,str) and x in ['#REF!','#VALUE!','#DIV/0!','#NAME?','#NUM!'] for r in rows for x in r),name
 spec=specs[name]
 assert tuple(rows[0])==tuple(spec['headers']),name
 for ri,(actual,desired) in enumerate(zip(rows[1:],spec['rows']),2):
  for ci,(x,y) in enumerate(zip(actual,desired)):
   key=spec['columns'][ci]
   if y is None:assert x is None,(name,ri,key,x)
   elif key in ['start_local','closed_local','end_local'] and isinstance(y,str):assert x.isoformat()[:19]==y[:19],(name,ri,key,x,y)
   elif (key.endswith('_id') or key.endswith('_node')) and isinstance(y,(int,float)):assert str(x)==(str(int(y)) if float(y).is_integer() else str(y)),(name,ri,key,x,y)
   elif isinstance(y,(int,float)) and not isinstance(y,bool):assert abs(x-y)<1e-7,(name,ri,key,x,y)
   else:assert x==y or (y=='' and x is None),(name,ri,key,x,y)
 if name=='Agency reports':
  assert len(set(r[0] for r in rows[1:]))==69
  datecol=rows[0].index('Report start EDT');assert rows[1][datecol].year==2019
 if name=='Combined evidence':assert len(set(r[0] for r in rows[1:]))==69
 results.append({'sheet':name,'records':count,'columns':len(rows[0]),'date_type_checked':name=='Agency reports','passed':True})
w.close()
(P/'deliverables/workbook_validation.json').write_text(json.dumps(results,indent=2),encoding='utf-8');print(json.dumps(results,indent=2))
