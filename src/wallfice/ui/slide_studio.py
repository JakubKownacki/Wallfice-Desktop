from io import BytesIO
from PySide6.QtCore import Qt,QPointF,QRectF,QSize,QTimer,QEvent
from PySide6.QtGui import (QPixmap,QPainter,QPen,QColor,QFont,QTextDocument,QTextCursor,QTextBlockFormat,
    QTextCharFormat,QTextOption,QKeySequence,QShortcut)
from PySide6.QtWidgets import (QWidget,QDialog,QHBoxLayout,QVBoxLayout,QComboBox,QSpinBox,QColorDialog,QMenu,
    QInputDialog,QScrollArea,QSplitter,QTableWidget,QTableWidgetItem,QDialogButtonBox,QPlainTextEdit,QLineEdit,QApplication)
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.enum.text import PP_ALIGN,MSO_ANCHOR
from pptx.util import Pt
from pptx.dml.color import RGBColor
from wallfice.office import decks,slide_actions as act
from . import slide_layout as layout_tools
from .work_ribbon import Strip,Thumbnails
from .results import label

def frame_text(p,shape,r):
    from .slides import font_data,rgb
    frame=shape.text_frame
    area=r.adjusted(frame.margin_left.pt,frame.margin_top.pt,-frame.margin_right.pt,-frame.margin_bottom.pt)
    if area.width()<=0 or area.height()<=0:return
    family,pt,bold,color=font_data(shape)
    doc=QTextDocument();doc.setDocumentMargin(0);doc.setTextWidth(area.width())
    options=doc.defaultTextOption()
    options.setWrapMode(QTextOption.WordWrap if frame.word_wrap is not False else QTextOption.NoWrap)
    doc.setDefaultTextOption(options)
    cursor=QTextCursor(doc)
    for i,par in enumerate(frame.paragraphs):
        block=QTextBlockFormat()
        block.setAlignment({PP_ALIGN.CENTER:Qt.AlignHCenter,PP_ALIGN.RIGHT:Qt.AlignRight,PP_ALIGN.JUSTIFY:Qt.AlignJustify}.get(par.alignment,Qt.AlignLeft))
        if par.space_before:block.setTopMargin(par.space_before.pt)
        if par.space_after:block.setBottomMargin(par.space_after.pt)
        if i:cursor.insertBlock(block)
        else:cursor.setBlockFormat(block)
        runs=iter(par.runs)
        for node in par._p:
            if node.tag.endswith('}br'):
                cursor.insertText('\u2028');continue
            if not node.tag.endswith('}r'):continue
            run=next(runs)
            f=run.font;fmt=QTextCharFormat();font=QFont(f.name or par.font.name or family)
            font.setPixelSize(max(1,round((f.size or par.font.size).pt if f.size or par.font.size else pt)))
            font.setBold(bool(f.bold if f.bold is not None else par.font.bold if par.font.bold is not None else bold))
            font.setItalic(bool(f.italic if f.italic is not None else par.font.italic))
            font.setUnderline(bool(f.underline if f.underline is not None else par.font.underline))
            fmt.setFont(font);fmt.setForeground(rgb(f.color,color.name()))
            cursor.insertText(run.text.replace('\v','\u2028'),fmt)
        if not par.runs and par.text:cursor.insertText(par.text)
    shift=max(0,area.height()-doc.size().height())
    anchor=frame.vertical_anchor
    y=shift if anchor==MSO_ANCHOR.BOTTOM else 0 if anchor==MSO_ANCHOR.TOP else shift*.5
    p.save()
    try:
        p.setClipRect(area,Qt.IntersectClip);p.translate(area.x(),area.y()+y);doc.drawContents(p)
    finally:p.restore()

def thumb(e,i):
    from .slides import draw
    w,h=e.size_pts();scale=min(236/w,158/h)
    pix=QPixmap(int(w*scale),int(h*scale));pix.fill(Qt.white);p=QPainter(pix)
    try:p.scale(scale,scale);draw(p,e.prs.slides[i],w,h)
    finally:p.end()
    return pix

def selected(e):
    return [e.slide.shapes[i] for i in sorted(e.multi) if 0<=i<len(e.slide.shapes)]

def duplicate(e,whole=False):
    if whole or e.selected<0:
        act.copy_slide(e.prs,e.index);e.index+=1;e.select(-1);e.persist()
    else:
        ids=[act.clone_shape(e.slide,s) for s in selected(e)]
        e.select(ids[-1]);e.multi=set(ids);e.persist()

