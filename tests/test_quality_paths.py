"""Behavioural QA for standalone Windows distribution paths, entirely offline."""
from hashlib import sha256
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from wallfice.ai import engine
from wallfice import speech_part
from wallfice.ui import assist_home,office


def test_update_requires_manual_install_without_update_helper():
    with patch.object(office.QMessageBox,'information') as show, patch('subprocess.Popen') as child:
        office.Office.update_release(None)
        show.assert_called_once()
        assert 'zamknij program' in show.call_args.args[2]
        child.assert_not_called()


@pytest.mark.parametrize("split",[False,True])
def test_offline_kit_copy_check_and_cancel(tmp_path,monkeypatch,split):
    # Exercise copy and checksum on small bytes. This does not start Qwen or install anything.
    root=tmp_path/'copies'
    root.mkdir()
    model=tmp_path/'test.gguf'
    model.write_bytes(b'local-fixture')
    installer=tmp_path/(speech_part.SETUP if split else 'Wallfice-1.3.4-Windows-x64.exe')
    installer.write_bytes(b'copy-only')
    app=SimpleNamespace(store=SimpleNamespace(home=tmp_path),h=SimpleNamespace(w=None))
    monkeypatch.setattr(assist_home.comparison,"model_path",lambda *_:model)
    monkeypatch.setattr(assist_home.QFileDialog,"getOpenFileName",lambda *_:(str(installer),''))
    monkeypatch.setattr(assist_home.QFileDialog,"getExistingDirectory",lambda *_:str(root))
    monkeypatch.setattr(assist_home,"confirm",lambda *_:True)
    jobs=[]
    monkeypatch.setattr(assist_home.comparison,"run_job",lambda w,h,t,job,done:jobs.append(job))
    assist_home.kit(app)
    assert len(jobs)==1
    job=jobs[0]
    if split:
        with pytest.raises(ValueError,match='Umieść'):
            job(Event(),lambda _:None)
        volume=tmp_path/speech_part.VOLUME
        volume.write_bytes(b'damaged')
        with pytest.raises(ValueError,match='SHA-256'):
            job(Event(),lambda _:None)
        volume.write_bytes(b'test-volume')
        monkeypatch.setattr(speech_part,'SIZE',volume.stat().st_size)
        monkeypatch.setattr(speech_part,'SHA256',sha256(volume.read_bytes()).hexdigest())
    with pytest.raises(ValueError,match='SHA-256'):
        job(Event(),lambda _:None)
    assert not list(root.iterdir())
    monkeypatch.setattr(engine,'SHA',sha256(model.read_bytes()).hexdigest())
    stop=Event()
    def cancel_during_copy(msg):
        if msg.startswith('Kopiuję'):
            stop.set()
    with pytest.raises(InterruptedError):
        job(stop,cancel_during_copy)
    assert not list(root.iterdir())
    dest=job(Event(),lambda _:None)
    assert (dest/engine.MODEL).read_bytes()==model.read_bytes()
    assert (dest/installer.name).read_bytes()==installer.read_bytes()
    assert not list(dest.glob('*.part'))
    lines=(dest/'SHA256.txt').read_text('utf8').splitlines()
    assert len(lines)==(3 if split else 2)
    if split:
        assert (dest/volume.name).read_bytes()==volume.read_bytes()
        assert volume.name in (dest/'Jak uruchomić.txt').read_text('utf-8-sig')
    for line in lines:
        digest,name=line.split('  ',1)
        assert sha256((dest/name).read_bytes()).hexdigest()==digest
