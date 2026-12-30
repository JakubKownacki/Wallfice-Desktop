"""Local PPTX editor and slide show. Draw the same editable elements on screen and PDF."""
from io import BytesIO
from pathlib import Path
from PySide6.QtCore import Qt,QSize,QRectF,QPointF,QSizeF,QMarginsF,QBuffer,QIODevice
from PySide6.QtGui import (QPainter,QBrush,QPen,QFont,QColor,QImage,QPdfWriter,QPageLayout,
    QPageSize,QKeySequence,QShortcut)
from PySide6.QtWidgets import (QWidget,QDialog,QHBoxLayout,QVBoxLayout,QListWidget,QComboBox,
    QPlainTextEdit,QLineEdit,QMessageBox,QFileDialog,QInputDialog,QSplitter,QSpinBox,QFormLayout,
    QDialogButtonBox,QLabel,QMenu,QPushButton,QSizePolicy)
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.enum.dml import MSO_FILL_TYPE
from pptx.util import Pt
from wallfice.office import decks,hub
from wallfice.editors.files import DocumentDraft,read_file,write_file
from . import slide_studio,slide_layout
from .results import label,btn

def rect(shape):
    return QRectF(*(float(getattr(shape,name) or 0)/12700 for name in ("left","top","width","height")))

def rgb(color,fallback):
    try:return QColor("#"+str(color.rgb))
    except (AttributeError,TypeError,ValueError):return QColor(fallback)

def fill_color(fill,fallback):
    try:return rgb(fill.fore_color,fallback)
    except (AttributeError,ValueError,TypeError):return QColor(fallback)

def font_data(shape):
    p=shape.text_frame.paragraphs[0]
    f=p.runs[0].font if p.runs else p.font
    return (f.name or "Arial",int(f.size.pt) if f.size else 22,bool(f.bold),rgb(f.color,"#192F47"))

def series_data(chart):
    from pptx.enum.chart import XL_CHART_TYPE as Types
    if len(chart.plots)!=1 or chart.chart_type not in (Types.LINE_MARKERS,Types.LINE,Types.COLUMN_CLUSTERED,Types.PIE,Types.DOUGHNUT,Types.BAR_CLUSTERED):
        raise ValueError("Nieobsługiwany rodzaj wykresu. Wybierz inny typ lub wstaw jego obraz.")
    rows=[(s.name or "Seria "+str(i+1),list(s.values)) for i,s in enumerate(chart.series)]
    labels=[str(c.label) for c in chart.plots[0].categories]
    if not labels or not rows or len(rows)>8 or any(len(values)!=len(labels) for _,values in rows):
        raise ValueError("Wykres ma brakujące dane lub więcej niż osiem serii.")
    return chart.chart_type!=Types.COLUMN_CLUSTERED,rows,labels