def add_blank(e):
    act.sibling(e.prs,e.index);e.index+=1;e.select(-1);e.persist()

def layer(e,front):
    if e.shape is None:raise ValueError("Wybierz element.")
    e.select(act.move_layer(e.slide,e.shape,front));e.persist()

def align(e,mode):
    act.align(selected(e),mode,*e.size_pts());e.persist()

def shape(e,oval):
    w,h=e.size_pts()
    item=decks.box(e.slide,w*.33,h*.32,w*.25,h*.25,decks.STYLES[e.style_box.currentText()][1],decks.MSO_SHAPE.OVAL if oval else decks.MSO_SHAPE.RECTANGLE)
    item.name='Elipsa' if oval else 'Prostokąt'
    e.select(len(e.slide.shapes)-1);e.persist()

def color(e,prop):
    c=QColorDialog.getColor(QColor('#0D7466'),e,'Kolor')
    if not c.isValid():return
    if prop=='bg':
        decks.paint(e.slide.background.fill,c.name()[1:]);e.persist()
    else:format_selection(e,prop,c.name()[1:])

def format_selection(e,prop,value=None):
    objs=[o for o in selected(e) if o.has_text_frame]
    if not objs:raise ValueError("Zaznacz tekst lub kształt na slajdzie.")
    if prop in ('bold','italic','underline'):
        p=objs[0].text_frame.paragraphs[0]
        value=not bool(getattr(p.runs[0].font if p.runs else p.font,prop))
    for obj in objs:
        if prop=='fill':decks.paint(obj.fill,value);continue
        for par in obj.text_frame.paragraphs:
            if prop=='align':par.alignment=value;continue
            for font in [par.font]+[r.font for r in par.runs]:
                if prop=='color':font.color.rgb=RGBColor.from_string(value)
                else:setattr(font,prop,value)
    e.persist()

def notes(e):
    old=''
    if e.slide.has_notes_slide:
        tf=e.slide.notes_slide.notes_text_frame
        if tf:old=tf.text
    value,ok=QInputDialog.getMultiLineText(e,'Notatki prelegenta','Zapisane w PPTX, niewidoczne podczas pokazu',old)
    if ok and value!=old:
        tf=e.slide.notes_slide.notes_text_frame
        if tf is None:raise ValueError('Ten układ nie ma pola notatek.')
        tf.text=value;e.persist()

def table(e,insert=False):
    w,h=e.size_pts()
    if insert:
        n,ok=QInputDialog.getInt(e,'Tabela','Wiersze',4,1,30)
        if not ok:return
        m,ok=QInputDialog.getInt(e,'Tabela','Kolumny',3,1,15)
        if not ok:return
    else:
        tab=e.shape.table;n,m=len(tab.rows),len(tab.columns)
    dlg=QDialog(e);dlg.setWindowTitle("Treść tabeli");dlg.resize(620,380)
    lay=QVBoxLayout(dlg);grid=QTableWidget(n,m);lay.addWidget(grid)
    if not insert:
        for i in range(n):
            for j in range(m):grid.setItem(i,j,QTableWidgetItem(tab.cell(i,j).text))
    bar=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
    bar.accepted.connect(dlg.accept);bar.rejected.connect(dlg.reject);lay.addWidget(bar)
    if not dlg.exec():return
    if insert:
        tab=e.slide.shapes.add_table(n,m,Pt(w*.09),Pt(h*.25),Pt(w*.82),Pt(h*.56)).table
        e.select(len(e.slide.shapes)-1)
    for i in range(n):
        for j in range(m):
            val=grid.item(i,j).text() if grid.item(i,j) else ''
            cell=tab.cell(i,j)
            if val!=cell.text:cell.text=val
    e.persist()

