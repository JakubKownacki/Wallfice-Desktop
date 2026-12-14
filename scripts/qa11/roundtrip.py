"""Reproducible, generated fixtures. No external documents or model required."""
from pathlib import Path
from io import BytesIO
from types import SimpleNamespace
import sqlite3,tempfile,hashlib
from docx import Document
from docx.shared import Cm
from openpyxl import Workbook,load_workbook
from openpyxl.styles import Font
from pptx import Presentation
from pptx.util import Inches
from PIL import Image
from pypdf import PdfReader,PdfWriter
from wallfice.sheets.book import Book
from wallfice.office.preservation import checked_write
from wallfice.office.portrait import photo_pdf
from wallfice.office import quick,decks
def data(d):
    b=BytesIO();d.save(b);return b.getvalue()
def run():
    db=sqlite3.connect(':memory:');e=SimpleNamespace(store=SimpleNamespace(db=db),project=1)
    with tempfile.TemporaryDirectory() as path:
        root=Path(path)
        def save(ext,old,new):
            file=root/(name+ext);file.write_bytes(old)
            checked_write(e,file,new,hashlib.sha256(old).hexdigest())
            assert db.execute('select data from life_originals order by id desc limit 1').fetchone()[0]==old
            return file
        for i in range(30):
            name=f'Próba {i+1}';pic=quick.encode(Image.new('RGB',(140+i,82+i),(30+i,80,150)),'JPEG')
            d=Document();d.sections[0].header.paragraphs[0].text=name;d.sections[0].footer.paragraphs[0].text='Stopka '+name
            for j in range(25 if i==0 else 6+i%10):
                if j:d.add_page_break()
                d.add_heading(name+' • '+str(j+1),level=1);d.add_paragraph('Kwota 125,00 zł.');d.add_table(1,2).cell(0,0).text=str(i+j)
                if j==5:d.add_picture(BytesIO(pic),width=Cm(4))
            old=data(d);d=Document(BytesIO(old));d.paragraphs[1].runs[0].text='Kwota 150,00 zł.'
            d.inline_shapes[0].height=round(d.inline_shapes[0].height*6.5/4);d.inline_shapes[0].width=Cm(6.5)
            if hasattr(d,'add_comment'):d.add_comment(d.paragraphs[1].runs,'Sprawdzono','Redakcja')
            rd=Document(save('.docx',old,data(d)))
            assert rd.paragraphs[1].text=='Kwota 150,00 zł.' and rd.sections[0].header.paragraphs[0].text==name
            assert len(rd.tables)==j+1 and rd.tables[-1].cell(0,0).text==str(i+j) and abs(rd.inline_shapes[0].width.cm-6.5)<.01
            assert rd.sections[0].footer.paragraphs[0].text=='Stopka '+name
            w=Workbook();s=w.active;s.title='Cennik';s['B2']=12.50;s['E4']=10;s['F4']='=E4*B2';s['F5']='=E4*$B$2';s['A1']=name
            s['A1'].font=Font(bold=True,size=9+i%5);s.auto_filter.ref='A1:F5';w.create_sheet('Dane').sheet_state='hidden'
            old=data(w);b=Book(old);assert b.value('Cennik','F4')==125
            b.set_cells({('Cennik','E4'):('number',12)});out=BytesIO();b._write(out)
            file=save('.xlsx',old,out.getvalue());rb=Book(file.read_bytes());rw=load_workbook(file)
            assert all(rb.value('Cennik',addr)==150 for addr in ('F4','F5'))
            assert rw.active['A1'].font.bold and rw.active['A1'].value==name and rw.active.auto_filter.ref=='A1:F5' and rw['Dane'].sheet_state=='hidden'
            p=Presentation()
            for j in range(3+i%5):
                slide=p.slides.add_slide(p.slide_layouts[5]);slide.shapes.title.text=name+' • '+str(j+1)
                slide.shapes.add_picture(BytesIO(pic), Inches(1), Inches(2));slide.notes_slide.notes_text_frame.text='Wynik '+str(i+j)
            old=data(p);p=decks.load(old);p.slides[0].shapes.title.text='Korekta'
            rp=Presentation(save('.pptx',old,data(p)))
            assert rp.slides[0].shapes.title.text=='Korekta' and len(rp.slides)==j+1 and rp.slides[-1].notes_slide.notes_text_frame.text=='Wynik '+str(i+j)
            assert rp.slides[-1].shapes[1].image.blob==pic
            old=photo_pdf([pic]*(2+i%9),210,297);r=PdfReader(BytesIO(old));out=PdfWriter()
            for slide in r.pages:out.add_page(slide)
            out.pages[-1].rotate(90);out.add_metadata({'/Title':name})
            buf=BytesIO();out.write(buf);pdf=PdfReader(save('.pdf',old,buf.getvalue()))
            assert pdf.metadata.title==name and pdf.pages[-1].rotation==90 and len(pdf.pages)==2+i%9 and pdf.pages[0].images[0].image.size==(140+i,82+i)
            print('OK',name,'DOCX XLSX PPTX PDF',flush=True)
        print('120/120 • struktura, wybrane treści i kopie sprzed zapisu')
if __name__=='__main__':run()

