"""Home ribbon and the picture-specific size controls."""
from io import BytesIO
from PySide6.QtCore import Qt,QSize,QTimer
from PySide6.QtGui import QFontDatabase,QTextCharFormat,QTextCursor,QBrush,QColor,QFont
from PySide6.QtWidgets import (QCheckBox,QColorDialog,QComboBox,QDialog,QDialogButtonBox,QDoubleSpinBox,
    QFormLayout,QMenu,QToolButton)
from docx.image.image import Image
from docx.oxml.ns import qn
from . import word_paragraph_ui as para,word_commands as command,word_tools
from .word_icons import glyph,label_icon,LABELS
from .design.theme import mark
from wallfice.editors.word_paragraph import BULLETS,FORMATS


def tool(e,group,caption,run,row,*,items=(),checkable=False,tint="#e8eef5"):
    b=QToolButton()
    b.setObjectName("homeCommand")
    if tint=="#e8eef5":mark(b,LABELS.get(caption.rstrip("…")))
    else:b.setIcon(label_icon(caption,tint))
    b.setAccessibleName(caption)
    b.setToolTip(caption)
    b.setFocusPolicy(Qt.NoFocus)
    b.setCheckable(checkable)
    b.setIconSize(QSize(18,18))
    b.clicked.connect(lambda _:e.safe(run))
    if items:
        menu=QMenu(b)
        for label,action in items:
            a=menu.addAction(label)
            mark(a,LABELS.get(label.rstrip("…")))
            a.triggered.connect(lambda _,fn=action:e.safe(fn))
        b.setMenu(menu)
        b.setPopupMode(QToolButton.MenuButtonPopup)
    group.rows[row].addWidget(b)
    return b


def brush_format(ed):
    src=ed.currentCharFormat()
    f=QTextCharFormat()
    f.setFont(src.font())
    f.setForeground(src.foreground())
    f.setBackground(src.background())
    f.setVerticalAlignment(src.verticalAlignment())
    return f


def brush(e):
    command.require_edit(e)
    e.edit.format_brush=brush_format(e.edit)
    e.status.setText("Malarz formatów · zaznacz myszą tekst, na który chcesz przenieść format.")


def clear_style(e):
    command.require_edit(e)
    p=e.paras[min(e.current_index,len(e.paras)-1)]
    f=QTextCharFormat()
    base=p.style.font if p.style else None
    f.setFontFamilies([base.name if base and base.name else "Calibri"])
    f.setFontPointSize(base.size.pt if base and base.size else 11)
    f.setFontWeight(QFont.Bold if base and base.bold else QFont.Normal)
    f.setFontItalic(bool(base and base.italic))
    f.setFontUnderline(False)
    f.setFontStrikeOut(False)
    f.setForeground(QBrush(QColor("#"+str(base.color.rgb))) if base and base.color.rgb else QBrush(Qt.NoBrush))
    f.setBackground(QBrush(Qt.NoBrush))
    f.setVerticalAlignment(QTextCharFormat.AlignNormal)
    e.edit.mergeCurrentCharFormat(f)
    e.edit.setFocus()


def change_case(e,kind):
    command.require_edit(e)
    c=e.edit.textCursor()
    if not c.hasSelection():
        c.select(QTextCursor.WordUnderCursor)
    lo,hi=c.selectionStart(),c.selectionEnd()
    if lo==hi:
        return
    spans=[]
    block=e.edit.document().findBlock(lo)
    while block.isValid() and block.position()<hi:
        it=block.begin()
        while not it.atEnd():
            frag=it.fragment()
            it+=1
            a,b=max(lo,frag.position()),min(hi,frag.position()+frag.length())
            if a<b and not frag.charFormat().isImageFormat():
                spans.append((a,b,frag.charFormat()))
        block=block.next()
    c.beginEditBlock()
    for a,b,fmt in reversed(spans):
        c.setPosition(a)
        c.setPosition(b,QTextCursor.KeepAnchor)
        value=c.selectedText()
        c.insertText(value.upper() if kind=="upper" else value.lower(),fmt)
    c.endEditBlock()
    e.edit.setTextCursor(c)
    e.edit.setFocus()


