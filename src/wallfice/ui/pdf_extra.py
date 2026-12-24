from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog,QFileDialog,QFormLayout,QHBoxLayout,QLabel,QLineEdit,QMessageBox,
                              QMenu,QProgressDialog,QPushButton,QScrollArea,QVBoxLayout,QWidget)
from wallfice.editors import pdf,pdf_extra as extra,pdf_review
from .results import label,btn


def build(e,layout):
    from .smart_forms import open_form
    from .editor_ai import ask
    button=QPushButton("Narzędzia PDF ▾")
    button.setAutoDefault(False)
    menu=QMenu(button)
    for title,fn in [("Asystent lokalny…",lambda:ask(e,"pdf")),
                     ("Edytuj blok tekstu…",lambda:edit_block(e)),
                     ("Wstaw obraz w prostokącie…",lambda:publish(e,"image")),
                     ("Wypełnij formularz z danych…",lambda:open_form(e,data=e.draft.data)),
                     ("Dodaj pole formularza…",lambda:publish(e,"field")),
                     ("Kompresja bez utraty jakości…",lambda:publish(e,"compress")),
                     ("Podpisz kopię certyfikatem PFX…",lambda:publish(e,"sign")),
                     ("Podpis odręczny w prostokącie…",lambda:sign(e)),
                     ("Dodaj zaznaczenie do zamazania",lambda:queue(e)),
                     ("Utwórz zamazaną kopię…",lambda:mask(e)),
                     ("Wyczyść listę zamazań",lambda:clear(e)),
                     ("OCR stron bez tekstu…",lambda:ocr(e)),
                     ("Wyodrębnij tekst do DOCX…",lambda:save(e,"docx",extra.office_copy(e.draft.data,"docx"))),
                     ("Tabele z liniami do XLSX…",lambda:save(e,"xlsx",extra.office_copy(e.draft.data,"xlsx")))]:
        menu.addAction(title,lambda checked=False,fn=fn:e.safe(fn))
    button.setMenu(menu)
    layout.addWidget(button)
    e.masks={}
    e.mask_revision=None
    e.region=None


def save(e,kind,data):
    name=e.draft.title+(" - zamazany" if kind=="pdf" else " - eksport")+"."+kind
    dst,_=QFileDialog.getSaveFileName(e,"Zapisz oddzielną kopię",name,kind.upper()+" (*."+kind+")")
    if not dst:return
    path=Path(dst)
    if path.suffix.casefold()!="."+kind:path=Path(str(path)+"."+kind)
    if path.exists():raise ValueError("Wybierz nową nazwę. Eksport wymaga osobnego pliku.")
    with path.open("xb") as file:
        try:file.write(data)
        except Exception:
            file.close()
            path.unlink(missing_ok=True)
            raise
    e.status.setText("Zapisano kopię · "+str(path))


def clear(e):
    e.masks={}
    e.mask_revision=None
    e.status.setText("Wyczyszczono obszary do zamazania.")


def queue(e):
    if not e.selected_boxes:raise ValueError("Kliknij tekst lub przeciągnij myszką po stronie z wciśniętym Ctrl.")
    if e.mask_revision is not e.draft.data:e.masks={}
    e.mask_revision=e.draft.data
    marks=e.masks.setdefault(e.current_index,[])
    for box in e.selected_boxes:
        if box not in marks:marks.append(box)
    e.status.setText(f"Obszary do zamazania · {sum(map(len,e.masks.values()))}. Wybierz „Utwórz zamazaną kopię…”.")


def batch(e,title,fn):
    dialog=QProgressDialog(title,"Anuluj",0,len(e.doc.pages),e)
    dialog.setWindowModality(Qt.WindowModal)
    dialog.setMinimumDuration(0)
    def progress(i,n):
        dialog.setValue(i)
        if dialog.wasCanceled():raise InterruptedError("Anulowano. Dokument pozostał bez zmian.")
    try:return fn(e.draft.data,progress)
    finally:dialog.close()


