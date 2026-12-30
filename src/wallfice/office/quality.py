"""Small deterministic preflight checks, shared between desktop and local exports."""
from decimal import Decimal
import re
from .intent import clean

def price_plan(previous, incoming, keep=False):
    """Return a reviewed order and a full change list, without mutating either input."""
    from .site_products import PRICE
    def collect(items):
        by={}
        for name,val in items:
            key=' '.join(name.split()).casefold()
            if not key or key in by or any(c in name for c in '|\r\n') or len(name)>185:
                raise ValueError('Sprawdź nazwę pozycji. Nazwy muszą być unikalne, bez pionowej kreski i znaków nowego wiersza.')
            if val and (not PRICE.fullmatch(val) or '\n' in val):raise ValueError('Sprawdź cenę dla '+name)
            by[key]=(name,val)
        return by
    a,b=collect(previous),collect(incoming.items())
    if not b:raise ValueError('Brak pozycji cennika.')
    merged=dict(a) if keep else {}
    changes=[]
    for k,(n,v) in b.items():
        name,old=a.get(k,(n,None))
        merged[k]=(name if keep else n,v)
        changes.append(('Nowa' if old is None else 'Bez zmian' if old==v else 'Zmiana',n,old or '—',v))
    for k,(n,v) in a.items():
        if k not in b:changes.append(('Zachowaj' if keep else 'Pomiń',n,v or '—',v if keep else '—'))
    if len(merged)>500:raise ValueError('Połączenie da ponad 500 pozycji. Wybierz zastąpienie lub mniejszy arkusz.')
    return list(merged.values()),changes

IMPORTANT=re.compile(r'(?i)(?:\d[\d \u00a0]*(?:[.,]\d+)?\s*(?:zł|pln|eur|usd|%|€|\$)|\b\d{1,4}[-./]\d{1,2}[-./]\d{1,4}\b|\b\d{1,2}:\d\d\b|\b(?:termin|płatność|kwota|razem|do zapłaty|zapłać|deadline)\b)')
def sentences(text):
    """Rejoin soft line wraps but keep neighbouring price rows distinct."""
    lines=[]
    for raw in text.splitlines():
        s=' '.join(raw.split())
        if not s or re.fullmatch(r'(?:strona )?\d{1,4}(?: / \d+)?',s,re.I):continue
        if lines and s[:1].islower() and not re.search(r'[.!?:;]$',lines[-1]) and not IMPORTANT.search(lines[-1]) and len(lines[-1])<550:
            lines[-1]+=' '+s
        else:lines.append(s)
    return [t.strip() for line in lines for t in re.split(r'(?<=[.!?])\s+(?=[A-ZĄĆĘŁŃÓŚŹŻ])',line) if t.strip()]

def excerpt(text,only=False):
    parts=list(dict.fromkeys(sentences(text)))
    facts=[i for i,t in enumerate(parts) if IMPORTANT.search(t)]
    chosen=set(facts[:18])
    if not only:
        def score(i):
            t=parts[i]
            return (int(bool(re.search('wniosek|zalec|uwaga|warunk|cel |nalezy|podsum',clean(t)))),int(t[:1].isupper()),min(len(t),145))
        other=sorted((i for i,t in enumerate(parts) if i not in chosen and len(t)>18),key=score,reverse=True)
        chosen.update(other[:max(0,3-len(chosen))])
        if not chosen and parts:chosen.add(0)
    out=[parts[i] for i in sorted(chosen)]
    if len(facts)>18:out.append('Więcej pozycji na tej stronie. Sprawdź oryginał.')
    return '\n'.join(out) or 'Brak rozpoznanych kwot lub terminów na tej stronie.'

