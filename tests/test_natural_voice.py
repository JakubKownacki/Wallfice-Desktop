"""Small offline tests. The packaged model runs separately in check_voice.py."""
from hashlib import sha256
from pathlib import Path
import io
import wave
from unittest.mock import patch

import numpy as np
import pytest
from wallfice.office import guard, natural, voice


def test_catalog():
    assert natural.profile("pl","natural") == "gosia"
    assert natural.profile("pl","darkman") == "darkman"
    assert natural.profile("de","darkman") == "thorsten"
    assert natural.profile("en","natural") == "alba"
    assert natural.profile("es","natural") == "davefx"
    assert natural.profile("pl","classic") is None
    assert natural.profile("fr","natural") is None
    assert len(natural.files(["gosia","gosia","darkman"])) == 10


def test_only_consent_can_fetch(tmp_path):
    item=("https://files.pythonhosted.org/example.whl",3,sha256(b"abc").hexdigest())
    class Reply(io.BytesIO):
        def geturl(self):return item[0]
    with patch.object(natural,"root",return_value=tmp_path),patch.object(natural,"files",return_value=[item]), \
            patch.object(natural,"urlopen") as fetch,patch.object(guard,"offline",True):
        args=(["gosia"],lambda:False,lambda msg:None)
        with pytest.raises(ValueError):natural.install(*args)
        fetch.assert_not_called()
        target=natural.target(item)
        target.write_bytes(b"old")
        fetch.return_value=Reply(b"xyz")
        with pytest.raises(ValueError,match="SHA-256"):natural.install(*args,consent=True)
        assert not guard._transfer.get() and target.read_bytes()==b"old"
        fetch.return_value=Reply(b"abc")
        natural.install(*args,consent=True)
        assert target.read_bytes()==b"abc" and not guard._transfer.get()
        fetch.reset_mock()
        natural.install(*args,consent=True)
        fetch.assert_not_called()
        with pytest.raises(InterruptedError):natural.install(["gosia"],lambda:True,print,consent=True)
        fetch.assert_not_called()


def test_same_size_corruption_never_runs(tmp_path):
    item=("https://files.pythonhosted.org/engine.whl",3,sha256(b"abc").hexdigest())
    with patch.object(natural,"root",return_value=tmp_path),patch.object(natural,"files",return_value=[item]), \
            patch.object(natural.subprocess,"Popen") as process:
        natural.target(item).write_bytes(b"xyz")
        with pytest.raises(ValueError,match="SHA-256"):
            list(natural.render(["Test"],"gosia",160,lambda:False,print))
        process.assert_not_called()


def test_diction_timing_and_literal_text(tmp_path):
    def generate(lines,name,speed,stop,progress):
        assert lines==["Test","Dwa"] and name=="darkman"
        for _ in lines:yield (np.sin(np.arange(11025)*.1)*32766).astype("<i2")
    out=tmp_path/"test.wav"
    rows=[dict(a=400,b=1100,pl="[[Test]]"),dict(a=1300,b=2000,pl="Dwa")]
    with patch.object(natural,"render",generate):
        voice.narrate(rows,"pl",out,2,lambda:False,print,volume=150,variant="darkman")
        with wave.open(str(out)) as f:
            a=np.frombuffer(f.readframes(2*voice.RATE),dtype="<i2")
        assert len(a)==2*voice.RATE and 30000<max(a)<32767
        assert not a[:17640].any() and not a[44100:57330].any() and not a[-8000:].any()
        rows[0]["b"]=500
        with pytest.raises(ValueError,match="Wiersz 1"):
            voice.narrate(rows,"pl",out,2,lambda:False,print,variant="darkman")


def test_release_delayed_voice_library():
    import shutil
    remove = shutil.rmtree
    attempts = []
    def cleanup(folder):
        attempts.append(folder)
        if len(attempts) < 3:
            raise PermissionError("DLL still mapped")
        remove(folder)
    with patch.object(natural.shutil, "rmtree", cleanup), patch.object(natural.time, "sleep"):
        with natural._workspace() as folder:
            assert folder.is_dir()
    assert len(attempts) == 3 and not folder.exists()


def test_finish_voice_process():
    from unittest.mock import Mock
    process = Mock()
    process.poll.side_effect = [None, 0]
    natural._finish(process, True)
    process.stdin.close.assert_called_once()
    process.kill.assert_not_called()
    process = Mock()
    process.poll.return_value = None
    natural._finish(process, False)
    process.kill.assert_called_once()
    process.wait.assert_called_once()


def test_voice_redirect_requires_tls():
    with pytest.raises(ValueError, match="HTTPS"):
        natural._SecureRedirect().redirect_request(None, None, 301, "", {}, "http://example.org")


def test_gosia_default_and_polish_words(tmp_path):
    from wallfice.office import atelier_media as ad
    with patch.object(natural, 'missing', return_value=[]), patch.object(ad, 'clips') as synth:
        synth.return_value = [np.zeros(3000, dtype='<i2')]*2
        text = 'Spotkajmy się o 22:05. Koszt np. 20 m² to 1 299,50 zł.'
        _, cues = ad.narration(dict(text=text), lambda: False, lambda _: None)
        assert synth.call_args.args[1] == 'gosia'
        assert ' '.join(x[2] for x in cues) == text
        assert synth.call_args.args[0] == [
            'Spotkajmy się o dwudziestej drugiej zero pięć.',
            'Koszt na przykład dwadzieścia metrów kwadratowych to tysiąc dwieście dziewięćdziesiąt dziewięć złotych i pięćdziesiąt groszy.']
        ad.narration(dict(text=text, engine=0), lambda: False, lambda _: None)
        assert synth.call_args.args[1] == ''
    with patch.object(natural, 'missing', return_value=[object()]):
        assert natural.polish_default() == 0
