"""Non-destructive smoke test for an installed Windows package."""
from pathlib import Path
import tempfile,os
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
        import tesserocr,spylls,pdfplumber,pypdfium2
        from wallfice.office import fala,portrait,life
        from threading import Event
        assert fala.info(fala.demos()[0]['path'])['length']>10
        assert len(next(fala.pcm(fala.demos()[1]['path'])))>0
        pic=portrait.Crop(Image.new('RGB',(800,1050),'white'))
        assert pic.sheet().startswith(b'%PDF')
        probe=Path(tmp)/'Test.jpg';probe.write_bytes(pic.jpg())
        assert len(life.album([probe],'.mp4',fala.demos()[1]['path'],1,Event(),str))>1000
        print("OK  Fala, zdjęcie do dokumentu, film z muzyką")
        from wallfice.office import speech,subtitles
        example=speech.ROOT.parent/"examples"/"Napisy"/"polski.mp4"
        lang,cues=speech.bilingual(example,0.,6.55,"auto",lambda:False,lambda msg:None)
        assert lang=="pl" and cues and all(item["pl"] and item["en"] for item in cues)
        assert "-->" in subtitles.track(cues,"both")
        assert speech.translate(["Good morning."],"en")[0]
        print("OK  Rozpoznawanie nagrania i tłumaczenia PL / EN")
        app=QApplication([])
        app.setStyle("Fusion")
        from wallfice.office import law_pl,briefs,books,print_run
        test=briefs.parse("Kara umowna za brak zapłaty.","Próba")
        assert any(f.code=="penalty" for f in law_pl.scan([test]))
        trial=print_run.sample()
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