def monthly(data,visible_only=False,stop=lambda:None):
    """Read calendar months as written in the source. Never guess ambiguous US dates."""
    from openpyxl import load_workbook
    from io import BytesIO
    from datetime import date,datetime
    from .transfer import amount
    from zipfile import ZipFile
    with ZipFile(BytesIO(data)) as book:
        if sum(x.file_size for x in book.infolist())>64000000:raise ValueError('Przygotuj mniejszy arkusz do porównania.')
    wb=load_workbook(BytesIO(data),data_only=False,keep_links=False)
    try:
        tab=next((x for x in wb.worksheets if x.sheet_state=='visible'),None)
        if not tab or tab.max_row>50000:raise ValueError('Wybierz arkusz z maksymalnie 50 tys. wierszy.')
        def col(names):
            found=[i for i in range(1,33) if clean(str(tab.cell(1,i).value or ' ')).split(' ')[0] in names]
            if len(found)!=1:raise ValueError('Wstaw jedną kolumnę Data i jedną Kwota w pierwszym wierszu.')
            return found[0]
        dc=col(('data','dzień','dzien','date'));vc=col(('kwota','wartosc','cena','koszt','wydatki'))
        result={};skip=0;last_col=min(8,tab.max_column);calculator=None
        for n in range(2,tab.max_row+1):
            if n%100==0:stop()
            if visible_only and n in tab.row_dimensions and tab.row_dimensions[n].hidden:skip+=1;continue
            val=tab.cell(n,vc).value;day=tab.cell(n,dc).value
            if val in (None,''):continue
            if any(clean(str(tab.cell(n,j).value or '')).strip(' :') in ('razem','suma','ogolem','lacznie','total') for j in range(1,last_col+1) if j!=vc):skip+=1;continue
            if tab.cell(n,dc).data_type in ('f','e') or tab.cell(n,vc).data_type=='e':
                raise ValueError(f'Sprawdź datę i kwotę w wierszu {n}. Użyj daty bez formuły.')
            if tab.cell(n,vc).data_type=='f':
                if calculator is None:
                    from ..sheets.book import Book
                    calculator=Book(data)
                val=calculator.value(tab.title,tab.cell(n,vc).coordinate)
            try:
                if not isinstance(day,date):
                    s=str(day).strip()
                    day=datetime.strptime(s,'%Y-%m-%d' if '-' in s else '%d.%m.%Y')
                key=day.strftime('%Y-%m')
                result[key]=result.get(key,Decimal('0'))+amount(val)
            except (TypeError,ValueError) as err:raise ValueError('Sprawdź datę i kwotę w wierszu '+str(n)+'. Użyj daty RRRR-MM-DD lub DD.MM.RRRR.') from err
        if not result:raise ValueError('W arkuszu nie znaleziono dat i kwot.')
        return sorted(result.items()),tab.title+' · według miesięcy z danymi · pominięte wiersze zsumowane lub ukryte: '+str(skip)
    finally:wb.close()

def verify_offer(files, rows, stop=lambda:None):
    """Check actual exported name/price pairs, independent of generator objects."""
    from io import BytesIO
    from zipfile import ZipFile
    from xml.etree import ElementTree as ET
    from collections import Counter
    import unicodedata
    def compact(t):
        return ''.join(unicodedata.normalize("NFC",t).split()).replace("–","-").replace("−","-").replace("—","-").casefold()
    pairs=Counter(compact(n+' – '+(p or 'Do ustalenia')) for n,_,p in rows)
    checks=[]
    for name in ('Oferta.pdf','Cennik.pdf','Oferta.docx','Prezentacja.pptx','Cennik i koszty.xlsx'):
        if name not in files:continue
        stop()
        raw=BytesIO(files[name])
        if name.endswith('.xlsx'):
            from openpyxl import load_workbook
            wb=load_workbook(raw,read_only=True,data_only=True)
            try:
                vals=list(wb.worksheets[0].iter_rows(min_row=2,values_only=True))
                if [(n,p or '') for n,p,*_ in vals]!=[(n,p or '') for n,_,p in rows]:
                    raise ValueError('Niezgodne ceny w arkuszu. Sprawdź cennik.')
            finally:wb.close()
        else:
            if name.endswith('.pdf'):
                from pypdf import PdfReader
                text=' '.join(p.extract_text() or '' for p in PdfReader(raw).pages)
            else:
                with ZipFile(raw) as z:
                    paths=[k for k in z.namelist() if k=='word/document.xml' or re.fullmatch(r'ppt/slides/slide\d+\.xml',k)]
                    text=' '.join(x.text or '' for k in paths for x in ET.fromstring(z.read(k)).iter() if x.tag.endswith('}t'))
            flat=compact(text)
            if name.endswith('.pdf') and any(flat.count(pair)<n for pair,n in pairs.items()):
                # Some Qt/Windows fonts encode word boundaries differently in the PDF.
                # Independently read the rendered page text and require every price again.
                import pdfplumber
                with pdfplumber.open(BytesIO(files[name])) as pdf:
                    flat=compact(' '.join(page.extract_text() or '' for page in pdf.pages))
            for pair,num in pairs.items():
                if flat.count(pair)<num:
                    raise ValueError(f'Nie udało się potwierdzić pozycji cennika w {name}. Sprawdź nazwy i ceny, w tym długość tekstu i nietypowe znaki.')
        checks.append(name)
    return checks

