"""Local paperwork on selected copies. Imported text never becomes a spreadsheet formula."""
from pathlib import Path
from io import BytesIO
from decimal import Decimal
import re,zipfile,html,difflib,datetime
from .intent import clean
from . import planner
MONTHS=['stycz','lut','mar','kwie','maj','czerw','lip','sierp','wrze','pazdz','listop','grudz']
def month(text):
    m=next((i for i,v in enumerate(MONTHS,1) if re.search(r'\b'+v+r'\w*',clean(text))),0)
    y=re.search(r'\b(19\d\d|20\d\d|21\d\d)\b',text)
    return (m,int(y[1])) if y else m
def bill(path,text,selected_month):
    quotes=planner.candidates(text)
    dates=sorted(set(d for d,k,q,t in quotes if 'wypowiedzenia (' not in q))
    m,y=selected_month if isinstance(selected_month,tuple) else (selected_month,0)
    issued=sorted({d for d,k,q,t in quotes if re.search(r'\bwystawi\w*|\bdata faktur',clean(q))})
    dates=issued or dates
    if (m or y) and dates and not any((not m or int(d[5:7])==m) and (not y or int(d[:4])==y) for d in dates):return
    uncertain=(m or y) and len(dates)!=1
    matches=[]
    for i,line in enumerate(text.splitlines(),1):
        for m in re.finditer(r'(?<![\d.,-])(\d{1,3}(?:[ \xa0]\d{3})+|\d{1,9})(?:[,.](\d\d))?\s*(?:zł|pln)\b',line,re.I):
            value=planner.amount(m[1]+'.'+(m[2] or '00'))
            score=2 if re.search('do zaplaty|naleznosc|razem brutto',clean(line)) else 1 if re.search('suma|razem|brutto',clean(line)) else 0
            matches.append((score,value,i,line.strip()[:360]))
    best=[v for v in matches if v[0]==max(m[0] for m in matches)]
    value=(best[0][1] if len(best)==1 else None)
    if uncertain:return (path.name,', '.join(dates[:6]) or 'Bez daty',None,'Potwierdź datę wystawienia i kwotę. '+(' / '.join(v[3] for v in best[:2])))
    return (path.name,', '.join(dates[:6]),value,'\n'.join(f'Wiersz {i}  ·  {q}' for _,_,i,q in best[:6]) or 'Nie znaleziono kwoty PLN')
def workbook(rows):
    import xlsxwriter
    buf=BytesIO()
    with xlsxwriter.Workbook(buf,{'in_memory':True,'strings_to_formulas':False,'strings_to_urls':False}) as wb:
        tab=wb.add_worksheet('Rachunki')
        header=wb.add_format({'bold':1,'font_color':'white','bg_color':'#164464'})
        money=wb.add_format({'num_format':'#,##0.00 "zł"'})
        wrap=wb.add_format({'text_wrap':True,'valign':'top'})
        for j,(key,size) in enumerate(zip(['Dokument','Daty w treści','Kwota','Podstawa odczytu'],[31,25,18,79])):
            tab.set_column(j,j,size);tab.write(0,j,key,header)
        for i,(name,dates,cents,quote) in enumerate(rows,1):
            tab.write(i,0,name);tab.write(i,1,dates);tab.write_number(i,2,cents/100,money);tab.write(i,3,quote,wrap);tab.set_row(i,45)
        tab.freeze_panes(1,0);tab.autofilter(0,0,len(rows),3)
        tab.write(len(rows)+1,1,'Razem',header)
        tab.write_formula(len(rows)+1,2,f'=SUM(C2:C{len(rows)+1})',money,sum(row[2] for row in rows)/100)
    return buf.getvalue()
def paragraphs(path):
    from docx import Document
    from docx.text.paragraph import Paragraph
    from wallfice.editors.files import read_file
    doc=Document(BytesIO(read_file(path)))
    return [p.text if isinstance(p,Paragraph) else '\n'.join('   |   '.join(c.text for c in r.cells) for r in p.rows) for p in doc.iter_inner_content()]
def changes(a,b):
    for op,i,j,k,l in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
        if op=='equal':continue
        reason={'replace':'Zmiana','insert':'Dodano','delete':'Usunięto'}[op]
        if op=='delete' and j==i+1 and a[i] in b:reason='Możliwe przesunięcie do akapitu '+str(1+b.index(a[i]))
        yield (reason, i+1, k+1,'\n'.join(a[i:j]),'\n'.join(b[k:l]))
from .word_exchange import prepare_letters,compare_parts,report,sheets,SCOPE

def letters(template,path,sheet=None):
    from wallfice.editors.files import read_file
    from .word_exchange import recipients,fields_in,FIELD
    _,rows=recipients(read_file(path),sheet,fields_in(template))
    return [FIELD.sub(lambda match:row[match[1]],template) for row in rows]

def letter_zip(items):
    from docx import Document
    from wallfice.ui.word_tools import render_pdf
    out=BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for i,item in enumerate(items,1):
            d=Document()
            for row in item.splitlines():d.add_paragraph(row)
            b=BytesIO();d.save(b);z.writestr(f'Pismo-{i:03}.docx',b.getvalue())
            z.writestr(f'Pismo-{i:03}.pdf',render_pdf('<div style="font-size:12pt;line-height:145%">'+html.escape(item).replace('\n','<br>')+'</div>'))
    return out.getvalue()

