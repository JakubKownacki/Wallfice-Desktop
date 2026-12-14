"""Review a copy before sharing. Bounded reads of popular document formats."""
import datetime,io,re,zipfile,html,os,csv
from pathlib import Path
from lxml import etree
from PIL import Image,ImageOps,ImageEnhance,ImageFilter
from . import quick
from wallfice.editors.files import read_file

def inspect(p):
    ext=p.suffix.lower()
    size=p.stat().st_size
    lines=[p.name,f'{size/1e6:.2f} MB']
    if ext in quick.PHOTOS:
        quick.pic(p)
        with Image.open(p) as im:
            exif=im.getexif()
            lines.append(f'{im.width} × {im.height} px')
            if exif:lines.append('Dane EXIF · '+str(len(exif))+' pól')
            if 34853 in exif:lines.append("Możliwe dane lokalizacji GPS")
    elif ext in ('.xlsx','.xlsm','.pptx','.docx','.zip'):
        with zipfile.ZipFile(p) as z:
            names=z.namelist()
            if len(names)>15000:raise ValueError("Zbyt wiele plików w archiwum.")
            for part,title in [('comments','Komentarze'),('vbaproject.bin','Makra VBA'),('embeddings/','Osadzone pliki'),('externallinks/','Łącza zewnętrzne'),('notesslides/notes','Notatki prelegenta'),('customxml/','Dodatkowe dane XML')]:
                if any(part in n.lower() for n in names):lines.append(title)
            for name in ['docProps/core.xml','xl/workbook.xml','word/document.xml']:
                if name not in names:continue
                if z.getinfo(name).file_size>12000000:lines.append("Pominięto duży element "+name);continue
                doc=etree.fromstring(z.read(name),parser=etree.XMLParser(resolve_entities=False,no_network=True))
                for el in doc.iter():
                    if not isinstance(el.tag,str):continue
                    tag=etree.QName(el).localname
                    if tag in ('creator','lastModifiedBy') and el.text:lines.append('Autor lub ostatnia zmiana · '+el.text[:160])
                    if tag=='sheet' and el.get('state') in ('hidden','veryHidden'):lines.append("Ukryty arkusz · "+el.get("name",""))
                    if tag in ('ins','del','moveFrom','moveTo') and 'Śledzone zmiany' not in lines:lines.append('Śledzone zmiany')
            if ext=='.zip':lines.extend([f'Pliki w archiwum · {len(names)}']+names[:45])
    elif ext=='.pdf':
        from pypdf import PdfReader
        doc=PdfReader(io.BytesIO(read_file(p)),strict=False)
        if doc.is_encrypted:return lines+['Zaszyfrowany PDF. Zawartość nie została odczytana.']
        lines.append('Strony · '+str(len(doc.pages)))
        if doc.metadata and doc.metadata.author:lines.append('Autor · '+str(doc.metadata.author)[:100])
        if doc.get_fields():lines.append('Pola formularzy lub podpisy')
        if '/Names' in doc.root_object and '/EmbeddedFiles' in doc.root_object['/Names']:lines.append('Osadzone załączniki')
        n=sum(bool(pg.get('/Annots')) for pg in list(doc.pages)[:400])
        if n:lines.append(f'Strony z adnotacjami lub linkami · {n}')
        if len(doc.pages)>400:lines.append('Sprawdzono tylko pierwsze 400 stron.')
    else:lines.append("Dla tego formatu sprawdzono tylko rozmiar.")
    return list(dict.fromkeys(lines))

def restore(p):
    ext=p.suffix.lower()
    if ext=='.pdf':
        from pypdf import PdfReader
        doc=PdfReader(io.BytesIO(read_file(p)),strict=False)
        if doc.is_encrypted:raise ValueError("Wybierz odszyfrowany plik.")
        out=[]
        for page in list(doc.pages)[:400]:
            try:out.append(page.extract_text() or '')
            except Exception:continue
        return '\n'.join(out)
    if ext not in ('.docx','.xlsx','.xlsm','.pptx'):raise ValueError('Wybierz DOCX, XLSX, XLSM, PPTX lub PDF.')
    parts=[];total=0
    with zipfile.ZipFile(p) as z:
        for i in z.infolist():
            if not re.fullmatch(r'word/document.xml|ppt/slides/slide\d+\.xml|xl/(sharedStrings|worksheets/sheet\d+)\.xml',i.filename):continue
            total+=i.file_size
            if total>48000000:break
            try:
                raw=z.read(i)
                doc=etree.fromstring(raw,etree.XMLParser(recover=True,resolve_entities=False,no_network=True))
                parts.extend([i.filename]+[el.text for el in doc.iter() if isinstance(el.tag,str) and etree.QName(el).localname in ('t','v') and el.text])
            except (ValueError,zipfile.BadZipFile,etree.XMLSyntaxError,AttributeError):continue
    return '\n'.join(parts)[:2000000]