def attach_images(slides,data,stop):
    """Preserve embedded body images as separate slides, without resolving external links."""
    from io import BytesIO
    from PIL import Image,ImageOps,UnidentifiedImageError
    from docx import Document
    from pptx import Presentation
    from . import decks
    document=Document(BytesIO(data))
    seen=set()
    prs=None
    for node in document.element.body.xpath('.//a:blip'):
        stop()
        key=node.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed')
        if not key or key in seen:continue
        rel=document.part.rels.get(key)
        if not rel or rel.is_external or not rel.reltype.endswith('/image'):continue
        if len(seen)>=12:break
        seen.add(key)
        raw=rel.target_part.blob
        if len(raw)>16_000_000:continue
        try:
            with Image.open(BytesIO(raw)) as im:
                if max(im.size)>14000 or im.width*im.height>20000000:continue
                im.thumbnail((1400,950))
                px=ImageOps.exif_transpose(im).convert('RGBA')
                buf=BytesIO();px.save(buf,'PNG')
        except (OSError,ValueError,Image.DecompressionBombError):continue
        if prs is None:prs=Presentation(BytesIO(slides))
        if len(prs.slides)>=150:break
        slide=prs.slides.add_slide(prs.slide_layouts[6])
        from pptx.util import Pt
        scale=min(870/px.width,465/px.height)
        w,h=px.width*scale,px.height*scale
        slide.shapes.add_picture(BytesIO(buf.getvalue()),Pt((960-w)/2),Pt((540-h)/2),Pt(w),Pt(h))
        slide.notes_slide.notes_text_frame.text='Ilustracja z dokumentu źródłowego'
    return decks.dump(prs) if prs else slides

def conversion_notes(action,name,data,result):
    if action in ('pdf_text','pdf_short','facts'):
        return ['Sprawdź kwoty i daty w oryginale. Przeniesiono tekst bez oryginalnego układu i zdjęć.']
    if action=='slides_pdf':
        return ['PDF jest statyczny. Sprawdź wykresy, napisy i kolejność stron. Animacje i multimedia nie będą odtwarzane.']
    if action!='doc_slides' or not name.lower().endswith('.docx'):return []
    from .preservation import inspect
    try:
        parts,features=inspect(data)
        _,dest=inspect(result)
    except ValueError:return ['Nie udało się porównać elementów. Sprawdź slajdy z dokumentem źródłowym.']
    note=['Slajdy mają własny układ. Sprawdź kolejność i numerację.']
    if features['tbl']:note.append(f"Tabele w dokumencie ({features['tbl']}) wymagają sprawdzenia. Układ tabel nie jest kopiowany.")
    if features['pic'] or any('/media/' in k for k in parts):
        note.append(f"Obrazy w treści · {features['pic']}. Osobne slajdy z ilustracjami · {dest['pic']}. Powtórzenia i nieobsługiwane formaty są pomijane.")
    if any('/charts/' in k or '/embeddings/' in k for k in parts):note.append('Wykresy i osadzone pliki wymagają osobnego przeniesienia.')
    return note
