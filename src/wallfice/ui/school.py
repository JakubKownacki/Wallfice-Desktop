"""Interactive study sessions built only from supplied materials."""
from pathlib import Path
import re
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QPlainTextEdit,QFileDialog,QInputDialog)
from .dom_widgets import row,label,btn
from wallfice.office import decks

def cards(text):
    from ..office.education import make_cards
    return [(c.q,c.a,c.source,c.number) for c in make_cards(text)]


def material(s,process):
    d=QDialog(s);d.setWindowTitle("Dodaj materiał");d.resize(610,420);box=QVBoxLayout(d)
    box.addWidget(label("Wklej treść lub odczytaj plik","title"))
    edit=QPlainTextEdit();edit.setPlaceholderText("Wpisz temat i najważniejsze punkty. Do nauki użyj zdań lub par pojęcie – definicja.")
    edit.setPlainText(s.h.source.toPlainText());box.addWidget(edit)
    use=[]
    def select():
        p=QFileDialog.getOpenFileNames(d,'Wybierz materiały')[0]
        if p:use.extend(map(Path,p));d.accept()
    box.addLayout(row(btn('Wybierz plik',select,'FolderOpen'),None,btn('Anuluj',d.reject),btn('Dalej',d.accept,'ChevronRight','go')))
    accepted=d.exec();raw=edit.toPlainText().strip();d.deleteLater()
    if not accepted:return
    if use:
        from .everyday import read_for
        return read_for(s,use,process)
    if not raw:raise ValueError("Dodaj treść lub wybierz plik.")
    process(raw)

def study(s,text,source=""):
    from .edu import open_edu
    return open_edu(s,text,source)


def slideshow(text,title,theme,brief=None):
    lines=[x.strip(' •–-') for x in re.split(r'\n+|(?<=[.!?])\s+',text) if x.strip(' •–-')]
    if len(lines)>1 and lines[0]==title:lines.pop(0)
    lines=[part[i:i+165] for part in lines for i in range(0,len(part),165)]
    if not lines or len(lines)>180:raise ValueError("Wybierz od 1 do 180 krótkich punktów.")
    prs=decks.new();decks.add(prs,0,title,[lines[0][:95]],theme)
    if brief:
        who,goal,minutes=brief
        prs.slides[0].notes_slide.notes_text_frame.text=f'{who}\n{goal}\nCzas wystąpienia · {minutes} min'
    for i in range(0,len(lines),3):
        group=lines[i:i+3];head=group[0].split(':')[0]
        heading=head if len(head)<65 and ':' in group[0] else title[:55]+f'   /   {1+i//3}'
        mode=1 if len(group)==1 else (3,7,4)[(i//3)%3]
        if any(re.search(r'\b(?:19|20)\d\d\b',x) for x in group) and len(group)>1:mode=7
        decks.add(prs,mode,heading,group,theme,footer=title[:55])
        prs.slides[-1].notes_slide.notes_text_frame.text='\n'.join(group)
    return decks.dump(prs)

def deck(s,text):
    name,ok=QInputDialog.getText(s,'Prezentacja','Tytuł prezentacji',text=text.strip().splitlines()[0][:64])
    if not ok or not name.strip():return
    theme,ok=QInputDialog.getItem(s,'Wygląd','Wybierz motyw',list(decks.STYLES),0,False)
    if not ok:return
    from .presentation_review import outline
    plan=outline(s,text)
    if not plan:return
    data=slideshow(plan[0],name,theme,plan[1:])
    from wallfice.editors.files import DocumentDraft
    from . import slides,desktop
    h=s.h;h.change(False,False)
    desktop.present(h.w.office,slides.Editor(h.w.office,DocumentDraft(s.store,h.w.project,'pptx',name,data)))

