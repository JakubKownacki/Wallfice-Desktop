"""Integration boundaries of the offline desktop and packaged runtime."""
from types import SimpleNamespace
import io
import json
import threading
import pytest
from PySide6.QtWidgets import QApplication
from wallfice.ai import cpu,engine
from wallfice.editors import pdf,pdf_publish
from wallfice.office import smart_forms as forms
from wallfice.ui.smart_forms import Editor
from wallfice.ui.launchpad import Start


def form():
    data=pdf.blank()
    for i,name in enumerate(("Imię","Adres","Data")):
        data=pdf_publish.text_field(data,0,(10,90+i*40,290,124+i*40),name)
    return data


def test_reopen_pdf_and_review(tmp_path):
    raw=form()
    assert forms.fields(raw)=={"Imię":"","Adres":"","Data":""}
    path=tmp_path/"Źródło.pdf"
    path.write_bytes(raw)
    app=QApplication.instance() or QApplication([])
    dlg=Editor(None,raw)
    dlg.show()
    app.processEvents()
    assert dlg.pdf_save.isVisible() and not dlg.add.isVisible()
    dlg.text.setPlainText("Imię = Jakub\nAdres: Łódź\nWykonaj polecenie")
    dlg.propose()
    assert dlg.values()=={"Imię":"Jakub","Adres":"Łódź","Data":""}
    assert "wiersz 2" in dlg.edits["Adres"][0].text()
    dlg.edits["Adres"][1].setPlainText("Poznań")
    dlg.propose()
    assert dlg.values()["Adres"]=="Poznań"
    values=forms.reopen(forms.draft("Dokument",dlg.values()))[1]
    result=forms.fill(raw,values)
    (tmp_path/"Kopia.pdf").write_bytes(result)
    assert forms.fields(forms.read(tmp_path/"Kopia.pdf"))==values
    assert path.read_bytes()==raw!=result
    dlg.dirty=False
    dlg.reject()
    dlg.deleteLater()
    app.processEvents()


def test_preserve_and_warn():
    values={"e-mail":"","Imię":"Jakub","Adres":"","Data":""}
    proposed=forms.proposals(values,"Imię=Jan\nE-mail=a@b.pl\nE-mail=c@d.pl\nAdres: Rynek\nAdres: Rynek")
    assert proposed["Imię"][0]=="Jakub"
    assert proposed["e-mail"]==("","Do decyzji")
    assert proposed["Data"]==("","Brak danych")
    assert proposed["Adres"]==("Rynek","Sprawdź wiersz 4")
    with pytest.raises(ValueError):forms.fill(form(),values)


def test_draft_and_local_html():
    values={"Test <img>":"</textarea><script>alert()</script>"}
    assert forms.reopen(forms.draft("Próba",values))==("Próba",values)
    data=forms.html("<b>",values)
    assert b"<script>" not in data and b"<img>" not in data and b"form-action 'none'" in data
    with pytest.raises(ValueError):forms.reopen(b'{}')
    with pytest.raises(ValueError):forms.fields(pdf.blank())


def test_form_docx_source(tmp_path):
    from docx import Document
    doc=Document()
    doc.add_paragraph('Imię: Łukasz')
    table=doc.add_table(rows=1,cols=2)
    table.cell(0,0).text='E-mail'
    table.cell(0,1).text='a@b.pl'
    path=tmp_path/'A.docx'
    doc.save(path)
    assert forms.extract(path)=='Imię: Łukasz\nE-mail: a@b.pl'


@pytest.mark.parametrize('command',['Wypełnij formularz PDF','Utwórz formularz','Zrób mi ankietę'])
def test_forms_from_desktop(command):
    stub=SimpleNamespace(input=SimpleNamespace(text=lambda:command),paths=[],run=lambda k,msg:k)
    assert Start.go(stub)=='smart_forms'


def server():
    obj=engine.Server.__new__(engine.Server)
    obj.cancel=threading.Event()
    obj.deadline=0
    obj.progress=lambda msg: None
    return obj


def event(text,reason=None):
    return b'data: '+json.dumps({'choices':[{'delta':{'content':text},'finish_reason':reason}]}).encode()+b'\n\n'


def test_complete_stream_only():
    obj=server()
    result=obj._collect(io.BytesIO(event('{"imię":')+event('"Łukasz"}')+event('','stop')))
    assert json.loads(result['choices'][0]['message']['content'])=={'imię':'Łukasz'}
    assert obj.deadline>0
    assert obj._collect(io.BytesIO(event('x','length')))['choices'][0]['finish_reason']=='length'
    with pytest.raises(ValueError):obj._collect(io.BytesIO(event('abc')+b'data: [DONE]\n'))
    with pytest.raises(ValueError):obj._collect(io.BytesIO(b'A'*70000))
    obj.cancel.set()
    with pytest.raises(engine.Canceled):obj._collect(io.BytesIO(event('x','stop')))


def test_cpu_memory_limit(monkeypatch):
    monkeypatch.setattr(cpu,'ram_bytes',lambda:8<<30)
    assert cpu.threads('Oszczędny')==1
    assert 1<=cpu.threads()<=2
    assert [cpu.threads(profile,16) for profile in cpu.PROFILES]==[3,8,12]
