"""Isolation regression cases for the 3.0 Word / Excel boundary."""
from io import BytesIO
from pathlib import Path
from threading import Event
from zipfile import ZipFile
from docx import Document
from docx.shared import Inches
from openpyxl import Workbook
from pypdf import PdfReader
from PySide6.QtWidgets import QApplication
import pytest
from wallfice.office import paperwork as pw
from wallfice.ui.tool_commands import transform

app=QApplication.instance() or QApplication([])

def workbook(folder):
    book=Workbook(); a=book.active; a.title="Pierwsza"
    b=book.create_sheet("Druga")
    for sheet,value in ((a,"Firma A"),(b,"Firma B")):
        sheet.append(["Nazwa","Kod"]);sheet.append([value,12]);sheet["B2"].number_format="00000"
    book.active=1
    book.save(folder/'b.xlsx')
    return book

def template(folder):
    d=Document()
    head=d.sections[0].header
    head.paragraphs[0].text='List • {{Nazwa}}'
    h=head.add_table(1,1,Inches(4));h.cell(0,0).text='Kod {{Kod}}'
    p=d.add_paragraph('Do ');p.add_run('{{Na').bold=True;p.add_run('zwa}}')
    d.add_table(1,1).cell(0,0).text='Kwota {{Kod}}'
    d.add_section().footer.paragraphs[0].text='Dla {{Nazwa}}'
    d.add_paragraph('Odbiorca {{Nazwa}}',style='List Number')
    d.save(folder/'a.docx')
    workbook(folder)
    return folder/'a.docx',folder/'b.xlsx'

def test_no_active_sheet_default(tmp_path):
    doc,sheet=template(tmp_path)
    with pytest.raises(ValueError,match='arkusz'):
        pw.letters('Do {{Nazwa}}',sheet)

@pytest.mark.parametrize('kind',['header','first_page_header','even_page_header','footer','first_page_footer','even_page_footer'])
def test_margin_diff(kind,tmp_path):
    paths=[]
    for days in [7,21]:
        d=Document();d.add_paragraph('Identyczny tekst');d.add_table(1,1).cell(0,0).text='100'
        getattr(d.sections[0],kind).add_table(1,1,Inches(3)).cell(0,0).text=f'Termin {days} dni'
        d.add_section()
        p=tmp_path/f'{days}.docx'; d.save(p);paths.append(p)
    _,files=transform('versions_doc','',paths,Event(),lambda *_:None)
    text=' '.join(x.text for x in Document(BytesIO(files['docx'])).paragraphs).lower()
    for word in ('termin 7 dni','termin 21 dni','sekcja 1','sekcja 2','nagłówek' if 'header' in kind else 'stopka','przypis','komentarz','obraz'):
        assert word in text

def test_structure(tmp_path):
    doc,sheet=template(tmp_path)
    old=doc.read_bytes()
    for key,other in [('Pierwsza','B'),('Druga','A')]:
        plan=pw.prepare_letters(doc,sheet,key)
        assert plan.sheet==key and plan.fields==('Nazwa','Kod')
        assert len(plan.rows)==1 and '00012' in plan.preview(0)
        with ZipFile(BytesIO(plan.archive())) as z:
            assert not z.testzip() and len(z.namelist())==1
            d=Document(BytesIO(z.read('Pismo-001.docx')))
            assert len(d.sections)==2 and len(d.tables)==1 and d.paragraphs[0].runs[1].bold
            assert d.sections[1].header.tables[0].cell(0,0).text=='Kod 00012'
            name='Firma '+('A' if other=='B' else 'B')
            assert d.paragraphs[0].text=='Do '+name
            assert d.sections[1].footer.paragraphs[0].text=='Dla '+name
            assert d.sections[0].header.paragraphs[0].text=='List • '+name
            assert d.paragraphs[-1].style.name=='List Number'
            assert 'Firma '+other not in plan.preview(0)
        with ZipFile(BytesIO(plan.archive(pdf=True))) as z:
            pdf=PdfReader(BytesIO(z.read('Pismo-001.pdf')))
            assert len(pdf.pages)>=2
            assert name in ' '.join(' '.join(p.extract_text().split()) for p in pdf.pages)
    assert doc.read_bytes()==old
    doc.write_bytes(old+b' ')
    with pytest.raises(ValueError,match='zmian'):plan.archive()

@pytest.mark.parametrize('problem',['blank','duplicate','empty','formula','repeat','limit','hidden'])
def test_rejected(tmp_path,problem):
    doc,sheet=template(tmp_path)
    book=workbook(tmp_path);target=book.active
    if problem=='hidden':target.sheet_state='hidden'
    if problem=='blank':target['A1']=None
    if problem=='duplicate':target['C1']='Kod'
    if problem=='empty':target['B2']=None
    if problem=='formula':target['A2']='=A1'
    if problem=='repeat':target.append(['Firma B','00012'])
    if problem=='limit':
        for i in range(200):target.append([str(i),'001'])
    book.save(sheet)
    with pytest.raises(ValueError):pw.prepare_letters(doc,sheet,'Druga')
