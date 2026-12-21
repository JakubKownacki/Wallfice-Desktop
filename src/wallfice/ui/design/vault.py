"""Ephemeral password dialog. No remembered files, keys or unlock state."""
from pathlib import Path
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialog, QFileDialog, QVBoxLayout, QLineEdit
from ..dom_widgets import label, btn, row, edit, combo, notice, confirm
from .theme import bind


def show(parent):
    d = QDialog(parent)
    d.setWindowTitle("Wallfice   /   Sejf")
    bind(d, "")
    d.resize(490,408)
    box = QVBoxLayout(d)
    box.setContentsMargins(20,18,20,18)
    box.setSpacing(12)
    box.addWidget(label("Sejf · szyfruj lub otwórz kopię","title"))
    mode = combo(["Utwórz zaszyfrowaną kopię","Odszyfruj do nowego pliku"])
    box.addWidget(mode)
    box.addWidget(label("Do 64 MiB na plik. Sejf nie zapamiętuje hasła ani otwartych dokumentów. Po każdej operacji blokuje się automatycznie.", "mini", True))
    pw, again = edit("Hasło · minimum 12 znaków"), edit("Powtórz hasło")
    timer = QTimer(d)
    timer.setSingleShot(True)
    def clear():
        timer.stop()
        pw.clear()
        again.clear()
    timer.timeout.connect(clear)
    for field in (pw,again):
        field.setMaxLength(1024)
        field.setEchoMode(QLineEdit.Password)
        field.setAccessibleName(field.placeholderText())
        field.textEdited.connect(lambda *_: timer.start(90000))
        box.addWidget(field)
    def reset(i):
        clear()
        again.setVisible(i==0)
    mode.currentIndexChanged.connect(reset)
    box.addWidget(label("Zapisz hasło osobno. Bez niego nie odzyskasz pliku. Zachowaj drugą kopię .wfv na innym nośniku. Oryginał pozostanie na dysku bez zmian. Nie dodawaj go do indeksowanych folderów, jeśli ma pozostać poufny.", "mini", True))
    box.addStretch()
    def apply():
        from ...office.vault import transform
        unlock = bool(mode.currentIndex())
        if len(pw.text())<12 or (not unlock and pw.text()!=again.text()):
            return notice(d,"Sprawdź długość i powtórzenie hasła.")
        src = QFileDialog.getOpenFileName(d,"Wybierz plik","","Sejf (*.wfv)" if unlock else "Dokumenty (*)")[0]
        if not src or not pw.text():
            return
        if unlock and not confirm(d,"Nowy plik będzie czytelny bez hasła. Zapisz go w bezpiecznym folderze. Kontynuować?"):
            return
        name = "Dokument" if unlock else "Sejf.wfv"
        dst = QFileDialog.getSaveFileName(d,"Podaj nową nazwę z rozszerzeniem",str(Path(src).with_name(name)),
                                          "Dokumenty (*)" if unlock else "Sejf (*.wfv)")[0]
        if not dst or not pw.text():
            return
        try:
            transform(src,dst,pw.text(),unlock)
        except OSError:
            return notice(d,"Nie udało się zapisać kopii. Sprawdź dostęp i wolne miejsce.")
        finally:
            clear()
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.information(d,"Wallfice","Zapisano nową kopię. Sejf jest zablokowany.")
        d.accept()
    box.addLayout(row(btn("Zamknij",d.reject),None,btn("Wybierz plik…",apply,role="go")))
    try:
        d.exec()
    finally:
        clear()
        d.deleteLater()
