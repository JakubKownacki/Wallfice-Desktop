import os
from pathlib import Path
from unittest.mock import patch
import pytest
from wallfice.editors.files import write_file
from wallfice.office.quick import write_new
from wallfice.office.google_mail import client_params
from scripts.windows.vendor_filter import include_member

def test_filter():
    assert not include_member('numpy/conftest.py')
    assert not include_member('numpy/core/tests/test_math.py')
    assert include_member('numpy/core/multiarray.py')
    assert include_member('numpy/testing/__init__.py')
    assert include_member('numpy-2.3.5.dist-info/licenses/LICENSE.txt')

@pytest.mark.parametrize('func',[write_file,write_new])
@pytest.mark.parametrize('failure',['fsync','commit','digest'])
def test_disk_failure(tmp_path,func,failure):
    target=tmp_path/'raport.txt'
    if func is write_file:target.write_bytes(b'old')
    op='replace' if func is write_file else ('rename' if os.name=='nt' else 'link')
    key={'fsync':'os.fsync','commit':'os.'+op,'digest':'hashlib.file_digest'}[failure]
    with patch(key,side_effect=OSError('synthetic IO error')),pytest.raises(OSError):
        func(target,b'new')
    assert [p.read_bytes() for p in tmp_path.iterdir()]==([b'old'] if func is write_file else [])

def test_no_overwrite(tmp_path):
    p=tmp_path/'Źródło.bin';p.write_bytes(b'old')
    q=tmp_path/'kopia.bin'
    write_new(q,p)
    with pytest.raises(FileExistsError):write_new(q,b'different')
    assert q.read_bytes()==p.read_bytes()==b'old'

@pytest.mark.parametrize('cfg',[None,{'installed':[]},{'web':{}},{'installed':{'client_id':'abc.apps.googleusercontent.com','client_secret':[]}},
                                 {'installed':{'client_id':'abc/test.apps.googleusercontent.com'}}])
def test_bad_credentials(cfg):
    with pytest.raises(ValueError):client_params(cfg)

def test_polish_copy_preserves_source_terms():
    from wallfice.office.slide_notes import language_ok
    assert not language_ok('Jak działa łančuch?', 'Rower', '')
    assert language_ok('Dziś w café.', 'Kawiarnia', 'Nasze café')
    assert language_ok('Brno i Český Krumlov', 'Wycieczki', '')
    assert language_ok('Łańcuch napędza koło.', 'Rower', '')

def test_reject_empty_pdf_output(tmp_path):
    from docx import Document
    from openpyxl import Workbook
    from wallfice.office.word_exchange import prepare_letters
    from wallfice.editors.pdf import blank
    d=Document();d.add_paragraph('Adres {{Imię}}');d.save(tmp_path/'a.docx')
    w=Workbook();w.active.append(['Imię']);w.active.append(['Adam']);w.save(tmp_path/'a.xlsx')
    p=prepare_letters(tmp_path/'a.docx',tmp_path/'a.xlsx',w.active.title)
    with patch('wallfice.ui.word_paper.pdf_bytes',return_value=blank()),pytest.raises(ValueError,match='Brak czytelnej'):
        p.archive(pdf=True)
