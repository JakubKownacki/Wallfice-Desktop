import sys
sys.setswitchinterval(.00025)
from gui_setup import *
from wallfice.ui import law_review,briefs,dom_widgets
from wallfice.office import law_pl as pl,books
import print_run
from PySide6.QtWidgets import QDialog,QMessageBox,QFileDialog,QListWidget,QLineEdit
from PySide6.QtCore import QTimer
from unittest.mock import patch
import time,os
def ready():
 end=time.time()+40
 while w.ai_worker and time.time()<end:
  QTest.qWait(20);time.sleep(.01)
 QTest.qWait(160)
 assert not w.ai_worker
messages=[]
def fail(*a):
 messages.append(str(a[-1]));print('Błąd',messages[-1],flush=True)
QMessageBox.warning=fail
briefs.notice=fail;briefs.confirm=lambda *a:True
data="""Licencjodawca: Wydawnictwo Próbne
Licencjobiorca: Studio Fikcyjne
Przedmiot: Fotografie
Wynagrodzenie: 8400 zł brutto
Termin płatności: 90 dni od doręczenia faktury
Rodzaj licencji: wyłączna
Kara umowna za brak zapłaty wynosi 500 zł dziennie.
Wystawa na pływalni pozostaje dozwolona.
Zamawiający powierza przetwarzanie danych osobowych.
"""
root=Path(tmp.name)
path=root/'Umowa.txt';path.write_text(data,encoding='utf-8')
h.start.assign([path]);h.start.input.setText('Sprawdź umowę')
q=h.start.go();q.read();ready();assert q.kind.currentIndex()==3
print(q.digest.toPlainText());assert q.total_law>=5
shot(q,'kontrola')
def interact():
 try:
    d=app.activeModalWidget();assert isinstance(d,law_review.Review)
    d.mode.setCurrentIndex(2)
    d.dpa.setChecked(True)
    shot(d,'uwagi')
    d.search.setText('karę');d.search.setText('kara umowna')
    assert d.current().code=='penalty'
    with patch.object(QFileDialog,'getSaveFileName',return_value=(str(root/'raport.html'),'')):d.export()
    assert '500 zł dziennie' in (root/'raport.html').read_text(encoding='utf-8')
    assert 'RODO' in (root/'raport.html').read_text(encoding='utf-8')
    d.locate_row()
 except Exception as err:
    messages.append(repr(err));d.reject()
QTimer.singleShot(100,interact);q.checks()
assert not messages,messages
assert q.lines.currentRow()==6
q.kind.setCurrentIndex(2)
assert q.fields['price'].text()=='8400 zł brutto'
q.fields['price'].setText('4800 zł brutto');QTest.qWait(500)
assert any(f.code=='delta' for f in law_review.results(q,0,False))
q.fields['price'].setText('8400 zł brutto');QTest.qWait(500)
assert not any(f.code=='delta' for f in law_review.results(q,0,False))
q.fields['stop'].setText('Kara umowna za brak zapłaty.')
def approve():
 d=app.activeModalWidget()
 if isinstance(d,law_review.Review):d.accept()
 else:messages.append('Brak przeglądu')
QTimer.singleShot(100,approve);q.generate(True);ready()
e=w.views.currentWidget()
assert e.kind=='docx'
def check_editor():
 d=app.activeModalWidget()
 if isinstance(d,law_review.Review):
    if not any(f.code=='penalty' for f in d.rows):messages.append(str(d.rows))
    d.locate_row()
    d.reject()
QTimer.singleShot(100,check_editor);law_review.from_word(e)
assert not messages,messages
h.change(True,False)
win=h.start.run('writer');win.guide();shot(win,'ksiazka')
assert win.b['title']==print_run.TITLE
win.focus_mode();assert win.rail.isHidden();win.focus_mode()
def find():
 d=app.activeModalWidget()
 if d:
    q=d.findChild(QLineEdit);q.setText('rower jadący')
    QTest.qWait(300);shot(d,'mapa');q.returnPressed.emit()
    d.reject()
from wallfice.ui.book_map import browse
QTimer.singleShot(120,find);browse(win)
assert win.i==9 and win.body.textCursor().selectedText()=='rower jadący'
for f in ('PDF','DOCX','EPUB','TXT'):
 raw=books.export(win.b,f);print(f,len(raw));assert raw
win.read()
reader=h.start.windows['reader'];shot(reader,'czytelnia');reader.close()
win.close();QTest.qWait(50)
w.quitting=True;w.close();app.processEvents()
print('OK • Pulpit, odczyt, raport, kontrola projektu, DOCX, edytor, książka, wyszukiwanie i eksport')
