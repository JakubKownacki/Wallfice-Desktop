"""Review costs, select a source and approve a consistent set of client documents."""
from decimal import Decimal
from PySide6.QtCore import Qt
import re
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout,
    QInputDialog, QLineEdit, QMessageBox, QPlainTextEdit, QVBoxLayout)
from wallfice.domain.language import fold
from wallfice.editors.files import write_file
from wallfice.office import prices, quotes
from wallfice.office.quotes import bundle_requested
from .results import label,btn
from .word_paper import pdf_bytes

def view_package(office, sheet):
    w=office.w
    row=w.store.db.execute("""SELECT q.*,d.title,d.revision AS doc_rev,p.revision AS pdf_rev,s.revision AS sheet_rev
        FROM quote_exports q JOIN editor_files d ON d.id=q.document AND d.project=q.project
        JOIN editor_files p ON p.id=q.pdf AND p.project=q.project
        JOIN sheet_drafts s ON s.id=q.sheet AND s.project=q.project
        WHERE q.project=? AND q.sheet=?""",(w.project,sheet)).fetchone()
    if not row:
        return
    dlg=QDialog(w)
    dlg.setWindowTitle("Dokumenty oferty")
    box=QVBoxLayout(dlg)
    box.addWidget(label(row["title"],"title"))
    box.addWidget(label("Wiadomość zawiera PDF z chwili utworzenia oferty. Późniejsze edycje plików są oddzielnymi wersjami."))
    from email import policy
    from email.parser import BytesParser
    message=BytesParser(policy=policy.default).parsebytes(row["mail"])
    preview=QPlainTextEdit(message.get_body(preferencelist=("plain",)).get_content())
    preview.setReadOnly(True)
    box.addWidget(preview)
    controls=QHBoxLayout()
    box.addLayout(controls)
    for name,kind,field in [("Wycena XLSX","xlsx","sheet"),("Oferta DOCX","docx","document"),("PDF","pdf","pdf")]:
        controls.addWidget(btn(name,lambda k=kind,i=row[field]:office.simple.open_saved(k,i)))
    decks=w.store.db.execute("SELECT * FROM deck_links WHERE project=? AND sheet=?",(w.project,sheet)).fetchone()
    if decks:
        slides=QHBoxLayout()
        box.addLayout(slides)
        for key,title in [("client","Prezentacja dla klienta"),("internal","Wewnętrzna z kosztami")]:
            slides.addWidget(btn(title,lambda k=key:office.simple.open_saved("pptx",decks[k])))
    from .customer import review
    check=btn("Oczami klienta · sprawdź i zapisz EML lub ZIP",lambda:review(dlg,w.store,w.project,sheet))
    check.setObjectName("primary")
    box.addWidget(check)
    from wallfice.office import hub
    has_previous=w.store.db.execute("SELECT previous FROM hub_deal WHERE project=? AND sheet=? AND active=1",(w.project,sheet)).fetchone()
    if has_previous and has_previous[0]:
        def undo():
            if QMessageBox.question(dlg,"Cofnij","Przywrócić poprzedni pakiet jako aktywny? Obie wersje pozostaną dostępne.")==QMessageBox.Yes:
                try:hub.rollback(w.store,w.project,sheet)
                except ValueError as exc:
                    QMessageBox.warning(dlg,"Oferta",str(exc))
                    return
                dlg.accept()
                office.refresh()
        box.addWidget(btn("Przywróć poprzedni pakiet",undo))
    dlg.resize(700,420)
    dlg.exec()

