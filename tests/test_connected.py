"""Cross-tool contracts. These tests do not install or mock language model weights."""
import hashlib
import io
import json
import shutil
import zipfile
import wave
import av
import pytest
from PySide6.QtWidgets import QApplication
from wallfice.office import business_kit, project_pack, media_tracks, lingua, vault, memory, catalog, sync, books
from wallfice.storage.workspace import Workspace
from wallfice.ui.design.creation import route
from scripts.windows import offline_verify

APP = QApplication.instance() or QApplication([])


def test_sealed_copy_without_plaintext_metadata(tmp_path):
    original = tmp_path / "Wynagrodzenie.txt"
    data = b"tylko dla wlasciciela"*20
    original.write_bytes(data)
    password = "test-dluga-fraza"
    safe = vault.transform(original,tmp_path/"Sejf.wfv",password)
    sealed = safe.read_bytes()
    assert data not in sealed and original.name.encode() not in sealed and original.read_bytes()==data
    assert sealed!=vault.seal(data,password)
    with pytest.raises(ValueError):
        vault.transform(safe,tmp_path/"wynik",password+"?",True)
    assert not (tmp_path/"wynik").exists()
    with pytest.raises(ValueError):
        vault.unseal(sealed[:-1]+bytes([sealed[-1]^1]),password)
    with pytest.raises(ValueError):
        vault.transform(safe,original,password,True)
    assert vault.transform(safe,tmp_path/"wynik",password,True).read_bytes()==data
    assert original.read_bytes()==data


def test_project_workflow(tmp_path):
    name = "Dąb i Len"
    plan = "Projekt mebli\nProjekt i montaż"
    entries=[("Biurko","2,5","szt.","14,99","Materiały")]
    raw=project_pack.render(name,plan,entries,"netto",project_pack.FORMATS)
    assert "37,48" not in raw["html"].decode()
    data=business_kit.extend(raw,name,plan,entries,"netto")
    paths=project_pack.save(tmp_path,name,data,business=True)
    assert len(paths)==12
    assert "Logo.svg" in paths["html"].read_text("utf8")
    assert not business_kit.changed(paths["zip"].parent)
    with zipfile.ZipFile(paths["zip"]) as z:
        assert len(z.namelist())==11 and z.testzip() is None
        assert z.read("index.html")==data["html"]
    paths["xlsx"].write_bytes(b"external edit")
    assert business_kit.changed(paths["zip"].parent)==["Kosztorys.xlsx"]
    assert project_pack.save(tmp_path,name,data,business=True)["zip"]!=paths["zip"]
    assert route("Stwórz kompletny projekt firmy sprzedającej meble. Przygotuj logo i prezentację.")=="pack"


def test_media_validation(tmp_path):
    assert lingua.intent("Daj mi napisy po polsku do tego nagrania")
    assert not lingua.intent("Nie rób napisów")
    assert not lingua.intent("Napisz mi książkę")
    assert lingua.targets("po polsku, angielsku i hiszpańsku")==["pl","en","es"]
    assert lingua.targets("FR, de, uk")==["de","fr","uk"]
    rows = [dict(a=0,b=1100,es="Buenos días."),dict(a=1100,b=2480,es="El avión.")]
    assert not media_tracks.validate(rows,["es"],2480)
    for ext in ("srt","vtt","ass","ssa"):
        text=media_tracks.subfile(rows,"es",ext)
        with av.open(io.BytesIO(text.encode()),format={"ssa":"ass"}.get(ext,ext if ext!="vtt" else "webvtt")) as z:
            packets=[x for x in z.demux() if x.size]
            assert [round(1000*p.pts*float(p.time_base)) for p in packets]==[0,1100]
            assert "Buenos días." in bytes(packets[0]).decode()
    rows[1]["a"]-=1
    with pytest.raises(ValueError):
        media_tracks.validate(rows,["es"],2480)


def test_closed_offline(tmp_path):
    root=tmp_path/"program"
    (root/"speech").mkdir(parents=True)
    exe=tmp_path/"dowolna-nazwa.exe"
    pack="Wallfice-Mowa.001"
    content=b"model-test"
    (root/"full-install.json").write_text(json.dumps({pack:[len(content),hashlib.sha256(content).hexdigest(),"test"]}))
    with pytest.raises(ValueError):
        offline_verify.install_speech(root,exe)
    with pytest.raises(ValueError):
        offline_verify.install_model(root,exe)
    (tmp_path/pack).write_bytes(content[::-1])
    if shutil.disk_usage(root).free >= offline_verify.SIZE+len(content)+(128<<20):
        with pytest.raises(ValueError,match="SHA-256"):
            offline_verify.install_speech(root,exe)
        (root/"speech"/pack).unlink()
        (tmp_path/pack).write_bytes(content)
        offline_verify.install_speech(root,exe)
        assert (root/"speech"/pack).read_bytes()==content


