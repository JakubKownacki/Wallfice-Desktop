"""Commands operating on the selection, the current section or the project draft."""
from pathlib import Path
from datetime import date
import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor, QTextCharFormat, QTextOption, QColor
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QInputDialog, QLabel, QMessageBox, QTextBrowser, QVBoxLayout)
from docx.enum.text import WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from wallfice.editors import word, word_features as features, word_preview
from .word_canvas import editable


def require_edit(e):
    if e.views.currentIndex() or e.edit.isReadOnly() or e.edit.tracking:
        raise ValueError("Przejdź do edycji zwykłego akapitu i wyłącz śledzenie zmian tekstu.")


def span(e):
    require_edit(e)
    e.commit()
    cursor = e.edit.textCursor()
    doc = e.edit.document()
    first, last = (doc.findBlock(n) for n in (cursor.selectionStart(), cursor.selectionEnd()))
    if e.edit.index_for(first) != e.edit.index_for(last):
        raise ValueError("Wybierz tekst w jednym akapicie.")
    return (e.edit.index_for(first), e.edit.paragraph_offset(first,cursor.selectionStart()),
            e.edit.paragraph_offset(last,cursor.selectionEnd()))


def inline(e, factory):
    index, a, b = span(e)
    e.commit()
    doc = word.load(e.draft.data)
    paragraphs=word.paragraphs(doc) or [doc.add_paragraph()]
    paragraph=paragraphs[index]
    obj = factory(doc)
    if obj is None:
        return
    features.insert_inline(paragraph, a, b, obj)
    e.draft.change(word.saved(doc))
    e.refresh(index)
    block = e.edit.block_for(index)
    cursor = QTextCursor(block)
    cursor.setPosition(e.edit.position_in_paragraph(index,a+1))
    e.edit.setTextCursor(cursor)
    e.edit.setFocus()


def add_link(e):
    require_edit(e)
    title, ok = QInputDialog.getText(e, "Wstaw hiperłącze", "Tekst do wyświetlenia", text=e.edit.textCursor().selectedText())
    if not ok or not title.strip():
        return
    url, ok = QInputDialog.getText(e, "Wstaw hiperłącze", "Adres internetowy lub mailto:")
    if ok and url.strip():
        inline(e, lambda doc: features.hyperlink(doc, title, url.strip()))


def add_note(e):
    value, ok = QInputDialog.getMultiLineText(e, "Wstaw przypis dolny", "Treść przypisu")
    if ok and value.strip():
        inline(e, lambda doc: features.footnote(doc, value.strip()))


def add_picture(e):
    from io import BytesIO
    from wallfice.editors.files import read_file
    path, _ = QFileDialog.getOpenFileName(e, "Wstaw obraz", "", "Obrazy (*.png *.jpg *.jpeg)")
    if path:
        def make(doc):
            p = doc.add_paragraph()
            p.add_run().add_picture(BytesIO(read_file(path)), width=Cm(9))
            obj = p.runs[0]._r
            p._p.getparent().remove(p._p)
            return obj
        inline(e, make)


def add_break(e, kind):
    run = features.node("r")
    run.append(features.node("br", type=kind))
    inline(e, lambda doc: run)


def type_text(e, value):
    require_edit(e)
    e.edit.insertPlainText(value)
    e.edit.setFocus()


def choose_symbol(e):
    value, ok = QInputDialog.getItem(e, "Symbol", "Wybierz symbol lub wpisz własny",
        ["§", "©", "®", "™", "€", "±", "×", "÷", "→", "°", "½", "µ", "Ω"], 0, True)
    if ok and value:
        type_text(e, value)


def paragraph_indexes(e):
    require_edit(e)
    c = e.edit.textCursor()
    start, end = c.selectionStart(), c.selectionEnd()
    doc = e.edit.document()
    e.commit()
    return range(e.edit.index_for(doc.findBlock(start)),e.edit.index_for(doc.findBlock(max(start,end-1)))+1)


def paragraph_change(e, action):
    indexes = paragraph_indexes(e)
    c = e.edit.textCursor()
    pos, anchor = c.position(), c.anchor()
    def apply(doc):
        paragraphs = word.paragraphs(doc)
        for i in indexes:
            action(paragraphs[i].paragraph_format)
    e.mutate(apply)
    c = e.edit.textCursor()
    c.setPosition(anchor)
    c.setPosition(pos, QTextCursor.KeepAnchor)
    e.edit.setTextCursor(c)
    e.edit.setFocus()