def border_settings(e):
    dialog=QDialog(e)
    dialog.setWindowTitle("Obramowanie akapitu")
    form=QFormLayout(dialog)
    mode=QComboBox()
    for title,key in BORDER_MODES:
        mode.addItem(title,key)
    mode.setCurrentIndex(max(0,mode.findData(e.border_mode)))
    form.addRow("Krawędzie",mode)
    line=QComboBox()
    for title,key in (("Ciągła","single"),("Kreskowana","dashed"),("Kropkowana","dotted")):
        line.addItem(title,key)
    line.setCurrentIndex(max(0,line.findData(e.border_style)))
    form.addRow("Linia",line)
    width=QDoubleSpinBox()
    width.setRange(.25,12)
    width.setSingleStep(.25)
    width.setSuffix(" pt")
    width.setValue(e.border_width)
    form.addRow("Grubość",width)
    from PySide6.QtWidgets import QPushButton
    color=QPushButton(e.border_color)
    def pick():
        value=QColorDialog.getColor(QColor(color.text()),dialog,"Kolor obramowania")
        if value.isValid():
            color.setText(value.name())
    color.clicked.connect(pick)
    form.addRow("Kolor",color)
    buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    form.addRow(buttons)
    if dialog.exec()==QDialog.Accepted:
        e.border_mode,e.border_width,e.border_color,e.border_style=mode.currentData(),width.value(),color.text(),line.currentData()
        para.borders(e,e.border_mode)


BORDER_MODES=[("Wszystkie obramowania","all"),("Zewnętrzne","outside"),("Dolne","bottom"),("Górne","top"),
              ("Lewe","left"),("Prawe","right"),("Linie wewnętrzne","inside"),("Brak obramowania","none")]


def dictate(e):
    import os
    command.require_edit(e)
    if os.name!="nt":
        raise ValueError("Dyktowanie systemowe jest dostępne w Windows 10/11.")
    e.edit.setFocus()
    def activate():
        import ctypes
        key=ctypes.windll.user32.keybd_event
        key(0x5B,0,0,0)
        try:
            key(0x48,0,0,0)
            key(0x48,0,2,0)
        finally:
            key(0x5B,0,2,0)
    QTimer.singleShot(100,activate)


