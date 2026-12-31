"""One sign-in dialog shared by first-run setup and connection settings."""
import json
import os
from pathlib import Path
import re
import sqlite3

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox,QDialog,QFileDialog,QFormLayout,
                               QLineEdit,QVBoxLayout,QWidget)
from wallfice.office import catalog,google_mail,sync
from .comparison import Worker

CLIENT_FILE = Path(__file__).resolve().parents[1] / "resources" / "google-desktop.json"


def configured_client(db):
    if CLIENT_FILE.is_file():
        return google_mail.client_params(json.loads(CLIENT_FILE.read_text("utf-8-sig")))
    row = db.execute("SELECT value FROM office_prefs WHERE name='oauth_client'").fetchone()
    if row:
        return google_mail.client_params({"installed": json.loads(row[0])})
    return None


class MailAccess(QDialog):
    def __init__(self,parent,office,project,*,password=False):
        super().__init__(parent)
        from .office import button, caption
        self.office,self.project=office,project
        self.db=office.w.store.db
        self.worker=None
        self.source_id=None
        self.leaving=False
        self.setWindowTitle("Połącz Gmail")
        self.setMinimumWidth(440)
        layout=QVBoxLayout(self)
        layout.addWidget(caption("Połącz Gmail","paneTitle"))
        layout.addWidget(caption("Po synchronizacji lokalne kopie trafią do projektu. Analiza i zapis szkicu są oddzielne. Wallfice nie wyśle odpowiedzi."))
        self.note=caption("")
        self.controls=QWidget()
        controls=QVBoxLayout(self.controls)
        controls.setContentsMargins(0,0,0,0)
        error=""
        try:
            self.params=configured_client(self.db) if not password else None
        except (ValueError,TypeError,AttributeError,OSError) as exc:
            self.params=None
            error="Nie udało się odczytać ustawień Google. Sprawdź plik klienta aplikacji komputerowej."
        self.oauth=button("Zaloguj się przez Google",self.login)
        self.oauth.setVisible(bool(self.params))
        controls.addWidget(self.oauth)
        if not self.params and not password:
            controls.addWidget(caption("W tej kopii nie skonfigurowano logowania wydawcy przez Google."))
            controls.addWidget(caption("Bez konta • wróć do Poczty projektu i wybierz Importuj EML. Kopia trafi do bieżącego projektu."))
            controls.addWidget(button("Wróć bez łączenia konta",self.reject))
            controls.addWidget(caption("Zaawansowane • własna konfiguracja konta","paneTitle"))
        self.pw_box=QWidget()
        form=QFormLayout(self.pw_box)
        form.setContentsMargins(0,0,0,0)
        self.email=QLineEdit()
        self.email.setPlaceholderText("adres@gmail.com")
        self.password=QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        form.addRow(caption("Jeśli Google udostępnia hasła aplikacji na Twoim koncie, utwórz jedno dla Wallfice."))
        form.addRow(button("Otwórz hasła aplikacji Google",lambda:QDesktopServices.openUrl(QUrl("https://myaccount.google.com/apppasswords"))))
        form.addRow("Adres Gmail",self.email)
        form.addRow("16-znakowe hasło aplikacji",self.password)
        self.remember=QCheckBox("Zapamiętaj dla mojego użytkownika Windows")
        self.remember.setChecked(False)
        self.remember.setEnabled(os.name=="nt")
        form.addRow(self.remember)
        form.addRow(button("Podłącz konto",self.connect_password))
        controls.addWidget(self.pw_box)
        self.pw_box.setVisible(not self.params)
        if self.params:
            controls.addWidget(button("Użyj hasła aplikacji",self.pw_box.show))
        if not password:
            controls.addWidget(button("Mam konfigurację Google OAuth…",self.choose_client))
        layout.addWidget(self.controls)
        layout.addWidget(self.note)
        self.note.setText(error or ("" if self.params or password else "Nie wpisuj zwykłego hasła konta Google."))
        self.cancel_button=button("Anuluj",self.reject)
        self.cancel_button.setAutoDefault(False)
        layout.addWidget(self.cancel_button)
        if self.params:
            QTimer.singleShot(0,self.login)

    def choose_client(self):
        path,_=QFileDialog.getOpenFileName(self,"Klient aplikacji komputerowej","","Google OAuth (*.json)")
        if not path:
            return
        try:
            self.params=google_mail.client_params(json.loads(Path(path).read_text("utf-8-sig")))
        except (ValueError,TypeError,AttributeError,OSError) as exc:
            self.note.setText("Niepoprawny plik klienta aplikacji komputerowej Google.")
            return
        self.oauth.show()
        self.login()

    def login(self):
        if self.worker or not self.params or self.leaving:
            return
        self.controls.setEnabled(False)
        self.note.setText("Otwieranie logowania w przeglądarce…")
        self.worker=Worker(self,lambda cancel,progress:google_mail.authorize(self.params,cancel.is_set,progress))
        self.worker.progress.connect(self.note.setText)
        self.worker.finished.connect(self.authorized)
        self.worker.start()

    def authorized(self):
        worker,self.worker=self.worker,None
        worker.deleteLater()
        self.controls.setEnabled(True)
        if self.leaving or worker.cancel.is_set():
            super().reject()
            return
        if worker.error:
            self.note.setText(worker.error)
            return
        addr,refresh=worker.result
        try:
            secret=sync.protected(refresh.encode()) if os.name=="nt" else None
            with self.db:
                idx=catalog.upsert_input(self.db,self.project,"google",addr,secret)
                self.db.execute("INSERT OR REPLACE INTO work_oauth VALUES(?,?)",(idx,json.dumps(self.params)))
                self.db.execute("INSERT OR REPLACE INTO office_prefs VALUES('oauth_client',?)",(json.dumps(self.params),))
            if secret is None:
                self.office.sessions[idx]=refresh
            else:
                self.office.sessions.pop(idx,None)
        except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:
            self.note.setText(str(exc))
            return
        self.source_id=idx
        self.accept()

    def connect_password(self):
        addr=self.email.text().strip().casefold()
        password="".join(self.password.text().split())
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",addr) or not re.fullmatch(r"[a-zA-Z0-9]{16}",password):
            self.note.setText("Sprawdź adres i wpisz 16 znaków hasła aplikacji Google.")
            return
        try:
            secret=sync.protected(password.encode()) if self.remember.isChecked() else None
            idx=catalog.subscribe(self.db,self.project,"gmail",addr,secret)
        except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:
            self.note.setText(str(exc))
            return
        if secret is None:
            self.office.sessions[idx]=password
        else:
            self.office.sessions.pop(idx,None)
        self.password.clear()
        self.source_id=idx
        self.accept()

    def reject(self):
        self.leaving=True
        if self.worker:
            self.worker.cancel.set()
            self.cancel_button.setEnabled(False)
            self.note.setText("Anulowanie logowania…")
            return
        super().reject()

    def closeEvent(self,event):
        if self.worker:
            event.ignore()
            self.reject()
        else:
            super().closeEvent(event)


def connect(parent,office,project,*,password=False):
    from wallfice.office import guard
    if guard.offline:
        from PySide6.QtWidgets import QMessageBox
        return QMessageBox.information(parent,"Poczta","Tryb offline. Zmień ustawienie w sekcji Prywatność.")
    dialog=MailAccess(parent,office,project,password=password)
    result=dialog.exec()
    ident=dialog.source_id if result==QDialog.Accepted else None
    dialog.deleteLater()
    if ident is not None:
        office.schedule(0)
    return ident
