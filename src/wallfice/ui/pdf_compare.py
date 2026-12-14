"""Compare visible pages locally. Rasterize just the selected pair at a common scale."""
from contextlib import closing, ExitStack
from pathlib import Path
from PIL import Image,ImageChops,ImageFilter
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap,QImage
from PySide6.QtWidgets import (QDialog,QHBoxLayout,QVBoxLayout,QLabel,QPushButton,QSpinBox,
                               QCheckBox,QFileDialog,QScrollArea,QWidget)
import pypdfium2 as pdfium
from wallfice.editors.files import read_file
from wallfice.editors.pdf import reader


def pair(docs, index, mark=True):
    with ExitStack() as stack:
        indices=index if isinstance(index,tuple) else (index,index)
        pages=[stack.enter_context(closing(doc[i])) if i is not None and 0<=i<len(doc) else None for doc,i in zip(docs,indices)]
        width,height=map(max,zip(*(p.get_size() for p in pages if p is not None)))
        if min(width,height)<=0:raise ValueError("Nieprawidłowy rozmiar strony.")
        scale=min(1440/width,1800/height,3)
        images=[]
        for page in pages:
            if page is None:
                images.append(None)
                continue
            with closing(page.render(scale=scale,draw_annots=True)) as bmp:
                images.append(bmp.to_pil().convert("RGB"))
    if None in images:return images,"Brak strony w jednym z plików"
    if images[0].size!=images[1].size:return images,"Inne wymiary stron"
    channels=ImageChops.difference(*images).split()
    mask=ImageChops.lighter(ImageChops.lighter(*channels[:2]),channels[2])
    if not mask.getbbox():return images,"Identyczny widok w tej rozdzielczości"
    if mark:
        mask=mask.point(lambda p:96 if p else 0).filter(ImageFilter.MaxFilter(5))
        for im in images:im.paste((255,137,19),mask=mask)
    return images,"Widoczne różnice"


def aligned(docs):
    import difflib,re
    def signature(doc):
        for i in range(len(doc)):
            with closing(doc[i]) as page, closing(page.get_textpage()) as txt:
                value=re.sub(r'\s+',' ',txt.get_text_range()[:1200]).strip().lower()
                yield value or '@scan'+str(i)
    a,b=map(lambda d:list(signature(d)),docs)
    pairs=[]
    for op,i,j,k,l in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
        pairs.extend((i+t if i+t<j else None,k+t if k+t<l else None) for t in range(max(j-i,l-k)))
    return pairs

def compare(e,path=None,source=None):
    if path is None:path,_=QFileDialog.getOpenFileName(e,"Porównaj z plikiem PDF","","PDF (*.pdf)")
    if not path:return
    data=read_file(path);reader(data)
    with pdfium.PdfDocument(source if source is not None else e.draft.data) as left, pdfium.PdfDocument(data) as right:
        left.init_forms();right.init_forms()
        dlg=QDialog(e);dlg.setWindowTitle("Porównaj PDF");dlg.resize(1150,810)
        box=QVBoxLayout(dlg);bar=QHBoxLayout();box.addLayout(bar)
        num=QSpinBox();count=max(len(left),len(right));num.setRange(1,count)
        num.setValue(1 if source is not None else e.current_index+1);num.setSuffix(f" z {count}");num.setKeyboardTracking(False)
        prev=QPushButton("‹ Wstecz");nxt=QPushButton("Dalej ›")
        prev.clicked.connect(num.stepDown);nxt.clicked.connect(num.stepUp)
        show=QCheckBox("Podświetl zmiany");show.setChecked(True);status=QLabel()
        close=QPushButton("Zamknij");close.clicked.connect(dlg.accept)
        for ctrl in (prev,num,nxt,show):bar.addWidget(ctrl)
        bar.addStretch();bar.addWidget(status);bar.addWidget(close)
        area=QScrollArea();area.setWidgetResizable(True);box.addWidget(area,1)
        holder=QWidget();area.setWidget(holder);row=QHBoxLayout(holder);panes=[]
        for caption in ("Pierwszy plik" if source is not None else "Otwarty dokument  ·  "+e.draft.title, "Drugi plik  ·  "+Path(path).name):
            col=QVBoxLayout();row.addLayout(col,1)
            label=QLabel(caption);label.setTextFormat(Qt.PlainText);label.setWordWrap(True);col.addWidget(label)
            view=QLabel();view.setAlignment(Qt.AlignTop|Qt.AlignHCenter)
            col.addWidget(view,1);panes.append(view)
        match=QCheckBox('Dopasuj strony na podstawie tekstu')
        box.addWidget(match);pairs=[]
        box.addWidget(QLabel("Sprawdź numery stron. Podobne skany i strony bez tekstu mogą wymagać porównania ręcznego."))
        def refresh():
            nonlocal pairs,count
            prev.setEnabled(num.value()>1);nxt.setEnabled(num.value()<count)
            for view in panes:view.clear()
            try:
                if match.isChecked() and not pairs:pairs=aligned((left,right))
                count=len(pairs) if match.isChecked() else max(len(left),len(right))
                num.blockSignals(True);num.setMaximum(count);num.setSuffix(f' z {count}');num.blockSignals(False)
                ix=pairs[num.value()-1] if match.isChecked() else num.value()-1
                images,text=pair((left,right),ix,show.isChecked())
                if isinstance(ix,tuple):text=' / '.join(str(v+1) if v is not None else '–' for v in ix)+'  ·  '+text
                nxt.setEnabled(num.value()<count)
                status.setText(text)
                for view,im in zip(panes,images):
                    if im is None:view.setText("Brak strony")
                    else:
                        q=QImage(im.tobytes(),im.width,im.height,im.width*3,QImage.Format_RGB888).copy()
                        view.setPixmap(QPixmap.fromImage(q).scaledToWidth(508,Qt.SmoothTransformation))
            except Exception as exc:status.setText("Błąd odczytu strony · "+str(exc)[:65])
        num.valueChanged.connect(refresh);show.toggled.connect(refresh);match.toggled.connect(refresh)
        refresh();dlg.exec();dlg.deleteLater()
