"""Regression cases for the desktop tools. All recovery fixtures are disposable."""
from io import BytesIO
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

from PIL import Image
import numpy as np
from wallfice.office import salvage, rescue, voice, lingua, sites_local, site_layouts


class Tools(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.work=self.root/'Work'
        self.bin=self.root/'trash'
        self.work.mkdir()
        self.bin.mkdir()

    def record(self,key,name,payload):
        meta=(name+chr(0)).encode("utf-16le")
        header=struct.pack('<QQQI',2,len(payload or b''),134103700000000000,len(meta)//2)
        (self.bin/('$I'+key)).write_bytes(header+meta)
        dest=self.bin/('$R'+key)
        if payload:dest.write_bytes(payload)
        else:dest.mkdir()
        return dest

    def scan(self):
        return salvage.scan_folder(self.work,bins=[self.bin],scope=r'C:\Work')[0]

    def test_scoped_bin_and_backups(self):
        self.record('1.txt',r'C:\Work\koszt.txt',b'123')
        self.record('2.txt',r'C:\Work2\wrong.txt',b'456')
        folder=self.record('3',r'c:\work\old',None)
        (folder/'lost.txt').write_bytes(b'abc')
        (self.work/'today.txt').write_bytes(b'untouched')
        copy=self.work/'budget.txt.bak'
        copy.write_bytes(b'xyz')
        hits=self.scan()
        self.assertEqual({x.title() for x in hits},{'lost.txt','koszt.txt','budget.txt.bak'})
        self.assertTrue(all(salvage.current_copy(x) for x in hits))
        with self.assertRaises(ValueError):salvage.restore_bin(hits,self.work)
        dest=Path('/dev/shm')
        if dest.is_dir() and dest.stat().st_dev!=copy.stat().st_dev:
            with TemporaryDirectory(dir=dest) as target:
                out=salvage.restore_bin(hits,target)
                self.assertEqual({p.read_bytes() for p in out.glob('*.txt')},{b'123',b'abc',b'xyz'})
        copy.write_bytes(b'changed')
        self.assertFalse(salvage.current_copy(next(x for x in hits if x.file==copy)))
        self.assertEqual((self.work/'today.txt').read_bytes(),b'untouched')

    def test_recover_from_image_without_bin_or_directory(self):
        buf=BytesIO()
        Image.new("RGB",(16,24),(12,34,56)).save(buf,format="PNG")
        data=buf.getvalue()
        file=self.root/'storage.img'
        original=bytes(8192)+data+bytes(65536)
        file.write_bytes(original)
        hits=rescue.scan(file,lost=True)
        self.assertEqual([(h.at,h.ext,h.length) for h in hits],[(8192,'png',len(data))])
        dest=Path('/dev/shm')
        if dest.is_dir() and dest.stat().st_dev!=file.stat().st_dev:
            with TemporaryDirectory(dir=dest) as target:
                out=rescue.export(file,rescue.fingerprint(file),hits,target)
                self.assertEqual(next(out.glob('*.png')).read_bytes(),data)
        self.assertEqual(file.read_bytes(),original)

    def test_multilingual_editing(self):
        from PySide6.QtWidgets import QApplication
        from wallfice.ui.design.media import Media
        from wallfice.ui.timeline import Movie
        app=QApplication.instance() or QApplication([])
        path=Path(__file__).resolve().parents[1]/'examples'/'Napisy'/'polski.mp4'
        w=Media(None,path,'Lektor i napisy z polskiego na angielski hiszpański i niemiecki MKV')
        self.addCleanup(w.deleteLater)
        self.assertTrue(w.soft.isChecked())
        w.four_languages()
        keys=[k for k,box in w.choices.items() if box.isChecked()]
        self.assertEqual(keys,['pl','en','es','de'])
        w.review('pl',[dict(a=0,b=2000,pl='Test',en='Test',es='Hola',de='Guten Morgen')],keys)
        w.slider.setValue(1700)
        w.mark('b')
        w.preview.setCurrentIndex(3)
        captured=[]
        with patch.object(Movie,'exec',lambda dialog:captured.append(dialog.selected()['sub'])):
            w.open_movie()
        self.assertIn('Guten Morgen',captured[0])
        self.assertEqual(w.read()[0]['b'],1700)
        self.assertTrue(w.batch.isChecked() and w.movie.isChecked())
        w.set_preset(2)
        self.assertEqual(w.speed.value(),166)
        w.modified=False
        w.reject()
        app.processEvents()

    def test_narrator_preserves_pitch(self):
        hz=22050
        samples=(np.sin(2*np.pi*440*np.arange(hz)/hz)*16000).astype('<i2')
        y=voice._fit(samples,hz,voice.RATE//2)
        self.assertLessEqual(len(y),voice.RATE//2)
        self.assertGreater(len(y),voice.RATE*.46)
        self.assertAlmostEqual(np.argmax(abs(np.fft.rfft(y)))*voice.RATE/len(y),440,delta=6)

    def test_mix_returns_to_normal_during_pauses(self):
        f=BytesIO()
        with wave.open(f,"wb") as w:
            w.setparams((1,2,voice.RATE,0,'NONE',''))
            w.writeframes(bytes(voice.RATE*2))
        f.seek(0)
        with wave.open(f) as w:
            w.duck_cues=[(12000,22000)]
            w.duck_ends=[22000]
            original=np.full(voice.RATE,0.5,dtype='<f4').tobytes()
            y=np.frombuffer(voice.mix(original,w,0,20),dtype='<f4')
            np.testing.assert_allclose(y[[0,16000,-1]],[.5,.1,.5])
            self.assertFalse(any(voice.mix(original,w,0,0)))

    def test_german_pivot_keeps_original(self):
        item=dict(a=0,b=1400,de='Hallo',en='Hello')
        with patch.object(lingua.speech,'recognize',return_value=('de',[item])) as recognize:
            lang,rows=lingua.transcribe('clip.wav',1.4,'auto',['de','en'],lambda:False,print)
            self.assertTrue(recognize.call_args.kwargs['english_for_de'])
            self.assertEqual((lang,rows),('de',[item]))

    def test_distinct_site_structures(self):
        for phrase,mode,structure in [('landing page','product','workbench'),('gazeta','press','frontpage'),
                                      ('atlas prac','atlas','plate'),('festiwal','stage','setlist')]:
            data=sites_local.plan('Strona „Północ” w stylu '+phrase)
            self.assertEqual(site_layouts.resolve(data),mode)
            data['brand']='<example>'
            html=sites_local.render(data,'Sosna')['index.html']
            self.assertIn('class="'+structure+'"',html)
            self.assertNotIn('<example>',html)
            self.assertEqual(html.count('<h1>'),1)
            self.assertIn('href="#offer"',html.split('</nav>')[0])
