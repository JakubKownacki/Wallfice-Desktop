"""Review the actual customer copy and write only the approved selection."""
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QPlainTextEdit,QTabWidget,
    QMessageBox,QFileDialog,QScrollArea,QLabel,QWidget)
from PySide6.QtGui import QPixmap,QImage
from .results import label,btn
from wallfice.office import customer
from wallfice.editors.files import write_file

def review(parent,store,p,sheet):
    try:
        initial=customer.scan(store,p,sheet)
    except Exception as exc:
        QMessageBox.warning(parent,"Nie udało się sprawdzić oferty",str(exc))
        return
    dlg=QDialog(parent)
    dlg.setWindowTitle("Oczami klienta · oferta "+str(sheet))
    dlg.resize(870,690)
    box=QVBoxLayout(dlg)
    box.addWidget(label("Oczami klienta","title"))
    info=label("Sprawdź dane odbiorcy, pozycje i treść. ZIP zawiera tylko DOCX, PDF oraz slajdy dla klienta. Poczta pozostaje szkicem.")
    info.setWordWrap(True)
    box.addWidget(info)
    notice=label("\n".join(initial.issues) if initial.issues else "Zgodność potwierdzona · sprawdzono kwoty, nazwy, wersje i załącznik PDF.")
    notice.setTextFormat(Qt.PlainText)
    notice.setStyleSheet("padding:10px;border-radius:7px;"+("background:#ffe5df;color:#8e3023" if initial.issues else "background:#def6eb;color:#075340"))
    notice.setWordWrap(True)
    box.addWidget(notice)
    tabs=QTabWidget()
    box.addWidget(tabs,1)
    if not initial.issues:
        import pypdfium2 as pdfium
        from io import BytesIO
        pdf=pdfium.PdfDocument(initial.parts["Oferta.pdf"])
        try:
            content=QWidget()
            pages=QVBoxLayout(content)
            for index in range(min(len(pdf),8)):
                page=pdf[index]
                bitmap=page.render(scale=1.15)
                try:
                    buf=BytesIO()
                    bitmap.to_pil().save(buf,"PNG")
                    view=QLabel()
                    view.setPixmap(QPixmap.fromImage(QImage.fromData(buf.getvalue())))
                    pages.addWidget(view,0,Qt.AlignHCenter)
                finally:bitmap.close();page.close()
            scroll=QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(content)
            tabs.addTab(scroll,"Załącznik PDF")
        finally:pdf.close()
    for name,value in initial.views.items():
        if name=="PDF" and not initial.issues:continue
        text=QPlainTextEdit()
        text.setReadOnly(True)
        text.setPlainText(value)
        tabs.addTab(text,name)
    row=QHBoxLayout()
    box.addLayout(row)
    def save(eml):
        ext=".eml" if eml else ".zip"
        name,_=QFileDialog.getSaveFileName(dlg,"Zapisz lokalnie","Oferta-"+str(sheet)+ext,"Szkic (*.eml)" if eml else "Pakiet (*.zip)")
        if not name:return
        try:
            if not name.lower().endswith(ext):name+=ext
            with store.db:
                store.db.execute("BEGIN IMMEDIATE")
                current=customer.scan(store,p,sheet)
                if initial.fingerprint!=current.fingerprint:raise ValueError("Oferta zmieniła się. Sprawdź ją ponownie.")
                write_file(name,current.export(eml))
            notice.setText("Zapisano lokalnie · "+Path(name).name)
        except Exception as exc:QMessageBox.warning(dlg,"Wstrzymano zapis",str(exc))
    for title,eml in [("Zapisz szkic EML z PDF",True),("Zapisz komplet ZIP",False)]:
        b=btn(title,lambda flag=eml:save(flag))
        b.setEnabled(not initial.issues)
        if not eml:b.setObjectName("primary")
        row.addWidget(b)
    row.addWidget(btn("Zamknij",dlg.reject))
    dlg.exec()

