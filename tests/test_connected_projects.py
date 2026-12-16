"""One dataset across five real formats, and a read-only recovery exercise."""
import hashlib
from decimal import Decimal
from io import BytesIO
import json
from pathlib import Path
import tempfile
import pytest
from PySide6.QtWidgets import QApplication, QWidget
from docx import Document
from pptx import Presentation
from pypdf import PdfReader
from wallfice.office import project_pack as pack, rescue
from wallfice.ui.design.creation import route
from wallfice.ui.design.manuscript import size_for, writing_idea
from wallfice.ui.design.project import ProjectDialog, requested
from wallfice.storage.workspace import Workspace
from wallfice.sheets.workspace import Draft
from wallfice.sheets.book import Book

ROWS = [('Papier', '12', 'ark.', '4,90', 'Materiały'), ('Farby', '12', 'kpl.', '18,50', 'Materiały'),
        ('Prowadzenie zajęć', '4', 'godz.', '125', 'Robocizna')]
TITLE = 'Pracownia nad jeziorem'
PLAN = 'Rozkładamy sztalugi.\nMalujemy pejzaże.\nPrzygotowujemy wystawę.'


def test_creation_intents():
    text = 'Utwórz prezentację, kosztorys i stronę dla Pracowni nad jeziorem'
    assert route(text) == 'pack'
    assert requested(text) == {'pptx', 'html', 'xlsx'}
    assert route('Zrób projekt na pulpicie') == 'pack'
    assert route('Wygeneruj stronę i opublikuj') == 'clarify'
    assert route('Nie twórz prezentacji') is None
    assert route('Stwórz prezentację i wyślij') == 'clarify'
    assert route('Napisz kryminał w edytorze dokumentów') == 'docx'
    assert size_for('Napisz książkę o Jakubie') == (20, 2100)
    assert size_for('Napisz opowiadanie') == (3, 300)


def test_same_cost_five_reopened_files(tmp_path):
    app = QApplication.instance() or QApplication([])
    files = pack.render(TITLE, PLAN, ROWS, 'netto', pack.FORMATS, web_prices=True)
    paths = pack.save(tmp_path, TITLE, files)
    assert len(paths) == 5
    book = Book(paths['xlsx'].read_bytes())
    assert pack.same_total(book, 5, pack.items(ROWS))
    assert round(book.value('Podsumowanie', 'F5'), 2) == Decimal('780.80')
    doc = Document(paths['docx'])
    deck = Presentation(paths['pptx'])
    pdf = PdfReader(paths['pdf'])
    assert len(deck.slides) >= 4
    for text in [' '.join(p.text for p in doc.paragraphs),
                 ' '.join(s.text for slide in deck.slides for s in slide.shapes if s.has_text_frame),
                 ' '.join(page.extract_text() for page in pdf.pages),
                 paths['html'].read_text('utf8')]:
        assert '780,80' in text and 'netto' in text and 'Pracownia' in text
    # Carry edited figures forward. The earlier outputs must not change.
    assert book.set_cells({('Materiały','D5'): ('number',5)})
    rows, basis = pack.from_book(book)
    more = pack.render(TITLE, PLAN, rows, basis, {'html', 'xlsx'}, web_prices=True)
    again = pack.save(tmp_path, TITLE, more)
    assert '782,00' in again['html'].read_text('utf8')
    assert all(path.read_bytes() == files[k] for k, path in paths.items())


def test_no_hidden_prices_or_markup():
    page = pack.render('<img>', '<script>alert(1)</script>', ROWS, 'netto', ['html'])['html'].decode()
    assert '<script>' not in page and '&lt;script&gt;' in page
    assert 'Papier' not in page and '780,80' not in page and "default-src 'none'" in page
    rows = [('=1+1','1,5','kg','3,55','Materiały')]
    raw = pack.render('test', '', rows, 'netto', ['xlsx'])['xlsx']
    book = Book(raw)
    assert book.raw('Materiały', 'A5') == ('text', '=1+1')
    assert book.value('Podsumowanie','F5') == Decimal('5.33')


@pytest.mark.parametrize('bad', ['','-1','1e3','1,234','0.001','NaN','1.2.3'])
def test_reject_bad_price(bad):
    with pytest.raises(ValueError):
        pack.items([('Papier','1','kg',bad,'Materiały')])


def test_reject_mixed_amounts_and_changed_totals():
    raw = pack.spreadsheet(pack.items(ROWS),'netto')
    for tab, address, value in [('Materiały','G5','brutto'), ('Materiały','F5','EUR'),
                                ('Materiały','H5','Wybierz'), ('Podsumowanie','F5','0')]:
        book = Book(raw)
        book.sheets[tab].changes[address] = ('text', value)
        with pytest.raises(ValueError):
            pack.from_book(book)


