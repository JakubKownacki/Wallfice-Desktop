"""Regression cases for editing, captions, office exports and search."""
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image
from PySide6.QtWidgets import QApplication
from wallfice.office import intent, speech, subtitles as sub, dom_media, fala
from wallfice.ui import timeline, caption_studio, file_search
from wallfice.editors import pdf,word
from wallfice.sheets.book import Book
from wallfice.office import decks

HERE=Path(__file__).resolve().parents[1]
DEMO=HERE/"examples"/"Napisy"/"polski.mp4"
ROWS=[dict(a=0,b=1200,pl="Dzień dobry.",en="Good morning."),
      dict(a=1600,b=3200,pl="Dziękuję za uwagę.",en="Thank you.")]


class Captions(unittest.TestCase):
    def test_request(self):
        for text in ("Daj mi polskie i angielskie napisy","Zrób mi napisy do filmu","Tłumacz napisy na polski","Stwórz SRT","Rozpoznaj mowę"):
            self.assertEqual(intent.understand(text,[DEMO]),"video")
            self.assertTrue(sub.plan(text)["subs"])
        self.assertEqual(intent.understand("napisz książkę"),"writer")
        self.assertEqual(intent.understand("otwórz arkusz",[Path("x.xlsx")]),"open")
    def test_instructions(self):
        q="Zmontuj film od 1,25 do 12 s, usuń ciszę, dodaj efekt kinowy, pion 9:16 oraz napisy PL i EN"
        self.assertEqual(intent.understand(q,[DEMO]),"timeline")
        opts=sub.plan(q)
        self.assertTrue(opts["cut"] and opts["fade"] and opts["subs"])
        self.assertEqual((opts["grade"],opts["canvas"],opts["mode"],opts["bounds"]),("cinema","portrait","both",[1.25,12.]))
    def test_without(self):
        opts=sub.plan("Zmontuj film bez efektów, zostaw ciszę, bez napisów")
        self.assertFalse(any(opts[k] for k in ("subs","fade","cut")))
        self.assertEqual(opts["grade"],"original")
    def test_modes(self):
        self.assertEqual(sub.plan("dodaj angielskie napisy")["mode"],"en")
        self.assertEqual(sub.plan("daj napisy po polsku")["mode"],"pl")
        self.assertEqual(sub.plan("Napisy dwujęzyczne")["mode"],"both")
    def test_srt(self):
        self.assertEqual(dom_media.captions(sub.track(ROWS,"both"))[1],(1.6,3.2,"Dziękuję za uwagę.\nThank you."))
        self.assertEqual(sub.track(ROWS,"off"),"")
        self.assertNotIn("Good",sub.track(ROWS,"pl"))
    def test_vtt(self):
        raw=sub.track([dict(ROWS[0],en="<b> &")],"en",True)
        self.assertTrue(raw.startswith("WEBVTT\n\n1\n00:00:00.000 --> 00:00:01.200"))
        self.assertIn("&lt;b&gt; &amp;",raw)
    def test_times(self):
        for ms in (0,7,1250,59999,3600001,14400000):
            self.assertEqual(sub.millis(sub.clock(ms)),ms)
        self.assertEqual(sub.millis("1:01.500"),61500)
        for t in ("-1","1:60","1e5","bad","1.0001"):
            with self.assertRaises(ValueError):sub.millis(t)
    def test_invalid(self):
        for x in (dict(a=-1),dict(a=0,b=0),dict(pl="",en=""),dict(a=0.5),dict(pl="t\nu"),dict(en="x"*351)):
            with self.assertRaises(ValueError):sub.validate([dict(ROWS[0],**x)])
        with self.assertRaises(ValueError):sub.validate([ROWS[0],ROWS[0]])
        with self.assertRaises(ValueError):sub.track([dict(ROWS[0],pl="")],"both")
    def test_join_and_trim(self):
        rows=sub.joined([dict(start=.2,end=2,cues=ROWS),dict(start=0,end=.6),dict(start=1.6,end=3.1,cues=ROWS)])
        self.assertEqual([(r["a"],r["b"]) for r in rows],[(0,1000),(1400,1800),(2400,3900)])
        self.assertEqual(ROWS[0]["a"],0)
    def test_sentence_repair(self):
        a,b=[dict(r) for r in ROWS]
        a["en"]="Hello. Thank"
        b["en"]="you for watching."
        fixed=speech.sentences([a,b],"en")
        self.assertEqual([r["en"] for r in fixed],["Hello.","Thank you for watching."])
        sub.validate(fixed)
    def test_long_lines(self):
        row=dict(a=50,b=5400,pl="Ala ma kota. "*10,en="A cat. "*14)
        cues=speech.short_cues([row])
        self.assertGreater(len(cues),1)
        self.assertEqual(" ".join(r["pl"] for r in cues),row["pl"].strip())
        self.assertEqual(cues[-1]["b"],5400)
        sub.validate(cues)
    def test_translation_real(self):
        self.assertIn("dobry",speech.translate(["Good morning."],"en")[0].lower())
        self.assertIn("thank",speech.translate(["Dziękuję."],"pl")[0].lower())
    def test_recognition_canceled(self):
        with self.assertRaises(InterruptedError):speech.recognize(DEMO,0,1,"auto",lambda:True)
    def test_audio_timing(self):
        blocks=list(speech.audio_blocks(DEMO,1.5,4.0,lambda:False,1))
        self.assertEqual([r[0] for r in blocks],[1.5,2.5,3.5])
        self.assertEqual(sum(len(x[1]) for x in blocks),40000)
    def test_quiet(self):
        import numpy as np
        samples=np.array([0]*16000+[.6]*16000+[0]*32000+[.6]*16000,dtype=np.float32)
        with patch.object(speech,'audio_blocks',return_value=[(0.,samples)]):
            self.assertEqual(speech.voice_ranges("x",0,5,lambda:False,str),[(.78,2.22),(3.78,5)])
    def test_preserve_manual(self):
        clip=timeline.clip(DEMO)
        clip.update(cues=ROWS,mode="pl",sub=sub.track(ROWS,"pl"),grade="warm",gain=40)
        out=timeline.auto_edit([clip],sub.plan("Napisy PL i EN"),lambda:False,str)[0]
        self.assertEqual(out["cues"],ROWS)
        self.assertEqual(out["grade"],"warm")
        self.assertEqual(out["gain"],40)
        self.assertIn("Good",out["sub"])
        self.assertNotIn("Good",clip["sub"])
    def test_filters(self):
        im=Image.new("RGB",(640,360),(84,145,22))
        for grade in sub.GRADES[1:]:
            self.assertNotEqual(im.getpixel((0,0)),dom_media.grade_frame(im,grade,False,1,0,2).getpixel((0,0)))
        self.assertEqual(dom_media.grade_frame(im,"warm",True,0,0,3).getpixel((0,0)),(0,0,0))
        for mode in sub.CANVASES[1:]:
            self.assertEqual(dom_media.canvas(im,timeline.dimensions(mode)).size,timeline.dimensions(mode))
    def test_movie_sound(self):
        self.assertGreater(len(next(fala.pcm(DEMO,.2,movie=True))),0)
    def test_export_and_existing_file(self):
        from tempfile import TemporaryDirectory
        import av
        with TemporaryDirectory() as td:
            out=Path(td)/"short.mp4"
            d=timeline.clip(DEMO)
            d.update(end=.33,canvas="portrait",sub=sub.track(ROWS,"both"),grade="warm")
            timeline.render([d],out,lambda:False,str)
            with av.open(str(out)) as v:
                self.assertEqual((v.streams.video[0].width,v.streams.video[0].height),(720,1280))
                self.assertTrue(v.streams.audio)
            before=out.read_bytes()
            with self.assertRaises(FileExistsError):timeline.render([d],out,lambda:False,str)
            self.assertEqual(before,out.read_bytes())
    def test_no_partial_on_cancel(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"x.mp4"
            with self.assertRaises(InterruptedError):timeline.render([timeline.clip(DEMO)],out,lambda:True,str)
            self.assertEqual(list(Path(tmp).iterdir()),[])


class Office(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def test_docx(self):
        doc=word.load(sub.document(ROWS,"docx","Test"))
        self.assertIn("Dzień dobry",doc.paragraphs[2].text)
    def test_pdf(self):
        doc=pdf.reader(sub.document(ROWS,"pdf","Test"))
        self.assertIn("Dziękuję",doc.pages[0].extract_text())
    def test_slides(self):
        prs=decks.load(sub.document(ROWS,"pptx","Test"))
        self.assertEqual(len(prs.slides),2)
        self.assertIn("Good morning.",[s.text for s in prs.slides[0].shapes if s.has_text_frame])
    def test_xlsx(self):
        data=sub.document([dict(ROWS[0],en="=SUM(A1:A5)")],"xlsx","Test")
        book=Book(data)
        self.assertEqual(book.raw("Napisy","D2")[0],"text")
        self.assertAlmostEqual(float(book.value("Napisy","E2")),1.2)
    def test_finder(self):
        e=file_search.Entry("Strona 1","Płatność i dziękuję.",(0,))
        self.assertTrue(list(file_search.find([e],"Dziekuje")))
        self.assertFalse(list(file_search.find([e],"Dziekuje",exact=True)))
        self.assertFalse(list(file_search.find([e],"płat",whole=True)))
        self.assertTrue(list(file_search.find([e],"Płatność",whole=True)))
    def test_search_export(self):
        entry=file_search.Entry("Slajd 4","=1+2",(3,4))
        book=Book(file_search.report([(entry,entry.value)]))
        self.assertEqual(book.raw("Wyniki","B2")[0],"text")
    def test_caption_editor(self):
        x=timeline.clip(DEMO)
        dlg=caption_studio.CaptionStudio(None,dict(x,cues=ROWS))
        dlg.table.item(0,2).setText("Nowy tekst")
        dlg.table.item(0,1).setText("1,1")
        dlg.apply()
        self.assertIn("Nowy tekst",dlg.result_item["sub"])
        self.assertEqual(dlg.result_item["cues"][0]["b"],1100)
        self.assertNotIn("cues",x)
        dlg.deleteLater()

if __name__=="__main__":unittest.main()
