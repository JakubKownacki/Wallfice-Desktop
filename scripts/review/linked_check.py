"""Reopen edited sources, refuse a stale refresh and verify public deliverables."""
from pathlib import Path
from tempfile import TemporaryDirectory
import zipfile,io,sys,shutil
from docx import Document
from pptx import Presentation
from pypdf import PdfReader
from PySide6.QtWidgets import QApplication
from wallfice.office import business_kit as b,walkthrough,continuity
from wallfice.sheets.book import Book,user_value


def check(project):
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/'firma'
        shutil.copytree(project,target)
        private="WEWNETRZNY-82093"
        plan=target/'Biznesplan.docx'
        document=Document(plan)
        document.paragraphs[1].text=private
        document.save(plan)
        old=b.linked_inputs(target)
        cost=target/'Kosztorys.xlsx'
        book=Book(cost.read_bytes())
        book.set_cells({('Materiały','B5'):user_value('3')})
        out=target/'zaktualizowany.xlsx'
        book.export(out)
        out.replace(cost)
        try:b.refresh_copy(target,old)
        except ValueError as ex:print('Zatrzymano zapis po konflikcie',ex)
        else:raise AssertionError('stale copy')
        update=b.linked_inputs(target)
        print('Zmienione wartości',old[4],update[4])
        assert '6241' in ''.join(update[4].split()) and private in update[1]
        new=b.refresh_copy(target,update)
        assert not b.changed(new["docx"].parent)
        texts=[' '.join(p.text for p in Document(new['docx']).paragraphs),
               ' '.join(s.text for slide in Presentation(new['pptx']).slides for s in slide.shapes if s.has_text_frame),
               ' '.join(p.extract_text() for p in PdfReader(new['pdf']).pages)]
        for t in texts:
            assert private in t and '6241' in ''.join(t.split()),t[:150]
        assert private not in str(Document(project/'Biznesplan.docx').paragraphs[1].text)
        print('DOCX, PDF i PPTX zawierają zaktualizowaną kwotę i ręczny wpis. Pierwotny projekt bez zmian.')
        for web in (True,False):
            raw=b.recipient_pack('Dąb i Len','Meble dębowe na zamówienie.\nUzgodnimy termin pomiaru.',web)
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                assert not z.testzip()
                assert set(z.namelist())==({'Logo.svg','index.html'} if web else {'Oferta.pdf','Oferta.docx','Prezentacja.pptx','Logo.png'})
                for name in z.namelist():
                    value=z.read(name)
                    if name.endswith(('.docx','.pptx')):
                        with zipfile.ZipFile(io.BytesIO(value)) as nested:
                            value=b'\n'.join(nested.read(n) for n in nested.namelist() if n.endswith('xml'))
                    if name.endswith('.pdf'):
                        value='\n'.join(p.extract_text() for p in PdfReader(io.BytesIO(value)).pages).encode()
                    assert private.encode() not in value and b'Prognoza.xlsx' not in value
                print('Rozdzielona paczka',z.namelist())


def guide(video,folder):
    steps=walkthrough.detect(video,lambda:False,lambda msg:None,limit=4)
    for i,step in enumerate(steps):step.text=f'Opis zredagowany ręcznie do kadru {i+1}'
    out=walkthrough.publish(steps,folder)
    assert len(steps)==len(PdfReader(out/'Instrukcja.pdf').pages)==len(Presentation(next(out.glob('*.pptx'))).slides)
    print('Kroki nagrania',len(steps),'PDF i PPTX otwarte', [s.time for s in steps])


if __name__=='__main__':
    app=QApplication([])
    folder=Path(sys.argv[1])
    guide(Path('examples/Napisy/polski.mp4'),folder)
    check(folder/'Projekt Dąb i Len')
