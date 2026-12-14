from pathlib import Path
import tempfile,os,sys
from PySide6.QtWidgets import QApplication,QPushButton
from PySide6.QtCore import QTimer
from unittest.mock import patch
from wallfice.ai import engine
from wallfice import __main__
with tempfile.TemporaryDirectory() as test:
    path=Path(test)/'USB test ę';path.mkdir()
    (path/engine.MODEL).write_bytes(b'placeholder')
    home=Path(test)/'czysty profil'
    os.environ['WALLFICE_HOME']=str(home)
    sys.argv=['Wallfice.exe','--setup-ai',str(path)]
    real=QApplication.exec
    checked=[]
    def inspect():
        w=QApplication.activeModalWidget()
        if not w:return QApplication.quit()
        buttons=[b for b in w.findChildren(QPushButton) if b.isVisible()]
        print(w.windowTitle(),[b.text() for b in buttons],flush=True)
        if all(any(t in b.text() for b in buttons) for t in ['bez internetu','bez zmian','Zgadzam się na pobranie']):
            next(b for b in buttons if 'bez zmian' in b.text()).click()
            checked.append(1)
        QTimer.singleShot(200,QApplication.quit)
    def started(app):
        QTimer.singleShot(1300,inspect)
        return real()
    with patch.object(QApplication,'exec',started),patch.object(engine,'urlopen',side_effect=AssertionError('zabroniony transfer')) as client:
        assert __main__.main()==0
        assert checked and home.exists() and not client.called and not list(home.rglob('*.gguf'))
    print('OK · nowy profil, ścieżka USB ze spacjami, pominięcie modelu bez pobrania.')
