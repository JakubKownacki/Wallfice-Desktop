"""Temporary desktop transformations. Tools never mutate input files."""
import os, re, json, stat, tempfile, shutil, zipfile, time, subprocess, sys
from pathlib import Path
from dataclasses import dataclass
from io import BytesIO
from PIL import Image, ImageOps, ImageChops, ImageFilter, ImageDraw

from .photo_lab import RAW, develop

PHOTOS=RAW | {'.jpg','.jpeg','.png','.webp','.bmp','.tif','.tiff','.heic','.heif','.avif'}
MEDIA={'.mp4','.mov','.avi','.mkv','.webm','.wmv','.mp3','.wav','.m4a','.ogg','.flac','.aac'}
DOCUMENTS={'.docx','.xlsx','.xlsm','.pptx','.pdf'}
FORBIDDEN=re.compile(r'[\x00-\x1f<>:"/\\|?*\u202a-\u202e\u2066-\u2069]')
DEVICE=re.compile(r'(?i)^(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³]|conin\$|conout\$)(\.|$)')
def clean(name):
    name=FORBIDDEN.sub('_',name).strip(' .')[:100].rstrip(' .')
    if not name:raise ValueError("Podaj nazwę kopii.")
    return '_'+name if DEVICE.match(name) else name

def free_path(folder,stem,ext):
    for i in range(10000):
        path=Path(folder)/(clean(stem)+(f" ({i})" if i else "")+ext)
        if not os.path.lexists(path):return path
    raise FileExistsError("Zmień nazwę kopii.")

def write_new(path,data):
    """Expose the final name only after a complete, verified write. Never replace a racing writer."""
    import hashlib
    target=Path(path)
    if os.path.lexists(target):raise FileExistsError(target)
    temporary=None
    digest=hashlib.sha256()
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as f:
            temporary=Path(f.name)
            def put(chunk):
                if f.write(chunk)!=len(chunk):raise OSError("Niepełny zapis kopii.")
                digest.update(chunk)
            if isinstance(data,Path):
                with data.open('rb') as src:
                    before=os.fstat(src.fileno())
                    while chunk:=src.read(1024*1024):put(chunk)
                    if before.st_size!=f.tell() or before.st_mtime_ns!=os.fstat(src.fileno()).st_mtime_ns:
                        raise ValueError("Plik zmienił się podczas kopiowania. Spróbuj ponownie.")
            else:put(data)
            f.flush()
            os.fsync(f.fileno())
        with temporary.open("rb") as staged:
            if hashlib.file_digest(staged,"sha256").digest()!=digest.digest():
                raise OSError("Błąd kontroli zapisanej kopii.")
        if os.name=="nt":os.rename(temporary,target)
        else:os.link(temporary,target)
    finally:
        if temporary is not None:temporary.unlink(missing_ok=True)
    return path