def chart(e,kind=None,imported=None):
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE
    s=e.shape
    old='Kategoria | Plan | Wykonanie\nStyczeń | 45 | 53\nLuty | 48 | 59'
    update=kind is None and s is not None and s.has_chart
    if update:
        from .slides import series_data
        _,rows,names=series_data(s.chart)
        old=' | '.join(['Kategoria']+[key for key,v in rows])+'\n'+'\n'.join(' | '.join([name]+[str(v[i]) if v[i] is not None else '' for key,v in rows]) for i,name in enumerate(names))
    if kind in (XL_CHART_TYPE.PIE,XL_CHART_TYPE.DOUGHNUT):old='Wydatek | Koszt\nPrzejazd | 150\nNocleg | 420\nPosiłki | 250'
    before=old
    if imported is not None:old=imported
    val,ok=QInputDialog.getMultiLineText(e,'Dane wykresu','Nagłówki i wartości. Rozdziel kolumny znakiem | lub tabulatorem.',old)
    if not ok:return
    if val==before and update:return
    lines=[[x.strip() for x in line.replace('\t','|').split('|')] for line in val.splitlines() if line.strip()]
    if len(lines)<2 or not 2<=len(lines[0])<=9 or any(len(row)!=len(lines[0]) or not row[0] for row in lines):
        raise ValueError("Wpisz kategorię oraz od jednej do ośmiu serii danych. Sprawdź liczbę kolumn.")
    from math import isfinite
    data=CategoryChartData();data.categories=[r[0] for r in lines[1:]]
    for i,key in enumerate(lines[0][1:],1):
        try:values=[float(r[i].replace(',','.')) if r[i] else None for r in lines[1:]]
        except ValueError:raise ValueError('Wartości wykresu muszą być liczbami.')
        if not key or not all(isfinite(x) for x in values if x is not None):raise ValueError("Sprawdź dane serii.")
        data.add_series(key,values)
    chart_kind=s.chart.chart_type if update else (kind or XL_CHART_TYPE.COLUMN_CLUSTERED)
    if chart_kind in (XL_CHART_TYPE.PIE,XL_CHART_TYPE.DOUGHNUT) and len(lines[0])!=2:raise ValueError("Dla wykresu kołowego wybierz jedną serię.")
    if update:s.chart.replace_data(data)
    else:
        w,h=e.size_pts()
        shape=e.slide.shapes.add_chart(chart_kind,Pt(w*.10),Pt(h*.18),Pt(w*.8),Pt(h*.7),data)
        shape.chart.has_legend=True
        e.select(len(e.slide.shapes)-1)
    e.persist()

def move_keys(e,x,y):
    if not e.multi:return
    w,h=e.size_pts()
    for s in selected(e):
        s.left=max(0,min(s.left+Pt(x),Pt(w)-s.width))
        s.top=max(0,min(s.top+Pt(y),Pt(h)-s.height))
    e.persist()

