"""Stop overwrites when a newly generated OOXML package discards protected parts."""
from io import BytesIO
from zipfile import ZipFile,BadZipFile
from collections import Counter
import re
def inspect(data):
    with ZipFile(BytesIO(data)) as z:
        entries = z.infolist()
        if len(entries) > 20000 or sum(f.file_size for f in entries) > 512_000_000:
            raise ValueError('Dokument przekracza limit porównania. Zapisz kopię.')
        important={n for n in z.namelist() if any(v in n.lower() for v in ('/media/','/diagrams/','/activex/','/ctrlprops/','/slicers/','/slicercaches/','/threadedcomments/','/persons/','/customxml/','/model/','/embeddings/','/charts/','/pivot','/externallinks/','vba','/notes','/slidemaster','/footnotes','/endnotes','/comments','/header','/footer','customxml/','_xmlsignatures/'))}
        features=Counter()
        for f in entries:
            if not (re.fullmatch(r'(?:xl/workbook|xl/worksheets/[^/]+|ppt/presentation|ppt/slides/[^/]+|word/document)\.xml',f.filename)):continue
            if f.file_size>16000000:raise ValueError('Za duży plik do sprawdzenia. Użyj nowej nazwy.')
            raw=z.read(f)
            features.update(v.decode() for v in re.findall(rb'<(?:\w+:)?(dataValidation|conditionalFormatting|tablePart|graphicFrame|smartTag|customShow|custShow|oMath|contentPart|fldSimple|fldChar|footnoteReference|endnoteReference|object|definedName|cxnSp|sldMasterId|commentRangeStart|bookmarkStart|ins|del|moveFrom|moveTo|sdt|altChunk|oleObject|hyperlink|pic|legacyDrawing|tbl|sectPr|anchor)\b',raw))
            features['ukryte arkusze lub slajdy']+=len(re.findall(rb'(?:state="(?:veryHidden|hidden)"|show="0")',raw))
        return important,features
def losses(old,new):
    if old==new:return []
    try:
        parts,features=inspect(old);updated,counts=inspect(new)
    except BadZipFile:return ['Nie można porównać zawartości pakietu.']
    missing=sorted(parts-updated)+sorted((features-counts).keys())
    if any(n.startswith('_xmlsignatures/') for n in parts):missing.append('podpis cyfrowy')
    return missing
def protect(path,new,original=None):
    if not path.exists():return
    if path.stat().st_size>100_000_000:raise ValueError('Wybierz nową nazwę pliku.')
    from hashlib import sha256
    current=path.read_bytes()
    if current==new:return
    if original and sha256(current).hexdigest()!=original:raise ValueError('Plik został zmieniony w innym programie. Wybierz inną nazwę.')
    if path.suffix.lower() not in ('.docx','.xlsx','.xlsm','.pptx'):return
    lost=losses(current,new)
    if lost:
        labels={'tbl':'tabela','pic':'obraz','anchor':'pozycja obiektu','sectPr':'podział na sekcje',
                'hyperlink':'łącze','sdt':'pole formularza','graphicFrame':'grafika lub wykres','fldChar':'pole automatyczne',
                'dataValidation':'reguła wpisywania danych','conditionalFormatting':'formatowanie warunkowe',
                'definedName':'nazwa zakresu','bookmarkStart':'zakładka','footnoteReference':'przypis'}
        def explain(x):
            for part,label in [('/media/','grafika lub multimedia'),('/charts/','wykres'),('/header','nagłówek'),('/footer','stopka'),('/comments','komentarz'),('/notes','notatki')]:
                if part in x:return label
            return labels.get(x,x)
        raise ValueError('Zachowano oryginał. Zapisz kopię pod inną nazwą. Możliwa utrata elementów  ·  '+', '.join(dict.fromkeys(explain(x) for x in lost[:5])))


