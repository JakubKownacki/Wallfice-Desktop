"""Operations behind the new controls. No microphone, user data or external services."""
from pathlib import Path
import tempfile
import struct
import zipfile
import sqlite3
import json
import threading
import os

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication,QLineEdit,QListWidget,QPushButton
from PySide6.QtTest import QTest
import pytest
from docx import Document
from pptx import Presentation
from openpyxl import Workbook,load_workbook
from wallfice.office import salvage, rescue, fala, books, sites_local as sites, site_layouts, webcraft
from wallfice.ui.design.guides import GUIDES
from wallfice.ui.launchpad import ALL, tool_matches
from wallfice.ai.cpu import threads, Pace
from test_workbench3 import profile
from test_rc10 import fixture


def recycle(folder,version=2,name=r'C:\Dane\Książki\Ślad.txt',content=b'tresc'):
    raw=(name+chr(0)).encode("utf-16le")
    end=struct.pack("<I",len(raw)//2)+raw if version==2 else raw.ljust(520,b'\0')
    meta=folder/'$I8XX99.txt'
    meta.write_bytes(struct.pack("<QQQ",version,len(content),134100000000000000)+end)
    f=folder/'$R8XX99.txt'
    f.write_bytes(content)
    return meta,f


@pytest.mark.parametrize('version',[1,2])
def test_bin_filter_restore(tmp_path,version):
    meta,file=recycle(tmp_path,version)
    entries=salvage.scan_bin(tmp_path)
    assert len(entries)==1 and entries[0].title()=='Ślad.txt'
    assert 'Książki' in entries[0].details()
    with pytest.raises(ValueError,match='inny dysk'):
        salvage.restore_bin(entries,tmp_path)
    if Path('/dev/shm').is_dir() and os.stat('/dev/shm').st_dev!=tmp_path.stat().st_dev:
        with tempfile.TemporaryDirectory(dir='/dev/shm') as dest:
            result=salvage.restore_bin(entries,dest)
            assert (result/'0001-Ślad.txt').read_bytes()==file.read_bytes()==b'tresc'
            assert json.loads((result/'Wyniki.jsonl').read_text('utf8'))['oryginal']==str(entries[0].original)
            file.write_bytes(b'changed')
            with pytest.raises(ValueError, match='zmienił'):
                salvage.restore_bin(entries,dest)
    meta.unlink()
    assert not salvage.scan_bin(tmp_path)


@pytest.mark.parametrize("name",[r"C:\..\evil.txt",r"D:\A\ads.txt:exec",r"\\host\share\secret.txt","folder/plik"])
def test_ignore_untrusted_paths(tmp_path,name):
    recycle(tmp_path,name=name)
    assert not salvage.scan_bin(tmp_path)


def test_bin_symbolic_link(tmp_path):
    meta,file=recycle(tmp_path)
    file.rename(tmp_path/'other')
    try:file.symlink_to(tmp_path/'other')
    except OSError:pytest.skip("No symlink privilege")
    assert not salvage.scan_bin(tmp_path)


@pytest.mark.parametrize("kind",["FAT32","exFAT"])
def test_directory_recovery(tmp_path,kind):
    raw,data=fixture(kind)
    root=4096
    raw[root+512:root+1024]=raw[root:root+512]
    raw[root:root+512]=bytes(512)
    if kind=='FAT32':
        raw[root:root+11]=b'PROJEKTY   '
        raw[root+11]=16
        raw[root+26]=3
    else:
        raw[root:root+2]=bytes([133,2])
        raw[root+4]=16
        raw[root+32]=192
        raw[root+35]=8
        raw[root+52]=3
        raw[root+64]=193
        raw[root+66:root+82]='PROJEKTY'.encode('utf-16le')
    f=tmp_path/'kopia.img'
    f.write_bytes(raw)
    hits=rescue.scan(f)
    assert len(hits)==1 and hits[0].folder=='/PROJEKTY/'
    assert hits[0].length==len(data)
    assert f.read_bytes()==raw


def remove_directory(file):
    with zipfile.ZipFile(file) as z:
        start=z.start_dir
    truncated=file.read_bytes()[:start]
    file.write_bytes(truncated)
    return truncated


@pytest.mark.parametrize("kind",["xlsx","docx","pptx","zip"])
def test_rebuild_and_reopen(tmp_path,kind):
    file=tmp_path/("dane."+kind)
    if kind=="docx":
        o=Document()
        o.add_paragraph("Ślad")
        o.save(file)
    elif kind=="xlsx":
        o=Workbook()
        o.active["A1"]="=1+2"
        o.save(file)
    elif kind=="pptx":
        o=Presentation()
        slide=o.slides.add_slide(o.slide_layouts[0])
        slide.shapes.title.text="Ślad"
        o.save(file)
    else:
        with zipfile.ZipFile(file,'w') as z:z.writestr('folder/test.txt','ABC')
    original=remove_directory(file)
    repaired=salvage.repair(file,tmp_path)/('Odbudowany.'+kind)
    assert file.read_bytes()==original and repaired!=file
    if kind=='xlsx':assert load_workbook(repaired).active["A1"].value=="=1+2"
    if kind=='docx':assert Document(repaired).paragraphs[0].text=="Ślad"
    if kind=='pptx':assert Presentation(repaired).slides[0].shapes.title.text=="Ślad"
    if kind=='zip':
        with zipfile.ZipFile(repaired) as z:assert z.read('folder/test.txt')==b'ABC'


def test_breakage_and_escape(tmp_path):
    file=tmp_path/"dane.zip"
    for label in ('../outside','x','/evil'):
        with zipfile.ZipFile(file,'w') as z:z.writestr(label,'ABC')
        broken=remove_directory(file)
        if label=='x':file.write_bytes(broken[:-1]+b'F')
        with pytest.raises(ValueError):salvage.repair(file,tmp_path)
    assert list(tmp_path.iterdir())==[file]


def test_catalog_help():
    assert set(GUIDES)==set(ALL) and len(set(GUIDES.values()))==119
    for k in ALL:
        assert tool_matches(k,ALL[k]) and tool_matches(k,GUIDES[k])
    assert tool_matches("rescue","usunąłem pliki")


def test_project_picker(profile):
    from wallfice.ui.design import theme
    profile.store.new_project("Łódź 2026")
    theme.apply(profile.h,'Nocny')
    state=[]
    def visit():
        dlg=profile.app.activeModalWidget()
        try:
            search=dlg.findChild(QLineEdit)
            lst=dlg.findChild(QListWidget)
            button=next(b for b in dlg.findChildren(QPushButton) if b.text()=="Otwórz")
            search.setText("niewidoczny")
            state.append((lst.currentItem(),button.isEnabled()))
            search.setText("lodz")
            state.append(lst.currentItem().text())
            button.click()
        finally:dlg.reject()
    QTimer.singleShot(60,visit)
    profile.w.projects_dialog()
    assert state==[(None,False),"Łódź 2026"] and profile.w.project!=profile.p


def test_music_queue_and_audio(profile):
    from wallfice.ui.fala import Player
    player=Player(profile.h.start)
    player.show()
    QTest.qWait(50)
    assert player.color.currentIndex()==4 and not player.visible
    player.tracks=[{k:v for k,v in track.items() if k!='demo'} for track in fala.demos()]
    player.draw()
    assert len(player.visible)==3
    player.query.setText("proba 2")
    assert player.visible==[1]
    player.select(1,False)
    player.star()
    player.stars.setChecked(True)
    player.query.clear()
    assert player.visible==[1]
    player.scope.setCurrentIndex(2)
    player.query.setText('nieznany')
    player.step(1)
    assert not player.engine.running and not player.visible
    player.query.clear()
    player.seek(3.2)
    player.persist()
    player.close()
    player=Player(profile.h.start)
    assert player.index==1 and player.engine.position==3.2
    assert player.item()['path'] in player.liked
    player.close()
    raw=next(fala.pcm(fala.demos()[1]['path'],2.0,1.25,fala.EQ['Głos']))
    assert raw and any(raw)


def test_cpu_and_eta():
    assert [threads('Oszczędny',16),threads(available=16),threads('Wydajny',16)]==[3,8,12]
    assert threads(available=1)==1 and threads(available=4)==3
    counter=iter([10,130])
    assert '4 min' in Pace(3,lambda:next(counter)).saved(350,1)


@pytest.mark.parametrize("prompt,layout,element",[
    ('Restauracja','menu','<dl'),('portfolio','portfolio','class="exhibit"'),
    ('wydarzenie','schedule','class="timeline"'),('książka','editorial','class="chapters"'),
    ('katalog, Stół 220 zł, Dostawa od 10 zł','catalog','data-grosze="22000"')])
def test_page_types(prompt,layout,element):
    data=sites.plan(prompt)
    assert site_layouts.resolve(data)==layout
    rendered=sites.render(data,'Sosna','test@example.org')
    assert not webcraft.audit(rendered) and element in rendered['index.html']
    assert 'data-grosze="1000"' not in rendered['index.html']
