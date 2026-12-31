"""One set of context actions for results, project history, selected files and editor tabs."""
from pathlib import Path
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QMenu,QDialog,QVBoxLayout,QPlainTextEdit,QFileDialog,QInputDialog,
                               QLineEdit,QFormLayout)
from ..office import project_links as flow,hub,workshop
from .dom_widgets import label,btn,row,guarded,confirm,save,STYLE
from .design import library
import json

PAGES={'ad':1,'product':5,'print':6,'movie':7,'repair':9}

def check_project(start,pid):
    if start.h.w.project!=pid:
        raise ValueError('Projekt się zmienił. Wybierz plik w jego projekcie.')

def checked(path):
    p=Path(path)
    if not library.local(p) or not library.local(p.resolve()) or not p.is_file():
        raise ValueError('Brak pliku na dysku. W „Ostatnich” możesz wskazać nowe położenie.')
    return p

def remember(start,pid,paths):
    if start.h.w.project!=pid:return
    files=[Path(p) for p in paths if Path(p).suffix.lower() in flow.ACCEPT]
    if not files:return
    library.remember_many(start.store,pid,files)
    if getattr(start,'dashboard',None) and start.dashboard.isVisible():
        QTimer.singleShot(0,start.dashboard,start.dashboard.refresh_files)

def source(parent):
    obj=parent
    while obj is not None:
        w=getattr(obj,'dom',None)
        if hasattr(w,'start'):return w.start
        host=getattr(obj,'tabhost',None)
        if getattr(getattr(host,'w',None),'dom',None):return host.w.dom.start
        obj=obj.parentWidget()
    return None

def file_menu(parent,start,pid,paths,studio=None,context=None,point=None):
    files=[Path(p) for p in paths if Path(p).suffix.lower() in flow.ACCEPT]
    if not files:raise ValueError('Wybierz zapisany dokument, obraz, nagranie lub stronę.')
    check_project(start,pid)
    menu=QMenu(parent)
    actions={}
    submenus=[]
    def add(target,p):
        for k,title in flow.choices(p).items():
            if k=='attach':target.addSeparator()
            actions[target.addAction(title)]=(k,p)
    menu.addSection(files[0].name.replace('&','&&')[:72])
    add(menu,files[0])
    if len(files)>1:
        more=menu.addMenu('Inny plik z zestawu')
        submenus.append(more)
        for p in files[1:]:
            child=more.addMenu(p.name.replace('&','&&')[:72])
            submenus.append(child)
            child.setToolTipsVisible(True)
            add(child,p)
    pick=menu.exec(point or parent.mapToGlobal(parent.rect().bottomLeft()))
    menu.deleteLater()
    if pick in actions:
        k,p=actions[pick]
        if studio is not None:
            return studio.forward(k,p)
        return dispatch(start,pid,p,k,context=context)

def mail(start,pid,path,context=None):
    from .caption_studio import work
    if path.stat().st_size>flow.LIMIT:raise ValueError('Wybierz plik do 16 MB.')
    dlg=QDialog(start.h.w)
    dlg.setWindowTitle('Przygotuj wiadomość')
    dlg.setObjectName('dom');dlg.setStyleSheet(STYLE)
    v=QVBoxLayout(dlg);form=QFormLayout();v.addLayout(form)
    meta=context or {}
    address=QLineEdit()
    contact=meta.get('contact','').strip()
    if '@' in contact and ' ' not in contact:address.setText(contact)
    address.setPlaceholderText('Możesz uzupełnić później')
    title=QLineEdit(meta.get('title') or path.stem)
    form.addRow('Do',address);form.addRow('Temat',title)
    body=QPlainTextEdit()
    from ..office.launch_kit import load
    sign=load(start.store,pid).get('brand','')
    body.setPlainText('Dzień dobry,\n\nw załączniku przesyłam plik „'+path.name+'”.\n\nPozdrawiam'+('\n'+sign if sign else ''))
    v.addWidget(body,1);v.addWidget(label('Załącznik · '+str(path),'mini',True))
    v.addWidget(label('Zapiszesz szkic EML na komputerze. Program nie wyśle wiadomości.','mini',True))
    def write():
        check_project(start,pid)
        fields=(address.text().strip(),title.text().strip(),body.toPlainText())
        def create(c,p):
            with checked(path).open('rb') as f:raw=f.read(flow.LIMIT+1)
            if not c.is_set():return flow.eml(path,raw,*fields)
        data=work(dlg,'Przygotowuję załącznik',create)
        check_project(start,pid)
        if not data:return
        target=save(start.h.w,'Wiadomość - '+path.stem,'.eml',data)
        if target:dlg.accept()
    v.addLayout(row(btn('Anuluj',dlg.reject),None,btn('Zapisz szkic EML',write,'Save','go')))
    dlg.resize(550,390);dlg.exec();dlg.deleteLater()

