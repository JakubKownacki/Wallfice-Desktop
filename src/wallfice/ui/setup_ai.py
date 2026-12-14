"""Install the pinned model into this profile after an explicit local choice."""
from pathlib import Path
import json,shutil,os
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QPushButton,QMessageBox
from ..ai import engine
from . import comparison

def signature(p):
    stat=p.stat()
    return [str(p.resolve()),stat.st_size,stat.st_mtime_ns,engine.SHA,engine.BUILD]

def state(home,p):
    try:
        if not p.is_file():
            part=home/'models'/(engine.MODEL+'.part')
            if part.exists():return f'Wznów AI · {part.stat().st_size/1e6:.0f} MB'
            return 'Bez modelu AI'
        if not p.stat().st_size:return 'Pusty model'
        if p.stat().st_size < 2_490_000_000 or p.stat().st_size>2_510_000_000:return 'Niewłaściwy rozmiar GGUF'
        s=signature(p)
        if json.loads((home/'tested-model.json').read_text('utf8'))==s:return 'AI · test zaliczony'
    except (OSError,ValueError):pass
    return 'AI · sprawdź model'

def test(home,p,cancel,progress):
    stamp=signature(p)
    with engine.Server(p,cancel,progress,os.environ.get('WALLFICE_LLAMA_SERVER') or None) as instance:
        progress('Sprawdzam datę, kwotę i cytat na fikcyjnym rachunku…')
        msg=engine.probe_answer(instance)
    engine.check(cancel)
    if signature(p)!=stamp:raise ValueError('Plik zmienił się w czasie próby.')
    from ..office.backup import atomic_text
    atomic_text(home/'tested-model.json',json.dumps(stamp))
    return msg

def start(w,folder=None,source=None):
    home=w.store.home
    current=comparison.model_path(home)
    local=Path(source) if source else (Path(folder)/engine.MODEL if folder else None)
    if local and not local.is_file():local=None
    d=QDialog(w);d.setWindowTitle('Wallfice   /   Lokalne AI');d.setMinimumWidth(505)
    lay=QVBoxLayout(d);lay.setSpacing(12);lay.setContentsMargins(26,22,26,22)
    def info(txt,bold=False):
        t=QLabel(txt);t.setWordWrap(True)
        if bold:t.setStyleSheet('font-size:19px;font-weight:600;')
        lay.addWidget(t)
    info('Jak chcesz korzystać z Wallfice?',True)
    info('Edytory oraz rozpoznawanie i tłumaczenie napisów PL / EN są gotowe do pracy offline. Do pisania i analizy tekstów możesz dodać Qwen3 4B.')
    info(f'Na dysku profilu jest {shutil.disk_usage(home).free/1e9:.2f} GB wolnego miejsca. Model zajmuje około 2,50 GB. Zawartość pliku i działanie silnika sprawdzimy automatycznie.')
    def choose(txt,k):
        b=QPushButton(txt);b.setMinimumHeight(36);lay.addWidget(b);b.clicked.connect(lambda:d.done(k))
    if current.is_file():choose('Sprawdź model zapisany na tym komputerze',2)
    if local:choose('Skopiuj i sprawdź model z nośnika bez internetu',3)
    if not source:
        info('Pobranie z huggingface.co (Unsloth) wymaga jednorazowego połączenia. Nie zmieni ustawień offline ani dostępu do Twoich plików.')
        choose('Zgadzam się na pobranie modelu  ·  2,50 GB',4)
    choose('Przejdź do edytorów bez zmian',0)
    action=d.exec();d.deleteLater()
    if action not in (2,3,4):return
    def task(c,p):
        path=current if action==2 else engine.download(home,c,p,consent=action==4,local=local if action==3 else None)
        return path,test(home,path,c,p)
    def finish(result):
        p,msg=result
        comparison.save_path(home,p)
        if getattr(w,"dom",None):w.dom.start.side.refresh()
        w.notify(msg)
        QMessageBox.information(w,'Lokalne AI',msg)
    comparison.run_job(w,w,'Przygotowanie lokalnego AI',task,finish)