def home(e,group):
    tab="Narzędzia główne"
    clip=group(tab,"Schowek")
    tool(e,clip,"Wklej",e.edit.paste,0)
    tool(e,clip,"Kopiuj",e.edit.copy,0)
    tool(e,clip,"Wytnij",e.edit.cut,1)
    tool(e,clip,"Malarz formatów",lambda:brush(e),1,tint="#eeb657")
    font=group(tab,"Czcionka")
    e.format_range=lambda prop,value=None:word_tools.format_range(e,prop,value)
    e.font_list=QComboBox()
    e.font_list.setEditable(True)
    e.font_list.setInsertPolicy(QComboBox.NoInsert)
    e.font_list.addItems(sorted(set(QFontDatabase.families())|{"Calibri","Cambria","Aptos","Arial","Times New Roman"}))
    e.font_list.setFixedWidth(113)
    e.font_size=QComboBox()
    e.font_size.setEditable(True)
    e.font_size.addItems("8 9 10 11 12 14 16 18 20 24 28 36 48 72".split())
    e.font_size.setFixedWidth(53)
    for box,key,title in [(e.font_list,"name","Czcionka"),(e.font_size,"size","Rozmiar czcionki")]:
        box.setAccessibleName(title)
        box.setToolTip(title)
        font.rows[0].addWidget(box)
        fn=lambda b=box,k=key:e.safe(lambda:e.format_range(k,b.currentText()))
        box.activated.connect(lambda _,fn=fn:fn())
        box.lineEdit().returnPressed.connect(fn)
    def grow(step):
        old=e.edit.currentCharFormat().fontPointSize() or 11
        steps=[1,4,6,8,9,10,11,12,14,16,18,20,22,24,26,28,32,36,40,44,48,54,60,66,72,80,96,120,144,200,300,400,500]
        value=next((x for x in (steps if step>0 else reversed(steps)) if (x-old)*step>0),old)
        e.format_range("size",str(value))
    tool(e,font,"Zwiększ czcionkę",lambda:grow(1),0)
    tool(e,font,"Zmniejsz czcionkę",lambda:grow(-1),0)
    tool(e,font,"Zmień wielkość liter",lambda:change_case(e,"upper"),0,items=[
        ("WIELKIE LITERY",lambda:change_case(e,"upper")),("małe litery",lambda:change_case(e,"lower"))])
    e.font_buttons={}
    for prop,title in [("bold","Pogrubienie"),("italic","Kursywa"),("underline","Podkreślenie")]:
        e.font_buttons[prop]=tool(e,font,title,lambda k=prop:e.format_range(k),1,checkable=True)
    tool(e,font,"Przekreślenie",lambda:e.format_range("strike"),1)
    e.ink_color="#b72c42"
    def color(value=None):
        command.require_edit(e)
        if value is None:
            v=QColorDialog.getColor(QColor(e.ink_color),e,"Kolor czcionki")
            if not v.isValid():return
            value=v.name()
        e.ink_color=value
        f=QTextCharFormat()
        f.setForeground(QColor(value))
        e.edit.mergeCurrentCharFormat(f)
        e.edit.setFocus()
    tool(e,font,"Kolor czcionki",lambda:color(e.ink_color),1,tint="#ff9396",items=[
        (t,lambda v=v:color(v)) for t,v in [("Czarny","#111111"),("Granatowy","#234778"),("Czerwony","#b72c42"),("Więcej kolorów…",None)]])
    e.mark_color="#ffff00"
    def mark(v):
        e.mark_color=v
        e.format_range("highlight",v)
    tool(e,font,"Wyróżnienie tekstu",lambda:mark(e.mark_color),1,tint="#f8d36c",items=[
        (t,lambda v=v:mark(v)) for t,v in [("Żółty","#ffff00"),("Zielony","#00ff00"),("Turkusowy","#00ffff"),("Różowy","#ff00ff"),("Usuń wyróżnienie",None)]])
    tool(e,font,"Wyczyść formatowanie",lambda:clear_style(e),1,tint="#dcacf1")
    tool(e,font,"Indeks górny",lambda:e.format_range("super"),1,items=[("Indeks górny",lambda:e.format_range("super")),
        ("Indeks dolny",lambda:e.format_range("sub"))])

    pg=group(tab,"Akapit")
    def lists(caption,options,default):
        last=[default]
        def apply(k):
            last[0]=k
            para.listing(e,k)
        items=[(k,lambda k=k:apply(k)) for k in options]
        if default!="Kropka":
            items.append(("Zacznij od 1",lambda:para.listing(e,last[0],True)))
        items.append(("Usuń listę",lambda:para.listing(e,"Brak")))
        tool(e,pg,caption,lambda:apply(last[0]),0,items=items,tint="#9ed7f7")
    lists("Punktory",BULLETS,"Kropka")
    lists("Numerowanie",FORMATS,"Liczby")
    tool(e,pg,"Lista wielopoziomowa",lambda:para.listing(e,"Wielopoziomowa"),0,
         items=[("Numeracja 1, 1.1, 1.1.1",lambda:para.listing(e,"Wielopoziomowa")),
                ("Poziom niżej",lambda:para.indent(e,1)),("Poziom wyżej",lambda:para.indent(e,-1))],tint="#9ed7f7")
    tool(e,pg,"Zmniejsz wcięcie",lambda:para.indent(e,-1),0)
    tool(e,pg,"Zwiększ wcięcie",lambda:para.indent(e,1),0)
    tool(e,pg,"Pokaż lub ukryj znaki formatowania",lambda:command.symbol_marks(e),0)
    for title,a in [("Do lewej",Qt.AlignLeft),("Wyśrodkuj",Qt.AlignHCenter),("Do prawej",Qt.AlignRight),("Wyjustuj",Qt.AlignJustify)]:
        tool(e,pg,title,lambda a=a:word_tools.align(e,a),1)
    def spacing(v):
        command.paragraph_change(e,lambda pf:setattr(pf,"line_spacing",v))
    tool(e,pg,"Interlinia",lambda:spacing(1.5),1,items=[(str(v).replace(".",","),lambda v=v:spacing(v)) for v in (1.,1.15,1.5,2.,2.5,3.)])
    e.border_mode,e.border_width,e.border_color,e.border_style="all",1.0,"#42556e","single"
    def border(k):
        e.border_mode=k
        para.borders(e,k)
    tool(e,pg,"Obramowania",lambda:border(e.border_mode),1,items=[(label,lambda k=k:border(k)) for label,k in BORDER_MODES]+[
        ("Ustawienia obramowania…",lambda:border_settings(e))])
    tool(e,pg,"Cieniowanie akapitu",lambda:para.shading(e,"#dfebf7"),1,tint="#aad1ff",items=[
        (t,lambda v=v:para.shading(e,v)) for t,v in [("Jasnoniebieskie","#dfebf7"),("Jasnozielone","#dcefdc"),
        ("Jasnożółte","#fff1bd"),("Brak wypełnienia",None)]]+[("Więcej kolorów…",lambda:para.choose_color(e,"shade"))])
    styles=group(tab,"Style")
    for title,key in (("Tytuł","Title"),("Nagłówek 1","Heading 1")):
        b=styles.button(title,lambda k=key:e.use_style(k))
        b.setObjectName("styleTile")
        b.setIconSize(QSize(0,0))
    e.styles=QComboBox()
    for key,title in [("Normal","Zwykły"),("Title","Tytuł"),("Subtitle","Podtytuł"),("Quote","Cytat")]+[
            (f"Heading {i}",f"Nagłówek {i}") for i in range(1,10)]+[("List Bullet","Lista punktowana"),("List Number","Lista numerowana")]:
        e.styles.addItem(title,key)
    styles.rows[1].addWidget(e.styles)
    e.styles.activated.connect(lambda _:e.safe(e.apply_style))
    edit=group(tab,"Edytowanie")
    edit.button("Znajdź…",lambda:word_tools.search(e,False))
    edit.button("Zamień…",lambda:word_tools.search(e,True),1)
    from .word_spelling import check
    proof=group(tab,"Narzędzia")
    proof.button("Redaktor",lambda:check(e))
    proof.button("Dyktuj",lambda:dictate(e),1)


