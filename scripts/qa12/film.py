"""Full GUI and media exercise. Run with PYTHONPATH=src QT_QPA_PLATFORM=offscreen."""
from pathlib import Path
import tempfile,sys,os,json
from unittest.mock import patch
import av
from PySide6.QtTest import QTest
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication,QFileDialog
from wallfice.__main__ import open_workspace,Window
from wallfice.ui import dom,timeline,caption_studio,file_search
from wallfice.office import guard,subtitles as sub
from wallfice.ui.document_editor import PdfEditor,WordEditor
from wallfice.ui.sheet_editor import SheetEditor
from wallfice.ui.slides import Editor
from wallfice.sheets.workspace import Draft
from wallfice.editors.files import DocumentDraft

def main(folder):
    folder.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["WALLFICE_HOME"]=tmp
        app=QApplication([])
        app.setStyle("Fusion")
        app.setFont(QFont("Segoe UI",10))
        store=open_workspace(Path(tmp)/"profile")
        guard.network(store.home,True)
        w=Window(store,dashboard=True,project=store.new_project("Test"),tabbed=True)
        h=dom.install(w,True)
        w.resize(1440,900)
        w.show()
        QTest.qWait(120)
        studio=timeline.Movie(h.start,[])
        studio.show()
        studio.demonstration()
        QTest.qWait(200)
        items=studio.items()
        assert [x.get("language") for x in items]==["pl","en"],items
        rows=sub.joined(items)
        print("Wiersze z dwóch plików",len(rows),flush=True)
        for r in rows:print(sub.clock(r['a']),r['pl'],"/",r['en'],flush=True)
        assert any("dobry" in r["pl"].lower() for r in rows)
        assert any("watching" in r["en"].lower() for r in rows)
        assert all(r["en"] and r["pl"] for r in rows)
        studio.grab().save(str(folder/"studio.png"))
        dlg=caption_studio.CaptionStudio(studio,items[0])
        dlg.show()
        QTest.qWait(100)
        dlg.grab().save(str(folder/"napisy.png"))
        dlg.table.item(0,2).setText("Ręczna korekta")
        dlg.apply()
        studio.update_clip(dlg.result_item)
        project=folder/"test.wfvideo"
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(project),"")):
            studio.store()
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(project),"")),patch.object(timeline,"confirm",return_value=True):
            studio.read()
        assert studio.items()[0]["cues"][0]["pl"]=="Ręczna korekta"
        assert "Ręczna korekta" in studio.items()[0]["sub"]
        print("OK • ręczna korekta i zapis projektu",flush=True)
        studio.stop()
        studio.accept()
        for k in ("pl","en","both"):
            (folder/(k+".srt")).write_text(sub.track(rows,k),encoding="utf-8")
            (folder/(k+".vtt")).write_text(sub.track(rows,k,True),encoding="utf-8")
        for k in ("docx","xlsx","pdf","pptx"):
            data=sub.document(rows,k,"Próba głosu")
            (folder/("napisy."+k)).write_bytes(data)
            if k=="docx":e=WordEditor(w,store,w.project,k,data,"Nagranie")
            if k=="pdf":e=PdfEditor(w,store,w.project,k,data,"Nagranie")
            if k=="xlsx":e=SheetEditor(w.office,Draft.create(store,w.project,"Nagranie",data))
            if k=="pptx":e=Editor(w.office,DocumentDraft(store,w.project,k,"Nagranie",data))
            e.show()
            QTest.qWait(150)
            form=file_search.Search(e,k)
            form.show()
            QTest.qWait(100)
            form.query.setText("Dziekuje")
            QTest.qWait(240)
            assert form.loaded and form.matches
            if k=="pdf":assert file_search.extract_pdf(e,form.matches).startswith(b"%PDF")
            assert file_search.report(form.matches).startswith(b"PK")
            form.navigate()
            QTest.qWait(75)
            if k=="pptx":assert e.index==len(rows)-1 and e.selected>=0
            if k=="xlsx":assert e.current()[2]=="C"+str(len(rows)+1)
            e.hide()
            print("OK • utworzenie, otwarcie i wyszukanie w",k,flush=True)
        target=folder/"test.mp4"
        timeline.render(items,target,lambda:False,lambda msg:None)
        with av.open(str(target)) as v:
            duration=sum(d["end"]-d["start"] for d in items)
            assert abs(v.duration/av.time_base-duration)<.1
            assert v.streams.video[0].codec_context.name=="h264"
            assert v.streams.audio[0].codec_context.name=="aac"
            assert len(list(v.decode(video=0)))>200
            print("OK • film H.264 / AAC, czas",v.duration/av.time_base,flush=True)
        w.hide()
        store.db.close()
if __name__=="__main__":
    main(Path(sys.argv[1]))
