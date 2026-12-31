import numpy as np
import pytest
from PIL import Image
from wallfice.office import quick, retouch, photo_lab


def test_tones():
    for op, base, n in [('shadows', 60, 75), ('lights', 205, -60)]:
        src = Image.new('RGBA', (10, 10), (base, base, base, 100))
        pixel = retouch.render(src, [(op,n)]).getpixel((5,5))
        assert (pixel[0]-base)*n > 0 and pixel[3] == 100
        assert src.getpixel((5,5))[0] == base


def test_negative_and_noise():
    src = Image.new('RGBA', (15,15), 'white')
    src.putpixel((7,7), (0,0,0,255))
    assert retouch.render(src,[('negative',None)]).getpixel((7,7))[0] == 255
    assert retouch.render(src,[('denoise',None)]).getpixel((7,7))[0] > 0


def test_raw_error(tmp_path):
    for suffix in photo_lab.RAW:
        path = tmp_path / ('bad'+suffix)
        path.write_bytes(b'broken file')
        with pytest.raises(ValueError):
            quick.pic(path)


def test_stitch(tmp_path):
    data = np.random.default_rng(42).integers(0,256,(450,1200,3),dtype=np.uint8)
    paths = []
    for x in (0,450):
        paths.append(tmp_path / f'{x}.png')
        Image.fromarray(data[:,x:x+750]).save(paths[-1])
    out = photo_lab.panorama(paths,lambda:False,lambda msg:None)
    assert out.width > 900
    with pytest.raises(InterruptedError):
        photo_lab.panorama(paths,lambda:True,lambda msg:None)


def test_series(tmp_path,monkeypatch):
    from PySide6.QtWidgets import QApplication,QFileDialog
    from wallfice.ui.retouch import Retouch
    app = QApplication.instance() or QApplication([])
    window = Retouch(None)
    paths = [tmp_path / f'{i}.png' for i in range(2)]
    for p in paths:
        Image.new('RGB',(90,80),'tan').save(p)
    window.add(paths)
    window.action.setCurrentIndex(6)
    window.enhance()
    assert window.ops == [('shadows',15)]
    window.undo()
    assert not window.ops
    monkeypatch.setattr(QFileDialog,'getExistingDirectory',lambda *args:str(tmp_path))
    work = []
    window.execute = lambda jobs,settings:work.extend(jobs)
    window.batch(auto=True)
    assert len(work)==2
    for p,_,ops,_ in work:
        assert ops == [('auto_photo',None)]
        assert retouch.render(quick.pic(p),ops).size == (90,80)
        assert not window.states[p][0]