def indent(e, amount):
    def set_indent(pf):
        pf.left_indent = Cm(max(0, min(15, (pf.left_indent.cm if pf.left_indent is not None else 0)+amount)))
    paragraph_change(e, set_indent)


def paragraph_form(e):
    indexes = paragraph_indexes(e)
    e.commit()
    pf = e.paras[indexes[0]].paragraph_format
    dialog = QDialog(e)
    dialog.setWindowTitle("Akapit")
    form = QFormLayout(dialog)
    inputs = {}
    for key, title, unit in (("left_indent","Wcięcie z lewej","cm"), ("right_indent","Wcięcie z prawej","cm"),
                              ("first_line_indent","Pierwszy wiersz","cm"), ("space_before","Odstęp przed","pt"),
                              ("space_after","Odstęp po","pt")):
        box = QDoubleSpinBox()
        box.setRange(-12 if key == "first_line_indent" else 0, 100 if unit == "pt" else 15)
        value = getattr(pf,key)
        box.setValue(getattr(value,unit) if value is not None else 0)
        box.setSuffix(" "+unit)
        form.addRow(title, box)
        inputs[key] = (box, Cm if unit=="cm" else Pt, box.value())
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    form.addRow(buttons)
    if dialog.exec() == QDialog.Accepted:
        def apply(pf):
            for key, (box, length, previous) in inputs.items():
                if box.value() != previous:
                    setattr(pf, key, length(box.value()))
        paragraph_change(e, apply)


def set_paper(e, name, size):
    def apply(doc):
        section = doc.sections[e.section(doc)]
        width, height = size
        if section.orientation == word.WD_ORIENT.LANDSCAPE:
            width, height = height, width
        section.page_width, section.page_height = Cm(width), Cm(height)
    e.mutate(apply)


def set_orientation(e, landscape):
    def apply(doc):
        s = doc.sections[e.section(doc)]
        if (s.orientation == word.WD_ORIENT.LANDSCAPE) != landscape:
            s.page_width, s.page_height = s.page_height, s.page_width
            s.orientation = word.WD_ORIENT.LANDSCAPE if landscape else word.WD_ORIENT.PORTRAIT
    e.mutate(apply)


def set_margins(e, values):
    def apply(doc):
        s = doc.sections[e.section(doc)]
        s.top_margin, s.bottom_margin, s.left_margin, s.right_margin = map(Cm, values)
    e.mutate(apply)


def symbol_marks(e):
    option = e.edit.document().defaultTextOption()
    marks = QTextOption.ShowTabsAndSpaces | QTextOption.ShowLineAndParagraphSeparators
    option.setFlags(option.flags() ^ marks)
    e.edit.document().setDefaultTextOption(option)
    e.edit.viewport().update()


def count(e):
    e.commit()
    value = "\n".join(word.text(p) for p in e.paras)
    selected = e.edit.textCursor().selectedText()
    lines = [f"Wyrazy: {len(value.split())}", f"Znaki ze spacjami: {len(value.replace(chr(10), ''))}",
             f"Znaki bez odstępów: {sum(not c.isspace() for c in value)}", f"Akapity: {len(e.paras)}"]
    if selected:
        lines.append(f"Wyrazy w zaznaczeniu: {len(selected.split())}")
    QMessageBox.information(e, "Statystyka wyrazów", "\n".join(lines))


def select_recipients(e):
    path, _ = QFileDialog.getOpenFileName(e, "Wybierz listę adresatów", "", "Lista adresatów (*.csv *.xlsx)")
    if path:
        rows = features.recipients(path)
        e.merge_sources[e.draft.id] = (Path(path).name, rows)
        e.status.setText(f"{Path(path).name} · adresatów: {len(rows)}")


def merge_rows(e):
    source = e.merge_sources.get(e.draft.id)
    if not source:
        raise ValueError("Najpierw wybierz listę adresatów w formacie CSV lub XLSX.")
    return source[1]


def add_merge_field(e):
    rows = merge_rows(e)
    key, ok = QInputDialog.getItem(e, "Wstaw pole korespondencji", "Kolumna z listy adresatów", list(rows[0]), 0, False)
    if ok:
        inline(e, lambda doc: features.field(f' MERGEFIELD "{key}" ', "«"+key+"»"))


