"""PDF page, annotation, form and text-object editing using the bundled PDF engines."""
from contextlib import closing
from ctypes import byref,c_float,c_uint,c_ubyte,cast,POINTER
from io import BytesIO
from pathlib import Path
import os

import pypdfium2 as pdfium
import pypdfium2.raw as raw
from pypdf import PdfReader,PdfWriter
from pypdf.annotations import Text
from pypdf.generic import ArrayObject,NameObject,NumberObject
from .files import LIMIT


def reader(data):
    if len(data)>LIMIT: raise ValueError("Limit PDF wynosi 64 MB.")
    doc=PdfReader(BytesIO(data),strict=False)
    if doc.is_encrypted: raise ValueError("Wybierz odszyfrowaną kopię PDF.")
    if not 0<len(doc.pages)<=400: raise ValueError("Edytor obsługuje dokumenty od 1 do 400 stron.")
    if any(v.get("/FT")=="/Sig" and v.get("/V") for v in (doc.get_fields() or {}).values()):
        raise ValueError("Dokument zawiera aktywny podpis. Do edycji potrzebna jest niepodpisana kopia.")
    return doc


def saved(writer):
    stream=BytesIO()
    writer.write(stream)
    return stream.getvalue()


def blank():
    writer=PdfWriter()
    writer.add_blank_page(595,842)
    return saved(writer)


def change_pages(data,idx,action,other=None):
    original=reader(data)
    writer=PdfWriter(clone_from=original)
    page=writer.pages[idx]
    if action=="rotate":
        page.rotate(90)
    elif action in ("blank","duplicate"):
        if len(original.pages)>=400:raise ValueError("Limit 400 stron.")
        if action=="blank":
            box=page.cropbox;size=(float(box.width),float(box.height))
            writer.insert_blank_page(*size[::(-1 if page.rotation%180 else 1)],index=idx+1)
        else:
            if any(a.get_object().get("/Subtype")=="/Widget" for a in page.get("/Annots",[])):
                raise ValueError("Kopiowanie strony z interaktywnym formularzem jest niedostępne.")
            writer.insert_page(original.pages[idx],idx+1)
    elif action=="remove_mark":
        annots=page.get("/Annots",[])
        for j in reversed(range(len(annots))):
            if annots[j].get_object().get("/Subtype") in ("/Ink","/Highlight","/Text"):
                del annots[j]
                break
        else:raise ValueError("Na stronie nie ma odręcznych oznaczeń, zakreśleń ani komentarzy.")
    elif action=="rotate_left":
        page.rotate(-90)
    elif action=="append":
        extra=reader(other)
        if len(original.pages)+len(extra.pages)>400: raise ValueError("Za dużo stron po połączeniu.")
        if extra.get_fields(): extra.add_form_topname("Import_"+str(len(original.pages)))
        writer.append(extra)
    elif action=="delete":
        if len(original.pages)==1: raise ValueError("Dokument musi mieć co najmniej jedną stronę.")
        writer.remove_page(idx,clean=True)
    else:
        pages=list(writer.pages)
        target=other if action=="move" else idx+(-1 if action=="up" else 1)
        if not 0<=target<len(pages): raise ValueError("To skrajna strona.")
        pages.insert(target,pages.pop(idx))
        root=writer.root_object["/Pages"]
        root[NameObject("/Kids")]=ArrayObject([p.indirect_reference for p in pages])
        root[NameObject("/Count")]=NumberObject(len(pages))
        for p in pages: p[NameObject("/Parent")]=root.indirect_reference
        writer.flattened_pages=pages
    return saved(writer)