def build(e):
    from .slides import Canvas,font_data
    e.multi=set();e.guides=True;e.grid=False
    layout=QVBoxLayout(e);layout.setSpacing(6);layout.setContentsMargins(8,6,8,7)
    from .design.theme import bind
    bind(e, '')
    r=e.ribbon=Strip(e,'#007f87');layout.addWidget(r);b=r.command
    from .design.studio import badge
    from PySide6.QtWidgets import QLabel
    mark=QLabel()
    badge(mark,'pptx')
    r.top.addWidget(mark)
    b('Zapisz','Save',e.save_file,'Ctrl+S',primary=True)
    b('Zapisz jako…','SaveAs',e.export,'F12',tiny=True)
    b('Cofnij','Undo2',e.undo,'Ctrl+Z',tiny=True)
    b('Ponów','Redo2',lambda:e.undo(True),'Ctrl+Y',tiny=True)
    from . import file_search
    b('Szukaj w pliku','FileSearch',lambda:file_search.open_search(e,'pptx'),'Ctrl+Shift+F',tiny=True)
    def print_slides():
        from .slides import pdf_copy
        from .pdf_studio import print_pages
        from PySide6.QtPrintSupport import QPrinter,QPrintDialog
        printer=QPrinter(QPrinter.HighResolution)
        prompt=QPrintDialog(printer,e)
        if prompt.exec()==QDialog.Accepted:
            print_pages(pdf_copy(e.prs),printer,range(len(e.prs.slides)))
    r.hot('Ctrl+F',lambda:file_search.open_search(e,'pptx'))
    r.hot('Ctrl+P',print_slides)
    r.title()
    b('Pokaz','Expand',lambda:e.showtime(False),'F5')
    r.page("Narzędzia główne")
    b("Nowy slajd","FilePlus2",e.insert,"Ctrl+M")
    b("Duplikuj","Copy",lambda:duplicate(e),"Ctrl+D")
    b("Kopiuj","CopyCheck",lambda:copy_selection(e),"Ctrl+C",tiny=True)
    b("Wklej","ClipboardPaste",lambda:paste_selection(e),"Ctrl+V",tiny=True)
    r.sep()
    e.font_name=QComboBox()
    e.font_name.addItems(["Arial","Calibri","Aptos","Segoe UI","Times New Roman","Georgia","Verdana","Consolas","Cambria","Tahoma","DejaVu Sans"])
    e.font_name.setEditable(True);e.font_name.setFixedWidth(121)
    e.font_name.activated.connect(lambda _:e.safe(lambda:format_selection(e,'name',e.font_name.currentText())))
    e.font_name.lineEdit().returnPressed.connect(lambda:e.safe(lambda:format_selection(e,'name',e.font_name.currentText())))
    r.bar.addWidget(e.font_name)
    e.size_box=QSpinBox();e.size_box.setRange(3,288);e.size_box.setValue(22);e.size_box.setFixedWidth(67)
    e.size_box.editingFinished.connect(lambda:e.safe(lambda:format_selection(e,'size',Pt(e.size_box.value()))) if e.shape is not None and e.shape.has_text_frame and e.size_box.value()!=font_data(e.shape)[1] else None)
    r.bar.addWidget(e.size_box)
    for title,key,art,sc in [('Pogrubienie','bold','Bold','Ctrl+B'),('Kursywa','italic','Italic','Ctrl+I'),('Podkreślenie','underline','Underline','Ctrl+U')]:
        b(title,art,lambda k=key:format_selection(e,k),sc,tiny=True)
    b('Kolor tekstu','Baseline',lambda:color(e,'color'),tiny=True);b('Wypełnienie','PaintBucket',lambda:color(e,'fill'),tiny=True)
    r.sep()
    for cap,side in [('Do lewej','Left'),('Wyśrodkuj','Center'),('Do prawej','Right')]:
        b(cap,'Align'+side,lambda s=side:format_selection(e,'align',getattr(PP_ALIGN,s.upper())),tiny=True)
    b('Edytuj','FilePenLine',e.edit,'F2')
    b("Usuń element","Trash2",e.erase,tiny=True)
    r.page('Wstawianie')
    from .cross_office import import_chart
    b('Wykres z XLSX','ChartNoAxesColumn',lambda:import_chart(e))
    b('Pole tekstowe','Baseline',e.text);b('Obraz','Image',e.picture)
    b('Prostokąt','Square',lambda:shape(e,False));b('Elipsa','Circle',lambda:shape(e,True))
    b('Tabela','Table2',lambda:table(e,True));b('Wykres','ChartNoAxesColumn',menu=[(title,lambda k=k:chart(e,k)) for title,k in [
        ('Kolumnowy',layout_tools.Types.COLUMN_CLUSTERED),('Liniowy',layout_tools.Types.LINE_MARKERS),('Kołowy',layout_tools.Types.PIE),
        ('Pierścieniowy',layout_tools.Types.DOUGHNUT),('Słupkowy',layout_tools.Types.BAR_CLUSTERED)]])
    b('Schemat','ListTree',menu=[('Hierarchia',lambda:layout_tools.diagram(e,'tree')),('Proces',lambda:layout_tools.diagram(e,'process'))])
    b('Prelegent','PanelsTopLeft',lambda:play(e,True,True))
    from . import presentation_review as review
    b('Przygotuj pokaz','ListChecks',menu=[('Sprawdź skład slajdów',lambda:review.review(e)),('Próba z pomiarem czasu',lambda:review.rehearsal(e)),('PDF z notatkami prelegenta',lambda:review.notes_pdf(e)),('PDF dla widzów bez notatek',lambda:e.export(True))])
    b('Efekty','Expand',menu=[('Zanikanie na tym slajdzie',lambda:set_transition(e,True)),
        ('Zanikanie na wszystkich slajdach',lambda:set_transition(e,True,True)),
        ('Usuń zanikanie z tego slajdu',lambda:set_transition(e,False)),
        ('Usuń zanikanie ze wszystkich slajdów',lambda:set_transition(e,False,True)),
        ('Pokaz po jednym obiekcie · tylko w Wallfice',lambda:play(e,True,False,True))])
    b('Notatki','FileText',lambda:notes(e));b('Skróć z AI','MessagesSquare',e.shorten)
    r.page('Slajdy')
    e.mode=QComboBox();e.mode.addItems(decks.LAYOUTS);e.mode.setCurrentIndex(1)
    e.style_box=QComboBox();e.style_box.addItems(decks.STYLES)
    from wallfice.office import hub
    e.style_box.setCurrentText(hub.get(e.store,e.project,"slide_style","Bałtyk"))
    r.bar.addWidget(e.mode);r.bar.addWidget(e.style_box)
    b('Dodaj','FilePlus2',e.insert);b('Pusty','Square',lambda:add_blank(e))
    b('Kopiuj slajd','Copy',lambda:duplicate(e,True),'Ctrl+Shift+D')
    b('Wyżej','ChevronLeft',lambda:e.move(-1),tiny=True);b('Niżej','ChevronRight',lambda:e.move(1),tiny=True)
    b('Kolor tła','Palette',lambda:color(e,'bg'));b('Usuń slajd','Trash2',e.remove)
    r.page("Rozmieszczanie")
    b('Wyrównaj','AlignLeft',menu=[(title,lambda k=k:align(e,k)) for title,k in [
        ('Do lewej','left'),('Do środka w poziomie','center'),('Do prawej','right'),('Do góry','top'),('Do środka w pionie','middle'),
        ('Do dołu','bottom'),('Rozłóż w poziomie','distx'),('Rozłóż w pionie','disty')]])
    b("Grupuj","PanelsTopLeft",lambda:layout_tools.group(e),"Ctrl+G")
    b("Rozgrupuj","Grid2X2",lambda:layout_tools.group(e,True),"Ctrl+Shift+G")
    b("Rozmiar i obrót","Scaling",lambda:size_position(e))
    b('Na wierzch','PanelTop',lambda:layer(e,True));b('Na spód','PanelBottom',lambda:layer(e,False))
    def toggle(k):setattr(e,k,not getattr(e,k));e.canvas.update()
    for name,k,icon in [('Prowadnice','Ruler','Scan'),('Siatka','Grid2X2','Grid2X2')]:
        flag='guides' if k=='Ruler' else 'grid'
        button=b(name,k,lambda f=flag:toggle(f));button.setCheckable(True);button.setChecked(getattr(e,flag))
    from .slide_show import play,set_transition
    r.page('Pokaz i plik')
    b('Od początku','Expand',lambda:e.showtime(False));b('Od bieżącego','Eye',lambda:e.showtime(True),'Shift+F5')
    b('Prelegent','PanelsTopLeft',lambda:play(e,True,True))
    b('Przygotuj pokaz','ListChecks',menu=[('Sprawdź skład slajdów',lambda:review.review(e)),('Próba z pomiarem czasu',lambda:review.rehearsal(e)),('PDF z notatkami prelegenta',lambda:review.notes_pdf(e)),('PDF dla widzów bez notatek',lambda:e.export(True))])
    b('Efekty','Expand',menu=[('Zanikanie na tym slajdzie',lambda:set_transition(e,True)),
        ('Zanikanie na wszystkich slajdach',lambda:set_transition(e,True,True)),
        ('Usuń zanikanie z tego slajdu',lambda:set_transition(e,False)),
        ('Usuń zanikanie ze wszystkich slajdów',lambda:set_transition(e,False,True)),
        ('Pokaz po jednym obiekcie · tylko w Wallfice',lambda:play(e,True,False,True))])
    b('Notatki','FileText',lambda:notes(e));b('Eksportuj PDF','FileOutput',lambda:e.export(True))
    b('Zapisz jako…','SaveAs',e.export);b('Wersje','History',e.versions)
    split=QSplitter(Qt.Horizontal)
    e.pages=Thumbnails(lambda a,d:e.safe(lambda:e.move(d-a)))
    e.canvas=Canvas(e);e.canvas.setFocusPolicy(Qt.StrongFocus)
    e.slide_scroll=QScrollArea()
    e.slide_scroll.setWidgetResizable(True)
    e.slide_scroll.setWidget(e.canvas)
    e.slide_scroll.setFrameShape(QScrollArea.NoFrame)
    split.addWidget(e.pages);split.addWidget(e.slide_scroll);split.setStretchFactor(1,1);split.setSizes([175,970])
    layout.addWidget(split,1)
    e.note=label('','sub');layout.addWidget(e.note)
    e.pages.currentRowChanged.connect(e.choose)
    e.pages.setContextMenuPolicy(Qt.CustomContextMenu)
    def menu(pos):
        m=QMenu(e)
        for name,fn in [('Duplikuj slajd',lambda:duplicate(e,True)),('Pusty slajd',lambda:add_blank(e)),('Notatki prelegenta',lambda:notes(e)),('Usuń slajd',e.remove)]:
            m.addAction(name,lambda _=False,fn=fn:e.safe(fn))
        m.exec(e.pages.mapToGlobal(pos))
    e.pages.customContextMenuRequested.connect(menu)
    r.hot('Delete',e.erase,e.canvas);r.hot('Delete',e.remove,e.pages)
    for key,x,y in [('Left',-1,0),('Right',1,0),('Up',0,-1),('Down',0,1)]:
        for mod,n in [('',1),('Shift+',10)]:
            r.hot(mod+key,lambda dx=x*n,dy=y*n:move_keys(e,dx,dy),e.canvas)
    for key,d in [('PgUp',-1),('PgDown',1)]:r.hot(key,lambda d=d:e.step(d))
    e.refresh()