def picture_tab(e,group):
    panel=group("Format obrazu","Wymiary zdjęcia")
    e.picture_lock=QCheckBox("Zachowaj proporcje")
    e.picture_lock.setChecked(True)
    def adjust(which,value):
        pic=e.edit.picture()
        if not pic:return
        x,y=pic[1].width()*9525,pic[1].height()*9525
        v=value*360000
        if which=="w":
            x,y=v,y*v/x if e.picture_lock.isChecked() else y
        else:
            x,y=x*v/y if e.picture_lock.isChecked() else x,v
        e.edit.set_picture_size(x,y)
    from PySide6.QtWidgets import QLabel
    for i,(title,axis) in enumerate([("Szerokość","w"),("Wysokość","h")]):
        box=QDoubleSpinBox()
        box.setRange(.1,55.88)
        box.setDecimals(2)
        box.setSingleStep(.25)
        box.setKeyboardTracking(False)
        box.setSuffix(" cm")
        box.setAccessibleName(title+" zdjęcia")
        panel.rows[i].addWidget(QLabel(title))
        panel.rows[i].addWidget(box)
        box.valueChanged.connect(lambda value,k=axis:e.safe(lambda:adjust(k,value)))
        if i:e.picture_height=box
        else:e.picture_width=box
    fit=group("Format obrazu","Skalowanie")
    fit.rows[0].addWidget(e.picture_lock)
    def fit_page():
        from .word_paper import lengths
        w,h,l,r,t,b=lengths(e.doc.sections[e.section(e.doc)])
        pic=e.edit.picture()
        if pic:
            width,height=pic[1].width(),pic[1].height()
            scale=min((w-l-r)/width,(h-t-b-12)/height)
            if scale<=0:raise ValueError("Sprawdź marginesy strony.")
            e.edit.set_picture_size(width*scale*9525,height*scale*9525)
    def natural():
        from .word_canvas import OBJECT
        frm=e.edit.picture()[1]
        node=e.edit.objects[frm.property(OBJECT)]
        blip=next(node.iter(qn("a:blip")))
        image=Image.from_blob(e.doc.part.related_parts[blip.get(qn("r:embed"))].blob)
        e.edit.set_picture_size(image.width,image.height)
    fit.button("Dopasuj do strony",fit_page,1)
    fit.button("Rozmiar oryginalny",natural,1)
    def half():
        from .word_paper import lengths
        w,h,l,r,t,b=lengths(e.doc.sections[e.section(e.doc)])
        pic=e.edit.picture()
        if not pic:raise ValueError("Zaznacz zdjęcie.")
        scale=min((w-l-r-12)*.5/pic[1].width(),(h-t-b-12)/pic[1].height())
        e.edit.set_picture_size(pic[1].width()*scale*9525,pic[1].height()*scale*9525)
    fit.button("Pół szerokości",half,0)
    layout=group("Format obrazu","Położenie w DOCX")
    layout.button("Zawijanie i opis…",lambda:placement(e),0)

