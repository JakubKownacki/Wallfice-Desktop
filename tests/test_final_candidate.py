"""Focused regressions for local recovery, playback and discoverability.

Disk fixtures are synthetic. Export separation is simulated in the test only;
physical recovery, actual speaker output and live mail synchronization are not tested.
"""
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

from wallfice.office import assist_home, fala, intent, rescue
from wallfice.ui import launchpad

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rc10 import fixture


class LocalFeatures(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_commands_and_search(self):
        for phrase, tool in (
            ('Odzyskaj pliki', 'rescue'), ('Ratunek', 'rescue'),
            ('Odzyskaj muzykę z pendrive', 'rescue'),
            ('Odtwórz plik MP3', 'fala'), ('Posłuchaj MP3', 'fala'),
            ('muzyka offline', 'fala'), ('Poczta', 'mail'), ('Lokalne AI', 'local_ai'),
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(assist_home.route(intent.clean(phrase)), tool)
        self.assertNotEqual(assist_home.route('wyciagnij muzyke z filmu'), 'fala')
        self.assertNotEqual(assist_home.route('odzyskaj tekst z dokumentu'), 'rescue')
        for query, key in [('mp3','fala'), ('muzyka','fala'), ('ratunek','rescue'),
                           ('pendrive','rescue'), ('email','mail'), ('Qwen','local_ai')]:
            self.assertTrue(launchpad.tool_matches(key,query))
        self.assertEqual(launchpad.actions([Path('kopia.img')])[0], 'rescue')
        self.assertEqual(launchpad.actions([Path('lista.m3u8')])[0], 'fala')
        self.assertEqual(launchpad.actions([Path('muzyka.mp3')])[0], 'fala')

    def test_recovery_readonly(self):
        p = self.root / 'obraz.img'
        for fs in ('NTFS','FAT32','exFAT'):
            for mode in ('delete','format','overwritten','zero'):
                with self.subTest(filesystem=fs,mode=mode):
                    raw, data = fixture(fs, mode)
                    p.write_bytes(raw)
                    hits = rescue.scan(p)
                    self.assertEqual(p.read_bytes(),raw)
                    if mode=='zero':
                        self.assertFalse(hits)
                        continue
                    self.assertEqual(len(hits),1)
                    h=hits[0]
                    self.assertEqual(h.ext,'png')
                    self.assertEqual(h.source.startswith(fs),mode=='delete')
                    self.assertEqual(raw[h.at:h.at+h.length]==data,mode!='overwritten')

    def test_recovery_verified_export(self):
        p=self.root/'obraz.img'
        raw,data=fixture('FAT32')
        p.write_bytes(raw)
        hits=rescue.scan(p)
        dest=self.root/'cel'
        dest.mkdir()
        stamp=rescue.fingerprint(p)
        with patch.object(rescue,'drives',return_value={1}):
            with self.assertRaises(ValueError):
                rescue.export(p,stamp,hits,dest)
        with patch.object(rescue,'drives',side_effect=[{1},{2}]):
            output=rescue.export(p,stamp,hits,dest)
        manifest=json.loads((output/'Wyniki.jsonl').read_text('utf8'))
        recovered=output/manifest['kopia']
        self.assertEqual(recovered.read_bytes(),data)
        self.assertEqual(manifest['sha256'],hashlib.sha256(data).hexdigest())
        self.assertEqual(p.read_bytes(),raw)

    def test_real_mp3_decode(self):
        import lameenc
        p=self.root/'próba.mp3'
        encoder=lameenc.Encoder()
        encoder.set_bit_rate(128)
        encoder.set_in_sample_rate(44100)
        encoder.set_channels(1)
        encoder.set_quality(3)
        samples=struct.pack('<hh',500,-500)*22050
        p.write_bytes(encoder.encode(samples)+encoder.flush())
        info=fala.info(p)
        self.assertGreater(info['length'],0.8)
        chunk=next(fala.pcm(p))
        self.assertGreater(len(chunk),0)
        self.assertEqual(len(chunk)%4,0)
        playlist=self.root/'lista.m3u8'
        playlist.write_text('#EXTM3U\nhttps://example.invalid/a.mp3\n'+p.name+'\n',encoding='utf8')
        self.assertEqual(list(fala.sources([playlist])),[p])
        tape=fala.tape([info],self.root,2_000_000)
        files=list(fala.sources([tape/'Fala.m3u8']))
        self.assertEqual(len(files),1)
        self.assertEqual(files[0].read_bytes(),p.read_bytes())

    def test_demo_audio(self):
        tracks=fala.demos()
        self.assertEqual(len(tracks),3)
        for track in tracks:
            self.assertGreater(fala.info(track['path'])['length'],20)
            self.assertGreater(len(next(fala.pcm(track['path'],offset=2))),0)


if __name__=='__main__':
    unittest.main(verbosity=2)
