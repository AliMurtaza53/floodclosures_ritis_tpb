"""Read the supplied workbook with bundled Python. Preserve source row IDs and cell values."""
from pathlib import Path
import json,hashlib,datetime
import openpyxl
ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parents[1]
FILE=Path(r'C:\Users\akothaw\OneDrive - George Mason University - O365 Production\Research\MWCOG\OneDrive_1_9-9-2026\Road Closure Analysis\Step0_RITISreview\RITIS_SampleFloodEvents.xlsx')
w=openpyxl.load_workbook(FILE,data_only=True,read_only=True)
data={}
for sheet in ['Events from DOT_07082019','NOAA_events_inCOG_2019-07-08']:
    ws=w[sheet];it=ws.iter_rows(values_only=True);headers=list(next(it));rows=[]
    for rownum,row in enumerate(it,2):
        obj={str(k):v for k,v in zip(headers,row) if k is not None}
        check='Agency' if sheet.startswith('Events') else 'EVENT_ID'
        if obj.get(check) is None:continue
        obj['source_excel_row']=rownum
        for k,v in obj.items():
            if isinstance(v,(datetime.date,datetime.datetime,datetime.time)):obj[k]=v.isoformat()
        rows.append(obj)
    data[sheet]=rows
data['source']={'workbook':str(FILE),'sha256':hashlib.sha256(FILE.read_bytes()).hexdigest(),
                'worksheets':w.sheetnames,'periods_confirmed_by_user':{'AM':'06:00-09:00','MD':'09:00-15:00','PM':'15:00-19:00','NT':'19:00-06:00 next day'}}
(OUT/'sources/input_workbook.json').write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf-8')
print('Agency records',len(data['Events from DOT_07082019']),'NOAA records',len(data['NOAA_events_inCOG_2019-07-08']))