def annotate(data,idx,note,at=None):
    if not note.strip(): raise ValueError("Wpisz treść komentarza.")
    writer=PdfWriter(clone_from=reader(data))
    box=writer.pages[idx].cropbox
    n=sum(a.get_object().get("/Subtype")=="/Text" for a in writer.pages[idx].get("/Annots",[]))
    x,y=at or (float(box.left)+16+26*(n//max(1,int(box.height)//28)),float(box.top)-16-26*(n%max(1,int(box.height)//28)))
    x=max(float(box.left),min(float(box.right)-20,x))
    y=max(float(box.bottom)+20,min(float(box.top),y))
    writer.add_annotation(idx,Text(rect=(x,y-20,x+20,y),text=note.strip()))
    return saved(writer)


def editable_form(data):
    doc=reader(data)
    form=doc.root_object.get('/AcroForm')
    if form and '/XFA' in form.get_object():
        raise ValueError('Ten formularz wymaga obsługi XFA. Nie zmieniono pliku.')
    entries=doc.get_fields() or {}
    if any(v.get('/FT')=='/Sig' and v.get('/V') for v in entries.values()):
        raise ValueError('To podpisany dokument. Wybierz wersję sprzed podpisania.')
    return entries


def fields(data):
    return {k:str(v.get("/V","")) for k,v in editable_form(data).items()
            if v.get("/FT")=="/Tx" and not int(v.get("/Ff",0))&(1|8192|1048576)}


def set_field(data,name,value):
    if name not in fields(data): raise ValueError("Wybierz edytowalne pole tekstowe formularza.")
    w=PdfWriter(clone_from=reader(data))
    w.update_page_form_field_values(None,{name:value},auto_regenerate=False)
    result=saved(w)
    if fields(result).get(name)!=value:raise ValueError('Nie potwierdzono zmiany pola. Oryginał pozostał bez zmian.')
    return result


def page_text_objects(page):
    with closing(page.get_textpage()) as tp:
        return [(i,value,o.get_bounds()) for i,o in enumerate(page.get_objects(max_depth=1,textpage=tp))
                if o.type==raw.FPDF_PAGEOBJ_TEXT and (value:=o.extract()).strip()]


def text_objects(data,idx):
    with pdfium.PdfDocument(data) as doc, closing(doc[idx]) as page:
        return page_text_objects(page)


def embedded_font(doc):
    for path in (Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"/"arial.ttf",
                 Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")):
        if path.is_file():
            data=path.read_bytes()
            handle=raw.FPDFText_LoadFont(doc,(c_ubyte*len(data)).from_buffer_copy(data),len(data),raw.FPDF_FONT_TRUETYPE,1)
            if handle: return handle
    raise ValueError("Nie udało się osadzić czcionki z polskimi znakami.")


def wide(text):
    return (raw.FPDF_WCHAR*(len(text.encode("utf-16-le"))//2+1)).from_buffer_copy(text.encode("utf-16-le")+b"\x00\x00")


def pdf_bytes(doc):
    stream=BytesIO()
    doc.save(stream)
    return stream.getvalue()


def replace_text(data,idx,index,new):
    new=new.strip()
    if not new or "\n" in new: raise ValueError("Wpisz jeden niepusty wiersz tekstu.")
    for fallback in (False,True):
        with pdfium.PdfDocument(data) as doc, closing(doc[idx]) as page:
            objects=list(page.get_objects(max_depth=1))
            old=objects[index]
            if old.type!=raw.FPDF_PAGEOBJ_TEXT: raise ValueError("Wybrany obiekt nie jest tekstem.")
            font=None
            try:
                if fallback:
                    font=embedded_font(doc)
                    handle=raw.FPDFPageObj_CreateTextObj(doc,font,old.get_font_size())
                    if not handle: raise ValueError("Nie można utworzyć obiektu tekstowego.")
                    target=pdfium.PdfObject(handle,pdf=doc)
                    target.set_matrix(old.get_matrix())
                    color=[c_uint() for _ in range(4)]
                    if raw.FPDFPageObj_GetFillColor(old,*map(byref,color)):
                        raw.FPDFPageObj_SetFillColor(target,*(v.value for v in color))
                    raw.FPDFTextObj_SetTextRenderMode(target,raw.FPDFTextObj_GetTextRenderMode(old))
                    page.remove_obj(old)
                    old.close()
                    page.insert_obj(target)
                else:
                    target=old
                if not raw.FPDFText_SetText(target,wide(new)):
                    if not fallback: continue
                    raise ValueError("Czcionka nie obsługuje wpisanego tekstu.")
                page.gen_content()
                out=pdf_bytes(doc)
            finally:
                if font: raw.FPDFFont_Close(font)
        expected=index if not fallback else len(objects)-1
        if any(i==expected and text==new for i,text,_ in text_objects(out,idx)):
            return out
    raise ValueError("Nie można wiernie zapisać tych znaków w zaznaczonym obiekcie.")


def scan_lines(data,idx):
    from wallfice.readers.ocr import recognize_pages
    doc=reader(data)
    parts=[{"label":f"Strona {i+1}","text":"pominięto" if i!=idx else ""} for i in range(len(doc.pages))]
    recognize_pages(data,".pdf",parts)
    lines=parts[idx].get("lines",[])
    if not lines: raise ValueError("OCR nie odczytał wierszy tekstu na stronie.")
    return lines


def page_axes(page):
    # Origin is the visible top left. x points right and y points down.
    l,b,r,t=page.get_bbox()
    return {0:((l,t),(1,0),(0,-1)),90:((l,b),(0,1),(1,0)),
        180:((r,b),(-1,0),(0,1)),270:((r,t),(0,-1),(-1,0))}[page.get_rotation()%360]

def to_view(page,x,y):
    o,u,v=page_axes(page)
    return tuple((x-o[0])*a[0]+(y-o[1])*a[1] for a in (u,v))

def text_matrix(page,x,y,sx=1):
    origin,u,v=page_axes(page)
    return pdfium.PdfMatrix(u[0]*sx,u[1]*sx,-v[0],-v[1],origin[0]+x*u[0]+y*v[0],origin[1]+x*u[1]+y*v[1])

def add_ocr(data,idx,lines):
    return searchable_pages(data,[(idx,lines)])


def searchable_pages(data, pages, check=lambda:None):
    """Reuse one embedded font and one save for all flattened pages."""
    with pdfium.PdfDocument(data) as doc:
        font=embedded_font(doc)
        try:
            for idx,lines in pages:
                check()
                with closing(doc[idx]) as page:
                    if page_text_objects(page):
                        raise ValueError("Strona ma już tekst. Wybrany fragment można poprawić w edytorze tekstu PDF.")
                    width,height=page.get_size()
                    for text,(x,y,w,h) in lines:
                        if not text.strip():continue
                        size=max(2,h*height*0.84)
                        obj=pdfium.PdfObject(raw.FPDFPageObj_CreateTextObj(doc,font,size),pdf=doc)
                        if not raw.FPDFText_SetText(obj,wide(text)):
                            raise ValueError("Nie można zapisać warstwy tekstowej.")
                        raw.FPDFTextObj_SetTextRenderMode(obj,3)
                        page.insert_obj(obj)
                        l,b,r,t=obj.get_bounds()
                        sx=w*width/max(1,r-l)
                        obj.set_matrix(text_matrix(page,x*width-l*sx,y*height+t,sx))
                    page.gen_content()
            return pdf_bytes(doc)
        finally:
            raw.FPDFFont_Close(font)


def insert_text(data,idx,value,x,y,size):
    if not value.strip() or "\n" in value: raise ValueError("Wpisz jeden niepusty wiersz tekstu.")
    with pdfium.PdfDocument(data) as doc,closing(doc[idx]) as page:
        width,height=page.get_size()
        left,bottom,right,top=page.get_bbox()
        if not (0<=x<width and 0<=y<height): raise ValueError("Pozycja wypada poza stroną.")
        font=embedded_font(doc)
        try:
            obj=pdfium.PdfObject(raw.FPDFPageObj_CreateTextObj(doc,font,size),pdf=doc)
            page.insert_obj(obj)
            if not raw.FPDFText_SetText(obj,wide(value)): raise ValueError("Nie udało się wpisać tekstu.")
            l,b,r,t=obj.get_bounds()
            if r-l>width-x or t-b>height-y: raise ValueError("Tekst wykracza poza stronę. Skróć go lub zmniejsz rozmiar.")
            obj.set_matrix(text_matrix(page,x-l,y+t))
            page.gen_content()
            return pdf_bytes(doc)
        finally:
            raw.FPDFFont_Close(font)

def form_choices(data):
    choices={}
    for name,v in editable_form(data).items():
        flags=int(v.get('/Ff',0))
        if flags&1:continue
        kind=v.get('/FT')
        if kind=='/Ch' and not flags&(1<<21):
            vals=[(str(val[1]),str(val[0])) if isinstance(val,list) and len(val)==2 else (str(val),str(val)) for val in v.get('/Opt',[])]
            if vals:choices[name]=vals
        if kind=='/Btn' and not flags&((1<<16)|(1<<15)):
            states=[str(x) for x in v.get('/_States_',[]) if str(x)!='/Off']
            if len(states)==1:choices[name]=[('Nie','/Off'),('Tak',states[0])]
    return choices
def change_option(data,name,value):
    if value not in [v for k,v in form_choices(data).get(name,[])]:raise ValueError('Niedostępna opcja formularza.')
    w=PdfWriter(clone_from=reader(data))
    w.update_page_form_field_values(None,{name:value},auto_regenerate=False)
    result=saved(w)
    if str(reader(result).get_fields()[name].get('/V'))!=value:raise ValueError('Nie potwierdzono zmiany wartości pola.')
    return result