def test_project_form(tmp_path):
    app = QApplication.instance() or QApplication([])
    w = QWidget()
    w.store = Workspace(tmp_path/'home')
    w.project = w.store.new_project('Studio')
    try:
        form = ProjectDialog(w, w, 'Przygotuj kosztorys i stronę dla Kawiarni')
        assert form.name.text() == 'Kawiarni'
        assert form.costs.isChecked() and not form.prices.isChecked()
        form.folder = tmp_path
        form.plan.setPlainText(PLAN)
        form.table.setRowCount(0)
        for values in ROWS:
            form.add(values)
        assert '780,80' in form.total.text()
        form.separate.setChecked(False)
        form.generate()
        assert set(form.paths) == {'xlsx','html'}
        assert 'Papier' not in form.paths['html'].read_text('utf8')
        draft = Draft.create(w.store,w.project,'Test',form.paths['xlsx'].read_bytes())
        sheet = type('Sheet',(),dict(book=draft.book,draft=draft))()
        linked = ProjectDialog(w,w,sheet=sheet)
        assert '780,80' in linked.total.text()
        imported = ProjectDialog(w,w,'Utwórz prezentację z kosztorysu')
        assert imported.outputs['pptx'].isChecked() and not imported.outputs['xlsx'].isChecked()
        imported.use_sheet(draft.id)
        assert not imported.separate.isChecked() and not imported.prices.isChecked()
        assert '780,80' in imported.total.text()
        imported.close()
        w.project = w.store.new_project('Obcy')
        other = ProjectDialog(w,w)
        with pytest.raises(ValueError):
            other.use_sheet(draft.id)
        other.close()
        with pytest.raises(ValueError):
            linked.generate()
        linked.close()
    finally:
        w.close()
        w.store.db.close()


def test_recovery_truncated_and_false_wave(tmp_path):
    from PIL import Image
    image = tmp_path/'disk.img'
    image.write_bytes(b'123EXFAT   ')
    assert rescue.scan(image) == []
    raw = BytesIO()
    Image.new('RGB',(42,77),'teal').save(raw,'PNG')
    part = b'WAVE' + bytes(128) + raw.getvalue()
    image.write_bytes(b'RIFF'+len(part).to_bytes(4,'little')+part)
    wave, png = rescue.scan(image)
    assert rescue.fragment(wave) and png.ext == 'png' and not rescue.fragment(png)
    assert image.read_bytes()[png.at:png.at+png.length] == raw.getvalue()
    with pytest.raises(ValueError):
        rescue.export(image,rescue.fingerprint(image),[png],tmp_path)


def test_recovery_real_separate_filesystem(tmp_path):
    memory = Path('/dev/shm')
    if not memory.is_dir() or memory.stat().st_dev == tmp_path.stat().st_dev:
        pytest.skip('Requires a second writable local filesystem')
    app = QApplication.instance() or QApplication([])
    files = pack.render(TITLE, PLAN, ROWS, 'netto', {'docx','pptx','xlsx','pdf'})
    disk = tmp_path/'image.img'
    initial = bytes(1024) + bytes(777).join(files.values()) + bytes(1024)
    disk.write_bytes(initial)
    hits = rescue.scan(disk)
    assert {hit.ext for hit in hits} == set(files)
    stamp = rescue.fingerprint(disk)
    with tempfile.TemporaryDirectory(dir=memory) as folder:
        result = rescue.export(disk, stamp, hits, folder)
        entries = [json.loads(line) for line in (result/'Wyniki.jsonl').read_text('utf8').splitlines()]
        assert len(entries) == len(files)
        for entry in entries:
            path = result/entry['kopia']
            raw = files[path.suffix[1:]]
            assert path.read_bytes() == raw
            assert hashlib.sha256(raw).hexdigest() == entry['sha256']
        with pytest.raises(ValueError):
            rescue.export(disk, stamp, [rescue.Hit(0, 3, '../bad', 'Niepełny')], folder)
        assert disk.read_bytes() == initial
        disk.write_bytes(initial + b'!')
        with pytest.raises(ValueError):
            rescue.export(disk, stamp, hits, folder)

def test_destination_is_not_a_story_element():
    command = 'Napisz mi książkę kryminalną o Janie, który szuka rodziny, w edytorze dokumentów.'
    assert writing_idea(command) == 'Napisz mi książkę kryminalną o Janie, który szuka rodziny'
    assert writing_idea('Napisz w DOCX powieść o górach') == 'Napisz powieść o górach'
    assert writing_idea('Napisz powieść i otwórz ją w edytorze PDF') == 'Napisz powieść'
    for text in ['Napisz książkę „W edytorze dokumentów”', 'Napisz o zmianach w dokumencie podczas pracy']:
        assert writing_idea(text) == text
    assert size_for('Napisz nowelę. 4 rozdziały po 320 słów') == (4, 320)
    assert route('Utwórz kosztorys i PDF dla biblioteki') == 'pack'
    assert requested('Utwórz kosztorys i PDF dla biblioteki') == {'pdf','xlsx'}
    assert route('Napisz książkę i utwórz kosztorys w PDF') == 'clarify'


