from PySide6.QtWidgets import QDialog,QVBoxLayout,QListWidget,QPlainTextEdit,QInputDialog,QAbstractItemView
from .dom_widgets import row,label,btn,save,edit,num
def audit(prs):
    for i,slide in enumerate(prs.slides,1):
        rectangles=[]
        for shape in slide.shapes:
            l,t,w,h=shape.left,shape.top,shape.width,shape.height
            if None in (l,t,w,h):continue
            if l<0 or t<0 or l+w>prs.slide_width+500 or t+h>prs.slide_height+500:yield i,shape.name,'Obiekt przekracza krawędź slajdu'
            if not shape.has_text_frame or not shape.text.strip():continue
            for old,a,b,c,d in rectangles:
                ov=max(0,min(c,l+w)-max(l,a))*max(0,min(d,t+h)-max(t,b))
                if ov>min(w*h,(c-a)*(d-b))*.08:yield i,shape.name,'Sprawdź nakładanie tekstu z '+old
            rectangles.append((shape.name,l,t,l+w,t+h))
            sizes=[r.font.size.pt for p in shape.text_frame.paragraphs for r in p.runs if r.font.size]
            if sizes and min(sizes)<14:yield i,shape.name,'Tekst poniżej 14 pkt'
            if sizes and len(shape.text)*min(sizes)**2*.56>w*h/(12700**2):yield i,shape.name,'Tekst może nie zmieścić się w ramce'
            try:
                def brightness(rgb):
                    values=[c/255 for c in rgb]
                    return sum(k*(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4) for x,k in zip(values,[.2126,.7152,.0722]))
                bg=brightness(shape.fill.fore_color.rgb)
                for p in shape.text_frame.paragraphs:
                    if any((max(bg,val)+.05)/(min(bg,val)+.05)<3 for val in (brightness(r.font.color.rgb) for r in p.runs)):
                        yield i,shape.name,'Słaby kontrast z wypełnieniem';break
            except (TypeError,AttributeError,ValueError):pass
def review(e):
    data=list(audit(e.prs));d=QDialog(e);d.setWindowTitle('Kontrola składu');v=QVBoxLayout(d);d.resize(700,460)
    ls=QListWidget();v.addWidget(label('Wskazówki do sprawdzenia  ·  '+str(len(data)),'title'));v.addWidget(ls)
    for i,name,t in data:ls.addItem(f'{i}   ·   {name}   ·   {t}')
    ls.itemActivated.connect(d.accept);ls.setCurrentRow(0)
    v.addWidget(label('Ocena orientacyjna. Kontrast dotyczy tekstu z jawnym kolorem i jednolitym wypełnieniem.','mini',True))
    v.addLayout(row(btn('Zamknij',d.reject),None,btn('Pokaż slajd',d.accept)))
    if d.exec() and ls.currentRow()>=0:e.index=data[ls.currentRow()][0]-1;e.refresh()
    d.deleteLater()
def notes_pdf(e):
    from .slides import pdf_copy
    from .slide_show import notes
    from .word_tools import render_pdf
    from pypdf import PdfReader,PdfWriter
    from io import BytesIO
    from html import escape
    slides=PdfReader(BytesIO(pdf_copy(e.prs)));out=PdfWriter()
    for i,page in enumerate(slides.pages):
        out.add_page(page)
        text=notes(e.prs.slides[i])
        if text.strip():
            doc=render_pdf('<h2>Notatki prelegenta · '+str(i+1)+'</h2><p>'+escape(text).replace('\n','<br>')+'</p>')
            for p in PdfReader(BytesIO(doc)).pages:out.add_page(p)
    raw=BytesIO();out.write(raw);save(e,'Prezentacja z notatkami','.pdf',raw.getvalue())
def rehearsal(e):
    from .slide_show import Show
    d=Show(e,False);d.showFullScreen()
    try:d.exec()
    finally:d.clock_slide();d.cleanup();d.deleteLater()
    from .dom_widgets import notice
    notice(e,'Próba  ·  '+str(round(sum(d.times)))+' s\n\n'+'\n'.join(f'Slajd {i}    {x:.1f} s'+('   ·   rozważ skrót' if x>90 else '') for i,x in enumerate(d.times,1) if x))
def outline(s,text):
    d=QDialog(s);d.resize(740,570);d.setWindowTitle('Plan pokazu')
    v=QVBoxLayout(d);who=edit('Dla kogo?');goal=edit('Co odbiorca ma zapamiętać?');minutes=num(1,180,7,' min')
    v.addLayout(row((who,1),minutes));v.addWidget(goal)
    v.addWidget(label('Przeciągnij punkty w wybranej kolejności. Podwójne kliknięcie pozwala zmienić tekst.','mini',True))
    ls=QListWidget();ls.setDragDropMode(QAbstractItemView.InternalMove);v.addWidget(ls)
    from PySide6.QtWidgets import QListWidgetItem
    from PySide6.QtCore import Qt
    def add(t):
        item=QListWidgetItem(t);item.setFlags(item.flags()|Qt.ItemIsEditable);ls.addItem(item)
    for t in text.splitlines():
        if t.strip():add(t.strip())
    v.addLayout(row(btn('Dodaj',lambda:add('Nowy punkt')),btn('Usuń',lambda:ls.takeItem(ls.currentRow())),None,btn('Anuluj',d.reject),btn('Utwórz',d.accept,'Check','go')))
    if d.exec():
        parts=[ls.item(i).text().strip() for i in range(ls.count())]
        return '\n'.join(parts),who.text().strip(),goal.text().strip(),minutes.value()

