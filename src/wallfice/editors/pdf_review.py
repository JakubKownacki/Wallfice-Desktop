"""Find text, mark it with native PDF annotations and copy selected pages."""
from contextlib import closing
from math import isfinite
import re
import pypdfium2 as pdfium
from pypdf import PdfWriter
from pypdf.annotations import Highlight
from pypdf.generic import (ArrayObject, FloatObject, DictionaryObject, NameObject,
                           DecodedStreamObject, RectangleObject, TextStringObject)
from . import pdf


def find_text(data,query,after=None,start=0,reverse=False):
    query=query.strip()
    if not query:return None
    with pdfium.PdfDocument(data) as doc:
        page0=after[0] if after else start
        # The final pass searches the beginning of the starting page after wrapping.
        for offset in range(len(doc)+(1 if after else 0)):
            i=(page0+(-offset if reverse else offset))%len(doc)
            pos=after[1]+after[2] if after and offset==0 else 0
            with closing(doc[i]) as page,closing(page.get_textpage()) as text:
                if reverse:
                    pos=after[1]-1 if after and not offset else text.count_chars()-1
                    if pos<0:continue
                if pos>=text.count_chars():continue
                with closing(text.search(query,index=pos)) as matches:
                    found=matches.get_prev() if reverse else matches.get_next()
                    if found:
                        index,count=found
                        rects=[text.get_rect(j) for j in range(text.count_rects(index,count))]
                        if rects:return i,index,count,rects
    return None


def highlight(data,index,boxes,color='FFE468'):
    if not boxes:raise ValueError('Wybierz tekst na stronie lub wyszukaj fragment.')
    if any(len(r)!=4 or not all(isfinite(x) for x in r) or r[0]>=r[2] or r[1]>=r[3] for r in boxes):
        raise ValueError('Nieprawidłowy obszar zaznaczenia.')
    rect=(min(r[0] for r in boxes),min(r[1] for r in boxes),max(r[2] for r in boxes),max(r[3] for r in boxes))
    points=ArrayObject()
    for l,b,r,t in boxes:
        points.extend(FloatObject(v) for v in (l,t,r,t,l,b,r,b))
    w=PdfWriter(clone_from=pdf.reader(data))
    ann=Highlight(rect=rect,quad_points=points,highlight_color=color,printing=True)
    # Explicit, translucent appearance for viewers which do not synthesize highlights.
    stream=DecodedStreamObject()
    gs=DictionaryObject({NameObject("/ca"): FloatObject(.58), NameObject("/BM"):NameObject("/Multiply")})
    stream[NameObject("/Type")]=NameObject("/XObject")
    stream[NameObject("/Subtype")]=NameObject("/Form")
    stream[NameObject("/BBox")]=RectangleObject(rect)
    stream[NameObject("/Resources")]=DictionaryObject({
        NameObject("/ExtGState"):DictionaryObject({NameObject("/Pen"):gs})})
    rgb=" ".join(f"{float(c):.5f}" for c in ann["/C"])
    commands=" ".join(f"{a:.4f} {b:.4f} {c-a:.4f} {d-b:.4f} re" for a,b,c,d in boxes)
    stream.set_data(f"q /Pen gs {rgb} rg {commands} f Q".encode("ascii"))
    added=w.add_annotation(index,ann)
    added[NameObject("/AP")]=DictionaryObject({NameObject("/N"):w._add_object(stream)})
    return pdf.saved(w)


def page_numbers(spec,length):
    indices=[]
    for token in spec.split(','):
        m=re.fullmatch(r'\s*(\d{1,4})(?:\s*[-–]\s*(\d{1,4}))?\s*',token)
        if not m:raise ValueError('Podaj strony, np. 1, 3-5.')
        lo=int(m[1])
        hi=int(m[2] or lo)
        if not 1<=lo<=hi<=length:raise ValueError('Zakres wykracza poza dokument.')
        indices.extend(range(lo-1,hi))
        if len(indices)>400:raise ValueError('Maksymalnie 400 stron.')
    if len(set(indices))!=len(indices):raise ValueError('Wskaż każdą stronę tylko raz.')
    return indices


def extract(data,spec):
    src=pdf.reader(data)
    writer=PdfWriter()
    writer.append(src,pages=page_numbers(spec,len(src.pages)))
    return pdf.saved(writer)


def ink(data,index,points,color='1E4DA3',width=2):
    """Write a standard PDF ink annotation with its own printable appearance."""
    from pypdf.generic import DictionaryObject,NameObject,NumberObject,DecodedStreamObject,RectangleObject
    if not 2<=len(points)<=12000 or not all(isfinite(x) and isfinite(y) for x,y in points):
        raise ValueError('Narysuj linię na stronie.')
    w=PdfWriter(clone_from=pdf.reader(data))
    k=NameObject
    if not re.fullmatch('[a-fA-F0-9]{6}',color) or type(width)!=int or not 1<=width<=20:
        raise ValueError("Sprawdź szerokość i kolor pisaka.")
    rgb=[n/255 for n in bytes.fromhex(color)]
    pad=max(2,width/2+1)
    x0=min(x for x,_ in points)-pad
    y0=min(y for _,y in points)-pad
    x1=max(x for x,_ in points)+pad
    y1=max(y for _,y in points)+pad
    commands=['q',' '.join(f'{v:.5f}' for v in rgb)+f' RG {width} w 1 J 1 j']
    for i,(x,y) in enumerate(points):
        commands.append(f'{x-x0:.3f} {y-y0:.3f} '+('l' if i else 'm'))
    commands.extend(['S','Q'])
    stream=DecodedStreamObject()
    stream.set_data(('\n'.join(commands)+'\n').encode('ascii'))
    stream.update({k('/Type'):k('/XObject'),k('/Subtype'):k('/Form'),k('/BBox'):RectangleObject((0,0,x1-x0,y1-y0)),
                   k('/Resources'):DictionaryObject()})
    annotation=DictionaryObject({
        k('/Type'):k('/Annot'),k('/Subtype'):k('/Ink'),k('/Rect'):RectangleObject((x0,y0,x1,y1)),
        k('/InkList'):ArrayObject([ArrayObject([FloatObject(v) for point in points for v in point])]),
        k('/C'):ArrayObject([FloatObject(v) for v in rgb]),k('/F'):NumberObject(4),
        k('/BS'):DictionaryObject({k('/W'):NumberObject(width),k('/S'):k('/S')}),
        k('/AP'):DictionaryObject({k('/N'):w._add_object(stream)})})
    w.add_annotation(index,annotation)
    return pdf.saved(w)

def update_note(data,index,position,value):
    """Edit the selected native note. None deletes just it and its linked popup."""
    writer=PdfWriter(clone_from=pdf.reader(data))
    items=writer.pages[index]["/Annots"]
    note=items[position].get_object()
    if note.get("/Subtype")!="/Text":
        raise ValueError("Wybierz komentarz.")
    if value is None:
        popup=note.get("/Popup")
        del items[position]
        if popup and popup in items and popup.get_object().get("/Subtype")=="/Popup":
            items.remove(popup)
    else:
        if not value.strip():raise ValueError("Treść jest pusta.")
        note[NameObject("/Contents")]=TextStringObject(value.strip())
    return pdf.saved(writer)
