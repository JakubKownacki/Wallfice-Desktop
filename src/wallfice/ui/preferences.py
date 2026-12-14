from PySide6.QtCore import QDate,Qt
from PySide6.QtWidgets import QFormLayout,QDialog,QLineEdit,QDateEdit,QPlainTextEdit,QMessageBox
from wallfice.office import preferences
from .results import label,btn

def rules(parent,store,p,contact,defaults=None):
    if not contact:
        QMessageBox.information(parent,"Pamięć firmy","Wybierz jednego zapisanego klienta. Nowy kontakt możesz dodać w sekcji Klienci.")
        return
    code=contact["code"]
    fields=preferences.get(store,p,code,True)
    fields.update(defaults or {})
    dlg=QDialog(parent)
    dlg.setWindowTitle("Ustalenia · "+contact["name"])
    dlg.resize(510,410)
    form=QFormLayout(dlg)
    note=label("Reguły działają tylko dla tego kontaktu w tym projekcie. Puste pole pozostawia decyzję użytkownikowi.")
    note.setWordWrap(True)
    form.addRow(note)
    controls={}
    for key,title in [("margin","Marża w %"),("delivery","Transport netto łącznie"),("currency","Waluta transportu"),("place","Miejsce dostawy")]:
        controls[key]=QLineEdit(fields.get(key,"PLN" if key=="currency" else ""))
        form.addRow(title,controls[key])
    signature=QPlainTextEdit()
    signature.setPlainText(fields.get("signoff",""))
    signature.setMaximumHeight(90)
    form.addRow("Podpis w odpowiedziach",signature)
    expiry=QDateEdit()
    expiry.setCalendarPopup(True)
    expiry.setDisplayFormat("dd.MM.yyyy")
    expiry.setDate(QDate.fromString(fields["until_day"],"yyyy-MM-dd") if "until_day" in fields else QDate.currentDate().addMonths(3))
    form.addRow("Ważne do",expiry)
    def accept():
        try:
            preferences.save(store,p,code,**{k:c.text().strip() for k,c in controls.items()},
                             signoff=signature.toPlainText(),until_day=expiry.date().toString("yyyy-MM-dd"))
            dlg.accept()
        except ValueError as exc:QMessageBox.warning(dlg,"Sprawdź regułę",str(exc))
    def clear():
        if QMessageBox.question(dlg,"Zapomnij","Usunąć zapisane reguły tego kontaktu?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
            preferences.forget(store,p,code)
            dlg.accept()
    form.addRow(btn("Zapomnij reguły",clear),btn("Zatwierdź i zapamiętaj",accept))
    dlg.exec()

