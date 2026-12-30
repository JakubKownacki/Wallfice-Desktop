"""Render short local movies, edit using Qt events and decode the exported MP4."""
import hashlib
from pathlib import Path
import wave
from unittest.mock import patch

import av
import numpy as np
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog

from wallfice.office import media_tracks as tracks, voice
from wallfice.ui.design.media import Media
from wallfice.ui.design.media_preview import preview_sound
from wallfice.ui.timeline import Movie

app = QApplication.instance() or QApplication([])
example = Path(__file__).resolve().parents[1] / "examples/Napisy/polski.mp4"


@pytest.fixture
def silent(tmp_path):
    p=tmp_path/"Bez dźwięku.mp4"
    with av.open(str(p),"w") as out:
        s=out.add_stream("libx264",rate=12)
        s.width,s.height=480,270
        s.pix_fmt="yuv420p"
        for i in range(48):
            f=av.VideoFrame.from_ndarray(np.full((270,480,3),i,dtype="uint8"),format="rgb24")
            for packet in s.encode(f):out.mux(packet)
        for packet in s.encode():out.mux(packet)
    return p


def close(dialog):
    dialog.modified=False
    dialog.reject()
    dialog.deleteLater()
    app.processEvents()


def drag(widget,p1,p2):
    QTest.mousePress(widget,Qt.LeftButton,pos=p1)
    QTest.mouseMove(widget,p2)
    QTest.mouseRelease(widget,Qt.LeftButton,pos=p2)
    QTest.qWait(85)


def test_drag_edit_play_export(silent,tmp_path):
    before=hashlib.sha256(silent.read_bytes()).digest()
    w=Media(None,silent)
    try:
        w.show()
        assert not w.auto.isEnabled()
        with patch.object(QInputDialog,"getText",return_value=("Próba",True)):w.manual()
        QTest.qWait(140)
        w.line.setFocus()
        w.line.selectAll()
        QTest.keyClicks(w.line,'Tekst na filmie')
        QTest.qWait(130)
        f=w.frame
        x,y,r,b=f.bounds
        pos=QPoint(round((x+r)*f.scale/2+f.picture.x()),round((y+b)*f.scale/2+f.picture.y()))
        drag(f,pos,f.rect().center())
        assert w.read()[0]["xy"]==pytest.approx([.5,.5],abs=.03)
        strip=w.strip
        drag(strip,QPoint(strip.width()//3,15),QPoint(strip.width()//3+strip.width()//8,15))
        row=w.read()[0]
        assert row["pl"]=="Tekst na filmie" and 475<=row["a"]<=525 and row["b"]-row["a"]==3000
        w.toggle()
        QTest.qWait(190)
        w.pause()
        assert w.slider.value()>row["a"] and not w.player.isActive()
        w.jump(-5000)
        assert not f.bounds
        w.seek(1000)
        assert f.bounds
        with patch.object(QFileDialog,"getExistingDirectory",return_value=str(tmp_path)):w.proceed()
        out=w.result/"Film_PL.mp4"
        assert out.is_file() and tracks.resume(w.result/"Transkrypcja.json",silent,4)[1]==w.read()
        with av.open(str(out)) as c:
            assert not c.streams.audio
            frames=list(c.decode(video=0))
            assert len(frames)==48
            assert frames[0].to_ndarray(format="gray").max()<100
            image=frames[12].to_ndarray(format="gray")
            ys,xs=np.where(image>140)
            assert abs(float(ys.mean())-135)<15 and abs(float(xs.mean())-240)<20
        assert hashlib.sha256(silent.read_bytes()).digest()==before
    finally:close(w)


def test_trim_and_navigation_do_not_overlap(silent):
    w=Media(None,silent)
    try:
        w.show()
        w.review("pl",[dict(a=0,b=1200,pl="Jeden"),dict(a=2000,b=3900,pl="Dwa")],["pl"])
        QTest.qWait(120)
        strip=w.strip
        drag(strip,QPoint(round(strip.width()*.3)-3,15),QPoint(round(strip.width()*.65),15))
        assert w.read()[0]["b"]==2000
        w.seek(2600)
        assert w.table.currentRow()==1 and w.line.text()=="Dwa"
        w.move_caption(.33,.25)
        assert w.read()[1]["xy"]==[.33,.25] and "xy" not in w.read()[0]
        w.reset_positions()
        assert all("xy" not in r for r in w.read())
    finally:close(w)


@pytest.mark.parametrize("value",[[0,1.1],[float("nan"),0],["2",1],[True,0],{},[]])
def test_bad_positions(value):
    with pytest.raises(ValueError):
        tracks.validate([dict(a=0,b=1000,pl="Tekst",xy=value)],["pl"],1500)


def test_narration_for_silent_clip(silent,tmp_path):
    def tone(rows,key,out,seconds,*args):
        with wave.open(str(out),"wb") as file:
            file.setparams((1,2,voice.RATE,0,"NONE",""))
            samples=9000*np.sin(np.arange(round(seconds*voice.RATE))*2*np.pi*440/voice.RATE)
            file.writeframes(samples.astype("<i2").tobytes())
    w=Media(None,silent)
    try:
        w.show()
        w.review("pl",[dict(a=0,b=2500,pl="Tekst")],["pl"])
        w.dubbing.setChecked(True)
        w.engine.setCurrentIndex(w.engine.findData("classic"))
        with patch.object(voice,"narrate",tone),patch.object(QFileDialog,"getExistingDirectory",return_value=str(tmp_path)):
            preview=w.voice_preview()
            samples=b"".join(preview(1,lambda:False))
            assert len(samples)==3*voice.RATE*4 and np.max(np.frombuffer(samples,dtype="<i2"))>5000
            w.proceed()
        out=w.result/"Film_lektor_PL.mp4"
        with av.open(str(out)) as video:
            assert video.streams.video and video.streams.audio
            assert max(abs(f.to_ndarray()).max() for f in video.decode(audio=0))>.12
    finally:close(w)


def test_from_timeline_preserves_edited_cut(tmp_path):
    w=Movie(None,[example])
    try:
        w.end.setValue(2.)
        seen=[]
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(tmp_path/"cut.mp4"),"")),patch.object(Media,"exec",lambda dialog:seen.append((dialog.path,dialog.seconds))):
            w.voice_editor()
        assert seen[0][0]==tmp_path/"cut.mp4" and abs(seen[0][1]-2)<.15
    finally:
        w.stop()
        w.dirty=False
        w.reject()
        w.deleteLater()


