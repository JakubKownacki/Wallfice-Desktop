"""Small dialogs shared by the delivery case views."""
import io
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QTextCursor
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QScrollArea, QVBoxLayout, QWidget
from .results import label
from wallfice.office import cases, delivery


class Cancelled(Exception):
    pass


def options(items, index=0):
    box = QComboBox()
    for entry in items:
        text, value = entry if isinstance(entry, tuple) else (str(entry), entry)
        box.addItem(text, value)
    if box.count():
        box.setCurrentIndex(max(0, index))
    return box


def longtext(value=''):
    w = QPlainTextEdit()
    w.setPlainText(str(value))
    w.setMinimumHeight(72)
    return w


class FormDialog(QDialog):
    def showEvent(self, event):
        area = self.screen().availableGeometry()
        self.resize(min(self.width(), area.width() - 16), min(self.height(), area.height() - 36))
        super().showEvent(event)


def dialog(parent, title):
    d = FormDialog(parent)
    d.setWindowTitle(title)
    return (d, QVBoxLayout(d))


def buttons(d, layout, ok='Zapisz', cancel='Anuluj'):
    b = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    b.button(QDialogButtonBox.Ok).setText(ok)
    b.button(QDialogButtonBox.Cancel).setText(cancel)
    b.accepted.connect(d.accept)
    b.rejected.connect(d.reject)
    layout.addWidget(b)


def run(d):
    if not d.exec():
        raise Cancelled()


def form(parent, title, fields, help='', ok='Zapisz'):
    d, v = dialog(parent, title)
    d.resize(560, min(650, 120 + 56 * len(fields)))
    if help:
        v.addWidget(label(help))
    f = QFormLayout()
    v.addLayout(f)
    items = []
    for name, val in fields:
        w = val if isinstance(val, QWidget) else QLineEdit(str(val))
        f.addRow(name, w)
        items.append(w)
    buttons(d, v, ok)
    run(d)
    return [w.currentData() if isinstance(w, QComboBox) else w.toPlainText() if isinstance(w, QPlainTextEdit) else w.text().strip() for w in items]


def choose(parent, title, items, ok='Wybierz'):
    if not items:
        raise ValueError('Brak pozycji do wyboru.')
    return form(parent, title, [('Wybór', options(items))], ok=ok)[0]


def checks(parent, title, items, initial=(), info='', ok='Zatwierdź'):
    d, v = dialog(parent, title)
    d.resize(660, 460)
    if info:
        v.addWidget(label(info))
    box = QListWidget()
    box.setWordWrap(True)
    v.addWidget(box)
    for i, (text, value) in enumerate(items):
        w = QListWidgetItem(text)
        w.setFlags(w.flags() | Qt.ItemIsUserCheckable)
        w.setCheckState(Qt.Checked if i in initial else Qt.Unchecked)
        box.addItem(w)
    buttons(d, v, ok)
    run(d)
    return [value for i, (_, value) in enumerate(items) if box.item(i).checkState() == Qt.Checked]


def proof(parent, store, p, default_sid=None, ext=None):
    rows = [r for r in store.sources(p) if not ext or r['ext'] in ext]
    if not rows:
        raise ValueError('Dodaj dokument lub wiadomość do projektu.')
    d, v = dialog(parent, 'Wskaż źródło')
    d.resize(720, 500)
    v.addWidget(label('Wybierz dokument i zaznacz zdanie myszą albo ustaw kursor w wybranym wierszu.'))
    source=options([(r['name']+' · #'+str(r['id']),r['id']) for r in rows])
    ix = source.findData(default_sid) if default_sid else -1
    if ix >= 0:
        source.setCurrentIndex(ix)
    fragment = QComboBox()
    text = longtext()
    text.setReadOnly(True)
    for w in (source, fragment, text):
        v.addWidget(w)
    def part(*_):
        if fragment.currentIndex() >= 0:
            text.setPlainText(store.source(source.currentData())['parts'][fragment.currentIndex()]['text'])
    def fill(*_):
        fragment.clear()
        for x in store.source(source.currentData())['parts']:
            fragment.addItem(x['label'])
        part()
    source.currentIndexChanged.connect(fill)
    fragment.currentIndexChanged.connect(part)
    fill()
    buttons(d, v, 'Użyj fragmentu')
    run(d)
    cur = text.textCursor()
    if not cur.hasSelection():
        cur.select(QTextCursor.LineUnderCursor)
    q = cur.selectedText().replace('\u2029', '\n').strip()
    return delivery.evidence(store, p, source.currentData(), fragment.currentIndex(), q)


def pix(im):
    stream = io.BytesIO()
    im.save(stream, 'PNG')
    pm = QPixmap()
    pm.loadFromData(stream.getvalue())
    return pm


def image_label(im):
    w = QLabel()
    w.setPixmap(pix(im))
    w.setAlignment(Qt.AlignCenter)
    return w


def message(parent, title, text):
    d, v = dialog(parent, title)
    d.resize(660, 460)
    w = longtext(text)
    w.setReadOnly(True)
    v.addWidget(w)
    b = QDialogButtonBox(QDialogButtonBox.Close)
    b.rejected.connect(d.reject)
    v.addWidget(b)
    d.exec()
