import pytest
from wallfice.office import speech,atelier_media,dom_media

def test_punctuation_and_time():
    text="Spotkanie z prof. Kowalską o godz. 14:15. Wrócimy jutro."
    assert len(list(atelier_media.phrases(text)))==2
    assert len(speech.sentences([dict(a=20,b=4100,pl=text)],"pl"))==2
    assert atelier_media.pronounce("o 00:00")=="o północy"
    assert atelier_media.pronounce("2 kg i 12 km")=="dwa kilogramy i dwanaście kilometrów"
    assert atelier_media.pronounce("tel. 123 456 789").endswith("siedem osiem dziewięć")


def test_translate_alignment_and_punctuation():
    line=dict(a=50,b=11150,pl='Dziś spotkamy się w Warszawie, a jutro pojedziemy na południe.',
              en='We meet in Warsaw today, and tomorrow we head south.')
    rows=speech.short_cues([line])
    assert len(rows)==2 and rows[0]['b']==rows[1]['a']
    assert rows[-1]['b']==11150 and rows[0]['a']==50
    for key in ('pl','en'):
        assert rows[0][key].endswith(',')
        assert ' '.join(x[key] for x in rows)==line[key]


def test_bom_crlf_and_invalid_srt():
    rows=dom_media.captions('\ufeff1\r\n00:00:00,090 --> 00:00:01,010\r\nŻaba')
    assert rows==[(.09,1.01,'Żaba')]
    with pytest.raises(ValueError):
        dom_media.captions('00:02:90 --> 00:04:00\nŹle')


def test_contact_intent_midnight_and_inflection():
    assert atelier_media.pronounce("Zadzwoń pod numer +48 700-800-900").lower() == (
        "zadzwoń pod numer plus czterdzieści osiem siedem zero zero osiem zero zero dziewięć zero zero")
    for minute, value in [(1,'minutę'),(2,'dwie minuty'),(12,'dwanaście minut'),(22,'dwadzieścia dwie minuty')]:
        assert atelier_media.pronounce(f"o 00:{minute:02}") == value + " po północy"


def test_can_read_last_word_and_keep_all_translations():
    line = dict(a=220,b=900,pl="To jest szczególnie długi początek naszej rozmowy. Co?")
    rows = speech.sentences([line],"pl")
    assert len(rows)==2 and rows[-1]["b"]-rows[-1]["a"]>=300
    line.update(b=22400,en="An exceptionally long introduction to the conversation. What?",
                de="Eine ungewöhnlich lange Einleitung zu unserem Gespräch. Was?")
    cues=speech.short_cues([line],("en","pl","de"))
    for lang in ("en","pl","de"):
        assert " ".join(c[lang] for c in cues)==line[lang]
    assert all(x['b']==y['a'] for x,y in zip(cues,cues[1:]))
    with pytest.raises(ValueError):
        speech.short_cues([dict(line,b=0)])


def test_audio_threshold_tracks_hiss_not_tone(tmp_path):
    import numpy as np
    import wave
    path = tmp_path/"sample.wav"
    def threshold(data):
        with wave.open(str(path),"wb") as stream:
            stream.setparams((1,2,16000,0,'NONE',''))
            stream.writeframes((data*32767).astype('<i2').tobytes())
        return dom_media.background_level(path,0,1,lambda:False)
    assert threshold(np.random.default_rng(42).normal(0,.035,16000)) > -33
    assert threshold(.2*np.sin(np.arange(16000)*.3)) == -38
    assert threshold(np.zeros(16000)) == -38
    with pytest.raises(InterruptedError):
        dom_media.background_level(path,0,1,lambda:True)


def test_editor_explains_fast_cue_and_updates_count():
    from PySide6.QtWidgets import QApplication
    from wallfice.ui.caption_studio import CaptionStudio
    app=QApplication.instance() or QApplication([])
    line=dict(a=0,b=500,pl="Ten napis jest zdecydowanie za długi.",en="Long text.")
    dlg=CaptionStudio(None,dict(path="próba.wav",length=8,start=0,cues=[line]))
    assert "Skróć" in dlg.hint.text()
    dlg.table.item(0,1).setText("4")
    assert "Skróć" not in dlg.hint.text()
    dlg.add()
    assert "napisów 2" in dlg.info.text()
    dlg.table.item(1,0).setText("3")
    assert "poprzedniego" in dlg.hint.text()
    dlg.remove()
    assert "napisów 1" in dlg.info.text()
    dlg.deleteLater()
    app.processEvents()