def grips(r):
    return [r.topLeft(),QPointF(r.center().x(),r.top()),r.topRight(),QPointF(r.right(),r.center().y()),
            r.bottomRight(),QPointF(r.center().x(),r.bottom()),r.bottomLeft(),QPointF(r.left(),r.center().y())]

def handles(canvas,p,w,h,scale):
    from .slides import rect
    e=canvas.e
    if e.grid:
        p.setPen(QPen(QColor(65,105,145,65),.9/scale,Qt.DotLine))
        for x in range(24,int(w),24):p.drawLine(x,0,x,int(h))
        for y in range(24,int(h),24):p.drawLine(0,y,int(w),y)
    for i in e.multi:
        if i>=len(e.slide.shapes):continue
        r=rect(e.slide.shapes[i])
        p.setPen(QPen(QColor('#2075c7'),1.5/scale))
        p.setBrush(Qt.NoBrush);p.drawRect(r)
        if i==e.selected:
            p.setBrush(Qt.white)
            for pt in grips(r):p.drawEllipse(pt,4.2/scale,4.2/scale)
    p.setPen(QPen(QColor('#cc3a4e'),1.2/scale,Qt.DashLine))
    for a,v in getattr(canvas,'lines',[]):
        if a==0:p.drawLine(QPointF(v,0),QPointF(v,h))
        else:p.drawLine(QPointF(0,v),QPointF(w,v))

