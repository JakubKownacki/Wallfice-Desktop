"""Non-destructive smoke test for an installed Windows package."""
from pathlib import Path
import tempfile,os
import sys
from io import BytesIO

def main():
    with tempfile.TemporaryDirectory(prefix="wallfice-qa-") as tmp:
        os.environ["WALLFICE_HOME"]=tmp
        os.environ["QT_QPA_PLATFORM"]="offscreen"
        from PySide6.QtWidgets import QApplication
        from wallfice.storage.workspace import Workspace
        from wallfice.ui.window import Window
        from wallfice.office import guard,studio,sync
        from wallfice.editors import pdf,word
        from wallfice.editors.files import DocumentDraft
        from wallfice.sheets.book import Book,blank_bytes,user_value
        from pptx import Presentation
        from PIL import Image
        if os.name == 'nt' and (Path(sys.executable).parent.parent / 'components.json').is_file():
            from importlib.util import find_spec
            import pypdf
            from PySide6 import __version__ as binding
            from PySide6.QtCore import qVersion
            from shiboken6 import __version__ as shiboken
            if (binding, qVersion(), shiboken) != ("6.12.1",)*3:
                raise ValueError("Unexpected Qt runtime")
            print("OK  Qt, PySide6, Shiboken 6.12.1")
            if pypdf.__version__ != '7.4.2' or any(find_spec(m) for m in ('PIL.ImageMath', 'PIL._imagingmath')):
                raise ValueError('Unexpected PDF or image runtime')
            print("OK  pypdf 7.4.2, brak ImageMath i _imagingmath")
        import tesserocr,spylls,pdfplumber,pypdfium2
        from wallfice.office import fala,portrait,life
        from threading import Event
        fala.DEMO=Path(__file__).resolve().parents[2]/'src/wallfice/resources/fala'
        assert fala.info(fala.demos()[0]['path'])['length']>10
        assert len(next(fala.pcm(fala.demos()[1]['path'])))>0
        pic=portrait.Crop(Image.new('RGB',(800,1050),'white'))
        assert pic.sheet().startswith(b'%PDF')
        probe=Path(tmp)/'Test.jpg';probe.write_bytes(pic.jpg())
        assert len(life.album([probe],'.mp4',fala.demos()[1]['path'],1,Event(),str))>1000
        print("OK  Fala, zdjęcie do dokumentu, film z muzyką")
        from wallfice.office import speech,subtitles
        example=Path(__file__).resolve().parents[2]/"examples"/"Napisy"/"polski.mp4"
        lang,cues=speech.bilingual(example,0.,6.55,"auto",lambda:False,lambda msg:None)
        assert lang=="pl" and cues and all(item["pl"] and item["en"] for item in cues)
        assert "-->" in subtitles.track(cues,"both")
        assert speech.translate(["Good morning."],"en")[0]
        print("OK  Rozpoznawanie nagrania i tłumaczenia PL / EN")
        app=QApplication([])
        app.setStyle("Fusion")
        from wallfice.office import law_pl,briefs,books
        test=briefs.parse("Kara umowna za brak zapłaty.","Próba")
        assert any(f.code=="penalty" for f in law_pl.scan([test]))
        import runpy
        fixture = Path(__file__).resolve().parents[1] / "qa11" / "print_run.py"
        trial=runpy.run_path(str(fixture))["sample"]()
        assert trial.get("cover") and len(trial["chapters"])==13
        assert books.export(trial,"PDF").startswith(b"%PDF")
        print("OK  Kontrola umów i książka w PDF")
        root=Path(tmp)
        store=Workspace(root)
        try:
            p=store.new_project("Instalacja")
            ident=studio.minutes(store,p,"Test","Dokument")
            assert word.load(DocumentDraft.open(store,p,"docx",ident).data).paragraphs[-1].text=="Dokument"
            book=Book(blank_bytes())
            name=next(iter(book.sheets))
            book.set_cells({(name,"A1"):user_value("=SUMA(40;2)")})
            book.export(root/"dane.xlsx")
            assert Book((root/"dane.xlsx").read_bytes()).value(name,"A1")==42
            assert len(pdf.reader(pdf.blank()).pages)==1
            assert len(Presentation(BytesIO(studio.slides("Tytul","Wiersz"))).slides)==2
            print("OK  DOCX, XLSX, PDF, PPTX")
            if os.name=="nt":
                assert sync.protected(sync.protected(b"test"),True)==b"test"
                print("OK  DPAPI")
            guard.seal(store,root/"test.wfs","tylko-do-testu")
            result=guard.restore(root,root/"test.wfs","tylko-do-testu")
            assert (result/"workspace.sqlite").is_file()
            print("OK  Kopia i odtworzenie")
            w=Window(store,dashboard=True,tabbed=True,project=p)
            w.office.timer.stop()
            from wallfice.ui import dom
            from wallfice.office import quick
            import av,lameenc,pillow_heif
            assert av.Codec("libx264","w") and av.Codec("aac","w")
            assert lameenc.Encoder()
            home=dom.install(w,True)
            # Exercise the actual installed home shortcuts, not just module imports.
            from PySide6.QtWidgets import QPushButton
            from PySide6.QtCore import QCoreApplication,QEvent
            from unittest.mock import patch
            from wallfice.ui import launchpad,comparison
            from wallfice.ui.tool_catalog import groups_for
            from wallfice.ui import project_tools
            import time
            assert groups_for(launchpad.ALL)
            catalog=home.start.catalog
            assert set(catalog.buttons)==set(launchpad.ALL)
            with patch.object(home.start,'run') as dispatch:
                for key,button in catalog.buttons.items():
                    dispatch.reset_mock();button.click();dispatch.assert_called_once_with(key)
            for query,key in [('mp3','fala'),('ratunek','rescue'),('Qwen','local_ai'),('kosztorys','project_estimate'),('asystent poczty','project_mail')]:
                catalog.search.setText(query);assert key in catalog.visible_keys,(query,catalog.visible_keys)
            catalog.search.clear()
            assert len(catalog.visible_keys)==len(launchpad.ALL)
            print('OK  Wszystkie',len(launchpad.ALL),'przyciski katalogu, wyszukiwanie i przekazanie do dyspozytora')
            for key,_,_,_ in launchpad.ESSENTIALS:
                assert home.start.findChild(QPushButton,'essential_'+key) is not None,key
            def click(key):
                home.start.findChild(QPushButton,'essential_'+key).click()
                app.processEvents()
            click('fala')
            player=home.start.windows.get('fala')
            assert player is not None and player.list.count()==0
            assert not player.tracks and player.item()['length']==0
            player.close()
            QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
            click('rescue')
            rescue=home.start.windows.get('rescue')
            assert rescue is not None
            sample=BytesIO();Image.new('RGB',(42,60),'red').save(sample,'PNG')
            probe=root/'ratunek-proba.img';raw=b'\0'*512+sample.getvalue()+b'\0'*512
            probe.write_bytes(raw);rescue.scan(probe)
            until=time.monotonic()+15
            while rescue.job is not None and time.monotonic()<until:
                app.processEvents();time.sleep(.02)
            assert rescue.job is None and len(rescue.hits)==1,rescue.state.text()
            assert rescue.hits[0].ext=='png' and probe.read_bytes()==raw
            assert rescue.table.rowCount()==1
            rescue.close()
            QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
            with patch.object(w.office,'open_inbox') as mail:
                click('mail');mail.assert_called_once_with()
            with patch.object(comparison,'settings') as ai:
                click('local_ai');ai.assert_called_once_with(w)
            with patch.object(w.office,'open_desk') as target:
                home.start.catalog.buttons['project_mail'].click();target.assert_called_once_with()
            with patch.object(w.office,'open_memory') as target:
                home.start.catalog.buttons['project_memory'].click();target.assert_called_once_with('')
            with patch.object(w.office,'open_automation') as target:
                home.start.catalog.buttons['project_automation'].click();target.assert_called_once_with()
            print("OK  Odzyskaj pliki, Fala MP3, Poczta i lokalne AI – skróty z pulpitu")
            home.files.demo()
            raw,_=quick.pdf_bundle(home.files.rows,2000000)
            assert len(pdf.reader(raw).pages)==3
            home.files.clear()
            home.change(False)
            print("OK  Dom, PDF, zdjęcia i dostęp do kodeków")
            w.show()
            for kind in ("docx","xlsx","pdf"):
                if kind=="pdf":
                    from wallfice.ui.simple_home import PdfText
                    form=PdfText(w.office.simple)
                    form.body.setPlainText("Test PDF")
                    form.continue_edit()
                else:w.office.simple.launch(kind)
                app.processEvents()
            ppt=DocumentDraft(store,p,"pptx","Test",studio.slides("Tytuł","Treść"))
            w.office.simple.open_saved("pptx",ppt.id)
            until=time.monotonic()+15
            while getattr(w,"file_task",None) and time.monotonic()<until:
                app.processEvents()
                time.sleep(.01)
            app.processEvents()
            assert w.views.count()==6,w.views.count()
            from wallfice.ui import slide_studio,sheet_plus
            from wallfice.ui.slides import Editor
            from wallfice.ui.document_editor import PdfEditor
            deck=w.views.currentWidget()
            assert isinstance(deck,Editor)
            slide_studio.duplicate(deck,True)
            assert len(Presentation(BytesIO(deck.draft.data)).slides)==3
            assert sheet_plus.cycle("=B1",3)[0]=="=$B$1"
            viewer=PdfEditor(w,store,p,"pdf",pdf.blank(),"Próba")
            viewer.pages("blank")
            assert len(viewer.doc.pages)==2
            viewer.close()
            print("OK  Wstawianie stron, kopia slajdu, blokowanie odwołania")
            w.close()
            app.processEvents()
            print("OK  Pulpit i cztery edytory")
        finally:store.db.close()

if __name__=="__main__":main()
