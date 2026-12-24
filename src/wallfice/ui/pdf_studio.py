"""Local page navigator, PDF annotation tools and raster print pipeline."""
from contextlib import closing
from io import BytesIO
from PySide6.QtCore import Qt,QSize,QRect,QTimer
from PySide6.QtGui import QPixmap,QPainter,QImage,QColor,QIcon
from PySide6.QtWidgets import QApplication,QComboBox,QSpinBox,QScrollArea,QLabel,QLineEdit,QCheckBox,QMenu,QDialog
import pypdfium2 as pdfium
from wallfice.editors import pdf
from . import pdf_tools as tools, pdf_extra as extra
from .work_ribbon import Strip,Thumbnails

def bitmap(page,scale):
    buf=BytesIO()
    with closing(page.render(scale=scale,draw_annots=True)) as image:image.to_pil().save(buf,'PNG')
    return QImage.fromData(buf.getvalue())

def thumb(e,i):
    with pdfium.PdfDocument(e.draft.data) as doc:
        doc.init_forms()
        with closing(doc[i]) as page:
            return QPixmap.fromImage(bitmap(page,228/max(1,*page.get_size())))

def navigator(e):
    def move(a,d):
        e.apply(pdf.change_pages(e.draft.data,a,'move',d),d)
    t=Thumbnails(lambda a,d:e.safe(lambda:move(a,d)))
    t.setContextMenuPolicy(Qt.CustomContextMenu)
    def menu(pos):
        if not t.itemAt(pos):return
        t.setCurrentItem(t.itemAt(pos));popup=QMenu(t)
        for label,op in [('Obróć w lewo','rotate_left'),('Obróć w prawo','rotate'),('Duplikuj stronę','duplicate'),('Wstaw pustą stronę','blank'),('Usuń stronę','delete')]:
            popup.addAction(label,lambda _=False,k=op:e.safe(lambda:e.pages(k)))
        popup.exec(t.viewport().mapToGlobal(pos))
    t.customContextMenuRequested.connect(menu)
    return t

def populate(e):
    n=len(e.doc.pages)
    box=e.outline_box;box.clear();box.addItem("Zakładki dokumentu")
    def add(nodes,depth=0):
        if depth>20:return
        for dest in nodes:
            if box.count()>2000:return
            if isinstance(dest,list):add(dest,depth+1)
            else:
                number=e.doc.get_destination_page_number(dest)
                if number is not None and 0<=number<n:box.addItem("  "*depth+str(dest.title)[:130],number)
    try:add(e.doc.outline)
    except Exception:box.clear();box.addItem("Błąd zakładek")
    box.setEnabled(box.count()>1)
    e.page_num.setRange(1,n);e.total.setText(f'/ {n}')
    e.list.configure(['Strona '+str(i+1) for i in range(n)],QSize(105,112),lambda i:thumb(e,i))

def jump(e,i):
    if 0<=i<e.list.count():
        e.list.setCurrentRow(i)
        e.scroll.verticalScrollBar().setValue(0)

def zoom(e,by):
    levels=[8,1,2,3,4,6,7]
    n=e.zoom.currentIndex()
    idx=levels.index(n) if n in levels else 2
    e.zoom.setCurrentIndex(levels[max(0,min(6,idx+by))])
    e.display(e.current_index)

class PageScroll(QScrollArea):
    def __init__(self,e):
        super().__init__();self.e=e;self.timer=QTimer(self);self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.fit)
        self.setObjectName('pdfPaperScroll')
    def fit(self):
        e=self.e
        if e.current_index>=0 and e.zoom.currentIndex() in (0,5) and not (e.region or e.preview.stroke or e.preview.corner or e.selected_boxes):
            e.safe(lambda:e.display(e.current_index))
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,"timer"):self.timer.start(120)
    def wheelEvent(self,event):
        delta=event.angleDelta().y()
        if not delta:return super().wheelEvent(event)
        v=self.verticalScrollBar();e=self.e
        if event.modifiers() & Qt.ControlModifier:
            e.safe(lambda:zoom(e,1 if delta>0 else -1));event.accept();return
        if abs(delta)>=100 and (delta<0 and v.value()==v.maximum() or delta>0 and v.value()==v.minimum()):
            before=e.current_index
            jump(e,before+(1 if delta<0 else -1))
            if delta>0 and before!=e.current_index:v.setValue(v.maximum())
            event.accept();return
        super().wheelEvent(event)