def press(canvas,event):
    from .slides import rect
    canvas.setFocus()
    e=canvas.e;org,z=canvas.transform();pt=(event.position()-org)/z
    grip=next((k for k,g in enumerate(grips(rect(e.shape))) if (g-pt).manhattanLength()<11/z),None) if e.shape is not None else None
    if grip is None:
        def contains(obj):
            from PySide6.QtGui import QTransform
            r=rect(obj)
            pos=r.center()+QTransform().rotate(-obj.rotation).map(pt-r.center()) if obj.rotation else pt
            return obj.name!='Tło' and r.contains(pos)
        idx=next((i for i in reversed(range(len(e.slide.shapes))) if contains(e.slide.shapes[i])),-1)
        if idx>=0 and event.modifiers()&(Qt.ControlModifier|Qt.ShiftModifier):
            ids=e.multi^{idx}
            e.select(idx if idx in ids else max(ids,default=-1));e.multi=ids;canvas.update();return
        if idx not in e.multi:e.select(idx)
    if event.button()==Qt.RightButton:
        menu=QMenu(canvas)
        for text,fn in [('Edytuj',e.edit),('Rozmiar i obrót',lambda:size_position(e)),('Kopiuj',lambda:copy_selection(e)),('Wklej',lambda:paste_selection(e)),('Duplikuj',lambda:duplicate(e)),('Na wierzch',lambda:layer(e,True)),('Na spód',lambda:layer(e,False)),('Usuń',e.erase)]:
            menu.addAction(text,lambda _=False,fn=fn:e.safe(fn))
        menu.exec(event.globalPosition().toPoint());return
    if e.shape is not None:
        canvas.drag=(pt,{i:rect(e.slide.shapes[i]) for i in e.multi},grip);canvas.moved=False

