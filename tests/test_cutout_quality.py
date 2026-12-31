"""Contract tests for the same commands as the desktop editor."""
from io import BytesIO

import pytest
from PIL import Image, ImageDraw

from wallfice.office import photo_plan, retouch


@pytest.mark.parametrize('back', ['white', 'black', '#ebebdc'])
def test_preserve_inner_print_and_brush_in_export(back):
    src = Image.new('RGBA',(300,200),back)
    draw = ImageDraw.Draw(src)
    draw.rectangle((50,30,249,169),fill='#78543a')
    draw.ellipse((141,91,159,109),fill=back)
    ops = [('cut',['auto',32,None]),('stroke',['erase',.05,[(.25,.25),(.25,.5)]])]
    work = retouch.render(src,ops)
    with Image.open(BytesIO(retouch.output(work))) as result:
        result.load()
        assert result.size == src.size
        assert result.getpixel((1,1))[3] == 0
        assert result.getpixel((75,75))[3] == 0
        assert result.getpixel((150,100)) == src.getpixel((150,100))
    ops.append(('stroke',['keep',.07,[(.25,.25),(.25,.5)]]))
    assert retouch.render(src,ops).getpixel((75,75)) == src.getpixel((75,75))
    assert src.getpixel((1,1))[3] == 255


def test_alpha_and_invalid():
    src = Image.new('RGBA',(90,60))
    src.paste((50,10,40,120),(20,10,50,45))
    work = retouch.render(src,[('cut',['auto',32,None])])
    assert work.getchannel('A').tobytes() == src.getchannel('A').tobytes()
    with pytest.raises(ValueError):
        retouch.cut(Image.new('RGBA',(90,80),'white'))


def test_commands():
    for txt,expected in [('Usuń tło z tego zdjęcia i zapisz jako PNG','photo_cut'),
                         ('Popraw wszystkie zdjęcia z wakacji','photo_auto'),
                         ('Przekonwertuj wszystkie zdjęcia RAW do JPG','photo_raw'),
                         ('Połącz te zdjęcia w panoramę','photo_pan')]:
        assert photo_plan.detect(txt)==expected
    txt = 'Odszum zdjęcia RAW, popraw i usuń tło, zapisz w PNG'
    ops,fmt = photo_plan.plan(photo_plan.detect(txt),txt)
    assert [op for op,_ in ops] == ['denoise','auto_photo','cut'] and fmt=='PNG'
    assert not photo_plan.detect('nie usuwaj tła z filmu')


def test_lift_shadows_without_clipping():
    src = Image.new('RGBA',(120,90),(52,53,51,200))
    src.paste((235,235,235,200),(0,0,20,90))
    work = retouch.render(src,[('auto_photo',None)])
    assert 52 < work.getpixel((70,50))[1] < 105
    assert work.getpixel((9,50))[1] < 255
    assert work.getchannel('A').getextrema()==(200,200)
