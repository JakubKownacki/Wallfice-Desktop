"""Local conversions. Treat the source as data. No implicit upload, model or disk write."""
from pathlib import Path
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from io import BytesIO
import re
from .intent import clean

ACTIONS={
 'lesson':('quiz','Prezentacja, fiszki, notatki i sprawdzian','.pdf .docx .txt .pptx','.folder'),
 'facts':('docx','Kwoty i terminy z numerami stron','.pdf .png .jpg .jpeg','.docx'),
 'months':('docx','Porównanie wydatków według miesięcy','.xlsx','.docx'),
 'doc_slides':('slides','Z dokumentu do prezentacji','.docx .txt','.pptx'),
 'doc_site':('code','Z tekstu do Studio WWW','.docx .txt',''),
 'photo_site':('code','Ze zdjęcia do Studio WWW','.png .jpg .jpeg .webp',''),
 'chart_slides':('slides','Z arkusza do prezentacji z wykresem','.xlsx','.pptx'),
 'report':('docx','Raport wydatków z wykresem','.xlsx','.docx'),
 'pdf_text':('docx','Edytowalny tekst z PDF lub skanu','.pdf .png .jpg .jpeg','.docx'),
 'pdf_short':('docx','Skrót z numerami stron','.pdf','.docx'),
 'slides_pdf':('pdf','Z prezentacji do PDF','.pptx','.pdf'),
 'budget':('sheet','Budżet domowy z wykresem','','.xlsx'),
 'atlas':('slides','Prezentacja z lokalnych materiałów','','.pptx'),
 'resume':('cv','Przygotuj edytowalne CV','',''),
 'formula':('sheet','Formuła z polecenia po polsku','','')
}
def route(text,paths=()):
    q=clean(text)
    if re.search(r'\b(nie|bez|wyslij|opublikuj|zastap|usun|nadpisz|anuluj)\b',q) or '|' in q:return
    ext=Path(paths[0]).suffix.lower() if len(paths)==1 else ''
    from .lesson_pack import match
    if len(paths)<=1 and match(text):return 'lesson'
    if len(paths)<=1 and (ext=='.xlsx' or re.search('arkusz|wydatk|tabel',q)) and re.search('porownaj|zestaw|podsumuj|raport',q) and 'miesi' in q and 'kosztorys' not in q:return 'months'
    if len(paths)>1 or re.search(r'\b(kosztorys\w*|na podstawie zalacznik\w*|porownaj|polacz|szablon\w*)\b',q):return
    if not paths:
        if re.search(r'(budzet\w* domow|wydatk\w* domow)',q) and re.search(r'arkusz|budzet|xlsx',q) and re.search(r'zrob|przygotuj|utworz|stworz',q):return 'budget'
        if re.search(r'kosmosie|wszechswiecie|astronomii',q) and re.search(r'prezentac|slajd',q) and not re.search('pdf|docx|html|xlsx',q):
            from .source_cards import overview
            if overview(text) and re.match(r'^(ai: *)?(prosze )?(przygotuj|stworz|zrob|utworz|wygeneruj)\b',q):return 'atlas'
        if re.search(r'\b(cv|zyciorys)\b',q):
            from .cv_request import matches
            if matches(text):return 'resume'
    sheet=ext=='.xlsx' or re.search('arkusz|tabel|excel|wydatkow z',q)
    doc=ext in ('.docx','.txt') or re.search(r'doku(?:men|mne)t|docx|pisma|tekstu|zaznaczeni',q)
    slides=re.search('pre[zs]en(?:tac|atc|tcj)|slajd|pptx',q)
    site=re.search('stron[ae]|witryn|www',q)
    pdf=ext=='.pdf' or 'pdf' in q
    if (pdf or 'skan' in q) and re.search('kwot|termin|daty|ceny',q) and re.search('pokaz|wybierz|znajdz|wypisz|wyciagnij|odczytaj',q):return 'facts'
    if pdf and re.search('podsum|skroc|stresc|najwazniej',q) and re.search('stron|numer',q):return 'pdf_short'
    if pdf and (ext=='.pptx' or slides) and re.search('do pdf|na pdf|jako pdf|pptx (?:w )?pdf|pdf z prezentac',q):return 'slides_pdf'
    if (pdf or 'skan' in q) and re.search('do docx|na docx|edytowaln|do word|na word|docx z (?:pdf|tego pdf|tego skanu|zeskanowan)',q):return 'pdf_text'
    if sheet and re.search('raport|najwiecej|najwieksz|wniosk',q) and not slides:return 'report'
    if sheet and slides:return 'chart_slides'
    if doc and slides and not pdf:return 'doc_slides'
    if site and doc and not pdf and re.search('przerob|zamien|z (?:tego )?(?:dokumentu|tekstu|docx|zaznaczenia)|na strone|na witryne',q):return 'doc_site'
    if site and (ext in ('.png','.jpg','.jpeg','.webp') or re.search('z (?:tej )?grafiki|ze zdjecia',q)):return 'photo_site'
    if not paths and formula(q) and re.search(r'zaznacz|formula|komork|zakres',q) and not re.search('plik|dokument|slajd|prezentac|pdf',q):return 'formula'