def add_to_order(start,pid,path):
    from .workshop import open_studio
    data=json.loads(hub.get(start.store,pid,'atelier13') or '{}')
    orders=data.get('orders',[])
    labels=[f"{i+1}. {d['client']} · {d['title']}" for i,d in enumerate(orders)]
    if not labels:
        return open_studio(start,3,files=[path])
    title,ok=QInputDialog.getItem(start.h.w,'Dołącz dokument',path.name,labels,0,False)
    if not ok:return
    check_project(start,pid)
    return open_studio(start,3,files=[path],order_id=orders[labels.index(title)]['id'])

def dispatch(start,pid,path,key,context=None):
    from ..office.transfer import ACTIONS
    check_project(start,pid)
    p=checked(path)
    if key not in flow.choices(p):raise ValueError('Ta czynność nie obsługuje wybranego pliku.')
    previous=library.metadata(start.store,pid).get(str(p))
    if previous and previous!=library.stamp(p):
        if not confirm(start.h.w,'Ten plik zmienił się na dysku. Użyć aktualnej wersji?\n'+str(p)):return
        check_project(start,pid)
    from .paper_tools import LABELS,run as local
    if key in LABELS:return local(start,key,paths=[p])
    if key=='open':return start.h.editor(p)
    if key=='reader':
        from .library_view import Reader
        win=start.open_window(key,lambda:Reader(start))
        win.open(p)
        return win
    if key=='unzip':
        from .everyday import setfiles
        if start.paths and [p]!=start.paths and not confirm(start.h.w,'Zastąpić bieżące załączniki tym archiwum?'):return
        return setfiles(start,[p],key,'')
    if key=='order':return add_to_order(start,pid,p)
    if key=='site_photo':
        from .site_studio import Studio
        from ..office import webcraft
        win=start.open_window('code',lambda:Studio(start))
        check_project(start,pid)
        photo=webcraft.photo(p,'Zdjęcie projektu')
        if win.data.get('_art'):
            win.revise('Dodaj galerię zdjęć',[photo])
        elif not win.dirty:
            if not win.prompt.text():win.prompt.setText('Portfolio fotograficzne z galerią')
            win.ai(photos=[photo])
        else:
            raise ValueError('Zapisz bieżącą stronę lub otwórz nowy projekt przed wstawieniem zdjęcia.')
        return win
    if key=='cards':
        from .edu_quick import run_flashcards
        if p.suffix.lower() in ('.srt','.vtt'):
            from ..readers.files import file_bytes
            from .caption_studio import work
            material=work(start.h.w,'Czytam napisy',lambda c,t:flow.script_for(p.name,file_bytes(p),c.is_set,True))
            if not material:return
            check_project(start,pid)
            return run_flashcards(start,'Utwórz fiszki',paths=[],material=material)
        return run_flashcards(start,'Utwórz fiszki',paths=[p])
    if key=='voice':
        from .caption_studio import work
        from ..readers.files import file_bytes
        text=work(start.h.w,'Przygotowuję tekst dla lektora',
                  lambda c,t:flow.script_for(p.name,file_bytes(p),c.is_set))
        if text:
            check_project(start,pid)
            from .workshop import open_studio
            return open_studio(start,8,files=[],values={'text':text})
        return
    if key in PAGES:
        from .workshop import open_studio
        return open_studio(start,PAGES[key],files=[p])
    if key in ACTIONS:
        from .transfer import run
        return run(start,key,source_path=p)
    if key=='mail':return mail(start,pid,p,context)
    if key=='attach':
        if start.paths and [p]!=start.paths and not confirm(start.h.w,'Zastąpić bieżące załączniki tym plikiem?'):return
        start.h.change(True,False);start.h.select(6)
        start.assign([p]);start.input.setFocus();return
    if key=='audio':
        from .caption_studio import open_audio
        return open_audio(start,p)
    if key=='timeline':
        from .timeline import timeline
        return timeline(start,[p])
    if key=='captions':
        from .design.media import Media
        dlg=Media(start.h,p,'')
        try:return dlg.exec()
        finally:dlg.deleteLater()
    if key=='retouch':
        from .retouch import Retouch
        win=start.open_window(key,lambda:Retouch(start.h.w))
        if p in win.states:win.files.setCurrentRow(list(win.states).index(p))
        else:win.add([p])
        return win
    if key=='fala':
        from .fala import Player
        win=start.open_window(key,lambda:Player(start));win.add([p],True)
        return win
    raise ValueError('Wybierz inną czynność.')