def copy_text(e):
    if e.find_text.hasFocus() and e.find_text.hasSelectedText():return e.find_text.copy()
    if not e.selected_boxes:raise ValueError("Zaznacz prostokąt lub kliknij tekst na stronie.")
    with pdfium.PdfDocument(e.draft.data) as doc,closing(doc[e.current_index]) as page,closing(page.get_textpage()) as text:
        if e.find_hit:result=text.get_text_range(*e.find_hit[1:3])
        else:result='\n'.join(text.get_text_bounded(*r) for r in e.selected_boxes)
    if not result.strip():raise ValueError("Brak rozpoznanego tekstu. Wypróbuj OCR.")
    QApplication.clipboard().setText(result);e.status.setText("Skopiowano zaznaczony tekst.")

def print_pages(data,printer,indices):
    p=QPainter()
    if not p.begin(printer):raise ValueError("Nie można rozpocząć drukowania.")
    try:
        with pdfium.PdfDocument(data) as d:
            d.init_forms()
            for n,i in enumerate(indices):
                if n and not printer.newPage():raise ValueError("Przerwano drukowanie.")
                with closing(d[i]) as page:
                    w,h=page.get_size()
                    im=bitmap(page,min(3,3600/max(w,h,1)))
                    size=im.size().scaled(p.viewport().size(),Qt.KeepAspectRatio)
                    rect=QRect();rect.setSize(size);rect.moveCenter(p.viewport().center())
                    p.drawImage(rect,im)
    finally:p.end()

def print_dialog(e):
    from PySide6.QtPrintSupport import QPrinter,QPrintDialog,QAbstractPrintDialog
    printer=QPrinter(QPrinter.HighResolution)
    dlg=QPrintDialog(printer,e);dlg.setMinMax(1,e.list.count())
    dlg.setOption(QAbstractPrintDialog.PrintPageRange);dlg.setOption(QAbstractPrintDialog.PrintCurrentPage)
    if dlg.exec()!=QDialog.Accepted:return
    if printer.printRange()==QPrinter.CurrentPage:indices=[e.current_index]
    elif printer.printRange()==QPrinter.PageRange:indices=range(max(0,printer.fromPage()-1),printer.toPage())
    else:indices=range(e.list.count())
    print_pages(e.draft.data,printer,indices)

def palette(names):
    box=QComboBox()
    for title,value in names:
        pix=QPixmap(16,16);pix.fill(QColor('#'+value));box.addItem(QIcon(pix),title,value)
    return box

