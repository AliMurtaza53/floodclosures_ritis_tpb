from pathlib import Path
import json,html
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,KeepTogether,PageBreak,Table,TableStyle
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
root=Path(__file__).resolve().parents[1]
sections=json.loads((root/'analysis/memo_content.json').read_text(encoding='utf-8'))
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='MemoTitle',fontName='Helvetica-Bold',fontSize=18,leading=22,textColor=HexColor('#243c55'),spaceAfter=10))
styles.add(ParagraphStyle(name='MemoHeading',fontName='Helvetica-Bold',fontSize=11.5,leading=15,textColor=HexColor('#673d99'),spaceBefore=10,spaceAfter=5,keepWithNext=True))
styles.add(ParagraphStyle(name='MemoBody',fontName='Helvetica',fontSize=9.5,leading=13,spaceAfter=6))
styles.add(ParagraphStyle(name='Meta',fontName='Helvetica',fontSize=9,leading=12,textColor=HexColor('#586573'),spaceAfter=10))
story=[Paragraph('July 8, 2019 flood reports<br/>and model-roadway matching',styles['MemoTitle']),Paragraph('Evidence memo | December 2, 2026 | Virginia, Maryland and District of Columbia',styles['Meta'])]
for ix,section in enumerate(sections):
 if ix in [2,3]:story.append(PageBreak())
 story.append(Paragraph(html.escape(section['heading']),styles['MemoHeading']))
 for text in section['paragraphs']:story.append(Paragraph(html.escape(text),styles['MemoBody']))
 if ix==2:
  story.append(Spacer(1,8))
  story.append(Paragraph('Tickets reporting a positive maximum lane count, by overlapping model period',styles['MemoHeading']))
  t=Table([['Reporting group','AM 06–09','MD 09–15','PM 15–19','NT 19–06'],['Virginia',3,14,6,6],['Maryland',1,7,4,4],['District',0,2,1,0]],colWidths=[140,96,96,96,96])
  t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),HexColor('#243c55')),('TEXTCOLOR',(0,0),(-1,0),HexColor('#ffffff')),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTNAME',(0,1),(-1,-1),'Helvetica'),('FONTSIZE',(0,0),(-1,-1),9),('BOTTOMPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),8),('ROWBACKGROUNDS',(0,1),(-1,-1),[HexColor('#eef2f6'),HexColor('#ffffff')]),('ALIGN',(1,0),(-1,-1),'CENTER')]))
  story.append(t);story.append(Spacer(1,6));story.append(Paragraph('Includes retained out-of-region source records. Counts are tickets touching a period; they are not independent blocked roads, simultaneous closures or verified restrictions.',styles['Meta']))
story.append(Paragraph('Primary references: RITIS_SampleFloodEvents.xlsx, specified agency and NOAA worksheets; archived agency parquet; July 2019 Waze exports; supplied news CSV v2; TRueShape2050 model network; TPB model user guide PDF pages 44, 124–125. Exact paths and file hashes are in source_inventory.csv. Reproduction scripts and association records accompany this memo.',styles['Meta']))
def footer(canvas,doc):
 canvas.setStrokeColor(HexColor('#d9dfe5'));canvas.line(43,34,569,34);canvas.setFont('Helvetica',8);canvas.setFillColor(HexColor('#586573'));canvas.drawString(43,22,'July 8, 2019 | Evidence and candidate links; scenario restrictions remain unverified');canvas.drawRightString(569,22,str(doc.page))
doc=SimpleDocTemplate(str(root/'deliverables/July8_2019_evidence_memo.pdf'),pagesize=letter,rightMargin=43,leftMargin=43,topMargin=37,bottomMargin=47,title='July 8, 2019 flood reports and model-roadway matching',author='TPB scenario evidence review')
doc.build(story,onFirstPage=footer,onLaterPages=footer)
print('Memo PDF written')
