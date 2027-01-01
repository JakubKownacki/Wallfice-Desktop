import numpy as np
from PIL import Image,ImageDraw
from wallfice.office import retouch,photo_plan,photo_lab


def test_translucent_strokes():
    for base,tint in [(0,155),(255,67)]:
        m=Image.new("L",(380,260))
        d=ImageDraw.Draw(m)
        d.ellipse((30,30,200,230),255)
        d.line((160,120,350,55),105,width=1)
        rgb=Image.composite(Image.new('L',m.size,tint),Image.new('L',m.size,base),m)
        result=retouch.render(rgb.convert('RGBA'),[('cut',('auto',36,None))])
        assert np.mean(abs(np.array(result.getchannel("A"),float)[(np.asarray(m)==105)&(np.arange(m.width)>202)]-105))<5
        assert result.getpixel((160,120))[3]==255  # shade printed inside the object


def test_grain_and_tiles():
    rng=np.random.default_rng(774)
    a=np.full((492,200,3),71,dtype='f')
    a[:,100:]=182
    source=Image.fromarray(np.uint8(a+rng.normal(0,14,a.shape)))
    assert 11<photo_lab.grain_sigma(source)<18
    out=np.asarray(photo_lab.reduce_grain(source,.55))
    assert np.abs(out-a).mean()<5
    assert np.abs(out[190:195]-a[190:195]).mean()<5
    assert out[:,100].mean()-out[:,99].mean()>96


def test_cv_intent():
    assert photo_plan.to_cv('Usuń tło ze zdjęcia i dodaj je do mojego CV')
    assert not photo_plan.to_cv('Usuń tło, nie dodawaj do CV')
    assert not photo_plan.to_cv('Popraw fotografię')


def test_cancel_before_second_tile_leaves_original_untouched():
    import pytest
    original=Image.new("RGB",(640,640),(128,96,72))
    checks=iter((False,False,True))
    with pytest.raises(InterruptedError):
        retouch.render(original,[('denoise',0)],cancel=lambda:next(checks))
    assert original.getextrema()==((128,128),(96,96),(72,72))


def test_mend_diagonal_scratch_round_brush():
    im=Image.new('RGBA',(200,200),(73,116,132,195))
    ImageDraw.Draw(im).line((77,77,123,123),fill=(255,0,0,195),width=3)
    im.putpixel((75,85),(25,40,130,13))
    original=im.tobytes()
    # Brush offset by one pixel, still covering the scratch.
    path=(5/200,[(75/199,74/199),(125/199,124/199)])
    fixed=retouch.mend(im,path)
    assert np.abs(np.asarray(fixed)[85:114,85:114,:3].astype(int)-[73,116,132]).max()<=2
    assert fixed.getpixel((75,85))==im.getpixel((75,85))
    assert fixed.getchannel('A').tobytes()==im.getchannel('A').tobytes()
    assert im.tobytes()==original
