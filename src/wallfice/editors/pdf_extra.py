"""Explicit PDF-to-office conversions and a raster-only redacted copy."""
from contextlib import closing
from io import BytesIO
import re
import pypdfium2 as pdfium
from pypdf import PdfWriter
from PIL import ImageDraw
from . import pdf
from .files import LIMIT


def redacted(data,regions,progress=lambda i,n:None,*,flat=False):
    from pypdf.generic import NameObject as N,NumberObject as Num,DictionaryObject as Dict,DecodedStreamObject
    writer=PdfWriter()
    used=0
    centers={}
    with pdfium.PdfDocument(data) as source:
        source.init_forms()
        if (not regions and not flat) or any(i<0 or i>=len(source) or not boxes for i,boxes in regions.items()):
            raise ValueError("Zaznacz obszar do ukrycia.")
        for i in range(len(source)):
            progress(i,len(source))
            with closing(source[i]) as page:
                width,height=page.get_size()
                scale=min(2.5,3400/max(width,height))
                with closing(page.render(scale=scale,draw_annots=True)) as bitmap:
                    conv=bitmap.get_posconv(page)
                    image=bitmap.to_pil().convert("RGB")
                    draw=ImageDraw.Draw(image)
                    for left,bottom,right,top in regions.get(i,[]):
                        x,y=conv.to_bitmap(left,bottom)
                        xx,yy=conv.to_bitmap(right,top)
                        if (min(x,xx)>=image.width or min(y,yy)>=image.height or
                            max(x,xx)<0 or max(y,yy)<0 or x==xx or y==yy):
                            raise ValueError("Zaznaczenie wychodzi poza widoczną stronę.")
                        centers.setdefault(i,[]).append(((max(0,min(x,xx))+min(image.width-1,max(x,xx)))//2,
                                                          (max(0,min(y,yy))+min(image.height-1,max(y,yy)))//2))
                        draw.rectangle((min(x,xx)-4,min(y,yy)-4,max(x,xx)+4,max(y,yy)+4),fill=(0,0,0))
                    obj=DecodedStreamObject()
                    obj.set_data(image.tobytes())
                    obj.update({N("/Type"):N("/XObject"),N("/Subtype"):N("/Image"),
                                N("/Width"):Num(image.width),N("/Height"):Num(image.height),
                                N("/ColorSpace"):N("/DeviceRGB"),N("/BitsPerComponent"):Num(8)})
                    compressed=obj.flate_encode()
                    used+=len(compressed._data)
                    if used>LIMIT:raise ValueError("Kopia przekroczyła 64 MB. Najpierw wydziel wybrane strony.")
                    output=writer.add_blank_page(width,height)
                    output[N("/Resources")]=Dict({N("/XObject"):Dict({N("/PageImage"):writer._add_object(compressed)})})
                    stream=DecodedStreamObject()
                    stream.set_data(f"q {width:.6f} 0 0 {height:.6f} 0 0 cm /PageImage Do Q".encode())
                    output[N("/Contents")]=writer._add_object(stream)
    result=pdf.saved(writer)
    check=pdf.reader(result)
    if any(key in check.root_object for key in ("/Metadata","/AcroForm","/OCProperties","/Names","/OpenAction","/Perms")) or "/Prev" in check.trailer:
        raise ValueError("Wykryto dodatkowe dane w kopii. Wstrzymano zapis.")
    if len(check.pages)!=len(writer.pages) or check.attachments or check.get_fields():
        raise ValueError("Nie udało się potwierdzić kompletności i usunięcia załączników.")
    for i,page in enumerate(check.pages):
        if any(k in page for k in ("/Annots","/Metadata","/AA","/PieceInfo")) or page.extract_text().strip() or len(page.images)!=1:
            raise ValueError(f"Strona {i+1} zawiera nieoczekiwane obiekty. Wstrzymano zapis kopii.")
        if i in centers:
            with page.images[0].image as img:
                if any(img.getpixel(pt)!=(0,0,0) for pt in centers[i]):
                    raise ValueError(f"Sprawdź zamazanie na stronie {i+1}. Kopii nie zapisano.")
    return result


def masked_ocr(clean,progress=lambda i,n:None):
    """Only accept flattened pages. Never transfer text from the source file."""
    pages=pdf.reader(clean).pages
    count=0
    data=clean
    for i,page in enumerate(pages):
        progress(i,len(pages))
        if page.extract_text().strip() or len(page.images)!=1 or page.get("/Annots"):
            raise ValueError("Oczekiwano kopii obrazowej po zamazaniu danych.")
        try:lines=pdf.scan_lines(clean,i)
        except ValueError:continue
        if lines:
            data=pdf.add_ocr(data,i,lines);count+=1
    return data,count


def recognize(data,progress=lambda i,n:None,*,allow_text=False):
    n=len(pdf.reader(data).pages)
    count=0
    for i in range(n):
        progress(i,n)
        if pdf.text_objects(data,i):continue
        lines=pdf.scan_lines(data,i)
        data=pdf.add_ocr(data,i,lines)
        count+=1
    if not count and not allow_text:raise ValueError("Wszystkie strony mają już warstwę tekstową.")
    return data,count


def block(data,index,changes):
    values={i:t for i,t,_ in pdf.text_objects(data,index)}
    for number,new in sorted(changes.items(),reverse=True):
        if number not in values:raise ValueError("Zaznacz bezpośrednio tekst na stronie.")
        if new.strip()==values[number]:continue
        # A re-encoded font can move its object to the end of the stream.
        current=dict((i,v) for i,v,_ in pdf.text_objects(data,index))
        if current.get(number)!=values[number]:
            raise ValueError("Układ warstwy tekstowej uległ zmianie. Zmień osobno wybrane wiersze.")
        data=pdf.replace_text(data,index,number,new)
    return data


def office_copy(data,kind):
    from docx import Document
    from openpyxl import Workbook
    from wallfice.readers.pdf_tables import read_tables
    from openpyxl.utils import get_column_letter
    pages=pdf.reader(data).pages
    out=BytesIO()
    def clean(s):return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]","",s)
    if kind=="docx":
        doc=Document()
        for i,page in enumerate(pages):
            if i:doc.add_page_break()
            text=clean(page.extract_text() or "").strip()
            if not text:raise ValueError(f"Strona {i+1} nie zawiera tekstu. Uruchom OCR lub wydziel strony tekstowe.")
            for line in text.splitlines():doc.add_paragraph(line)
        doc.save(out)
    elif kind=="xlsx":
        tables,errors=read_tables(BytesIO(data),set(range(1,len(pages)+1)))
        if errors:raise ValueError("Sprawdź tabele na stronach "+", ".join(map(str,errors)))
        if not tables:raise ValueError("Brak rozpoznanych tabel z liniami. Możesz wyeksportować tekst do DOCX.")
        wb=Workbook()
        wb.remove(wb.active)
        for t in tables:
            sheet=wb.create_sheet(f"Strona {t.page} · {t.ordinal}")
            sheet.freeze_panes="A2"
            for i,row in enumerate(t.rows,1):
                for j,v in enumerate(row,1):
                    v=clean(v)
                    if len(v)>32767:raise ValueError("Tekst wykracza poza limit komórki XLSX.")
                    cell=sheet.cell(i,j,v)
                    cell.data_type="s"
                    column=sheet.column_dimensions[get_column_letter(j)]
                    column.width=min(65,max(column.width,len(v)+3))
        wb.save(out)
    else:raise ValueError("Wybierz tekst DOCX albo tabele XLSX.")
    return out.getvalue()