def test_query_scoped_to_project(tmp_path):
    db=Workspace(tmp_path/"profile")
    try:
        project=db.new_project("Biuro")
        other=db.new_project("Oddzielny")
        folder=tmp_path/"Dane"
        folder.mkdir()
        (folder/"Projekt.txt").write_text("Kontrakt. Wynagrodzenie 2 500 PLN. Termin do końca miesiąca.",encoding="utf-8")
        (folder/"Obcy.txt").write_text("Umowa. Kwota 2 501 PLN.",encoding="utf-8")
        sub=catalog.subscribe(db.db,project,"folder",str(folder))
        source=db.db.execute("SELECT * FROM office_inputs WHERE id=?",(sub,)).fetchone()
        sync.folders(db,source,lambda:False,lambda msg:None,35)
        question="Znajdź umowę, w której była mowa o płatności 2500 zł."
        hits=memory.search(db.db,project,question)
        assert [x.name for x in hits]==["Projekt.txt"]
        assert not memory.search(db.db,other,question)
        assert not memory.payment_expression(question+" firma ABC")
    finally:
        db.db.close()


def test_dashboard_request(tmp_path,monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from wallfice.__main__ import open_workspace, Window
    from wallfice.ui import dom
    from wallfice.ui.design.dashboard import suggest
    from wallfice.ui.design.media import Media
    monkeypatch.setenv("WALLFICE_HOME",str(tmp_path))
    store=open_workspace(tmp_path/"profile")
    w=Window(store,dashboard=True,tabbed=True,project=store.new_project("Napisy"))
    w.office.timer.stop()
    h=dom.install(w,True)
    w.show()
    try:
        path = tmp_path/"próba.wav"
        with wave.open(str(path),"wb") as track:
            track.setparams((1,2,16000,0,"NONE",""))
            track.writeframes(bytes(32000))
        h.start.assign([path])
        text="Weź ten filmik i daj mi napisy po polsku, angielsku i hiszpańsku"
        h.search.setText(text)
        h.debounce.stop()
        suggest(h)
        assert "Napisy" in h.matches.item(0).text()
        actual=[]
        def inspect(d):
            actual.append((d.path,[k for k,c in d.choices.items() if c.isChecked()]))
        monkeypatch.setattr(Media,"exec",inspect)
        h.matches.setCurrentRow(0)
        QTest.keyClick(h.search,Qt.Key_Return)
        APP.processEvents()
        assert actual==[(path,["pl","en","es"])]
    finally:
        w.hide()
        store.db.close()


def test_presets_are_all_catalog_tools():
    from wallfice.ui.design.dashboard import PRESETS
    from wallfice.ui.launchpad import ALL
    for keys in PRESETS.values():
        assert len(set(keys))==len(keys)==4
        assert set(keys)<=ALL.keys()


def test_writer_reused_opening_requires_correction():
    sentence="Nad jeziorem unosiła się szara mgła i było słychać kroki na mokrym pomoście."
    book=dict(title='Mgła',words=2100,chapters=[dict(name='Świt',body=sentence,memo='Świt')])
    assert not books.check(book)
    assert 'Krótszy' in str(books.check(book, generated=True))
    book['chapters'].append(dict(name='Wieczór',body=sentence,memo='Wieczór',generated_goal=2100))
    assert 'Powtórzenie' in str(books.check(book))
    assert 'Krótszy' in str(books.check(book))


def test_review_resume_never_takes_a_source_from_json(tmp_path):
    f=tmp_path/'film.mp4'
    f.write_bytes(b"identity A")
    data=dict(sha256=hashlib.sha256(f.read_bytes()).hexdigest(),language='pl',tracks=['pl'],
              rows=[dict(a=0,b=1200,pl='Tekst.',action='ignored')],path='ignored')
    config=tmp_path/'korekta.json'
    config.write_text(json.dumps(data))
    assert media_tracks.resume(config,f,2)==('pl',[dict(a=0,b=1200,pl='Tekst.')],['pl'])
    f.write_bytes(b"identity B")
    with pytest.raises(ValueError):
        media_tracks.resume(config,f,2)