def motion(canvas,event):
    from .slides import rect
    e=canvas.e
    if not canvas.drag or e.shape is None:return
    pt,saved,grip=canvas.drag
    org,z=canvas.transform();d=(event.position()-org)/z-pt
    if not canvas.moved and d.manhattanLength()<3/z:return
    canvas.moved=True;canvas.lines=[]
    w,h=e.size_pts();r=saved[e.selected];s=e.shape
    if grip is not None:
        left,top,right,bottom=r.left(),r.top(),r.right(),r.bottom()
        if grip in (0,6,7):left=max(0,min(right-8,left+d.x()))
        if grip in (2,3,4):right=min(w,max(left+8,right+d.x()))
        if grip in (0,1,2):top=max(0,min(bottom-8,top+d.y()))
        if grip in (4,5,6):bottom=min(h,max(top+8,bottom+d.y()))
        if grip%2==0 and r.width()>0 and r.height()>0 and (s.shape_type==MSO_SHAPE_TYPE.PICTURE or event.modifiers()&Qt.ShiftModifier):
            ratio=min((right-left)/r.width(),(bottom-top)/r.height())
            if grip in (0,6):left=right-r.width()*ratio
            else:right=left+r.width()*ratio
            if grip in (0,2):top=bottom-r.height()*ratio
            else:bottom=top+r.height()*ratio
        s.left,s.top=Pt(left),Pt(top);s.width,s.height=Pt(max(1,right-left)),Pt(max(1,bottom-top))
    else:
        whole=QRectF(r)
        for old in saved.values():whole=whole.united(old)
        if e.guides and not event.modifiers()&Qt.AltModifier:
            targets=[QRectF(0,0,w,h)]+[rect(obj) for i,obj in enumerate(e.slide.shapes) if i not in saved and obj.name!='Tło']
            for axis,points in enumerate([lambda r:(r.left(),r.center().x(),r.right()),lambda r:(r.top(),r.center().y(),r.bottom())]):
                diff,t=min(((v-a,v) for obj in targets for v in points(obj) for a in points(whole.translated(d))),key=lambda x:abs(x[0]))
                if abs(diff)<5/z:
                    canvas.lines.append((axis,t));d+=QPointF(diff,0) if not axis else QPointF(0,diff)
        dx=max(-whole.left(),min(d.x(),w-whole.right()));dy=max(-whole.top(),min(d.y(),h-whole.bottom()))
        for i,old in saved.items():
            obj=e.slide.shapes[i];obj.left=Pt(old.left()+dx);obj.top=Pt(old.top()+dy)
    canvas.update()

def release(canvas):
    if not canvas.drag:return
    canvas.drag=None;canvas.lines=[];canvas.update()
    if canvas.moved:canvas.e.safe(canvas.e.persist)

def slideshow(e,current):
    from .slide_show import play
    play(e,current)


def inline_text(e):
    """Edit over the slide and commit only after explicit acceptance."""
    from .slides import rect,font_data
    from PySide6.QtWidgets import QPushButton,QLabel
    from PySide6.QtCore import QPoint
    obj=e.shape
    if obj is None or not obj.has_text_frame:return
    r=rect(obj);origin,z=e.canvas.transform()
    face,point,bold,_=font_data(obj)
    dialog=QDialog(e,Qt.Dialog|Qt.FramelessWindowHint)
    dialog.setObjectName("textOverlay")
    dialog.setStyleSheet("""#textOverlay{border:2px solid #1978bb;background:#f3f6fa}
        QPlainTextEdit{border:none;background:white;color:#162f46;padding:3px}
        QPushButton{padding:5px 10px}""")
    box=QVBoxLayout(dialog);box.setContentsMargins(2,2,2,2);box.setSpacing(2)
    field=QPlainTextEdit();field.setPlainText(obj.text.replace('\v','\n'))
    field.setObjectName('tekstSlajdu')
    font=QFont(face);font.setPixelSize(max(12,min(110,round(point*z))));font.setBold(bold)
    field.setFont(font);box.addWidget(field)
    row=QHBoxLayout();row.setContentsMargins(6,1,6,3)
    row.addWidget(QLabel("Ctrl + Enter"));row.addStretch()
    for title,fn in [("Anuluj",dialog.reject),("Zastosuj",dialog.accept)]:
        button=QPushButton(title);button.setAutoDefault(False);button.clicked.connect(fn);row.addWidget(button)
    box.addLayout(row)
    for k in ('Ctrl+Return','Ctrl+Enter'):QShortcut(QKeySequence(k),dialog,activated=dialog.accept)
    pos=e.canvas.mapToGlobal((origin+r.topLeft()*z).toPoint())
    screen=e.canvas.screen().availableGeometry()
    width=min(screen.width(),max(310,round(r.width()*z)))
    height=min(screen.height(),max(124,round(r.height()*z)+54))
    dialog.resize(width,height)
    dialog.move(max(screen.x(),min(pos.x(),screen.right()-width)),max(screen.y(),min(pos.y(),screen.bottom()-height)))
    field.selectAll();field.setFocus()
    accepted=dialog.exec();new=field.toPlainText();dialog.deleteLater()
    if accepted and new!=obj.text.replace('\v','\n'):e.replace(new)