def placement(e):
    from .word_canvas import OBJECT
    from .word_flow import PLACEMENT
    from PySide6.QtWidgets import QLineEdit,QLabel
    pic=e.edit.picture()
    if not pic:raise ValueError("Zaznacz zdjęcie.")
    cursor,fmt=pic
    obj=e.edit.objects[fmt.property(OBJECT)]
    anchor=next(obj.iter(qn("wp:anchor")),None)
    docpr=next(obj.iter(qn("wp:docPr")),None)
    original=docpr.get("descr","") if docpr is not None else ""
    mode="inline"
    def offset(axis):
        if anchor is None:return 0
        node=anchor.find(qn("wp:position"+axis)+"/"+qn("wp:posOffset"))
        return int(node.text)/360000 if node is not None else 0
    if anchor is not None:
        mode="square"
        if anchor.find(qn("wp:wrapTopAndBottom")) is not None:mode="above"
        if anchor.find(qn("wp:wrapNone")) is not None:mode="behind" if anchor.get("behindDoc")=="1" else "front"
    m,a,b,desc=fmt.property(PLACEMENT) or (mode,offset("H"),offset("V"),original)
    dlg=QDialog(e)
    dlg.setWindowTitle("Obraz w zapisanym DOCX")
    form=QFormLayout(dlg)
    choice=QComboBox()
    modes={"inline":"Równo z tekstem","square":"Prostokątnie","above":"Góra i dół","behind":"Za tekstem","front":"Przed tekstem"}
    choice.addItems(modes.values())
    choice.setCurrentText(modes[m])
    form.addRow("Zawijanie",choice)
    x,y=QDoubleSpinBox(),QDoubleSpinBox()
    for box,label,val in ((x,"Od lewej krawędzi kolumny",a),(y,"Od początku akapitu",b)):
        box.setRange(-55.88,55.88)
        box.setSuffix(" cm")
        box.setValue(val)
        box.setEnabled(m!="inline")
        choice.currentIndexChanged.connect(lambda i,box=box:box.setEnabled(i!=0))
        form.addRow(label,box)
    alt=QLineEdit(desc)
    alt.setMaxLength(1000)
    form.addRow("Tekst alternatywny",alt)
    form.addRow(QLabel("Podgląd Wallfice umieszcza zdjęcie w wierszu.\nOpcja zawijania zostanie zachowana w DOCX."))
    buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
    buttons.accepted.connect(dlg.accept)
    buttons.rejected.connect(dlg.reject)
    form.addRow(buttons)
    if dlg.exec():
        fmt.setProperty(PLACEMENT,[list(modes)[choice.currentIndex()],x.value(),y.value(),alt.text()])
        cursor.setCharFormat(fmt)
        e.edit.setTextCursor(cursor)
        e.commit()
        e.status.setText("Ustawiono położenie obrazu w DOCX.")
