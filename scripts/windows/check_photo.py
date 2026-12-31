"""Exercise the actual bundled native libraries with network access disabled."""
import tempfile
from pathlib import Path
from io import BytesIO
import os

with tempfile.TemporaryDirectory() as tmp:
    os.environ['WALLFICE_HOME']=tmp
    from wallfice.office import cutout, retouch, guard, quick
    guard.network(Path(tmp), True)
    import rawpy
    import cv2
    from PIL import Image, ImageDraw
    print('Studio Foto', cv2.__version__, rawpy.__version__, rawpy.libraw_version)
    assert cutout.available()
    sample = Path(quick.__file__).resolve().parents[1]/'resources'/'jezioro.jpg'
    im = quick.pic(sample)
    im.thumbnail((400,400))
    import numpy as np
    # Landscape photos do not necessarily contain a subject.
    cutout.neural(np.asarray(im.convert('RGB')))
    src = Image.new('RGBA',(500,400),'white')
    ImageDraw.Draw(src).ellipse((60,15,440,385),fill='#2a6e52')
    result=retouch.render(src,[('cut',['auto',32,None])])
    with Image.open(BytesIO(retouch.output(result))) as exported:
        exported.load()
        assert exported.getpixel((0,0))[-1]==0 and exported.getpixel((250,200))[-1]==255
    print('Offline model + PNG OK')