def mask(e,searchable=False):
    if e.mask_revision is not e.draft.data and e.masks:
        clear(e)
        raise ValueError("Dokument zmienił się. Ponownie zaznacz obszary do zamazania.")
    if e.selected_boxes:queue(e)
    if not e.masks:raise ValueError("Zaznacz tekst albo przytrzymaj Ctrl i przeciągnij po stronie.")
    detail=", ".join(f"{n+1} ({len(boxes)})" for n,boxes in sorted(e.masks.items()))
    if QMessageBox.question(e,"Oddzielna kopia PDF","Strony i liczba zaznaczeń · "+detail+
        "\nWszystkie strony staną się obrazami. Oryginalny tekst, metadane, załączniki, pola, warstwy i podpisy cyfrowe nie zostaną przeniesione. Widoczna treść pól i adnotacji poza zaznaczeniem może pozostać na obrazie. " +
        ("OCR odczyta obrazy po zamazaniu i może popełnić błędy. " if searchable else "Kopia będzie zawierała wyłącznie obrazy. ") +
        "Oryginał pozostanie w projekcie. Przed udostępnieniem sprawdź każdą stronę kopii. Kontynuować?",
        QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
    out=batch(e,"Tworzenie kopii…",lambda data,p:extra.redacted(data,e.masks,p))
    if searchable:
        out,count=batch(e,"Rozpoznawanie zamazanej kopii…",lambda _,p:extra.masked_ocr(out,p))
        if QMessageBox.question(e,"Odczyt zamazanej kopii",
            f"OCR odczytał {count} z {len(e.doc.pages)} stron. Pozostałe strony są obrazami. Zapisać kopię?")!=QMessageBox.Yes:return
    save(e,"pdf",out)


def ocr(e):
    result,count=batch(e,"Rozpoznawanie stron bez tekstu…",extra.recognize)
    if QMessageBox.question(e,"OCR",f"Dodać rozpoznaną warstwę tekstu do {count} stron? Sprawdź zapis liczb i nazw.")==QMessageBox.Yes:
        e.apply(result)


def edit_block(e):
    dlg=QDialog(e)
    dlg.setWindowTitle("Zmiana tekstu w obiektach PDF")
    dlg.resize(720,460)
    box=QVBoxLayout(dlg)
    box.addWidget(label("Ctrl i przeciągnięcie ogranicza listę do obszaru strony. Po zmianie sprawdź szerokość tekstu i czcionki."))
    scroll=QScrollArea()
    scroll.setWidgetResizable(True)
    body=QWidget()
    form=QFormLayout(body)
    fields={}
    for i,text,(l,b,r,t) in pdf.text_objects(e.draft.data,e.current_index):
        if e.region:
            x,y,xx,yy=e.region
            if r<x or t<y or l>xx or b>yy:continue
        fields[i]=(QLineEdit(text),text)
        form.addRow(str(i+1),fields[i][0])
        if len(fields)>300:raise ValueError("Zaznacz mniejszy blok, przytrzymując Ctrl.")
    if not fields:raise ValueError("W zaznaczeniu nie ma tekstu. Dla skanu użyj OCR.")
    scroll.setWidget(body)
    box.addWidget(scroll)
    box.addWidget(btn("Zastosuj razem",dlg.accept))
    if dlg.exec():
        updates={i:field.text() for i,(field,v) in fields.items() if field.text()!=v}
        if updates:e.apply(extra.block(e.draft.data,e.current_index,updates))


def sign(e):
    from .word_ink import Pad
    if not e.region:raise ValueError("Najpierw wciśnij Ctrl i przeciągnij myszką, aby wskazać miejsce podpisu.")
    dlg=QDialog(e)
    dlg.setWindowTitle("Podpis odręczny")
    box=QVBoxLayout(dlg)
    box.addWidget(label("Rysunek na stronie PDF. Nie potwierdza tożsamości podpisującego."))
    pad=Pad(dlg)
    box.addWidget(pad)
    box.addWidget(btn("Wyczyść",lambda:(pad.strokes.clear(),pad.update())))
    box.addWidget(btn("Wstaw rysunek w zaznaczonym miejscu",dlg.accept))
    if not dlg.exec():return
    l,b,r,t=e.region
    data=e.draft.data
    if int(e.doc.pages[e.current_index].rotation)%360:raise ValueError("Przed podpisaniem ustaw obrót strony na 0°.")
    strokes=[pts for _,_,pts in pad.strokes if len(pts)>1]
    if not strokes or len(strokes)>40:raise ValueError("Narysuj podpis w maksymalnie 40 pociągnięciach.")
    pts=[p for stroke in strokes for p in stroke]
    x0,y0=min(p.x() for p in pts),min(p.y() for p in pts)
    dx,dy=max(p.x() for p in pts)-x0,max(p.y() for p in pts)-y0
    scale=min((r-l)/max(1,dx),(t-b)/max(1,dy))
    for line in strokes:
        coords=[((l+r)/2+(p.x()-x0-dx/2)*scale,(b+t)/2-(p.y()-y0-dy/2)*scale) for p in line]
        data=pdf_review.ink(data,e.current_index,coords)
    e.apply(data)


def publish(e,action):
    from wallfice.editors import pdf_publish as output
    from wallfice.editors.files import read_file
    from PySide6.QtWidgets import QInputDialog
    data=e.draft.data
    if action=="compress":
        out=batch(e,"Kompresja…",output.compress)
        if len(out)==len(data):
            return QMessageBox.information(e,"Kompresja","Nie udało się zmniejszyć rozmiaru bez zmiany jakości.")
        if QMessageBox.question(e,"Zapisz kopię",f"Rozmiar po kompresji {len(out):,} B. Oszczędność {len(data)-len(out):,} B. Zapisać?")==QMessageBox.Yes:save(e,"pdf",out)
        return
    if action=="sign":
        path=QFileDialog.getOpenFileName(e,"Certyfikat z kluczem prywatnym","","PKCS#12 (*.pfx *.p12)")[0]
        if not path:return
        password,ok=QInputDialog.getText(e,"Podpis cyfrowy","Podpis niewidoczny bez zaufanego znacznika czasu.\nHasło certyfikatu",QLineEdit.Password)
        if ok:save(e,"pdf",output.sign(data,read_file(path),password))
        return
    if not e.region:raise ValueError("Przytrzymaj Ctrl i przeciągnij myszką, żeby wskazać prostokąt.")
    if e.doc.pages[e.current_index].rotation:raise ValueError("Ustaw obrót strony na 0°.")
    if action=="field":
        name,ok=QInputDialog.getText(e,"Pole tekstowe","Nazwa pola")
        if ok:e.apply(output.text_field(data,e.current_index,e.region,name.strip()))
    else:
        file=QFileDialog.getOpenFileName(e,"Wstaw obraz","","Obraz (*.png *.jpg *.jpeg *.webp)")[0]
        if file:e.apply(output.image(data,e.current_index,e.region,read_file(file)))

def flatten(e):
    from .dom_widgets import confirm,save as save_new
    if not confirm(e,'Utworzyć osobną kopię PDF do wydruku? Każda strona stanie się obrazem. Kopia utraci zaznaczanie tekstu, formularze i odsyłacze. Sprawdź wartości przed wysłaniem.'):return
    raw=batch(e,'Kopia do wydruku…',lambda data,progress:extra.redacted(data,{},progress,flat=True))
    save_new(e,'Kopia do wydruku','.pdf',raw)
