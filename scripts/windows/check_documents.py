"""Regression with the installed client, independent of source dependencies."""
from pathlib import Path
import tempfile,sys,os
from io import BytesIO
from zipfile import ZipFile
from hashlib import sha256

def test(work):
    from docx import Document
    from openpyxl import Workbook
    from pypdf import PdfReader
    from wallfice.office.word_exchange import prepare_letters,compare_parts,report
    from wallfice.office.quick import write_new
    from wallfice.editors.files import write_file
    from PySide6.QtWidgets import QApplication
    app=QApplication.instance() or QApplication([])
    from PySide6.QtGui import QFont
    from wallfice.ui.design.icons import family
    app.setStyle('Fusion')
    app.setFont(QFont('Segoe UI',10))
    print('Document test',app.platformName(),family(),flush=True)
    doc=Document()
    doc.sections[0].header.paragraphs[0].text='Do {{Nazwa}}'
    doc.add_paragraph('Kod {{Kod}}')
    doc.add_table(1,1).cell(0,0).text='Dla {{Nazwa}}'
    doc.add_section().footer.paragraphs[0].text='Firma {{Nazwa}}'
    paths=work/'Pismo.docx',work/'Lista.xlsx'
    doc.save(paths[0])
    x=Workbook()
    for sheet,name in [(x.active,'Pierwsza'),(x.create_sheet(),'Druga')]:
        sheet.title=name
        sheet.append(['Nazwa','Kod']);sheet.append([name,'00123'])
    x.active=1;x.save(paths[1])
    before=[sha256(p.read_bytes()).digest() for p in paths]
    plan=prepare_letters(*paths,'Pierwsza')
    out=work/'próba.zip'
    write_new(out,plan.archive(pdf=True))
    with ZipFile(out) as z:
        result=Document(BytesIO(z.read('Pismo-001.docx')))
        assert result.sections[0].header.paragraphs[0].text=='Do Pierwsza'
        assert result.sections[1].footer.paragraphs[0].text=='Firma Pierwsza'
        assert result.tables[0].cell(0,0).text=='Dla Pierwsza'
        pdf=PdfReader(BytesIO(z.read('Pismo-001.pdf')))
        check=' '.join(' '.join(p.extract_text().split()) for p in pdf.pages)
        assert 'Pierwsza' in check and 'Druga' not in check and '00123' in check,check
    assert before==[sha256(p.read_bytes()).digest() for p in paths]
    for part in ('header','footer','even_page_header','even_page_footer','first_page_header','first_page_footer'):
        docs=[]
        for n in (7,21):
            d=Document();d.add_paragraph('Ten sam tekst')
            getattr(d.sections[0],part).paragraphs[0].text=f'{n} dni'
            docs.append(work/f'{part}-{n}.docx')
            d.save(docs[-1])
        changes=compare_parts(docs)
        assert changes
        dest=work/'wynik.docx'
        write_file(dest,report(docs,changes))
        with ZipFile(dest) as z:
            xml=z.read('word/document.xml')
            assert b'7 dni' in xml and b'21 dni' in xml
    print('OK first sheet, template, reopened ZIP/DOCX/PDF and 6 section comparisons')

if __name__=='__main__':
    if not __debug__:raise ValueError('Run without -O')
    with tempfile.TemporaryDirectory(prefix='Łódź 01 ') as folder:
        os.environ['WALLFICE_HOME']=folder
        os.environ['QT_QPA_PLATFORM']='windows' if os.name=='nt' else 'offscreen'
        test(Path(folder))