def merge_preview(e):
    rows = merge_rows(e)
    i, ok = QInputDialog.getInt(e, "Podgląd wyników", f"Adresat (1–{len(rows)})", 1, 1, len(rows))
    if not ok:
        return
    e.commit()
    dialog = QDialog(e)
    dialog.setWindowTitle(f"Podgląd listu · adresat {i} z {len(rows)}")
    box = QVBoxLayout(dialog)
    view = QTextBrowser()
    box.addWidget(view)
    view.setHtml(word_preview.content(word.load(features.merged(e.draft.data, rows[i-1]))))
    dialog.resize(740, 620)
    dialog.exec()


def merge_finish(e):
    rows = merge_rows(e)
    e.commit()
    path, _ = QFileDialog.getSaveFileName(e, "Zakończ i scal do plików DOCX", "Listy.zip", "Archiwum ZIP (*.zip)")
    if path:
        features.merge_archive(e.draft.data, rows, path if path.lower().endswith(".zip") else path+".zip")
        e.status.setText(f"Zapisano spersonalizowane listy · {len(rows)}")


def template(e):
    from docx import Document
    from wallfice.editors.files import DocumentDraft
    name, ok = QInputDialog.getItem(e, "Nowy z szablonu", "Szablon", ["Pismo firmowe", "Protokół spotkania", "Raport"], 0, False)
    if not ok:
        return
    e.commit()
    doc = Document()
    doc.sections[0].page_width, doc.sections[0].page_height = Cm(21), Cm(29.7)
    if name == "Pismo firmowe":
        doc.add_paragraph("[Miejscowość], "+date.today().strftime("%d.%m.%Y"))
        doc.add_paragraph("[Nazwa i adres nadawcy]")
        doc.add_paragraph("[Nazwa i adres odbiorcy]")
        doc.add_heading("Dotyczy: [temat pisma]", 1)
        for line in ("Szanowni Państwo,", "[Treść pisma]", "Z poważaniem", "[Imię i nazwisko]"):
            doc.add_paragraph(line)
    else:
        doc.add_heading(name, 0)
        for title in (["Uczestnicy", "Porządek spotkania", "Ustalenia", "Następne kroki"] if name=="Protokół spotkania"
                      else ["Streszczenie", "Wyniki", "Wnioski"]):
            doc.add_heading(title, 1)
            doc.add_paragraph("[Wpisz treść]")
    e.draft = DocumentDraft(e.store, e.project, "docx", name, word.saved(doc))
    e.refresh()


def next_change(e, step):
    e.commit()
    count = len(e.paras)
    for n in range(1, count+1):
        i = (e.current_index + step*n) % count
        if any(c.tag in (qn("w:ins"), qn("w:del")) for c in e.paras[i]._p):
            e.views.setCurrentIndex(0)
            e.refresh(i)
            return
    e.status.setText("Dokument nie zawiera kolejnych zmian tekstu.")


def add_equation(e):
    require_edit(e)
    from PySide6.QtWidgets import QLineEdit
    dialog=QDialog(e)
    dialog.setWindowTitle("Wstaw równanie")
    form=QFormLayout(dialog)
    kinds=QComboBox()
    kinds.addItems(["Wiersz","Ułamek","Potęga","Indeks dolny","Pierwiastek"])
    form.addRow("Struktura",kinds)
    a,b=QLabel(),QLabel()
    first,second=QLineEdit(),QLineEdit()
    form.addRow(a,first)
    form.addRow(b,second)
    labels={"Wiersz":("Równanie",""),"Ułamek":("Licznik","Mianownik"),"Potęga":("Podstawa","Wykładnik"),
            "Indeks dolny":("Podstawa","Indeks"),"Pierwiastek":("Wyrażenie","Stopień (opcjonalny)")}
    def update(kind):
        a.setText(labels[kind][0])
        b.setText(labels[kind][1])
        b.setVisible(kind!="Wiersz")
        second.setVisible(kind!="Wiersz")
    kinds.currentTextChanged.connect(update)
    update(kinds.currentText())
    buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    form.addRow(buttons)
    if dialog.exec()!=QDialog.Accepted:
        return
    kind=kinds.currentText()
    if not first.text().strip() or (kind not in ("Wiersz","Pierwiastek") and not second.text().strip()):
        raise ValueError("Uzupełnij składniki równania.")
    inline(e,lambda d:features.equation(kind,first.text(),second.text()))
