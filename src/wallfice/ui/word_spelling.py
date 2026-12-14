"""Offline Polish spelling review for editable prose."""
from collections import Counter
from itertools import islice
from pathlib import Path
import re

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QPushButton, QVBoxLayout)
from wallfice.editors import word
from .word_canvas import joinable

WORDS = re.compile(r"[^\W\d_]+(?:[-’'][^\W\d_]+)*", re.UNICODE)


class Check(QThread):
    ready = Signal(object,object)
    failed = Signal(str)

    def __init__(self,parent,words):
        super().__init__(parent)
        self.words = words

    def run(self):
        try:
            from spylls.hunspell import Dictionary
            path = Path(__file__).resolve().parents[1] / "resources" / "slownik" / "pl_PL"
            dictionary = Dictionary.from_files(str(path))
            issues = []
            for token in self.words:
                if self.isInterruptionRequested():
                    return
                if len(token)<100 and not dictionary.lookup(token):
                    issues.append(token)
            self.ready.emit(dictionary,issues)
        except Exception as exc:
            self.failed.emit(str(exc))


class Review(QDialog):
    def __init__(self,e,counts):
        super().__init__(e)
        self.counts = counts
        self.corrections = {}
        self.dictionary = None
        self.setWindowTitle("Pisownia · polski")
        self.resize(550,420)
        box = QVBoxLayout(self)
        self.note = QLabel("Sprawdzanie pisowni…")
        box.addWidget(self.note)
        self.words = QListWidget()
        box.addWidget(self.words)
        row = QHBoxLayout()
        self.value = QLineEdit()
        self.value.setPlaceholderText("Wpisz poprawną pisownię")
        row.addWidget(self.value,1)
        change = QPushButton("Zamień w dokumencie")
        row.addWidget(change)
        box.addLayout(row)
        self.suggestions = QListWidget()
        self.suggestions.setMaximumHeight(90)
        box.addWidget(self.suggestions)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.addWidget(buttons)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.words.currentTextChanged.connect(self.choose)
        self.suggestions.itemClicked.connect(lambda item:self.value.setText(item.text()))
        change.clicked.connect(self.record)
        self.worker = Check(self,counts)
        self.worker.ready.connect(self.loaded)
        self.worker.failed.connect(lambda msg:self.note.setText("Nie udało się otworzyć słownika · "+msg))
        self.worker.start()

    def loaded(self,dictionary,issues):
        self.dictionary=dictionary
        self.words.addItems(issues)
        self.note.setText(f"Wyrazy spoza słownika: {len(issues)}" if issues else "Nie znaleziono błędów w sprawdzonych akapitach.")
        if issues:
            self.words.setCurrentRow(0)

    def choose(self,token):
        self.suggestions.clear()
        self.value.setText(token)
        if token and self.dictionary:
            proposals = list(islice(self.dictionary.suggest(token),5))
            self.suggestions.addItems(proposals)
            if proposals:
                self.value.setText(proposals[0])
            self.note.setText(f"„{token}” · liczba wystąpień: {self.counts[token]}")

    def record(self):
        item=self.words.currentItem()
        if item and self.value.text().strip() and item.text()!=self.value.text().strip():
            self.corrections[item.text()]=self.value.text().strip()
            self.words.takeItem(self.words.currentRow())
            if not self.words.count():
                self.note.setText("Zatwierdź poprawki przyciskiem OK.")

    def done(self,result):
        self.worker.requestInterruption()
        self.worker.wait()
        super().done(result)


def apply(doc,corrections,track):
    for i,p in enumerate(word.paragraphs(doc)):
        if not joinable(p):
            continue
        text=word.text(p)
        changes=[m for m in WORDS.finditer(text) if m[0] in corrections]
        if track and changes:
            word.edit(doc,i,WORDS.sub(lambda m:corrections.get(m[0],m[0]),text),True)
        else:
            for m in reversed(changes):
                text=text[:m.start()]+corrections[m[0]]+text[m.end():]
                word.edit(doc,i,text)


def check(e):
    e.commit()
    counts=Counter(m[0] for p in e.paras if joinable(p) for m in WORDS.finditer(word.text(p)))
    dialog=Review(e,counts)
    if dialog.exec()==QDialog.Accepted and dialog.corrections:
        e.mutate(lambda d:apply(d,dialog.corrections,e.track.isChecked()))
    dialog.deleteLater()