def build(e):
    from .daily import history
    from .design.theme import bind
    e.setObjectName("pdfStudio")
    bind(e, "")
    from .pdf_compare import compare
    r=e.ribbon=Strip(e,'#007f87');e.tools.addWidget(r);b=r.command
    from .design.studio import badge
    mark=QLabel()
    badge(mark,'pdf')
    r.top.addWidget(mark)
    b('Zapisz','Save',e.save_file,'Ctrl+S',primary=True)
    b('Zapisz jako…','SaveAs',e.export,'F12',tiny=True)
    b('Cofnij','Undo2',lambda:e.history(False),'Ctrl+Z',tiny=True)
    b('Ponów','Redo2',lambda:e.history(True),'Ctrl+Y',tiny=True)
    from . import file_search
    b('Szukaj w pliku','FileSearch',lambda:file_search.open_search(e,'pdf'),'Ctrl+Shift+F',tiny=True)
    r.title()
    b('Drukuj','Printer',lambda:print_dialog(e),'Ctrl+P',tiny=True)
    b('Miniatury','PanelsTopLeft',lambda:e.list.setVisible(e.list.isHidden()),tiny=True)
    e.page_num=QSpinBox();e.page_num.setFixedWidth(74);e.total=QLabel()
    e.page_num.editingFinished.connect(lambda:jump(e,e.page_num.value()-1))
    b('Poprzednia strona','ChevronLeft',lambda:jump(e,e.current_index-1),'PgUp',tiny=True)
    r.bar.addWidget(e.page_num);r.bar.addWidget(e.total)
    b('Następna strona','ChevronRight',lambda:jump(e,e.current_index+1),'PgDown',tiny=True)
    r.hot('Ctrl+Home',lambda:jump(e,0));r.hot('Ctrl+End',lambda:jump(e,e.list.count()-1))
    r.page("Czytanie")
    e.find_text=QLineEdit();e.find_text.setPlaceholderText('Znajdź w PDF…');e.find_text.setFixedWidth(179)
    e.find_text.returnPressed.connect(lambda:e.safe(lambda:tools.find(e)))
    r.bar.addWidget(e.find_text)
    def focus():
        if r.isHidden():return file_search.open_search(e,'pdf')
        r.stack.show();r.tabs.setCurrentIndex(0);e.find_text.setFocus();e.find_text.selectAll()
    r.hot('Ctrl+F',focus)
    b('Poprzedni wynik','ChevronLeft',lambda:tools.find(e,True),'Shift+F3',tiny=True)
    b('Następny wynik','ChevronRight',lambda:tools.find(e),'F3',tiny=True)
    r.sep()
    e.zoom=QComboBox();e.zoom.addItems(['Dopasuj','75%','100%','150%','200%','Szerokość','300%','400%','50%'])
    e.zoom.activated.connect(lambda _:e.safe(lambda:e.display(e.current_index)))
    b('Pomniejsz','AArrowDown',lambda:zoom(e,-1),'Ctrl+-',tiny=True);r.bar.addWidget(e.zoom)
    b('Powiększ','AArrowUp',lambda:zoom(e,1),'Ctrl++',tiny=True)
    r.sep()
    e.zoom.setFixedWidth(130)
    e.area=QCheckBox("Zaznacz obszar");r.bar.addWidget(e.area)
    e.place_text=QCheckBox("Wpisz w miejscu")
    e.place_text.setToolTip("Kliknij na stronie, aby dodać w tym miejscu wiersz tekstu.")
    b('Kopiuj','Copy',lambda:copy_text(e),'Ctrl+C')
    b('Zakreśl','Highlighter',lambda:tools.mark(e))
    b('Komentarz','MessageSquarePlus',e.comment);b('Tekst','TextCursorInput',e.insert_text)
    r.page('Strony')
    e.outline_box=QComboBox();e.outline_box.setFixedWidth(189)
    e.outline_box.activated.connect(lambda i:jump(e,e.outline_box.itemData(i)) if i>0 else None)
    r.bar.addWidget(e.outline_box)
    for title,icon,op in [('W lewo','Undo2','rotate_left'),('W prawo','Redo2','rotate'),('Przenieś wyżej','ChevronLeft','up'),('Przenieś niżej','ChevronRight','down'),
        ('Duplikuj','Copy','duplicate'),('Pusta strona','FilePlus2','blank'),('Dołącz PDF','Files','append'),('Usuń stronę','Trash2','delete')]:
        b(title,icon,lambda k=op:e.pages(k))
    b('Wydziel strony','Scissors',lambda:tools.extract(e))
    r.page('Notatki')
    e.highlighter=QCheckBox("Zakreślaj")
    e.pin_mode=QCheckBox("Przypnij notatkę")
    e.draw=QCheckBox('Rysuj')
    modes=(e.draw,e.area,e.place_text,e.highlighter,e.pin_mode)
    for tool in (e.highlighter,e.pin_mode,e.draw):r.bar.addWidget(tool)
    def hint():
        if e.highlighter.isChecked():e.status.setText("Zakreślacz • kliknij tekst lub przeciągnij po stronie. Esc kończy.")
        elif e.pin_mode.isChecked():e.status.setText("Kliknij miejsce na stronie, aby dodać notatkę.")
        else:e.status.setText("")
    def stop():
        for tool in modes:tool.setChecked(False)
        e.preview.corner=None
        e.preview.stroke=[]
        e.preview.update()
    r.hot("Esc",stop)
    def activate(mode,on):
        if on:
            for other in modes:
                if other is not mode:other.setChecked(False)
        e.preview.setCursor(Qt.IBeamCursor if e.place_text.isChecked() else Qt.CrossCursor if any(m.isChecked() for m in modes) else Qt.ArrowCursor)
        hint()
    for mode in modes:mode.toggled.connect(lambda on,m=mode:activate(m,on))
    e.ink_color=palette([('Niebieski','1E4DA3'),('Czarny','182231'),('Zielony','147B4A'),('Czerwony','B42C35'),('Fioletowy','7742AA')])
    e.pen_size=QSpinBox();e.pen_size.setRange(1,16);e.pen_size.setValue(2);e.pen_size.setSuffix(' pt')
    r.bar.addWidget(e.ink_color);r.bar.addWidget(e.pen_size);r.sep()
    e.marker=palette([('Żółty','FFE468'),('Limonkowy','A5F78B'),('Różowy','FF99C0'),('Błękitny','75D8FF')])
    r.bar.addWidget(e.marker);b('Zakreśl','Highlighter',lambda:tools.mark(e))
    b('Komentarz','MessageSquarePlus',e.comment)
    b('Usuń ostatnią adnotację','Trash2',lambda:e.pages("remove_mark"))
    r.page('Edycja i podpis')
    r.bar.addWidget(e.place_text)
    from .cross_office import inspect_pdf,scan_table
    b('Analiza PDF','FileSearch',menu=[('Rozpoznaj rodzaj stron',lambda:inspect_pdf(e)),('Strona lub skan do XLSX…',lambda:scan_table(e))])
    b('Edytuj blok','FilePenLine',lambda:extra.edit_block(e))
    b('Obraz','Image',lambda:extra.publish(e,'image'));b('Formularz','ClipboardPaste',e.form);b('Spłaszcz kopię','FileOutput',lambda:extra.flatten(e))
    b('Nowe pole','Square',lambda:extra.publish(e,'field'))
    b('Podpis','PenLine',menu=[('Odręczny',lambda:extra.sign(e)),('Certyfikat PFX',lambda:extra.publish(e,'sign'))])
    b('Zamazanie','SquareDashed',menu=[('Dodaj obszar',lambda:extra.queue(e)),('Zapisz zamazaną kopię',lambda:extra.mask(e)),('Zapisz zamazaną kopię z OCR',lambda:extra.mask(e,True)),('Wyczyść',lambda:extra.clear(e))])
    b('OCR strony','Scan',e.ocr);b('OCR dokumentu','FileSearch',lambda:extra.ocr(e))
    r.page('Plik')
    b("Nowy","FilePlus2",e.new);b("Otwórz…","FolderOpen",e.open_file,'Ctrl+O')
    b("Moje dokumenty","Files",e.recent);b("Wersje","History",lambda:history(e,'pdf'))
    b('Porównaj PDF…','PanelsTopLeft',lambda:compare(e))
    b('Kompresja','FileOutput',lambda:extra.publish(e,'compress'))
    e.find_hit=None;e.last_query='';e.search_data=None;e.selected_boxes=[]

