"""Section-aware comparison and explicit, snapshot-bound Word mail merges."""
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED
import re
from docx.oxml.ns import qn
from ..editors import word
from ..editors.files import LIMIT,read_file

SCOPE=('Porównano tekst akapitów i tabel, nagłówki i stopki wszystkich sekcji '
       '(standardowe, pierwszej strony oraz stron parzystych, także dziedziczone).\n'
       'Poza zakresem są formatowanie, wyniki pól dynamicznych, przypisy, zmiany śledzone, '
       'komentarze, obrazy, pola tekstowe i osadzone obiekty. To nie jest porównanie całych plików.')
FIELD=re.compile(r'\{\{([^{}\r\n]{1,60})\}\}')
VARIANTS=(('', 'standardowa'),('first_page_', 'pierwsza strona'),('even_page_', 'strony parzyste'))

def parts(doc):
    yield 'Treść główna',doc.element.body
    for i,section in enumerate(doc.sections,1):
        for kind,name in [('header','Nagłówek'),('footer','Stopka')]:
            for prefix,role in VARIANTS:
                area=getattr(section,prefix+kind)
                while area is not None and area.is_linked_to_previous:
                    area=area._prior_headerfooter
                yield f'Sekcja {i} · {name} · {role}',None if area is None else area._element

def text_groups(root):
    if root is None:return
    for para in root.iter(qn('w:p')):
        if any(e.tag==qn('w:txbxContent') for e in para.iterancestors()):continue
        nodes=[n for n in para.iter(qn('w:t')) if next(n.iterancestors(qn('w:p')),None) is para]
        yield nodes

def lines(root):
    for group in text_groups(root):
        yield ''.join(n.text or '' for n in group)

def compare_parts(paths):
    from .paperwork import changes
    if len(paths)!=2 or any(Path(p).suffix.lower()!='.docx' for p in paths):
        raise ValueError('Wybierz dwie wersje DOCX.')
    def read(path):
        result={};count=0
        for key,node in parts(word.load(read_file(path))):
            group=list(lines(node))
            count+=len(group)
            if count>12000:raise ValueError('Podziel dokument na mniejsze części.')
            result[key]=group
        return result
    first,second=map(read,paths)
    result=[]
    for label in dict.fromkeys([*first,*second]):
        for action,i,j,a,b in changes(first.get(label,[]),second.get(label,[])):
            result.append((label+' · '+action,i,j,a,b))
    return result

def report(paths,items):
    from .personal import document
    description=f'Przed zmianą — {Path(paths[0]).name}\nPo zmianie — {Path(paths[1]).name}\n'+SCOPE+'\n\n'
    body='\n\n'.join(f'# {op} · {i} → {j}\nPrzed zmianą\n{old}\nPo zmianie\n{new}' for op,i,j,old,new in items)
    return document('Porównanie tekstu',description+(body or 'W sprawdzonym zakresie nie znaleziono różnic w tekście.'))

def workbook(raw):
    import openpyxl
    with ZipFile(BytesIO(raw)) as z:
        if sum(x.file_size for x in z.infolist())>3*LIMIT:
            raise ValueError('Lista jest zbyt duża po rozpakowaniu.')
    return openpyxl.load_workbook(BytesIO(raw),read_only=True,data_only=False,keep_links=False)

def sheets(path):
    book=workbook(read_file(path))
    try:return [(w.title,w.sheet_state=='visible') for w in book.worksheets]
    finally:book.close()

def value(cell):
    if cell.value is None:return ''
    if cell.data_type in ('f','e'):
        raise ValueError(f'Komórka {cell.coordinate} wymaga sprawdzonej wartości zamiast formuły lub błędu.')
    if isinstance(cell.value,int) and re.fullmatch('0{2,30}',cell.number_format or ''):
        return str(cell.value).zfill(len(cell.number_format))
    return str(cell.value).strip()

def recipients(raw,sheet,fields):
    if not fields:raise ValueError('Wstaw pole w podwójnych klamrach, np. {{Imię}}.')
    book=workbook(raw)
    try:
        if sheet is None:
            if len(book.worksheets)!=1:raise ValueError('Wybierz arkusz adresatów przed przygotowaniem pism.')
            sheet=book.worksheets[0].title
        if sheet not in book.sheetnames or book[sheet].sheet_state!='visible':
            raise ValueError('Wybierz widoczny arkusz adresatów.')
        ws=book[sheet]
        if (ws.max_column or 0)>64:raise ValueError('Wybierz listę do 64 kolumn.')
        ws.reset_dimensions()
        rows=ws.iter_rows()
        keys=[value(c) for c in next(rows,())]
        if not keys or not all(keys) or len(keys)>64 or len({k.casefold() for k in keys})!=len(keys):
            raise ValueError('Puste lub powtórzone nagłówki. Wypełnij pierwszy wiersz arkusza.')
        if any(k not in keys for k in fields):
            raise ValueError('Brakuje kolumny w arkuszu '+sheet+' — '+', '.join(k for k in fields if k not in keys))
        result=[];seen={}
        for i,row in enumerate(rows,2):
            if i>10000:raise ValueError('Usuń puste wiersze z listy przed eksportem.')
            if all(c.value is None for c in row):continue
            if any(c.value is not None for c in row[len(keys):]):
                raise ValueError(f'Brak nagłówka nad danymi w wierszu {i}.')
            entry={k:value(c) for k,c in zip(keys,row) if k in fields}
            for k in fields:
                if not entry.get(k):raise ValueError(f'Puste pole {k} w wierszu {i}.')
                if '{{' in entry[k] or '}}' in entry[k]:raise ValueError(f'Znacznik w danych wiersza {i}.')
            identity=tuple(entry[f].casefold() for f in fields)
            if identity in seen:
                raise ValueError(f'Te same dane w wierszach {seen[identity]} i {i}. Rozróżnij odbiorców lub usuń duplikat.')
            seen[identity]=i;result.append(entry)
            if len(result)>200:raise ValueError('Maksymalnie 200 adresatów.')
        if not result:raise ValueError(f'Brak adresatów w arkuszu „{sheet}”.')
        return sheet,tuple(result)
    finally:book.close()