def prepare_quote(office,prompt,task):
    from .simple_home import CommandProgress
    w=office.w
    project=w.project
    progress=CommandProgress(office.simple)
    progress.work(lambda store,stop:quotes.candidates(store,project,task,stop),progress.complete)
    progress.exec()
    rows=progress.output
    progress.deleteLater()
    if not rows or w.project!=project:
        return
    dlg=QDialog(w)
    dlg.setWindowTitle("Oferta dla klienta")
    dlg.resize(730,610)
    layout=QVBoxLayout(dlg)
    layout.addWidget(label("Od kosztorysu do wiadomości","title"))
    layout.addWidget(label(f'Zakres · {task.folder or "bieżący projekt"}   /   Ilość · '+quotes.quantity_text(rows[0])))
    layout.addWidget(label("Ceny jednostkowe netto od najniższej w każdej walucie. Sprawdź, czy pozycje są porównywalne.","sub"))
    groups={(fold(r["name"]),r["currency"],r["basis"],r["unit"]) for r in rows}
    if len(groups)>1:
        layout.addWidget(label("Różne produkty, waluty lub jednostki. Porównaj specyfikację i kurs. Wybierz pozycję ręcznie."))
    choice=QComboBox()
    for r in rows:
        choice.addItem(f'{r["file"]} · {r["name"]} · {quotes.money(r["price"])} {r["currency"]}')
    layout.addWidget(choice)
    evidence=label("")
    layout.addWidget(evidence)
    form=QFormLayout()
    layout.addLayout(form)
    from wallfice.office import hub
    client=QLineEdit(hub.client_name(prompt))
    from PySide6.QtWidgets import QCompleter
    names=hub.contacts(w.store,project)
    completer=QCompleter([c["name"] for c in names],dlg)
    completer.setCaseSensitivity(Qt.CaseInsensitive)
    client.setCompleter(completer)
    client.setMaxLength(100)
    client.setPlaceholderText("Opcjonalnie")
    margin_text,delivery_text=quotes.inputs(prompt)
    margin=QLineEdit(margin_text or ("" if "marz" in fold(prompt) or "narzut" in fold(prompt) else "0"))
    delivery=QLineEdit(delivery_text or ("" if re.search("transport|dostaw[ae]",fold(prompt)) else "0"))
    from wallfice.office import preferences
    from .preferences import rules
    def load_rules():
        c=preferences.find(w.store,project,name=client.text())
        if not c or choice.currentIndex()<0:
            QMessageBox.information(dlg,"Pamięć firmy","Wybierz pozycję i jednego klienta z kartoteki.")
            return
        pref=preferences.get(w.store,project,c["code"])
        if not pref:
            rules(dlg,w.store,project,c)
            pref=preferences.get(w.store,project,c["code"])
        if not pref:return
        code=rows[choice.currentIndex()]["currency"]
        if pref["delivery"] and pref["currency"]!=code:
            QMessageBox.warning(dlg,"Inna waluta","Warunki transportu są w innej walucie. Nie zmieniono wyceny.")
            return
        changes=[(ctrl,pref[key],title) for ctrl,key,title in ((margin,"margin","Marża %"),(delivery,"delivery","Transport "+code),(place,"place","Dostawa")) if pref[key] and ctrl.text()!=pref[key]]
        if not changes:return
        prompt="\n".join(f"{title} · {ctrl.text() or '—'} → {v}" for ctrl,v,title in changes)
        if QMessageBox.question(dlg,"Zastosować ustalenia do oferty?",prompt,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
            for ctrl,val,_ in changes:ctrl.setText(val)
    def remember():
        if choice.currentIndex()>=0:
            rules(dlg,w.store,project,preferences.find(w.store,project,name=client.text()),
                  dict(margin=margin.text(),delivery=delivery.text(),currency=rows[choice.currentIndex()]["currency"],place=place.text()))
    actions=QHBoxLayout()
    actions.addWidget(client,1)
    actions.addWidget(btn("Użyj ustaleń",load_rules))
    actions.addWidget(btn("Zapamiętaj…",remember))
    form.addRow("Odbiorca do eksportu",actions)
    place=QLineEdit()
    place.setMaxLength(130)
    place.setPlaceholderText("Do uzgodnienia")
    form.addRow("Miejsce dostawy",place)
    terms=label("","sub")
    terms.setTextFormat(Qt.PlainText)
    def client_changed():
        matches=[c for c in names if c["name"].casefold()==client.text().strip().casefold()]
        terms.setText(("Warunki do sprawdzenia · "+matches[0]["terms"][:350]) if len(matches)==1 and matches[0]["terms"] else "")
        terms.setVisible(bool(terms.text()))
    client.textChanged.connect(client_changed)
    form.addRow(terms)
    client_changed()
    form.addRow("Marża w % ceny sprzedaży",margin)
    form.addRow("Transport netto łącznie",delivery)
    if delivery_text and rows[0]["currency"]!="PLN":delivery.clear()
    logo=QLineEdit()
    logo.setReadOnly(True)
    logo.setPlaceholderText("Bez logo")
    def pick():
        path,_=QFileDialog.getOpenFileName(dlg,"Logo firmy","","Obrazy (*.png *.jpg *.jpeg)")
        if path:
            logo.setText(path)
    line=QHBoxLayout()
    line.addWidget(logo)
    line.addWidget(btn("Wybierz…",pick))
    line.addWidget(btn("Usuń",logo.clear))
    form.addRow("Logo na ofercie",line)
    amount=label("","paneTitle")
    layout.addWidget(amount)
    layout.addWidget(label("Szkic wiadomości z PDF · przeliczanie zachowa Twoje dopiski.","sub"))
    mail=QPlainTextEdit()
    layout.addWidget(mail)
    def values():
        if choice.currentIndex()<0:raise ValueError("Wybierz pozycję oferty.")
        fields=[box.text().strip().replace(",",".") for box in (delivery,margin)]
        if any(not re.fullmatch(r"\d{1,11}(?:\.\d{1,2})?",t) for t in fields):
            raise ValueError("Uzupełnij transport i marżę. Wpisz 0, jeśli chcesz je pominąć.")
        return quotes.calculate(rows[choice.currentIndex()],*fields)
    generated=""
    last_currency=rows[0]["currency"]
    def refresh(*args):
        nonlocal last_currency,generated
        if choice.currentIndex()<0:
            evidence.setText("Wybierz produkt z listy.")
            save.setEnabled(False)
            return
        row=rows[choice.currentIndex()]
        if row["currency"]!=last_currency:
            last_currency=row["currency"]
            delivery.clear()
        form.labelForField(delivery).setText("Transport netto · "+last_currency)
        evidence.setTextFormat(Qt.PlainText)
        evidence.setText(row["label"]+"  ·  "+row["quote"][:300])
        try:
            v=values()
            amount.setText(f'Zakup {quotes.money(v.material)}  ·  Koszt {quotes.money(v.material+v.delivery)}  ·  Netto {quotes.money(v.value)} {row["currency"]}  ·  Różnica {quotes.money(v.value-v.material-v.delivery)}')
            updated=quotes.body(row,v)
            merged=quotes.refresh_text(mail.toPlainText(),generated,updated)
            if merged!=mail.toPlainText():mail.setPlainText(merged)
            generated=updated
            save.setEnabled(True)
        except ValueError as exc:
            amount.setText(str(exc))
            save.setEnabled(False)
    def approve():
        try:
            v=values()
            try:quotes.validate_mail(mail.toPlainText(),rows[choice.currentIndex()],v)
            except ValueError as exc:
                amount.setText("Sprawdź ofertę · "+str(exc))
                mail.setFocus()
                return
            if w.project!=project:
                raise ValueError("Zmieniono projekt. Uruchom polecenie ponownie.")
            sheet,_,_=quotes.save(w.store,project,rows,choice.currentIndex(),v,client.text().strip(),
                                   logo.text(),mail.toPlainText(),pdf_bytes,task.folder,place=place.text())
        except Exception as exc:
            QMessageBox.warning(dlg,"Sprawdź ofertę",str(exc))
            return
        dlg.accept()
        office.refresh()
        view_package(office,sheet)
    save=btn("Utwórz XLSX, DOCX, PDF, dwie prezentacje i szkic e-maila",approve)
    save.setObjectName("primary")
    layout.addWidget(save)
    if len(groups)>1:choice.setCurrentIndex(-1)
    choice.currentIndexChanged.connect(refresh)
    margin.textChanged.connect(refresh)
    delivery.textChanged.connect(refresh)
    refresh()
    return bool(dlg.exec())

def review_prices(parent,store,p,book,*,for_offer=False):
    issues=prices.review(store,p,book,included_only=for_offer)
    if not issues:
        if not for_offer:
            QMessageBox.information(parent,"Ceny","Brak zmian w powiązanych źródłach w ostatnim odczycie.")
        return True
    updates={}
    for issue in issues:
        new=issue.replacement
        question=QMessageBox(parent)
        question.setWindowTitle("Sprawdź źródło kosztorysu")
        question.setTextFormat(Qt.PlainText)
        question.setText(f"{issue.file} · {issue.name}\nŹródło jest zmienione lub niedostępne.")
        details=f'W kosztorysie · {issue.price} {issue.currency}\n{issue.quote[:300]}'
        accept=None
        if new:
            details+=f'\n\nNowy odczyt · {new["price"]} {issue.currency}\n{new["quote"][:300]}'
            if isinstance(issue.quantity,(int,float,Decimal)):
                old_sum=prices.total(issue.quantity,issue.price)
                new_sum=prices.total(issue.quantity,new["price"])
                details+=f'\nWartość · {quotes.money(old_sum)} → {quotes.money(new_sum)} {issue.currency}'
            accept=question.addButton("Zastosuj nową cenę",QMessageBox.AcceptRole)
        question.setInformativeText(details)
        keep=question.addButton("Zachowaj dotychczasową",QMessageBox.ActionRole)
        cancel=question.addButton("Anuluj",QMessageBox.RejectRole)
        question.setDefaultButton(cancel)
        question.exec()
        if question.clickedButton() is keep:
            continue
        if not accept or question.clickedButton() is not accept:
            return False
        updates.update(issue.edits())
    if updates:
        if prices.review(store,p,book,included_only=for_offer)!=issues:
            raise ValueError("Ceny zmieniły się podczas weryfikacji. Sprawdź je ponownie.")
        book.set_cells(updates)
        if hasattr(parent,"book") and parent.book is book:
            parent.changed()
            parent.flush()
    return True
