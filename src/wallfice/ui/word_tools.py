"""Word editing controls, keyboard shortcuts, and PDF export of the formatted preview."""
from PySide6.QtCore import QBuffer,QByteArray,QIODevice,Qt,QMarginsF,QSizeF
from PySide6.QtGui import (QColor,QFont,QKeySequence,QPdfWriter,QPageSize,QPageLayout,
                           QShortcut,QTextCharFormat,QTextCursor,QTextDocument)
from PySide6.QtWidgets import QColorDialog,QComboBox,QFileDialog,QInputDialog,QMenu,QPushButton
from wallfice.editors import word_preview
from wallfice.editors.files import write_file
from .word_canvas import BOLD,NORMAL,joinable


def menu(e,row,title,items):
    button = QPushButton(title)
    button.setAutoDefault(False)
    drop = QMenu(button)
    for name,action in items:
        drop.addAction(name,lambda checked=False,fn=action:e.safe(fn))
    button.setMenu(drop)
    row.addWidget(button)
    return button


def align_icon(alignment):
    from PySide6.QtGui import QIcon, QPainter, QPen, QPixmap
    pixmap=QPixmap(24,18)
    pixmap.fill(Qt.transparent)
    painter=QPainter(pixmap)
    painter.setPen(QPen(QColor("#38516d"),1.7))
    for i, size in enumerate((18,12,16,10)):
        if alignment==Qt.AlignJustify:
            size=18
        x=3 if alignment in (Qt.AlignLeft,Qt.AlignJustify) else (21-size if alignment==Qt.AlignRight else (24-size)//2)
        painter.drawLine(x,3+i*4,x+size,3+i*4)
    painter.end()
    return QIcon(pixmap)


def format_range(e, prop, value=None):
    from .word_commands import require_edit
    from PySide6.QtGui import QBrush
    require_edit(e)
    ed = e.edit
    active = ed.currentCharFormat()
    fmt = QTextCharFormat()
    if prop=="bold":
        fmt.setFontWeight(NORMAL if active.fontWeight()>=BOLD else BOLD)
    elif prop=="italic":
        fmt.setFontItalic(not active.fontItalic())
    elif prop=="underline":
        fmt.setFontUnderline(not active.fontUnderline())
    elif prop=="strike":
        fmt.setFontStrikeOut(not active.fontStrikeOut())
    elif prop=="name":
        if not value.strip():
            return
        fmt.setFontFamilies([value.strip()])
    elif prop=="size":
        size = float(value.replace(",","."))
        if not 1 <= size <= 500:
            raise ValueError("Wpisz rozmiar czcionki od 1 do 500 punktów.")
        fmt.setFontPointSize(size)
    elif prop=="color":
        picked=QColorDialog.getColor(active.foreground().color(),e,"Kolor czcionki")
        if not picked.isValid():
            return
        fmt.setForeground(picked)
    elif prop=="highlight":
        fmt.setBackground(QBrush(QColor(value)) if value else QBrush(Qt.NoBrush))
    elif prop in ("super","sub"):
        mode=QTextCharFormat.AlignSuperScript if prop=="super" else QTextCharFormat.AlignSubScript
        fmt.setVerticalAlignment(QTextCharFormat.AlignNormal if active.verticalAlignment()==mode else mode)
    ed.mergeCurrentCharFormat(fmt)
    ed.setFocus()



def align(e,a):
    if e.edit.isReadOnly() or e.edit.tracking or e.views.currentIndex()!=0:
        raise ValueError('Wybierz edytowalny fragment dokumentu.')
    c=e.edit.textCursor()
    from PySide6.QtGui import QTextBlockFormat
    f=QTextBlockFormat()
    f.setAlignment(a)
    c.mergeBlockFormat(f)
    e.edit.setFocus()


def search(e,replace):
    from wallfice.editors import word
    e.commit()
    term,ok=QInputDialog.getText(e,'Znajdź w dokumencie','Szukany tekst',text=getattr(e,'term',''))
    if not ok or not term:return
    if replace:
        value,ok=QInputDialog.getText(e,'Zamień wszystkie wystąpienia','Nowy tekst')
        if not ok:return
        doc=word.load(e.draft.data)
        count=0
        for i,p in enumerate(word.paragraphs(doc)):
            old=word.text(p)
            if joinable(p) and term in old:
                if e.track.isChecked():
                    word.edit(doc,i,old.replace(term,value),True)
                else:
                    # Work back to front so each replacement keeps surrounding character styles.
                    positions=[]
                    n=old.find(term)
                    while n!=-1:
                        positions.append(n)
                        n=old.find(term,n+len(term))
                    for n in reversed(positions):
                        p=word.paragraphs(doc)[i]
                        text=word.text(p)
                        word.edit(doc,i,text[:n]+value+text[n+len(term):])
                count+=old.count(term)
        if count:
            e.draft.change(word.saved(doc))
            e.refresh(e.current_index)
        e.status.setText(f'Zamienione wystąpienia w edytowalnych akapitach: {count}.')
    else:
        results=[(i,pos) for i,p in enumerate(e.paras) for pos in positions_of(word.text(p),term)]
        if not results: raise ValueError('Nie znaleziono tekstu w dokumencie.')
        last=getattr(e,'last_hit',None) if term==getattr(e,'term','') else None
        hit=results[(results.index(last)+1)%len(results)] if last in results else results[0]
        i,pos=hit
        e.views.setCurrentIndex(0)
        e.refresh(i)
        block=e.edit.block_for(i)
        cur=QTextCursor(block)
        text=word.text(e.paras[i])
        def canvas_offset(pos,end=False):
            from wallfice.editors.word_features import inline_parts
            from docx.oxml.ns import qn
            from docx.text.run import Run
            shown=logical=0
            for kind,child in inline_parts(e.paras[i]):
                if kind=="text":
                    value=Run(child,e.paras[i]).text
                    if logical<=pos<logical+len(value):
                        return shown+pos-logical
                    size=len(value)
                else:
                    value="\n" if kind=="break" else "".join(n.text or "" for n in child.iter(qn("w:t"))
                        if not any(a.tag in (qn("w:del"),qn("w:drawing")) for a in n.iterancestors()))
                    if logical<=pos<logical+len(value):
                        return shown+int(end and pos>logical)
                    size=1
                if end and pos==logical:
                    return shown
                logical+=len(value)
                shown+=size
            return shown
        cur.setPosition(e.edit.position_in_paragraph(i,canvas_offset(pos)))
        cur.setPosition(e.edit.position_in_paragraph(i,canvas_offset(pos+len(term),True)),QTextCursor.KeepAnchor)
        e.edit.setTextCursor(cur)
        e.edit.setFocus()
        e.last_hit=hit
        e.status.setText(f'Wystąpienie {results.index(hit)+1} z {len(results)}.')
    e.term=term


def positions_of(text,term):
    start=0
    while (pos:=text.find(term,start))!=-1:
        yield pos
        start=pos+len(term)


def render_pdf(html, width=595, height=842, margins=(48,48,48,48)):
    data=QByteArray()
    buffer=QBuffer(data)
    buffer.open(QIODevice.WriteOnly)
    writer=QPdfWriter(buffer)
    writer.setResolution(96)
    page=QPageSize(QSizeF(width,height),QPageSize.Point)
    writer.setPageLayout(QPageLayout(page,QPageLayout.Portrait,QMarginsF(*margins),QPageLayout.Point))
    doc=QTextDocument()
    doc.setHtml(html)
    doc.print_(writer)
    del writer
    buffer.close()
    from wallfice.editors import pdf
    pdf.reader(bytes(data))
    return bytes(data)


def export_pdf(e):
    e.commit()
    from .word_paper import has_revisions
    review=False
    if has_revisions(e.doc):
        options=["Kopia dla odbiorcy · przyjmij zmiany tylko w PDF","Recenzja · pokaż również skreślone treści"]
        mode,ok=QInputDialog.getItem(e,"Eksport PDF","W dokumencie są nierozstrzygnięte zmiany. Sprawdź kopię przed przekazaniem.",options,0,False)
        if not ok:return
        review=mode==options[1]
    path,_=QFileDialog.getSaveFileName(e,'Eksport podglądu dokumentu' ,e.draft.title+'.pdf','PDF (*.pdf)')
    if not path:return
    if not path.lower().endswith('.pdf'):path+='.pdf'
    from .word_paper import pdf_bytes
    data=pdf_bytes(e.doc,review=review)
    write_file(path,bytes(data))
    e.status.setText('Zapisano podgląd PDF · '+path)


def add_comment(e):
    from wallfice.editors import word
    cursor=e.edit.textCursor()
    if not cursor.hasSelection() or e.edit.isReadOnly() or e.edit.tracking:
        raise ValueError('Zaznacz tekst w jednym edytowalnym akapicie.')
    document=e.edit.document()
    start=document.findBlock(cursor.selectionStart())
    end=document.findBlock(cursor.selectionEnd())
    if start!=end:raise ValueError('Zaznacz fragment jednego akapitu.')
    def at(pos):
        raw=start.text().encode('utf-16-le')
        return len(raw[:(pos-start.position())*2].decode('utf-16-le'))
    e.commit()
    i=e.edit.index_for(start)
    a,b=at(cursor.selectionStart()),at(cursor.selectionEnd())
    note,ok=QInputDialog.getMultiLineText(e,'Komentarz do zaznaczenia','Treść komentarza')
    if ok and note.strip():e.mutate(lambda d:word.comment_range(d,i,a,b,note.strip()))


def list_comments(e):
    from PySide6.QtWidgets import QDialog,QTextBrowser,QVBoxLayout
    e.commit()
    comments=e.doc.comments
    if not len(comments):
        e.status.setText('Dokument nie ma komentarzy.')
        return
    dialog=QDialog(e)
    dialog.setWindowTitle('Komentarze dokumentu')
    layout=QVBoxLayout(dialog)
    view=QTextBrowser()
    view.setPlainText('\n\n'.join(c.author+'\n'+c.text for c in comments))
    layout.addWidget(view)
    dialog.resize(520,360)
    dialog.exec()