def requirements(text):
    t=text.lower().replace("nie więcej niż","do").replace("×","x")
    if re.search(r"\b(minimum|min\.?|od|powyżej)\s*\d|co najmniej|\d\s+\d{3}\s*[km]b|-\s*\d+\s*[km]b",t):
        raise ValueError("Podaj jeden maksymalny rozmiar i opcjonalnie wymiary.")
    sizes=re.findall(r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*([km]b)\b",t)
    dims=re.findall(r"(\d{1,6})\s*(?:px)?\s*x\s*(\d{1,6})",t)
    kinds=set(re.findall(r'\b(jpg|jpeg|png|pdf|webp)\b',t.replace("jpeg","jpg")))
    if max(map(len,[sizes,dims,kinds]))>1 or not (sizes or dims or kinds):
        raise ValueError("Wklej pojedyncze wymaganie, np. JPG do 500 KB, 1200 × 800.")
    kb=round(float(sizes[0][0].replace(',','.'))*(1000 if sizes[0][1]=='mb' else 1),6) if sizes else None
    if kb is not None and not 1<=kb<=100000:raise ValueError("Zakres od 1 KB do 100 MB.")
    dim=tuple(map(int,dims[0])) if dims else None
    if dim and (min(dim)<1 or max(dim)>8192 or dim[0]*dim[1]>30000000):raise ValueError("Wymiary poza zakresem.")
    return next(iter(kinds),''),kb,dim

def pic(path):
    if Path(path).suffix.lower() in RAW:
        return develop(path)
    if Path(path).suffix.lower() in ('.heic','.heif'):
        import pillow_heif
        pillow_heif.register_heif_opener(thumbnails=False)
    with Image.open(path,formats=['HEIF'] if Path(path).suffix.lower() in ('.heic','.heif') else ('JPEG','WEBP','PNG','BMP','TIFF','AVIF')) as im:
        if im.width*im.height>55000000:raise ValueError("Zdjęcie przekracza 55 megapikseli.")
        if getattr(im,'is_animated',False) or getattr(im,'n_frames',1)>1 and im.format!='HEIF':
            raise ValueError("Wybierz pojedynczą klatkę lub stronę obrazu.")
        out=ImageOps.exif_transpose(im).convert('RGBA')
        out.info.clear()
        return out

def white(im):
    if im.mode=='RGB':return im
    im=im.convert('RGBA')
    background=Image.new("RGB",im.size,"white")
    background.paste(im,mask=im.getchannel("A"))
    return background

def encode(im,fmt='PNG',**opts):
    b=BytesIO()
    im.save(b,fmt,**opts)
    return b.getvalue()

def clear_bg(im,tolerance=36):
    from .retouch import render
    return render(im,[('cut',['auto',tolerance,None])])

def photo_bytes(im,fmt,limit=0,bounds=(0,0),fit='max',tolerance=36):
    if fmt=='cut':
        im=clear_bg(im,tolerance)
        fmt='png'
    if fmt=='jpg':im=white(im)
    w,h=bounds
    if not w or not h:fit='max'
    if fit=='crop':im=ImageOps.fit(im,bounds,Image.Resampling.LANCZOS)
    elif fit=='pad':im=ImageOps.pad(im,bounds,Image.Resampling.LANCZOS,color='white')
    else:im.thumbnail((w or im.width,h or im.height),Image.Resampling.LANCZOS)
    im.info.clear()
    while True:
        if fmt=='png':
            data=encode(im,'PNG',compress_level=7)
            if not limit or len(data)<=limit:return data
        else:
            def trial(quality):
                return encode(im,'JPEG' if fmt=='jpg' else 'WEBP',quality=quality,optimize=True)
            data=trial(94)
            if not limit or len(data)<=limit:return data
            lo,hi,best=44,93,None
            while lo<=hi:
                q=(lo+hi)//2
                buf=trial(q)
                if len(buf)<=limit:best,lo=buf,q+1
                else:hi=q-1
            if best:return best
        if fit!='max' or max(im.size)<=320:break
        im.thumbnail(tuple(max(1,round(n*.8)) for n in im.size),Image.Resampling.LANCZOS)
    raise ValueError("Nie uzyskano limitu dla tych wymiarów i formatu. Zwiększ limit lub wybierz JPG.")

@dataclass(frozen=True)
class Page:
    path:Path
    number:int=0
    rotation:int=0
    @property
    def ext(self):return self.path.suffix.lower()
    @property
    def label(self):
        return self.path.name+(f'   ·   s. {self.number+1}' if self.ext=='.pdf' else '')+(f'   ·   {self.rotation}°' if self.rotation else '')

def read_pdf(path):
    from pypdf import PdfReader
    reader=PdfReader(path)
    if reader.is_encrypted:raise ValueError("Zaszyfrowany PDF. Wybierz niezabezpieczoną kopię.")
    root=reader.root_object
    if any(key in root for key in ('/Perms','/Collection')) or ('/AcroForm' in root and (root['/AcroForm'].get('/Fields') or '/XFA' in root['/AcroForm'])):
        raise ValueError("Ten PDF zawiera formularz lub podpis. Użyj oryginału.")
    if '/Names' in root and '/EmbeddedFiles' in root['/Names']:raise ValueError('PDF zawiera dodatkowe pliki.')
    return reader

def pages(paths):
    result=[]
    for p in paths:
        p=Path(p)
        if p.suffix.lower() not in PHOTOS|{'.pdf'}:raise ValueError("Wybierz zdjęcia i PDF-y.")
        n=len(read_pdf(p).pages) if p.suffix.lower()=='.pdf' else 1
        if not n or len(result)+n>120:raise ValueError("Wybierz od 1 do 120 stron.")
        result.extend(Page(p,i) for i in range(n))
    return result

def render(path,num,edge):
    # Called on the GUI thread or in a separate worker process (PDFium).
    import pypdfium2 as pdfium
    with pdfium.PdfDocument(path) as doc:
        page=doc[num]
        try:
            size=page.get_size()
            bitmap=page.render(scale=edge/max(size))
            try:return bitmap.to_pil().convert("RGB").copy()
            finally:bitmap.close()
        finally:page.close()

def page_image(p,edge=1600):
    im=render(p.path,p.number,edge) if p.ext=='.pdf' else pic(p.path)
    if edge:im.thumbnail((edge,edge))
    return im.rotate(-p.rotation,expand=True) if p.rotation else im

def pdf_bundle(rows,limit=0,raster=False,cancel=lambda:False,progress=lambda _:None):
    from pypdf import PdfReader, PdfWriter
    if not rows or len(rows)>120:raise ValueError("Dodaj od 1 do 120 stron.")
    docs={p.path:None for p in rows if p.ext=='.pdf'}
    for path in docs:docs[path]=read_pdf(path)
    for flattened in ([False,True] if docs and raster else [False]):
        levels=[(2560,92),(2300,80),(1970,70),(1570,65),(1270,54),(1020,48),(820,43)]
        if not flattened and all(p.ext=='.pdf' for p in rows):levels=levels[:1]
        for edge,q in levels:
            writer=PdfWriter()
            subtotal=0
            for i,p in enumerate(rows):
                if cancel():raise InterruptedError("Anulowano.")
                progress(f"Strona {i+1} z {len(rows)}   ·   jakość {q}%")
                if not flattened and p.ext=='.pdf':
                    added=writer.add_page(docs[p.path].pages[p.number])
                    if p.rotation:added.rotate(p.rotation)
                    continue
                im=white(page_image(p,edge))
                box=(842,595) if im.width>im.height else (595,842)
                if p.ext=='.pdf':
                    pg=docs[p.path].pages[p.number]
                    box=(float(pg.cropbox.width),float(pg.cropbox.height))
                    if (pg.rotation+p.rotation)%180:box=box[::-1]
                width=max(1,round(box[0]*edge/max(box)))
                height=max(1,round(box[1]*edge/max(box)))
                im=ImageOps.pad(im,(width,height),Image.Resampling.LANCZOS,color='white')
                tmp=BytesIO()
                im.save(tmp,'PDF',quality=q,resolution=72*edge/max(box))
                subtotal+=tmp.tell()
                if limit and subtotal>limit+len(rows)*2000:break
                writer.add_page(PdfReader(tmp).pages[0])
            else:
                data=BytesIO()
                writer.write(data)
                if not limit or data.tell()<=limit:return data.getvalue(),flattened
    if docs and not raster:raise ValueError("Nie osiągnięto limitu z zachowaniem tekstu. Zwiększ limit albo zezwól na wersję obrazową.")
    raise ValueError("Limit jest zbyt mały. Zwiększ go lub usuń część stron.")

def pdf_job(rows,limit,raster,cancel,progress):
    if not raster or not any(p.ext=='.pdf' for p in rows):
        return pdf_bundle(rows,limit,raster,cancel,progress)
    with tempfile.TemporaryDirectory(prefix='wallfice-pdf-') as name:
        work=Path(name)
        (work/'in.json').write_text(json.dumps([[str(p.path.absolute()),p.number,p.rotation] for p in rows]),encoding='utf8')
        proc=subprocess.Popen([sys.executable,'-m','wallfice.office.quick',name,str(limit)],
             creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        try:
            while proc.poll() is None:
                if cancel():raise InterruptedError("Anulowano")
                time.sleep(.1)
            if proc.returncode:raise ValueError((work/'error').read_text('utf8') if (work/'error').exists() else "Błąd konwersji PDF.")
            return (work/'out.pdf').read_bytes(),(work/'raster').exists()
        finally:
            if proc.poll() is None:proc.kill();proc.wait()


def group(folder,p):
    typ=p.suffix.lower()
    return ('Zdjęcia' if typ in PHOTOS else 'Multimedia' if typ in MEDIA else
            'Dokumenty' if typ in DOCUMENTS|{'.txt','.csv','.odt','.rtf'} else
            'Archiwa' if typ in {'.zip','.7z','.rar'} else 'Pozostałe')

def unpack(source,dest,sort=True,cancel=lambda:False):
    """Expand ordinary files to a new folder. No overwrites or active content."""
    if os.path.lexists(dest):raise ValueError("Folder już istnieje.")
    dest.mkdir()
    try:
        with zipfile.ZipFile(source) as z:
            infos=z.infolist()
            if len(infos)>5000 or sum(i.file_size for i in infos)>2_000_000_000:raise ValueError("Archiwum przekracza 2 GB lub 5000 wpisów.")
            seen=set()
            for item in infos:
                if cancel():raise InterruptedError("Anulowano.")
                parts=item.filename.replace('\\','/').removesuffix('/').split('/')
                if any(not s or s in {'.','..'} or s!=s.rstrip('. ') or FORBIDDEN.search(s) or DEVICE.match(s) for s in parts) or stat.S_ISLNK(item.external_attr>>16):
                    raise ValueError("Niedozwolona ścieżka w ZIP.")
                if item.is_dir():continue
                relative=Path(*parts)
                target=dest/group(dest,relative)/relative if sort else dest/relative
                if str(target).casefold() in seen or not target.resolve().is_relative_to(dest.resolve()):raise ValueError("Kolizja ścieżek w ZIP.")
                seen.add(str(target).casefold())
                target.parent.mkdir(parents=True,exist_ok=True)
                with z.open(item) as src,target.open('xb') as out:
                    while chunk:=src.read(1024*1024):
                        if cancel():raise InterruptedError("Anulowano.")
                        out.write(chunk)
        if not seen:raise ValueError("Puste archiwum.")
        return len(seen)
    except BaseException:
        shutil.rmtree(dest,ignore_errors=True)
        raise

def pack(files,output,prefix='',cancel=lambda:False):
    used=set()
    output=Path(output)
    with output.open('xb') as stream:
        try:
            with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
                for i,path in enumerate(files,1):
                    if cancel():raise InterruptedError("Anulowano.")
                    key=clean(prefix)+f"_{i:02}"+path.suffix if prefix else path.name
                    if key.casefold() in used:raise ValueError("Powtarzają się nazwy. Wybierz numerowanie.")
                    if FORBIDDEN.search(key) or DEVICE.match(key) or key!=key.rstrip('. '):
                        raise ValueError("Nazwa pliku nie jest zgodna z systemem Windows.")
                    used.add(key.casefold())
                    info=zipfile.ZipInfo.from_file(path,key)
                    info.compress_type=zipfile.ZIP_DEFLATED
                    with path.open('rb') as src,z.open(info,'w') as dst:
                        while chunk:=src.read(1024*1024):
                            if cancel():raise InterruptedError("Anulowano.")
                            dst.write(chunk)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            output.unlink(missing_ok=True)
            raise

if __name__=='__main__':
    root=Path(sys.argv[1])
    try:
        rows=[Page(Path(p),n,r) for p,n,r in json.loads((root/'in.json').read_text('utf8'))]
        raw,raster=pdf_bundle(rows,int(sys.argv[2]),True)
        (root/'out.pdf').write_bytes(raw)
        if raster:(root/'raster').touch()
    except Exception as exc:
        (root/'error').write_text(str(exc),encoding='utf8')
        sys.exit(1)