def editor_menu(menu,editor,start,*,nested=True):
    """Use the current document or selection directly, even before its first disk save."""
    from ..office.transfer import ACTIONS
    from .transfer import run
    kind='xlsx' if hasattr(editor,'book') else getattr(editor,'kind','')
    if not start or kind not in ('xlsx','pdf','docx','pptx'):return
    group=menu.addMenu('Użyj dalej') if nested else menu
    if nested:menu.continuation=group
    from .paper_tools import editor_action,LABELS
    for action in ['translate_file']+(['signature'] if kind in ('docx','pdf') else [])+(['sheets'] if kind=='pdf' else []):
        group.addAction(LABELS[action],guarded(editor,lambda action=action:editor_action(editor,action)))
    for k,(_,name,inputs,_) in ACTIONS.items():
        if '.'+kind in inputs.split():
            group.addAction(name,guarded(editor,lambda k=k:run(start,k,editor=editor)))
    if kind in ('docx','pptx','pdf'):
        group.addAction('Utwórz fiszki',guarded(editor,lambda:voice_editor(start,editor,True)))
        group.addAction('Przeczytaj lektorem',guarded(editor,lambda:voice_editor(start,editor)))

def current_text_editor(start):
    from .transfer import active
    if not getattr(getattr(start,'h',None),'w',None) or not hasattr(start.h.w,'mode_stack'):return None
    e=active(start)
    if getattr(e,'kind','') in ('docx','pptx','pdf'):return e

def voice_editor(start,editor,cards=False,command='Utwórz fiszki'):
    from .caption_studio import work
    from .workshop import open_studio
    from ..office.guard import check_draft
    pid=start.h.w.project
    check_project(start,editor.project)
    check_draft(start.store,pid,editor.kind,editor.draft.id)
    if editor.kind=='docx' and editor.edit.textCursor().hasSelection():
        text=editor.edit.textCursor().selectedText().replace('\u2029','\n')
    else:
        editor.commit()
        raw=editor.draft.data;name='Materiał.'+editor.kind
        text=work(start.h.w,'Odczytuję tekst',lambda c,t:flow.script_for(name,raw,c.is_set,for_cards=cards))
    if text:
        check_project(start,pid)
        if cards:
            from .edu_quick import run_flashcards
            return run_flashcards(start,command,paths=[],material=text)
        return open_studio(start,8,files=[],values={'text':text})
