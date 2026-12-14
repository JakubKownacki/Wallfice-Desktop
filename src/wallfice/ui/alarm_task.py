"""Opt-in, per-login check. No command from a file or from AI is executed."""
from pathlib import Path
import os,sys,subprocess,sqlite3
from PySide6.QtWidgets import QSystemTrayIcon
from PySide6.QtCore import QTimer
from .dom_widgets import confirm,notice
from wallfice.office import planner
TASK='Wallfice-1.2.1-Calendar'
def scheduled(args):
    tool=Path(os.environ['SystemRoot'])/'System32'/'schtasks.exe'
    return subprocess.run([str(tool),*args,'/TN',TASK],capture_output=True,timeout=12,creationflags=subprocess.CREATE_NO_WINDOW)
def settings(w):
    if sys.platform!='win32':return notice(w,'Harmonogram wymaga instalacji w Windows.')
    from wallfice.storage.workspace import default_home
    exe=Path(sys.executable).parent.parent/'Wallfice.exe'
    if not exe.is_file():raise ValueError('Uruchom program z zainstalowanego wydania.')
    enabled=scheduled(['/Query']).returncode==0
    if not enabled and (default_home()/'start.lock').exists():raise ValueError('Po założeniu blokady startu przypomnienia działają tylko w otwartym Wallfice.')
    text='Zadanie jest zarejestrowane. Usunąć je z Harmonogramu Windows?' if enabled else 'Dodać do Harmonogramu Windows sprawdzanie terminów co 5 minut po zalogowaniu? Działa również po zamknięciu programu. Powiadomienie pokazuje tylko liczbę spraw. Blokada startu i wyłączenie powiadomień w Wallfice zatrzymają odczyt.'
    if not confirm(w,text):return
    cmd=['/Delete','/F'] if enabled else ['/Create','/SC','MINUTE','/MO','5','/TR','"'+str(exe)+'" --alarm-check','/IT','/RL','LIMITED']
    if scheduled(cmd).returncode or (scheduled(['/Query']).returncode==0)==enabled:raise ValueError('Nie potwierdzono zmiany. Sprawdź zadanie '+TASK+' i uprawnienia w Harmonogramie Windows.')
    notice(w,'Usunięto harmonogram.' if enabled else 'Potwierdzono rejestrację zadania. Włącz też powiadomienia w kalendarzu i ustawieniach Windows.')
def check(app,root):
    from wallfice.office.backup import active_home
    if (root/'start.lock').exists() or not QSystemTrayIcon.isSystemTrayAvailable() or not QSystemTrayIcon.supportsMessages():return 0
    p=active_home(root)/'workspace.sqlite'
    if not p.is_file():return 0
    try:
        db=sqlite3.connect(p.as_uri()+'?mode=rw',uri=True,timeout=1);db.row_factory=sqlite3.Row
        try:
            pref=db.execute("SELECT value FROM hub_setting WHERE project=0 AND key='personal_alerts'").fetchone()
            if pref and pref[0]!='1':return 0
            n=planner.claim(db)
        finally:db.close()
    except sqlite3.Error:return 1
    if not n:return 0
    tray=QSystemTrayIcon(app.windowIcon());tray.show()
    tray.showMessage('Wallfice',f'Sprawy wymagające uwagi · {n}. Otwórz kalendarz.')
    QTimer.singleShot(13000,app.quit)
    return app.exec()