def size_position(e):
    from .slides import rect
    from PySide6.QtWidgets import QDoubleSpinBox,QFormLayout,QCheckBox
    obj=e.shape
    if obj is None:raise ValueError("Zaznacz obiekt na slajdzie.")
    if obj.shape_type==MSO_SHAPE_TYPE.GROUP:raise ValueError("Zaznacz pojedynczy obiekt poza grupą.")
    d=QDialog(e);d.setWindowTitle("Pozycja i rozmiar")
    form=QFormLayout(d);w,h=e.size_pts()
    def entry(caption,val,lo,hi,suffix=' pt'):
        sp=QDoubleSpinBox();sp.setDecimals(2);sp.setRange(lo,hi);sp.setValue(val);sp.setSuffix(suffix)
        form.addRow(caption,sp);return sp
    r=rect(obj)
    x=entry("Od lewej",r.left(),-w,2*w);y=entry("Od góry",r.top(),-h,2*h)
    width=entry("Szerokość",r.width(),1,4*w);height=entry("Wysokość",r.height(),1,4*h)
    lock=QCheckBox("Zachowaj proporcje");form.addRow(lock)
    image=obj.shape_type==MSO_SHAPE_TYPE.PICTURE
    lock.setChecked(image);ratio=r.width()/max(.01,r.height())
    def change(other,val):
        if not lock.isChecked():return
        other.blockSignals(True);other.setValue(val);other.blockSignals(False)
    width.valueChanged.connect(lambda v:change(height,v/max(.001,ratio)))
    height.valueChanged.connect(lambda v:change(width,v*ratio))
    angle=entry("Obrót",obj.rotation,-360,360,'°')
    if image:
        cuts=[entry('Przytnij '+label,getattr(obj,'crop_'+key)*100,-100,99,' %') for label,key in
              [('z lewej','left'),('z prawej','right'),('od góry','top'),('od dołu','bottom')]]
    bar=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
    bar.accepted.connect(d.accept);bar.rejected.connect(d.reject);form.addRow(bar)
    if not d.exec():return
    if image:
        l,r,t,b=[i.value()/100 for i in cuts]
        if l+r>=1 or t+b>=1:raise ValueError("Kadrowanie usuwa cały obraz.")
        obj.crop_left,obj.crop_right,obj.crop_top,obj.crop_bottom=l,r,t,b
    obj.left,obj.top,obj.width,obj.height=[Pt(f.value()) for f in (x,y,width,height)]
    obj.rotation=angle.value()
    e.persist()

def copy_selection(e):
    from PySide6.QtCore import QMimeData
    from PySide6.QtGui import QImage
    from uuid import uuid4
    if not e.multi:raise ValueError('Zaznacz obiekt na slajdzie.')
    token=uuid4().hex;mime=QMimeData()
    mime.setData('application/x-wallfice-slide-parts',token.encode())
    if e.shape.shape_type==MSO_SHAPE_TYPE.PICTURE:mime.setImageData(QImage.fromData(e.shape.image.blob))
    text='\n'.join(obj.text for obj in selected(e) if obj.has_text_frame and obj.text)
    if text:mime.setText(text)
    e.copied=(token,e.draft.id,e.draft.revision,e.index,sorted(e.multi))
    QApplication.clipboard().setMimeData(mime)
    e.note.setText("Skopiowano obiekty. Ctrl+V wkleja je na wybranym slajdzie.")

def paste_selection(e):
    from PySide6.QtCore import QBuffer,QIODevice
    clip=QApplication.clipboard();mime=clip.mimeData()
    if not mime:raise ValueError("Schowek jest pusty.")
    saved=getattr(e,'copied',None)
    w,h=e.size_pts()
    if saved and saved[0].encode()==bytes(mime.data('application/x-wallfice-slide-parts')) and saved[1:3]==(e.draft.id,e.draft.revision):
        source=e.prs.slides[saved[3]]
        ids=[act.clone_shape(e.slide,source.shapes[i]) for i in saved[4]]
        e.select(ids[-1]);e.multi=set(ids);e.persist()
    elif mime.hasImage():
        im=clip.image()
        if im.isNull() or im.width()*im.height()>24000000:raise ValueError("Wybierz obraz do 24 mln pikseli.")
        buf=QBuffer();buf.open(QIODevice.WriteOnly);im.save(buf,"PNG")
        factor=min(w*.7/im.width(),h*.72/im.height());iw,ih=im.width()*factor,im.height()*factor
        e.slide.shapes.add_picture(BytesIO(bytes(buf.data())),Pt((w-iw)/2),Pt((h-ih)/2),Pt(iw),Pt(ih))
        e.select(len(e.slide.shapes)-1);e.persist()
    elif mime.hasText() and mime.text().strip():
        decks.label(e.slide,w*.08,h*.28,w*.84,h*.44,mime.text(),24,"187768",role="Tekst")
        e.select(len(e.slide.shapes)-1);e.persist()
    else:raise ValueError("Skopiuj element ponownie lub wklej obraz albo tekst.")