def chart_view(p,r,chart):
    trend,rows,names=series_data(chart)
    types=slide_layout.Types
    if chart.chart_type==types.BAR_CLUSTERED:return slide_layout.bars(p,r,chart,rows,names)
    if chart.chart_type in (types.PIE,types.DOUGHNUT):return slide_layout.pies(p,r,chart,rows,names)
    numbers=[v for _,vs in rows for v in vs if v is not None]+[0]
    multi=len(rows)>1
    top,bottom=max(numbers),min(numbers)
    pad=34+(22*((len(rows)+2)//3) if multi else 0)
    factor=max(1,r.height()-pad-59)/max(top-bottom,0.01)
    step=r.width()/len(names)
    baseline=r.top()+pad+factor*top
    colors=["#14796A","#395BBA","#B04B18","#7957AA","#027F9E","#9B294B","#735832","#344E50"]
    font=QFont("Arial")
    font.setPixelSize(12 if multi else 14)
    p.setFont(font)
    p.setPen(QPen(QColor("#AFAFAF"),1))
    p.drawLine(QPointF(r.left(),baseline),QPointF(r.right(),baseline))
    for j,(name,values) in enumerate(rows):
        color=QColor(colors[j]) if multi else fill_color(chart.series[0].format.fill,colors[0])
        if multi:
            width=r.width()/min(3,len(rows))
            left=r.left()+width*(j%3)
            y=r.top()+22*(j//3)
            p.fillRect(QRectF(left+3,y+5,10,10),color)
            p.setPen(QColor("#213047"))
            p.drawText(QRectF(left+18,y,width-20,21),Qt.AlignVCenter,p.fontMetrics().elidedText(name,Qt.ElideRight,int(width-20)))
        prev=None
        for i,v in enumerate(values):
            if v is None:
                prev=None
                continue
            unit=step*.84/len(rows)
            x=r.left()+step*(i+.5)+(0 if trend else unit*(j-(len(rows)-1)/2))
            y=baseline-v*factor
            if trend:
                p.setPen(QPen(color,3))
                if prev:p.drawLine(prev,QPointF(x,y))
                p.setBrush(color)
                p.drawEllipse(QPointF(x,y),4,4)
                prev=QPointF(x,y)
            else:
                p.fillRect(QRectF(x-unit*.42,min(baseline,y),unit*.84,max(1,abs(baseline-y))),color)
            p.setPen(color if trend else QColor("#213047"))
            label=f"{v:,.2f}".replace(","," ").replace(".",",")
            width=step if trend else unit
            font.setBold(True)
            font.setPixelSize(12 if multi else 14)
            p.setFont(font)
            while font.pixelSize()>8 and p.fontMetrics().horizontalAdvance(label)>width-2:
                font.setPixelSize(font.pixelSize()-1)
                p.setFont(font)
            p.drawText(QRectF(x-width/2,y+2 if v<0 or (trend and j%2) else y-23,width,20),Qt.AlignCenter,label)
    font.setBold(False)
    font.setPixelSize(12)
    p.setFont(font)
    p.setPen(QColor("#213047"))
    for i,name in enumerate(names):
        p.drawText(QRectF(r.left()+i*step,r.bottom()-36,step,36),Qt.AlignCenter|Qt.TextWordWrap,name)

def draw(p,slide,w,h,selected=-1,*,strict=False,hidden=()):
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.fillRect(QRectF(0,0,w,h),fill_color(slide.background.fill,"#FFFFFF"))
    draw_items(p,slide.shapes,strict,hidden)
    if 0<=selected<len(slide.shapes):
        r=rect(slide.shapes[selected])
        p.setPen(QPen(QColor("#1483d6"),2,Qt.DashLine))
        p.setBrush(Qt.NoBrush);p.drawRect(r)

def draw_items(p,shapes,strict=False,hidden=()):
    for i,s in enumerate(shapes):
        if s.shape_id in hidden:continue
        p.save()
        r=rect(s)
        if s.rotation:
            p.translate(r.center());p.rotate(s.rotation);p.translate(-r.center())
        p.setClipRect(r,Qt.IntersectClip)
        try:
            if s.shape_type==MSO_SHAPE_TYPE.GROUP:
                dx,dy,sx,sy=slide_layout.group_transform(s)
                p.translate(dx,dy);p.scale(sx,sy)
                draw_items(p,s.shapes,strict,hidden)
            elif s.shape_type==MSO_SHAPE_TYPE.LINE:
                p.setPen(QPen(QColor("#557985"),1.5))
                p.drawLine(r.topLeft(),r.bottomRight())
            elif s.shape_type==MSO_SHAPE_TYPE.PICTURE:
                image=QImage.fromData(s.image.blob)
                if image.isNull():raise ValueError("Format grafiki")
                src=QRectF(image.rect())
                src.adjust(s.crop_left*image.width(),s.crop_top*image.height(),-s.crop_right*image.width(),-s.crop_bottom*image.height())
                p.drawImage(r,image,src)
            elif s.has_chart:chart_view(p,r,s.chart)
            elif s.has_table:slide_layout.table_view(p,r,s.table)
            elif s.has_text_frame:
                if s.fill.type==MSO_FILL_TYPE.SOLID:
                    color=fill_color(s.fill,"#FFFFFF")
                    if s.shape_type==MSO_SHAPE_TYPE.AUTO_SHAPE and s.auto_shape_type==decks.MSO_SHAPE.OVAL:
                        p.setBrush(color)
                        p.setPen(Qt.NoPen)
                        p.drawEllipse(r)
                    else:p.fillRect(r,color)
                elif (s.shape_type==MSO_SHAPE_TYPE.AUTO_SHAPE and s.auto_shape_type==decks.MSO_SHAPE.OVAL
                      and s.line.fill.type==MSO_FILL_TYPE.SOLID):
                    p.setPen(QPen(fill_color(s.line.fill,"#557985"),max(0.5,s.line.width.pt if s.line.width else 1)))
                    p.setBrush(Qt.NoBrush)
                    p.drawEllipse(r.adjusted(.5,.5,-.5,-.5))
                if s.text and getattr(p.device(),"editing_id",None)!=s.shape_id:slide_studio.frame_text(p,s,r)
            else:raise ValueError("Obiekt")
        except Exception as exc:
            if strict:raise ValueError(f"{s.name} · {exc}") from exc
            p.setPen(QColor("#70513A"))
            p.drawText(r,Qt.AlignCenter|Qt.TextWordWrap,"Obiekt niedostępny w podglądzie")
        finally:p.restore()

def pdf_copy(prs,stop=lambda:None):
    for i,slide in enumerate(prs.slides,1):
        for shape in slide.shapes:
            if shape.has_chart:
                try:series_data(shape.chart)
                except Exception as exc:raise ValueError(f"Slajd {i}. Nie można wiernie pokazać wykresu w PDF. {exc}") from exc
    buf=QBuffer()
    buf.open(QIODevice.WriteOnly)
    writer=QPdfWriter(buf)
    writer.setResolution(72)
    w,h=prs.slide_width.pt,prs.slide_height.pt
    writer.setPageSize(QPageSize(QSizeF(w,h),QPageSize.Point,"Prezentacja"))
    writer.setPageMargins(QMarginsF(0,0,0,0),QPageLayout.Point)
    p=QPainter(writer)
    try:
        for i,s in enumerate(prs.slides):
            stop()
            if i and not writer.newPage():raise ValueError("Błąd zapisu strony.")
            try:draw(p,s,w,h,strict=True)
            except Exception as ex:raise ValueError(f"Slajd {i+1}. Wstrzymano niepełny eksport. {ex}") from ex
    finally:p.end()
    return bytes(buf.data())

class Canvas(QWidget):
    def __init__(self,editor,show=False):
        super().__init__()
        self.e,self.showing=editor,show
        self.drag=None
        self.setMinimumSize(250,160)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if not self.showing and self.e.typing:self.e.typing.place()
    def transform(self):
        w,h=self.e.size_pts()
        scale=min((self.width()-18)/w,(self.height()-18)/h)
        return QPointF((self.width()-w*scale)/2,(self.height()-h*scale)/2),scale
    def paintEvent(self,event):
        p=QPainter(self)
        try:
            p.fillRect(self.rect(),QColor("#101823" if self.showing else "#dfe6ec"))
            origin,scale=self.transform()
            p.translate(origin)
            p.scale(scale,scale)
            if getattr(self,"black",False):return
            draw(p,self.e.slide,*self.e.size_pts(),hidden=getattr(self,'hide_ids',()))
            if not self.showing and not self.e.typing:slide_studio.handles(self,p,*self.e.size_pts(),scale)
        finally:p.end()
    def mousePressEvent(self,event):
        if self.showing:
            self.e.step(1 if event.button()==Qt.LeftButton else -1)
            self.update()
            return
        slide_studio.press(self,event)
    def mouseMoveEvent(self,event):
        if not self.showing:slide_studio.motion(self,event)
    def mouseReleaseEvent(self,event):
        if not self.showing:slide_studio.release(self)
    def mouseDoubleClickEvent(self,event):
        if not self.showing:self.e.safe(self.e.edit)

class Editor(QDialog):
    kind="pptx"
    def __init__(self,office,draft,prepared=None):
        super().__init__(office.w)
        self.typing=None
        self._prepared=prepared
        self.file=None
        self.file_hash=None
        self.store=office.w.store
        self.office,self.draft,self.project=office,draft,draft.project
        from .word_save import target
        link=target(self)
        if link:
            self.file=Path(link["path"])
            self.file_hash=bytes.fromhex(link["digest"])
        self.selected=-1
        self.index=0
        self.setWindowTitle(draft.title+" · Prezentacja")
        self.resize(1170,730)
        slide_studio.build(self)
    @property
    def slide(self):return self.prs.slides[self.index]
    @property
    def shape(self):
        return self.slide.shapes[self.selected] if 0<=self.selected<len(self.slide.shapes) else None
    def size_pts(self):return self.prs.slide_width.pt,self.prs.slide_height.pt
    def safe(self,fn):
        try:fn()
        except Exception as exc:
            self.refresh()
            QMessageBox.warning(self,"Prezentacja",str(exc))
    def refresh(self,reload=True):
        if reload:
            self.prs=self._prepared if self._prepared is not None else decks.load(self.draft.data)
            self._prepared=None
            self._titles={}
        self.index=min(self.index,len(self.prs.slides)-1)
        self.pages.blockSignals(True)
        captions=[]
        count=len(self.prs.slides)
        for i,s in enumerate(self.prs.slides):
            if i==self.index or (count<=24 and s._element not in self._titles):
                self._titles[s._element]=next((x.text[:56] for x in s.shapes if x.has_text_frame and x.text.strip()),'')
            title=self._titles.get(s._element) or s.name
            captions.append(f"{i+1:02}   "+title[:56])
        self.pages.configure(captions,QSize(114,74),lambda i:slide_studio.thumb(self,i))
        self.pages.setCurrentRow(self.index)
        self.pages.blockSignals(False)
        self.select(-1)
    def choose(self,i):
        if self.typing:self.typing.finish()

        if 0<=i<len(self.prs.slides):
            self.index=i
            self.select(-1)
    def step(self,delta):self.pages.setCurrentRow(max(0,min(self.index+delta,len(self.prs.slides)-1)))
    def select(self,i):
        self.selected=i
        self.multi={i} if i>=0 else set()
        if self.shape is not None and self.shape.has_text_frame:
            face,sz,*_=font_data(self.shape)
            self.size_box.setValue(sz);self.font_name.setCurrentText(face)
        self.canvas.update()
        self.note.setText(f"{self.index+1} / {len(self.prs.slides)}   ·   "+("Ctrl + klik zaznacza kilka obiektów. Przeciągnij uchwyt, aby zmienić rozmiar. Dwuklik edytuje treść." if i>=0 else
            "Ctrl + klik zaznacza kilka obiektów   ·   Ctrl + G grupuje   ·   F5 uruchamia pokaz"))
    def persist(self):
        keep=self.multi.copy();active=self.selected
        data=decks.dump(self.prs)
        self.draft.change(data)
        self.refresh(False)
        if 0<=active<len(self.slide.shapes):
            self.select(active);self.multi=keep;self.canvas.update()
        self.note.setText(f"Zapisano w projekcie · wersja {self.draft.revision+1} · {self.draft.title}")
    def commit(self):
        if self.typing:self.typing.finish()
        if self.canvas.drag and self.canvas.moved:
            self.canvas.drag=None
            self.persist()
        self.note.setText("Zapisano w projekcie. Ctrl+S zapisuje plik na dysku.")
    def undo(self,redo=False):
        self.commit()
        if not (self.draft.redo_stack if redo else self.draft.undo_stack):
            self.note.setText("Brak zmian do ponowienia." if redo else "Brak zmian do cofnięcia.")
            return
        self.draft.history(redo)
        self.refresh()
    def save_file(self):
        from .word_save import save
        return save(self)

    def export(self,pdf=False):
        if not pdf:
            from .word_save import save
            return save(self,choose=True)
        self.commit()
        file,_=QFileDialog.getSaveFileName(self,"Zapisz PDF",self.draft.title+".pdf","PDF (*.pdf)")
        if not file:
            from .edit_actions import cancelled
            cancelled(self)
            return False
        from .edit_actions import chosen_path
        file=chosen_path(file,".pdf")
        from wallfice.office.preservation import checked_write
        checked_write(self,file,pdf_copy(self.prs))
        self.note.setText("Zapisano PDF · "+str(file))
        return True

    def versions(self):
        from .daily import history
        history(self,self.kind)
    def quick_slide(self):
        self.commit()
        empty_title(self.prs,False)
        ids=self.prs.slides._sldIdLst
        self.index+=1
        ids.insert(self.index,ids[-1])
        self.selected=-1
        self.persist()
        self.select(0)
        self.edit()
    def insert(self):
        mode=self.mode.currentIndex()
        title,ok=QInputDialog.getText(self,"Nowy slajd","Tytuł")
        if not ok or not title.strip():return
        image=None
        if mode==2:
            path=QFileDialog.getOpenFileName(self,"Zdjęcie do prezentacji","","Zdjęcie (*.png *.jpg *.jpeg *.webp)")[0]
            if path:image=read_file(path)
        prompt={5:"Nazwa | liczba, każda para w osobnym wierszu",6:"Nazwa | liczba, każda para w osobnym wierszu",9:"Nazwa | wartość, maksymalnie 5 wierszy"}.get(mode,"Do 5 wierszy treści, po jednym na element")
        body,ok=QInputDialog.getMultiLineText(self,"Treść slajdu",prompt)
        if not ok:return
        rows=[s.strip() for s in body.splitlines() if s.strip()]
        points=[]
        if mode in (5,6):
            points=points_of(rows)
            rows=[title]
        style=self.style_box.currentText()
        slide=decks.add(self.prs,mode,title,rows,style,points,image)
        slide_studio.act.fit_layout(self.prs,slide)
        ids=self.prs.slides._sldIdLst
        self.index+=1
        ids.insert(self.index,ids[-1])
        self.selected=-1
        self.persist()
        hub.put(self.office.w.store,self.project,"slide_style",style)
    def move(self,n):
        target=self.index+n
        if not 0<=target<len(self.prs.slides):return
        ids=self.prs.slides._sldIdLst
        node=ids[self.index]
        ids.remove(node)
        ids.insert(target,node)
        self.index=target
        self.selected=-1
        self.persist()
    def remove(self):
        if len(self.prs.slides)<2:raise ValueError("Prezentacja musi zawierać slajd.")
        if QMessageBox.question(self,"Usuń slajd","Usunąć wybrany slajd?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        ids=self.prs.slides._sldIdLst
        node=ids[self.index]
        self.prs.part.drop_rel(node.rId)
        ids.remove(node)
        self.selected=-1
        self.persist()
    def text(self):
        self.commit()
        w,h=self.size_pts()
        decks.label(self.slide,w*.08,h*.37,w*.78,h*.24,"",25,"143346",role="Tekst")
        self.select(len(self.slide.shapes)-1)
        self.persist()
        self.edit()
    def picture(self):
        from PySide6.QtGui import QPixmap
        dlg=QDialog(self)
        dlg.setWindowTitle("Zdjęcia tego projektu")
        dlg.resize(590,480)
        box=QVBoxLayout(dlg)
        box.addWidget(label("Wybierz zdjęcie produktu lub dodaj własne. Przed wstawieniem sprawdź, czy można pokazać je odbiorcy."))
        picker=QComboBox()
        box.addWidget(picker)
        thumb=QLabel()
        thumb.setMinimumHeight(216)
        thumb.setAlignment(Qt.AlignCenter)
        box.addWidget(thumb,1)
        def selection():
            row=picker.currentData()
            if row:
                return decks.asset(self.store,self.project,row["code"],row["token"])
        def display():
            raw=selection()
            if not raw:return thumb.setText("Brak zatwierdzonych zdjęć. Wybierz plik z dysku lub pozostaw slajd bez fotografii.")
            pix=QPixmap()
            pix.loadFromData(raw)
            thumb.setPixmap(pix.scaled(530,250,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        def refresh(token=None):
            picker.clear()
            for r in decks.assets(self.store,self.project):
                picker.addItem(f'{r["code"]}  ·  {r["w"]} × {r["h"]}  ·  {r["token"][:6]}',r)
                if r["token"]==token:picker.setCurrentIndex(picker.count()-1)
            display()
        def add():
            path=QFileDialog.getOpenFileName(dlg,"Zdjęcie produktu","","Zdjęcie (*.jpg *.png *.jpeg *.webp)")[0]
            if not path:return
            code,ok=QInputDialog.getText(dlg,"Dodaj do projektu","Nazwa lub kod produktu")
            if ok:refresh(decks.approve_image(self.store,self.project,code,read_file(path)))
        def remove():
            r=picker.currentData()
            if r and QMessageBox.question(dlg,"Wycofaj zdjęcie","Usunąć z listy? Wcześniejsze dokumenty zachowają wstawione zdjęcia.")==QMessageBox.Yes:
                with self.store.db:self.store.db.execute("DELETE FROM approved_photos WHERE project=? AND code=? AND token=?",(self.project,r["code"],r["token"]))
                refresh()
        picker.currentIndexChanged.connect(display)
        refresh()
        row=QHBoxLayout()
        box.addLayout(row)
        row.addWidget(btn("Dodaj zdjęcie…",lambda:self.safe(add)))
        row.addWidget(btn("Wycofaj",remove))
        row.addWidget(btn("Wstaw",dlg.accept))
        if dlg.exec() and selection():
            w,h=self.size_pts()
            decks.photo(self.slide,selection(),w*.5,h*.25,w*.43,h*.58)
            self.select(len(self.slide.shapes)-1);self.persist()
    def erase(self):
        if self.shape is None:return
        for idx in sorted(self.multi,reverse=True):
            element=self.slide.shapes[idx]._element
            self.slide.shapes._spTree.remove(element)
            from pptx.oxml.ns import qn
            for tag in element.iter():
                for a in ("r:id","r:embed","r:link"):
                    rid=tag.get(qn(a))
                    if rid and rid in self.slide.part.rels and not any(rid in el.attrib.values() for el in self.slide._element.iter()):
                        self.slide.part.drop_rel(rid)
        self.selected=-1
        self.persist()
    def edit(self):
        s=self.shape
        if s is None:raise ValueError("Zaznacz element na slajdzie.")
        if s.has_table:return slide_studio.table(self)
        if s.has_chart:return slide_studio.chart(self)
        elif s.has_text_frame:return slide_studio.inline_text(self)
        else:return slide_studio.size_position(self)
    def replace(self,value,size=None,quiet=False):
        s=self.shape
        if s is None or not s.has_text_frame:return
        name,old,bold,color=font_data(s)
        point=decks.fit(value,s.width.pt,s.height.pt,size or old,bold)
        frame=s.text_frame
        original=frame.paragraphs
        for n,line in enumerate(value.split("\n")):
            para=original[n] if n<len(original) else frame.add_paragraph()
            runs=para.runs
            if runs and len(runs)>1 and "\v" not in para.text:
                from difflib import SequenceMatcher
                old_text=para.text
                idx=[i for i,r in enumerate(runs) for _ in r.text]
                pieces=[""]*len(runs)
                for op,i,j,a,b in SequenceMatcher(None,old_text,line,autojunk=False).get_opcodes():
                    for offset,ch in enumerate(line[a:b]):
                        at=i+offset if op=="equal" else i
                        pieces[idx[min(at,len(idx)-1)] if idx else 0]+=ch
                for run,text in zip(runs,pieces):run.text=text
            elif len(runs)==1 and "\v" not in para.text:runs[0].text=line
            else:
                para.text=line
                for run in para.runs:
                    run.font.bold=bold;run.font.name=name
                    run.font.color.rgb=decks.RGBColor.from_string(color.name()[1:])
            if point!=old or not runs:
                for run in para.runs:run.font.size=Pt(point)
        for para in original[len(value.split("\n")):]:frame._txBody.remove(para._p)
        if quiet:self.draft.change(decks.dump(self.prs))
        else:self.persist()
    def shorten(self):
        from . import comparison,editor_ai
        s=self.shape
        if s is None or not s.has_text_frame or not s.text:raise ValueError("Wybierz tekst do skrócenia.")
        from wallfice.office.guard import check_draft
        check_draft(self.store,self.project,"pptx",self.draft.id)
        home=self.office.w.store.home
        if not comparison.model_path(home).is_file():raise ValueError("Wskaż lokalny model GGUF w ustawieniach AI.")
        text=s.text
        def job(cancel,progress):
            with comparison.server(home,cancel,progress) as engine:
                return editor_ai.answer(engine,"Skróć tekst slajdu. Zachowaj liczby i sens. Zwróć sam tekst.",text)
        def done(value):
            if self.shape is not None and self.shape._element is s._element and self.shape.text==text:
                if QMessageBox.question(self,"Przyjąć propozycję?",value)==QMessageBox.Yes:self.safe(lambda:self.replace(value))
        comparison.run_job(self.office.w,self,"Redakcja lokalna",job,done)
    def showtime(self,current=False):slide_studio.slideshow(self,current)

def points_of(lines):
    import math
    pairs=[]
    for line in lines:
        if "|" not in line:raise ValueError("Oddziel nazwę od liczby znakiem |.")
        k,v=line.split("|",1)
        value=float(v.replace(",",".").replace(" ",""))
        if not math.isfinite(value) or not k.strip() or k.strip()[0] in "=+-@":raise ValueError("Sprawdź nazwę i wartość.")
        pairs.append((k.strip(),value))
    if not 1<=len(pairs)<=8:raise ValueError("Wybierz od 1 do 8 kategorii.")
    return pairs

def empty_title(prs,cover=True):
    slide=prs.slides.add_slide(prs.slide_layouts[6])
    w,h=prs.slide_width.pt,prs.slide_height.pt
    decks.label(slide,w*.08,h*(.35 if cover else .05),w*.84,h*(.3 if cover else .2),
                "",42 if cover else 34,"143346",True,"Tytuł")
    return slide

def open_deck(office,path=None,ident=None,prepared=None,data=None):
    from .desktop import present
    w=office.w
    if ident:
        draft=DocumentDraft.open(w.store,w.project,"pptx",ident)
    else:
        if path:
            if data is None:data=read_file(path)
            if prepared is None:prepared=decks.load(data)
            title=Path(path).stem
        else:
            title=base="Nowa prezentacja"
            used={r[0] for r in w.store.db.execute(
                "SELECT title FROM editor_files WHERE project=? AND kind='pptx' AND title LIKE ?",(w.project,base+"%"))}
            n=1
            while title in used:
                n+=1
                title=f"{base} {n}"
            prepared=decks.new()
            empty_title(prepared)
            data=decks.dump(prepared)
        draft=DocumentDraft(w.store,w.project,"pptx",title,data)
    e=Editor(office,draft,prepared)
    if path and not ident:
        from hashlib import sha256
        from .word_save import remember
        remember(e,Path(path).absolute(),draft.data)
        e.file=Path(path)
        e.file_hash=sha256(draft.data).digest()
    present(office,e)
    if not path and not ident and e.isVisible():
        e.select(0)
        e.edit()
    return e

