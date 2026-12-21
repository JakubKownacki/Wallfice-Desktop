"""A single, explicit decision before a long local writing task."""
import re
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox, QSpinBox, QPlainTextEdit
from ...office.intent import clean
from .theme import bind


# Only separate explicit destinations at a command boundary. The author sees
# the extracted text before any model call and can edit or restore it.
_DEST = (r"(?:(?:w|we|do|jako)\s+(?:(?:formacie|pliku|formatu)\s+)?"
         r"(?:edytor(?:ze|a)\s+(?:dokument[oó]w|tekstu|pdf)|docx|pdf|word(?:zie)?|dokumencie))")


def writing_idea(command):
    text = re.sub(r'\s+(?:i\s+)?zapisz\s+(?:jako|w(?: formacie)?)\s+(?:pdf|docx)[.!?]*$', '',command.strip(),flags=re.I)
    start = re.compile(r"^((?:prosz[ęe][ ,]+)?(?:napisz|stw[oó]rz|utw[oó]rz|zr[oó]b|przygotuj|wygeneruj)"
                       r"(?:\s+mi)?)\s+" + _DEST + r"\s+(?=\w)", re.I)
    text = start.sub(r"\1 ", text)
    end = re.search(r"[ ,]+(?:(?:i\s+)?otw[oó]rz\s+(?:(?:j[aą]|go|wynik)\s+)?)?"
                    + _DEST + r"[.!?]*$", text, re.I)
    if end:
        text = text[:end.start()].rstrip(" ,")
    return text


def size_for(text):
    q = clean(text)
    count = re.search(r'\b(\d{1,2})\s+rozdzial', q)
    goal = re.search(r'\b(\d{3,4})\s+slow(?:a)?\s+(?:na|w)\s+rozdzial', q)
    if not goal and count:
        goal = re.search(r'\brozdzial\w*[, ]+po\s+(\d{3,4})\s+slow(?:a)?\b', q)
    short = re.search(r'\b(krotk\w*|miniatur\w*|opowiadanie)\b', q)
    normal = re.search(r'\b(nowel\w*|sredni\w*)\b', q)
    n, words = (3, 300) if short else (8, 900) if normal else (20, 2100)
    return (int(count[1]) if count else n, int(goal[1]) if goal else words)


def ask(parent, text, target):
    d = QDialog(parent)
    d.setObjectName("manuscriptOptions")
    d.setWindowTitle("Wallfice   /   Nowa książka")
    d.resize(590, 490)
    bind(d, "QLabel#title {font-size:23px} QDialog {font-size:14px}")
    body = QVBoxLayout(d)
    body.setContentsMargins(24, 20, 24, 20)
    body.setSpacing(12)
    header = QLabel("Jaką książkę napisać?")
    header.setObjectName("title")
    body.addWidget(header)
    idea = QPlainTextEdit(writing_idea(text))
    idea.setAccessibleName("Pomysł na książkę")
    idea.setMinimumHeight(78)
    body.addWidget(idea)
    size = QComboBox()
    size.setAccessibleName("Długość książki")
    for caption, values in [("Opowiadanie", (3, 300)), ("Nowela", (8, 900)), ("Powieść", (20, 2100)), ("Własna długość", None)]:
        size.addItem(caption, values)
    body.addWidget(size)
    line = QHBoxLayout()
    body.addLayout(line)
    count, goal = QSpinBox(), QSpinBox()
    for caption, box, lo, hi in [("Rozdziały",count,3,24), ("Słów na rozdział",goal,160,4800)]:
        box.setRange(lo,hi)
        box.setAccessibleName(caption)
        line.addWidget(QLabel(caption))
        line.addWidget(box,1)
    summary = QLabel()
    summary.setProperty("role","accent")
    body.addWidget(summary)
    outputs = QComboBox()
    outputs.setAccessibleName("Gdzie otworzyć wynik")
    for caption, kind in [("Otwórz w edytorze dokumentów (DOCX)", "docx"),
                          ("Otwórz w edytorze PDF", "pdf"), ("Pozostań w Pracowni książek", "writer")]:
        outputs.addItem(caption,kind)
    outputs.setCurrentIndex(outputs.findData(target))
    body.addWidget(outputs)
    preview = QCheckBox("Najpierw pokaż mi plan do poprawienia")
    body.addWidget(preview)
    note=QLabel("Opis powyżej to pomysł dla modelu. Miejsce otwarcia wybierz osobno. Qwen3 pracuje lokalnie. Długa książka może powstawać wiele godzin. "
                "Model może pomylić fakty lub napisać mniej słów. Tekst sprawdzisz przed eksportem. "
                "Po przerwaniu wybierz Moje książki i wznów pisanie.")
    note.setWordWrap(True)
    note.setProperty("role","mini")
    body.addWidget(note)
    controls=QHBoxLayout()
    controls.addStretch()
    cancel=QPushButton("Anuluj")
    cancel.clicked.connect(d.reject)
    controls.addWidget(cancel)
    go=QPushButton("Napisz książkę")
    go.setProperty("role","go")
    go.setDefault(True)
    go.clicked.connect(d.accept)
    preview.toggled.connect(lambda checked: go.setText("Utwórz plan" if checked else "Napisz książkę"))
    controls.addWidget(go)
    body.addLayout(controls)

    def update():
        n=count.value()*goal.value()
        summary.setText(f"Cel całej książki   ·   około {n:,} słów".replace(",", " "))
        size.setCurrentIndex(next((i for i in range(3) if size.itemData(i)==(count.value(),goal.value())),3))
        text=idea.toPlainText().strip()
        go.setEnabled(0<len(text)<=2000)
        if len(text)>2000:
            summary.setText("Skróć pomysł do 2000 znaków.")

    def values(pair):
        if pair:
            count.setValue(pair[0])
            goal.setValue(pair[1])
            update()

    size.activated.connect(lambda idx: values(size.itemData(idx)))
    count.valueChanged.connect(update)
    goal.valueChanged.connect(update)
    idea.textChanged.connect(update)
    values(size_for(text))
    try:
        if d.exec()==QDialog.Accepted:
            return idea.toPlainText().strip(), count.value(), goal.value(), outputs.currentData(), preview.isChecked()
    finally:
        d.deleteLater()