def test_review_only_literary_text_before_generation():
    from PySide6.QtCore import QTimer
    from wallfice.ui.design.manuscript import ask
    app = QApplication.instance() or QApplication([])
    parent = QWidget()
    QTimer.singleShot(50, lambda: app.activeModalWidget().accept())
    idea,n,goal,target,preview = ask(parent, 'Napisz kryminał o malarzu w edytorze dokumentów.', 'docx')
    assert (idea,n,goal,target,preview) == ('Napisz kryminał o malarzu',20,2100,'docx',False)
    parent.close()


def test_read_only_previews_and_editable_estimate_agree():
    from openpyxl import load_workbook
    raw = pack.spreadsheet(pack.items(ROWS), 'netto')
    view = load_workbook(BytesIO(raw), data_only=True)
    edit = load_workbook(BytesIO(raw), data_only=False)
    try:
        assert view['Podsumowanie']['F5'].value == 780.80
        assert view['Materiały']['E5'].value == 58.80
        assert view['Robocizna']['E5'].value == 500
        assert edit['Podsumowanie']['F5'].value == '=SUM(C5:E5)'
        assert edit['Materiały']['E5'].data_type == 'f'
    finally:
        view.close()
        edit.close()


def test_each_nonempty_selection_and_web_consent(tmp_path):
    from itertools import combinations
    from openpyxl import load_workbook
    app = QApplication.instance() or QApplication([])
    choices = count = 0
    for n in range(1, len(pack.FORMATS)+1):
        for selected in combinations(pack.FORMATS, n):
            for show in ([False, True] if 'html' in selected else [False]):
                files = pack.render(TITLE, PLAN, ROWS, 'netto', selected, web_prices=show)
                paths = pack.save(tmp_path, TITLE, files)
                assert set(paths) == set(selected)
                choices += 1
                for kind, path in paths.items():
                    count += 1
                    if kind == 'xlsx':
                        book = load_workbook(path, data_only=True)
                        try:
                            assert book['Podsumowanie']['F5'].value == 780.80
                        finally:
                            book.close()
                        continue
                    if kind == 'html':
                        text = path.read_text('utf8')
                        if not show:
                            assert TITLE in text and 'Papier' not in text and '780,80' not in text
                            continue
                    elif kind == 'pdf':
                        text = ' '.join(p.extract_text() for p in PdfReader(path).pages)
                    elif kind == 'pptx':
                        text = ' '.join(s.text for slide in Presentation(path).slides
                                        for s in slide.shapes if s.has_text_frame)
                    else:
                        assert kind == 'docx'
                        text = ' '.join(p.text for p in Document(path).paragraphs)
                    assert TITLE in ' '.join(text.split())
                    assert '780,80' in text and 'netto' in text
    assert (choices, count) == (47, 128)
    assert len(list(tmp_path.iterdir())) == choices


def test_only_truncation_retries_and_never_saves_a_partial_chapter():
    from unittest.mock import Mock
    from wallfice.office import books
    from wallfice.ai.engine import OutputLimit, Canceled
    book = books.new('Kryminał nad jeziorem', n=3)
    book['chapters'][0]['body'] = 'Zapisany tekst autora.'
    for error, calls in ((OutputLimit, 2), (Canceled, 1), (ValueError, 1)):
        server = Mock()
        server.ask.side_effect = error('Stop')
        with pytest.raises(error):
            books.generate(book, 0, server, lambda _: None)
        assert server.ask.call_count == calls
        assert book['chapters'][0]['body'] == 'Zapisany tekst autora.'
        assert not book['chapters'][0]['versions']


def test_retry_keeps_chapter_context_and_validates_paragraphs():
    from unittest.mock import Mock
    from wallfice.office import books
    from wallfice.ai.engine import OutputLimit
    server = Mock()
    server.ask.side_effect = [OutputLimit(), dict(poczatek='A', zwrot='B', koniec='C', fakty='D')]
    data = dict(numer=1, liczba=3, cel_slow=160, kanon='Port', kartoteka='materiały')
    reply = books.write_scene(server, 'Pisz', data, 800, lambda _: None)
    assert reply['tekst'].splitlines()[::2] == ['A', 'B', 'C']
    assert server.ask.call_args.args[1]['kanon'] == 'Port' and 'kartoteka' in data
    server.ask.side_effect = [OutputLimit(), dict(poczatek='A', zwrot='A', koniec='C', fakty='D')]
    with pytest.raises(ValueError, match='akapit'):
        books.write_scene(server, 'Pisz', data, 800, lambda _: None)