def test_natural_choice_and_cancel(silent):
    w=Media(None,silent)
    try:
        w.review("pl",[dict(a=0,b=2500,pl="Dzień dobry.",en="Hello.")],["pl","en"])
        w.dubbing.setChecked(True)
        assert w.engine.currentText().startswith("Gosia")
        w.engine.setCurrentIndex(w.engine.findData("darkman"))
        assert w.voice_args()[-1]=="darkman" and not w.pitch.isEnabled()
        w.preview.setCurrentIndex(1)
        assert w.engine.currentText().startswith("Alba")
        w.preview.setCurrentIndex(0)
        assert w.engine.currentText().startswith("Darkman")
        with patch("wallfice.ui.design.media.confirm",return_value=False), \
                patch("wallfice.office.natural.install") as install, \
                patch("wallfice.office.natural.missing",return_value=[("",10,"")]):
            assert w.voice_preview() is None
            install.assert_not_called()
        w.engine.setCurrentIndex(w.engine.findData("classic"))
        assert w.pitch.isEnabled() and w.voice_args()[-1]==""
    finally:close(w)

def test_short_preview_cannot_replace_whole_voice_track(silent,tmp_path):
    durations=[]
    def record(rows,key,out,seconds,*args):
        durations.append(seconds)
        with wave.open(str(out),"wb") as file:
            file.setparams((1,2,voice.RATE,0,"NONE",""))
            file.writeframes(bytes(round(seconds*voice.RATE)*2))
    w=Media(None,silent)
    try:
        w.show()
        w.review("pl",[dict(a=0,b=2500,pl="Tekst")],["pl"])
        w.dubbing.setChecked(True)
        w.engine.setCurrentIndex(w.engine.findData("classic"))
        with patch.object(voice,"narrate",record),patch.object(QFileDialog,"getExistingDirectory",return_value=str(tmp_path)):
            preview=w.voice_preview((1000,2000))
            assert len(b"".join(preview(1,lambda:False)))==voice.RATE*4
            w.proceed()
        assert durations==[1,4]
        with av.open(str(w.result/"Film_lektor_PL.mp4")) as video:
            assert video.streams.audio and abs(video.duration/av.time_base-4)<.2
    finally:close(w)