def formula(q):
    for pat,key in [('sredni','AVERAGE'),('zsumuj|suma|sume|dodaj liczby','SUM'),('najwyzsz|najwieksz|maksimum','MAX'),('najnizsz|najmniejsz|minimum','MIN'),('policz liczb|ile liczb','COUNT')]:
        if re.search(pat,clean(q)):return key

def amount(v):
    if isinstance(v,bool):raise ValueError('Wartość logiczna zamiast ceny.')
    raw=re.sub(r'\s|zł|pln','',str(v).lower()).replace(',','.')
    try:money=Decimal(raw)
    except InvalidOperation as e:raise ValueError('Nieprawidłowa kwota.') from e
    if not money.is_finite() or abs(money)>Decimal('1e12') or not re.fullmatch(r'[+-]?\d+(?:\.\d+)?',raw):raise ValueError('Sprawdź kwotę.')
    return money.quantize(Decimal('.01'),rounding=ROUND_HALF_UP)

def breakdown(data,stop=lambda:None,visible_only=False):
    from ..sheets.book import Book
    from openpyxl.utils import get_column_letter
    book=Book(data)
    sheet=next((x for x in book.sheets.values() if x.visible),None)
    if not sheet:raise ValueError('Brak widocznego arkusza.')
    headers={get_column_letter(i):clean(str(book.value(sheet.name,get_column_letter(i)+'1') or '')) for i in range(1,33)}
    def column(names,fallback):
        found=[c for c,v in headers.items() if v.split(' ')[0] in names]
        if len(found)>1:raise ValueError('Zostaw jedną kolumnę z nazwą i jedną z kwotą w pierwszym widocznym arkuszu.')
        return found[0] if found else fallback
    key=column(('kategoria','grupa','nazwa','produkt','usluga','pozycja','dzial'),'A')
    val=column(('cena','kwota','wartosc','koszt','wydatki','suma'),'B')
    if not headers[key] or not headers[val] or key==val:raise ValueError('W pierwszym wierszu wstaw nagłówki Kategoria i Kwota.')
    ids=sorted({int(m[1]) for cell in sheet.base if (m:=re.fullmatch('(?:'+key+'|'+val+')(\\d+)',cell)) and int(m[1])>1})
    totals={};skipped=0;n=0;hidden_total=Decimal(0);hidden_count=0
    hidden=set(sheet.hidden_rows)
    for i in ids:
        if i in hidden and visible_only:skipped+=1;continue
        if i%100==0:stop()
        label=str(book.value(sheet.name,key+str(i)) or '').strip()
        v=book.value(sheet.name,val+str(i))
        if v is None or v=='':skipped+=1;continue
        if not label:raise ValueError('Brak kategorii w wierszu '+str(i))
        if clean(label).strip(' :') in ('razem','suma','ogolem','lacznie','total'):skipped+=1;continue
        try:value=amount(v)
        except ValueError as exc:raise ValueError('Sprawdź kwotę w '+val+str(i)) from exc
        if i in hidden:hidden_count+=1;hidden_total+=value
        totals[label]=totals.get(label,Decimal(0))+value;n+=1
    if not totals:raise ValueError('Brak kwot w kolumnie '+val+'. Użyj nagłówków Kategoria i Kwota.')
    if len(totals)>1500:raise ValueError('Ponad 1500 grup. Wybierz mniejszą tabelę.')
    return sorted(totals.items(),key=lambda x:-x[1]), f'{sheet.name} · kolumny {key} i {val} · uwzględniono {n} · pominięto {skipped} ' + ('· tylko widoczne wiersze' if visible_only else '· także ukryte wiersze') + (f' · z ukrytych wierszy ({hidden_count}) {zl(hidden_total)} · suma widoczna {zl(sum(totals.values())-hidden_total)}' if hidden_count else '')

def zl(x):return f'{x:,.2f}'.replace(',',' ').replace('.',',')+' zł'
def serialize(doc):
    b=BytesIO();doc.save(b);return b.getvalue()