def suggest(raw):
    amounts=re.findall(r'(?i)(?:do zapłaty|razem|suma|łącznie|wartość brutto)\s*[:=]?\s*(?:PLN\s*)?(\d[\d \xa0]*[.,]\d{2})\b',raw)
    days=re.findall(r'(?i)(?:ważn[aey] do|termin płatności|termin zwrotu|data wygaśnięcia|płatne do)\s*:?\s*(\d{2}[./-]\d{2}[./-]\d{4}|\d{4}-\d{2}-\d{2})',raw)
    day=''
    if len(set(days))==1:
        for fmt in ('%d-%m-%Y','%Y-%m-%d'):
            try:day=datetime.datetime.strptime(re.sub('[./]','-',days[0]),fmt).date().isoformat()
            except ValueError:pass
    return (re.sub(r'\s','',amounts[0]) if len(set(amounts))==1 else ''),day

def grid(text):
    rows=[]
    for line in text.splitlines():
        if not line.strip():continue
        if ';' in line or '\t' in line:
            cols=next(csv.reader([line],delimiter='\t' if '\t' in line else ';'))
        elif '|' in line or '  ' in line:cols=re.split(r'\s*\|\s*|\s{2,}',line.strip())
        else:cols=line.split()
        if len(cols)>80 or len(rows)>=5000:raise ValueError("Wybierz mniejszą tabelę.")
        rows.append(cols)
    if not rows:raise ValueError("Brak rozpoznanych wierszy.")
    return rows

def spreadsheet(text):
    import xlsxwriter
    out=io.BytesIO()
    with xlsxwriter.Workbook(out,{'in_memory':True,'strings_to_formulas':False,'strings_to_urls':False}) as wb:
        sh=wb.add_worksheet('Dane');sh.freeze_panes(1,0)
        head=wb.add_format({'bold':1,'font_color':'white','bg_color':'#126958'})
        rows=grid(text);cols=max(map(len,rows))
        for i,cells in enumerate(rows):
            for j,item in enumerate(cells):
                val=float(item.replace(',','.')) if re.fullmatch(r'-?(0|[1-9]\d{0,11})([,.]\d{1,5})?',item) else item
                sh.write(i,j,val,head if not i else None)
        for j in range(cols):sh.set_column(j,j,min(52,max(13,max((len(r[j]) for r in rows if j<len(r)),default=0)+3)))
        if len(rows)>1:sh.autofilter(0,0,len(rows)-1,cols-1)
    return out.getvalue()

def enhance(path,scan=False):
    im=quick.white(quick.pic(path));im.thumbnail((3400,3400))
    if scan:
        gray=ImageOps.grayscale(im)
        tiny=gray.copy();tiny.thumbnail((580,580))
        ink=tiny.point(lambda x:1 if x<122 else 0)
        def score(a):
            rot=ink.rotate(a,fillcolor=0)
            rows=list(rot.resize((1,rot.height),Image.Resampling.BOX).getdata())
            return sum((x-y)**2 for x,y in zip(rows,rows[1:]))
        ink=ink.point(lambda x:x*255)
        angle=max([0]+[v/2 for v in range(-10,11)],key=score)
        if score(angle)>score(0)*1.25:gray=gray.rotate(angle,resample=Image.Resampling.BICUBIC,expand=True,fillcolor=255)
        return ImageOps.autocontrast(gray,cutoff=1).convert('RGB')
    return ImageOps.autocontrast(im,cutoff=1).filter(ImageFilter.UnsharpMask(1.6,110,4))

def scan_pdf(paths,cancel,progress):
    import tempfile
    if len(paths)>35:raise ValueError("Do 35 zdjęć w jednym skanie.")
    with tempfile.TemporaryDirectory() as tmp:
        rows=[]
        for i,p in enumerate(paths):
            if cancel():raise InterruptedError("Anulowano.")
            progress(f"Prostowanie {i+1} z {len(paths)}")
            im=enhance(p,True);page=Image.new('RGB',(1654,2339),'white')
            im.thumbnail((1574,2259));page.paste(im,((page.width-im.width)//2,(page.height-im.height)//2))
            f=Path(tmp)/f'{i}.jpg';page.save(f,quality=95,dpi=(200,200));rows.append(quick.Page(f))
        raw,_=quick.pdf_bundle(rows,2000000,True,cancel,progress)
        return raw