def validate(data,ext):
    from lxml import etree
    try:
        if ext=='.pdf':
            from pypdf import PdfReader
            pdf=PdfReader(BytesIO(data),strict=False)
            if pdf.is_encrypted or not len(pdf.pages):raise ValueError('Nie można zweryfikować stron PDF.')
            for pg in pdf.pages:
                if pg.mediabox.width<=0 or pg.mediabox.height<=0:raise ValueError('Niewłaściwy rozmiar strony PDF.')
            return
        main={'.docx':'word/document.xml','.xlsx':'xl/workbook.xml','.xlsm':'xl/workbook.xml','.pptx':'ppt/presentation.xml'}.get(ext)
        if not main:return
        with ZipFile(BytesIO(data)) as z:
            names=z.namelist()
            if len(names)>20000 or len(names)!=len(set(names)) or sum(f.file_size for f in z.infolist())>512_000_000:raise ValueError('Nie można zweryfikować rozmiaru lub powtórzonych części dokumentu.')
            if not {main,'[Content_Types].xml','_rels/.rels'}.issubset(names):raise ValueError('Brak wymaganej części · '+main)
            for name in names:
                if name.startswith(('/','\\')) or '..' in name.replace('\\','/').split('/'):raise ValueError('Niepoprawna nazwa elementu.')
                if name.endswith(('.xml','.rels')):
                    parser=etree.XMLParser(resolve_entities=False,no_network=True,load_dtd=False)
                    with z.open(name) as stream:
                        doc=etree.parse(stream,parser)
                        if doc.docinfo.doctype:raise ValueError('Nieobsługiwana deklaracja XML · '+name)
                else:
                    with z.open(name) as stream:
                        while stream.read(1024*1024):pass
    except Exception as e:
        raise ValueError('Kontrola zapisu nie powiodła się. Zachowano oryginał. '+str(e)[:250]) from e

def preserve(store,project,name,old):
    # Local originals never enter the document search index.
    with store.db as db:
        db.execute("""CREATE TABLE IF NOT EXISTS life_originals(
           id INTEGER PRIMARY KEY AUTOINCREMENT,project INTEGER,title TEXT,data BLOB,
           stamp TEXT DEFAULT(datetime('now','localtime')))""")
        db.execute("INSERT INTO life_originals(project,title,data) VALUES(?,?,?)",(project,name,old))
        total=0
        for i,row in enumerate(db.execute("SELECT id,length(data) FROM life_originals WHERE project=? ORDER BY id DESC",(project,))):
            total+=row[1]
            if i>=24 or (i and total>192*1024**2):
                db.execute("DELETE FROM life_originals WHERE project=? AND id<=?",(project,row[0]));break

def checked_write(editor,path,data,original=None):
    """Keep the original recoverable and verify the actual temp file before commit."""
    import os,stat
    from tempfile import NamedTemporaryFile
    from pathlib import Path
    from hashlib import sha256
    path=Path(path);ext=path.suffix.lower()
    def before():
        if path.is_symlink():raise ValueError('Wskaż bezpośrednio plik zamiast dowiązania.')
        if not path.exists():return None
        if not path.is_file() or path.stat().st_size>100_000_000:raise ValueError('Wybierz nową nazwę pliku.')
        return path.read_bytes()
    old=before()
    if old==data:return
    if old is not None:
        if original and sha256(old).hexdigest()!=original:raise ValueError('Wykryto inną wersję poza Wallfice. Użyj nowej nazwy.')
        protect(path,data,original)
        if ext=='.pdf' and old:
            from pypdf import PdfReader
            try:
                pdf=PdfReader(BytesIO(old))
                signed=pdf.is_encrypted or b'/ByteRange' in old or any(f.get('/FT')=='/Sig' for f in (pdf.get_fields() or {}).values())
            except Exception:signed=True
            if signed:raise ValueError('PDF może zawierać podpis lub zabezpieczenia. Edycja może unieważnić podpis. Zapisz osobną kopię.')
    tmp=None
    try:
        with NamedTemporaryFile(dir=path.parent,delete=False) as f:
            tmp=Path(f.name);f.write(data);f.flush();os.fsync(f.fileno())
        check=tmp.read_bytes()
        if check!=data:raise ValueError('Niepełny zapis. Oryginał zachowany.')
        validate(check,ext)
        if before()!=old:raise ValueError('Plik zmienił się w czasie kontroli zapisu. Wybierz inną nazwę.')
        if old is not None:
            preserve(editor.store,editor.project,path.name,old)
            if os.name!='nt':os.chmod(tmp,stat.S_IMODE(path.stat().st_mode))
        if before()!=old:raise ValueError('Plik zmienił się w czasie zapisu. Wybierz inną nazwę.')
        if old is None:
            if os.name=='nt':os.rename(tmp,path)
            else:os.link(tmp,path)
        else:os.replace(tmp,path)
    finally:
        if tmp:tmp.unlink(missing_ok=True)