def report(data,slides,stop,visible_only=False,months=False):
    from .quality import monthly
    rows,note=monthly(data,visible_only,stop) if months else breakdown(data,stop,visible_only)
    from . import decks
    heading='Kwoty według kategorii'
    findings=['Suma po korektach '+zl(sum(x[1] for x in rows)), 'Najwięcej · '+rows[0][0]+' · '+zl(rows[0][1])]
    if months:
        heading='Wydatki w kolejnych miesiącach'
        high=max(rows,key=lambda item:item[1])
        findings[1]='Najwięcej · '+high[0]+' · '+zl(high[1])
        if len(rows)>1:
            change=rows[-1][1]-rows[-2][1]
            findings.append(rows[-1][0]+' względem '+rows[-2][0]+' · różnica '+zl(change))
        else:findings.append('Wczytano tylko jeden miesiąc. Dodaj kolejny, aby porównać wydatki.')
        if len(rows)>8:findings.append('Wykres pokazuje ostatnie osiem miesięcy z danymi. Pełne wyniki są w tabeli.')
    if slides:
        deck=decks.new()
        if len(rows)>350:raise ValueError('Wybierz do 350 kategorii do prezentacji.')
        for i in range(0,len(rows),5):
            stop()
            group=rows[i:i+5]
            decks.add(deck,6,heading+(' · '+str(1+i//5) if i else ''),findings if not i else [k+' · '+zl(v) for k,v in group],points=group,footer=note)
        return decks.dump(deck)
    from docx import Document
    from docx.shared import Inches
    from PIL import Image,ImageDraw,ImageFont
    doc=Document();doc.add_heading(heading,0)
    for line in findings:doc.add_paragraph(line)
    count=min(8,len(rows))
    pic=Image.new('RGB',(1400,count*88+40),'white');pen=ImageDraw.Draw(pic)
    font=ImageFont.truetype(str(Path(__file__).parents[1]/'resources'/'DMSans_400Regular.ttf'),30)
    peak=max(abs(v) for k,v in rows) or 1
    shown=rows[-count:] if months else rows[:count]
    origin=720 if any(v<0 for k,v in shown) else 404
    for i,(name,v) in enumerate(shown):
        y=20+88*i
        end=origin+int((1020-origin)*v/peak)
        while font.getlength(name)>355:name=name[:-2].strip()+'…'
        pen.text((6,y+4),name,fill='#102f47',font=font)
        pen.rectangle((min(origin,end),y,max(origin,end),y+46),fill='#008778' if v>=0 else '#ae4a2d')
        pen.text((1394,y+4),zl(v),fill='#102f47',font=font,anchor='rt')
    stream=BytesIO();pic.save(stream,'PNG');stream.seek(0)
    doc.add_picture(stream,width=Inches(6))
    doc.add_paragraph(note)
    t=doc.add_table(rows=0,cols=2);t.style='Table Grid'
    for k,v in [('Miesiąc' if months else 'Kategoria','Kwota')]+rows:
        stop();a,b=t.add_row().cells;a.text=k;b.text=zl(v) if not isinstance(v,str) else v
    return serialize(doc)

def make(action,name,data,stop=lambda:None,progress=lambda message:None,visible_only=False):
    from ..readers import files
    from . import decks
    ext=Path(name).suffix.lower()
    if ext not in ACTIONS[action][2].split():raise ValueError('Wybierz właściwy format źródła.')
    stop();progress('Odczytuję kopię · '+name)
    if action=='slides_pdf':
        from ..ui.slides import pdf_copy
        return pdf_copy(decks.load(data),stop)
    if action in ('chart_slides','report','months'):return report(data,action=='chart_slides',stop,visible_only,action=='months')
    if action=='photo_site':
        from . import webcraft,site_brief
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/('grafika'+ext);p.write_bytes(data)
            photo=webcraft.photo(p,Path(name).stem)
        return site_brief.compose('Portfolio z galerią',photos=[photo])
    source=files.read_bytes(name,data,progress=lambda i,n:progress(f'Odczytuję stronę {i} z {n}'),cancel=stop)
    parts=source['parts'];lines=[p['text'].strip() for p in parts if p['text'].strip()]
    if not lines:raise ValueError('Nie udało się odczytać tekstu. Sprawdź skan i lokalny moduł OCR.')
    stop();progress('Tworzę edytowalną kopię')
    title=Path(name).stem[:75]
    if action=='doc_slides':
        raw=decks.slides(title,'\n'.join(lines))
        if ext=='.docx':
            from .quality import attach_images
            raw=attach_images(raw,data,stop)
        return raw
    if action=='doc_site':
        from . import site_brief,site_products
        from textwrap import wrap
        paragraphs=[t.strip() for raw in lines for t in raw.splitlines() if t.strip()]
        section=[]
        for i,t in enumerate(paragraphs):
            for chunk in wrap(t,width=1200,replace_whitespace=False):
                section.append(('Fragment '+str(len(section)+1),chunk,''))
        d=site_brief.compose('Strona informacyjna bez oferty')
        d.update(brand=title,line=paragraphs[0][:135],intro='Przeczytaj dokument w kolejności od pierwszego fragmentu.',tag='Dokument',heading='Treść',_order=['offer'],_suggested=False)
        return site_products.set_rows(d,section)
    from docx import Document
    doc=Document();doc.add_heading(title,0)
    short=action in ('pdf_short','facts')
    if short:doc.add_paragraph(('Kwoty i terminy' if action=='facts' else 'Wybrane zdania')+' z każdej strony. Sprawdź je w oryginale.')
    for i,p in enumerate(parts):
        stop()
        if i and not short:doc.add_page_break()
        doc.add_heading(p['label'],2)
        text=p['text'].strip()
        if not text:doc.add_paragraph('Nie udało się odczytać tej strony. Sprawdź obraz w oryginale.');continue
        if short:
            from .quality import excerpt
            text=excerpt('\n'.join(' '.join(line.split()) for line in text.splitlines()),action=='facts')
        doc.add_paragraph(re.sub('[\x00-\x08\x0b-\x1f]',' ',text.replace('\n','\u2028')).replace('\u2028','\n'))
    return serialize(doc)

def budget():
    """A blank live workbook. Never label sample expenses as the user's own."""
    import xlsxwriter
    buf=BytesIO()
    with xlsxwriter.Workbook(buf,{'in_memory':True}) as wb:
        tab=wb.add_worksheet('Wydatki');summary=wb.add_worksheet('Podsumowanie')
        head=wb.add_format({'bold':True,'bg_color':'#10334a','font_color':'white','valign':'vcenter'})
        cash=wb.add_format({'num_format':'#,##0.00 "zł";[Red]-#,##0.00 "zł"'})
        date=wb.add_format({'num_format':'dd.mm.yyyy'})
        groups=['Mieszkanie','Zakupy','Transport','Zdrowie','Edukacja','Rozrywka','Pozostałe']
        tab.set_column(0,0,17,date);tab.set_column(1,1,25);tab.set_column(2,2,18,cash);tab.set_column(3,3,44)
        for sheet,titles in [(tab,['Data','Kategoria','Kwota','Opis']),(summary,['Kategoria','Kwota'])]:
            sheet.freeze_panes(1,0);sheet.set_row(0,28);sheet.write_row(0,0,titles,head)
        tab.autofilter('A1:D1001');tab.data_validation('B2:B1001',{'validate':'list','source':groups})
        tab.write('F2','Wpisz wydatki w kolumnach A–D. Korekty wpisz z minusem.')
        tab.write('F3','Wybierz kategorię z listy. Zestawienie i wykres są w karcie Podsumowanie.')
        tab.set_column(5,5,75)
        summary.set_column(0,1,27)
        for row,name in enumerate(groups,2):
            summary.write('A'+str(row),name)
            summary.write_formula('B'+str(row),'=SUMIF(Wydatki!$B$2:$B$1001,A%d,Wydatki!$C$2:$C$1001)'%row,cash,0)
        summary.write('A9','Inne lub bez kategorii')
        summary.write_formula('B9','=SUM(Wydatki!C2:C1001)-SUM(B2:B8)',cash,0)
        summary.write('A10','Razem',head);summary.write_formula('B10','=SUM(B2:B9)',cash,0)
        summary.write('A12','Najwyższa kwota');summary.write_formula('B12','=MAX(B2:B9)',cash,0)
        summary.conditional_format('B2:B9',{'type':'top','value':1,'format':wb.add_format({'bg_color':'#88F0DB','bold':True})})
        chart=wb.add_chart({'type':'column'})
        chart.add_series({'name':'Kwota w zł','categories':'=Podsumowanie!$A$2:$A$9','values':'=Podsumowanie!$B$2:$B$9','fill':{'color':'#00857e'}})
        chart.set_title({'name':'Wydatki według kategorii'});chart.set_legend({'none':True})
        summary.insert_chart('D2',chart)
    return buf.getvalue()