def substitute(nodes,values):
    # Work backwards by character offsets so styling, bookmarks and drawings stay in place.
    spans=[];text=''
    for node in nodes:
        start=len(text);text+=node.text or ''
        spans.append((node,start,len(text)))
    for match in reversed(list(FIELD.finditer(text))):
        for node,a,b in spans:
            if b<=match.start() or a>=match.end():continue
            lo=max(0,match.start()-a);hi=match.end()-a
            old=node.text or ''
            node.text=old[:lo]+(values[match[1]] if a<=match.start()<b else '')+old[hi:]
            node.set(qn('xml:space'),'preserve')

def groups(doc):
    seen=set()
    for _,root in parts(doc):
        if root is not None and root not in seen:
            seen.add(root)
            yield from text_groups(root)

def fields_in(text):
    if '{{' in FIELD.sub('',text) or '}}' in FIELD.sub('',text):
        raise ValueError('Sprawdź pary klamer w szablonie.')
    return tuple(dict.fromkeys(FIELD.findall(text)))

@dataclass(frozen=True)
class Plan:
    paths:tuple
    digests:tuple
    raw:bytes
    sheet:str
    fields:tuple
    rows:tuple
    pattern:str
    simple:bool

    def preview(self,i):
        return FIELD.sub(lambda m:self.rows[i][m[1]],self.pattern)

    def verify(self):
        for p,h in zip(self.paths,self.digests):
            if sha256(read_file(p)).digest()!=h:
                raise ValueError('Wykryto zmianę pliku. Odśwież podgląd i potwierdź go ponownie.')

    def archive(self,*,pdf=False,cancel=lambda:False,progress=lambda i,n:None):
        from docx import Document
        from ..ui.word_paper import pdf_bytes
        from pypdf import PdfReader
        self.verify()
        out=BytesIO()
        with ZipFile(out,'w',ZIP_DEFLATED) as z:
            for i,row in enumerate(self.rows):
                if cancel():raise InterruptedError('Anulowano bez zapisu.')
                progress(i+1,len(self.rows))
                if self.simple:
                    doc=Document()
                    for line in self.preview(i).splitlines():doc.add_paragraph(line)
                else:
                    doc=word.load(self.raw)
                    for group in groups(doc):substitute(group,row)
                buf=BytesIO();doc.save(buf)
                copy=Document(BytesIO(buf.getvalue()))
                actual='\n'.join(''.join(n.text or '' for n in group) for group in groups(copy))
                if actual!=self.preview(i):raise ValueError(f'Niezgodna treść kopii nr {i+1}. Wstrzymano zapis.')
                z.writestr(f'Pismo-{i+1:03}.docx',buf.getvalue())
                if pdf:
                    data=pdf_bytes(copy)
                    pages=PdfReader(BytesIO(data)).pages
                    if not pages or not any(p.extract_text().strip() for p in pages):
                        raise ValueError("Brak czytelnej treści w PDF. Sprawdź czcionki lub zapisz same pliki DOCX.")
                    z.writestr(f'Pismo-{i+1:03}.pdf',data)
                if out.tell()>LIMIT:raise ValueError('Podziel zestaw na mniejsze partie do 64 MB.')
        self.verify()
        return out.getvalue()

def prepare_letters(doc,sheet_path,sheet=None,*,simple_text=None):
    paths=tuple(map(Path,(doc,sheet_path)))
    raw,book=map(read_file,paths)
    model=word.load(raw)
    if simple_text is None:
        for part in model.part.package.parts:
            name=str(part.partname)
            if name.startswith(('/word/comments','/word/footnotes','/word/endnotes','/word/embeddings/')):
                raise ValueError('Szablon ma przypisy, komentarze lub obiekty osadzone. Usuń je w kopii lub wybierz prosty tekst.')
        for _,root in parts(model):
            if root is not None and any(next(root.iter(qn('w:'+tag)),None) is not None
                                         for tag in ('ins','del','moveFrom','moveTo','txbxContent','sdt')):
                raise ValueError('Rozstrzygnij zmiany i sprawdź pola tekstowe lub użyj uproszczonej kopii.')
        pattern='\n'.join(''.join(n.text or '' for n in ns) for ns in groups(model))
    else:pattern=simple_text
    fields=fields_in(pattern)
    selected,rows=recipients(book,sheet,fields)
    return Plan(paths,tuple(sha256(data).digest() for data in (raw,book)),raw,selected,fields,rows,pattern,simple_text is not None)
