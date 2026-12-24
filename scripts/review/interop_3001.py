"""Generate two saved revisions per synthetic example, reopen them outside the product."""
import os,subprocess,sys,tempfile,json,time
from pathlib import Path
from io import BytesIO
from hashlib import sha256
from docx import Document
from pptx import Presentation
from openpyxl import Workbook,load_workbook
from PySide6.QtWidgets import QApplication
from pypdf import PdfReader,PdfWriter
from pypdf.annotations import Text
from reportlab.pdfgen import canvas
from wallfice.editors import word,pdf_extra
from wallfice.editors.files import write_file
from wallfice.sheets.book import Book,user_value
from wallfice.office import decks
from wallfice.ui.pdf_compare import aligned,pair
from wallfice.ui.word_paper import pdf_bytes
import pypdfium2 as pdfium

def call(*args,timeout=480):
    return subprocess.run(list(map(str,args)),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=True,timeout=timeout).stdout.decode('utf8','replace')
def checkpdf(p):
    return ' '.join(call('pdftotext','-layout',p,'-').split())
def make(root,i):
    topic=('Mickiewicz','Fotografia','Rower','Las','Remont','Kawiarnia','Woda','Fizyka','Meble','Robotyka')[i]
    p=root/f'pismo{i}.docx'
    d=Document();d.add_paragraph('Pierwszy tekst')
    d.add_table(1,2).cell(0,0).text=topic
    d.sections[0].header.paragraphs[0].text='Naglowek '+str(i)
    d.sections[0].footer.paragraphs[0].text='Stopka '+str(i)
    d.add_page_break();d.add_paragraph('Koniec '+str(i))
    d.save(p)
    x=root/f'arkusz{i}.xlsx'
    w=Workbook();s=w.active;s.title='Ceny'
    s.append(['Towar','Sztuki','Cena','Razem'])
    s.append([topic,i+1,17,'=B2*C2'])
    s.column_dimensions['A'].width=24
    w.create_sheet('Pomoc').sheet_state='hidden'
    w.save(x)
    a=root/f'projekt{i}.pptx'
    deck=decks.new()
    decks.add(deck,0,topic,['Projekt'])
    deck.slides[0].notes_slide.notes_text_frame.text='Notatka kontrolna'
    write_file(a,decks.dump(deck))
    for j in (1,2):
        d=word.load(p.read_bytes())
        word.edit(d,0,f'Korekta {j} wariant {i}')
        write_file(p,word.saved(d))
        b=Book(x.read_bytes())
        b.set_cells({('Ceny','B2'):user_value(str(10+i+j))})
        assert b.value('Ceny','D2')==(10+i+j)*17
        b.export(x)
        deck=decks.load(a.read_bytes())
        decks.add(deck,(i+j)%10,f'Wersja {j}',[topic,'Wynik'],points=[('A',1),('B',2)])
        write_file(a,decks.dump(deck))
    assert len(Document(p).tables)==1
    assert load_workbook(x)['Pomoc'].sheet_state=='hidden'
    assert Presentation(a).slides[0].notes_slide.notes_text_frame.text=='Notatka kontrolna'
    return topic,p,x,a

def privacy(folder,i):
    mark=f'SECRET{i}TEST'
    original=folder/f'prywatny{i}.pdf';out=folder/f'kopia{i}.pdf'
    stream=BytesIO();c=canvas.Canvas(stream,pagesize=(600,800))
    c.setFont('Helvetica-Bold',26);c.drawString(55,680,mark)
    c.drawString(55,400,'PUBLIC')
    text=c.beginText(55,510);text.setTextRenderMode(3);text.textLine(mark);c.drawText(text)
    c.acroForm.textfield(name='internal',value=mark,x=60,y=570,width=180,height=23)
    c.showPage();c.save()
    w=PdfWriter(clone_from=PdfReader(BytesIO(stream.getvalue())))
    w.add_attachment('internal.txt',mark.encode())
    w.add_metadata({'/Title':mark,'/Author':mark})
    w.add_annotation(page_number=0,annotation=Text(rect=(50,650,65,667),text=mark))
    w.write(original)
    data=original.read_bytes()
    assert mark in checkpdf(original)
    assert PdfReader(original).attachments and PdfReader(original).get_fields()
    copy=pdf_extra.redacted(data,{0:[(25,550,450,750)]})
    write_file(out,copy)
    copy2=pdf_extra.redacted(out.read_bytes(),{0:[(25,550,450,750)]})
    write_file(out,copy2)
    assert not checkpdf(out) and mark not in call('pdfinfo',out)
    with pdfium.PdfDocument(copy2) as r:
        assert len(r)==1 and not r.count_attachments()
    assert mark.encode() not in copy2 and original.read_bytes()==data
    image=folder/f'ocr{i}'
    call('pdftoppm','-scale-to','1300','-singlefile','-png',out,image)
    transcript=call('tesseract',str(image)+'.png','stdout','--psm','6','-l','eng')
    assert 'PUBLIC' in transcript and 'SECRET' not in transcript,transcript
    print(i,'OK PDF twice, annotation, hidden text, form, attachment, title, poppler + PDFium + OCR',flush=True)

def compare():
    def source(lines):
        s=BytesIO();c=canvas.Canvas(s)
        for t in lines:c.drawString(50,600,t);c.showPage()
        c.save();return s.getvalue()
    with pdfium.PdfDocument(source(['First','Second','Invoice 7'])) as a,pdfium.PdfDocument(source(['Inserted','First','Second','Invoice 8'])) as b:
        pairs=aligned((a,b));print('Page alignment',pairs,flush=True)
        assert pairs==[(None,0),(0,1),(1,2),(2,3)]
        assert 'różnice' in pair((a,b),pairs[-1])[1]
        assert 'Identyczny' in pair((a,b),pairs[1])[1]

def main(root):
    os.environ.update(MAX_CONCURRENCY="2",OMP_NUM_THREADS="1",SAL_USE_VCLPLUGIN="svp")
    app=QApplication([])
    root.mkdir(exist_ok=True,parents=True)
    compare()
    with tempfile.TemporaryDirectory() as work:
        print(call('soffice','--version'),flush=True)
        examples=[make(root,i) for i in range(10)]
        output=root/'odczyt';output.mkdir(exist_ok=True)
        for k in (1,2,3):
            files=[row[k] for row in examples]
            for batch in ([[f] for f in files] if k==2 else [files]):
                print(call('soffice','-env:UserInstallation='+Path(work).as_uri(),'--headless','--convert-to','pdf','--outdir',output,*batch),flush=True)
        validate(examples,root)

def validate(examples,root):
    output=root/'odczyt'
    for i,(topic,p,x,a) in enumerate(examples):
        def converted(f):return output/f.with_suffix('.pdf').name
        content=checkpdf(converted(p))
        assert all(t in content for t in (topic,f'Korekta 2 wariant {i}',f'Naglowek {i}',f'Stopka {i}',f'Koniec {i}')),content
        assert len(PdfReader(converted(p)).pages)==2
        content=checkpdf(converted(x))
        assert str((12+i)*17) in content and topic in content,content
        content=checkpdf(converted(a))
        assert topic in content and 'Wersja 2' in content and len(PdfReader(converted(a)).pages)==3,content
        print('OK',i,topic,'DOCX XLSX PPTX',flush=True)
    for i in range(10):privacy(root,i)
    print('40/40 selected independent checks')
if __name__=='__main__':main(Path(sys.argv[1]).resolve())
