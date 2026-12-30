"""One local command surface for the live tool registry. Never evaluate generated commands."""
from pathlib import Path
import re
from ..office.intent import clean
from .dom_widgets import notice,confirm,guarded

def norm(v):
    return ' '.join(re.findall(r'[a-z0-9]+',clean(v)))

def resolve(text,catalog):
    """Match the whole name before attempting file generation or fuzzy search."""
    if not text.casefold().startswith('ai:'):return
    label,_,detail=text[3:].strip().partition('|')
    query=norm(label)
    index={norm(v):k for k,v in catalog.items()}
    for prefix in ('','uruchom ','otworz ','pokaz ','wlacz ','wybierz ','narzedzie '):
        if prefix and not query.startswith(prefix):continue
        key=index.get(query[len(prefix):])
        if key:return key,detail.strip()
    if detail:return
    q=clean(label)
    for pattern,key in (
        (r'(?:znajdz plik|wyszukaj plik) (.+)','find'),
        (r'(?:zapytaj o projekt|zapytaj projekt) (.+)','project_question'),
        (r'(?:spakuj|skompresuj) (?:pliki |zalaczniki )?(?:w |do )?zip','zip'),
        (r'rozpakuj (?:archiwum|plik zip)','unzip'),
        (r'(?:usun|wytnij) (?:jednolite )?tlo(?: ze zdjecia)?','cut'),
        (r'(?:odczytaj|rozpoznaj) tekst(?: ze skanu| ze zdjecia)?','ocr'),
        (r'(?:zrob|przygotuj|utworz) fiszki(?: z plikow)?','learn'),
        (r'(?:przygotuj|zrob) (?:quiz|sprawdzian)(?: z plikow)?','quiz'),
        (r'(?:porownaj|zestaw) (?:dwa )?(?:dokumenty|pliki) docx','versions_doc'),
        (r'(?:zrob|utworz) kopie projektow','project_backup'),
        (r'(?:pokaz|otworz) skrzynke(?: pocztowa)?','mail'),
    ):
        m=re.fullmatch(pattern,q.strip(' .!?'))
        if m and key in catalog:return key,label[m.start(1):m.end(1)] if m.groups() else ''

def catalog_dialog(start, key=None):
    from .easy_start import Guide
    dlg=Guide(start,key)
    try:
        if not dlg.exec() or not dlg.key:return
        if dlg.flash:
            from .continue_work import current_text_editor,voice_editor
            if not dlg.study_paths and not dlg.detail() and not dlg.search.text().partition('|')[2].strip():
                active=current_text_editor(start)
                if active is not None:return guarded(start,lambda:voice_editor(start,active,True,dlg.search.text()))()
            from .edu_quick import run_flashcards
            return guarded(start,lambda:run_flashcards(start,dlg.search.text(),dlg.study_paths,dlg.detail()))()
        if dlg.insert:
            start.input.setText(dlg.command())
            start.input.setFocus()
            return
        if dlg.key=='local_action':
            from .paper_tools import run as local
            return guarded(start,lambda:local(start,dlg.local_action,dlg.command()))()
        if dlg.key=='workshop':
            from .workshop import open_studio
            return guarded(start,lambda:open_studio(start,dlg.workshop,dlg.command()))()
        if dlg.corrected and not confirm(start,'Otworzyć podpowiedziane narzędzie „'+dlg.title.text()+'”?'):
            return
        if dlg.action:
            from ..office.transfer import ACTIONS
            if dlg.action in ACTIONS:
                from .transfer import run
                return guarded(start,lambda:run(start,dlg.action,dlg.command()))()
            if dlg.action=='code' and dlg.edit_site:
                start.input.setText(dlg.command())
                return guarded(start,start.go)()
            return start.run(dlg.action, dlg.command())
        return execute(start,dlg.key,dlg.detail())
    finally:
        dlg.deleteLater()

def execute(start,key,arg='',suggested=False):
    from .launchpad import ALL
    from ..office import director as core
    from . import director
    if key not in ALL:raise ValueError('Nieznane narzędzie.')
    if suggested or key in {'project_restore','project_update','project_automation','project_rules','project_connect_mail',
                            'project_sort','project_question','project_mail','project_folder','record','phone','migrate','mail'}:
        if not confirm(start,'Uruchomić narzędzie „'+ALL[key]+'”?'):return
    if key in {'letters','versions_doc'} and start.paths:
        from . import paperwork
        return (paperwork.mailing if key=='letters' else paperwork.compare)(start,list(start.paths))
    paths=tuple(start.paths)
    if suggested and paths and key in {'zip','unzip','cut','improve','jpg','scan','ocr','merge','text_pdf','learn','quiz','meeting','recover','versions_doc','doc','png','webp','letters'}:
        return copies(start,key,'',paths)
    if not suggested:
        if key=='code' and arg and not paths:
            return start.run('code',arg)
        if key in {'slides','gift','docx','code','sheet','cv','project_estimate'} and arg:
            kind={'slides':'PPTX','gift':'PPTX','docx':'DOCX','code':'HTML','sheet':'XLSX','cv':'CV','project_estimate':'kosztorys XLSX'}[key]
            command='AI: '+kind+' '+arg
            keys=core.plan(command,paths)
            if keys:return director.run(start,command,keys)
        if key in {'jpg','png','webp'} and paths and arg and re.search(r'\d',arg):
            from ..office.quick import requirements
            fmt,kb,dims=requirements(key+' '+arg)
            if fmt!=key:raise ValueError('Wybierz jeden format.')
            cmd='AI: zmniejsz zdjęcia do '+fmt
            if kb:cmd+=f' do {int(kb)} KB'
            if dims:cmd+=' %dx%d'%dims
            if core.plan(cmd,paths)=={'photos'}:return director.run(start,cmd,{'photos'})
        if key=='pdf' and paths and not arg and all(p.suffix.lower()=='.pdf' for p in paths):
            return director.run(start,'AI: połącz w PDF',{'merge'})
        if key in {'zip','unzip','cut','improve','jpg','scan','ocr','merge','text_pdf','learn','quiz','meeting','recover','versions_doc','doc','png','webp','letters'}:
            if paths or (arg and key in {'text_pdf','learn','quiz','meeting','merge'}):
                return copies(start,key,arg,paths)
        if key=='project_text_size' and norm(arg) in ('powieksz','pomniejsz'):
            return start.h.w.scale_text(10 if norm(arg)=='powieksz' else -10)
    if key=='translate' and arg and not paths and not suggested:
        if start.h.put_text(arg):return start.h.translate_text(arg)
        return
    return start.run(key,arg)

def transform(key,arg,paths,cancel,progress):
    from ..office import personal,project_pack,quick,handy,paperwork
    if len(paths)>60:raise ValueError('Jednorazowo wybierz do 60 plików.')
    if key in {'cut','improve','jpg','png','webp'}:
        files={}
        for i,path in enumerate(paths,1):
            if cancel.is_set():raise InterruptedError()
            progress(f'Obraz {i} z {len(paths)}')
            image=handy.enhance(path) if key=='improve' else quick.pic(path)
            fmt=key if key in ('jpg','webp') else 'png'
            files[f'{i:03}.{fmt}']=quick.photo_bytes(image,'cut' if key=='cut' else fmt)
            if sum(map(len,files.values()))>150_000_000:raise ValueError('Podziel serię na mniejsze części.')
        return 'Zdjęcia',files
    if key=='scan':return 'Skan',{'pdf':handy.scan_pdf(paths,cancel.is_set,progress)}
    if key=='versions_doc':
        return 'Porównanie',{'docx':paperwork.report(paths,paperwork.compare_parts(paths))}
    if key=='doc' and all(p.suffix.lower() in quick.PHOTOS|{'.pdf'} for p in paths):
        return 'Strony',{'pdf':quick.pdf_bundle(quick.pages(paths),cancel=cancel.is_set,progress=progress)[0]}
    chunks=[]
    for path in paths:
        if cancel.is_set():raise InterruptedError()
        progress('Odczyt · '+path.name)
        value=handy.restore(path) if key=='recover' else personal.text_from(path,cancel.is_set)
        if not value.strip():raise ValueError('Brak tekstu w pliku '+path.name)
        chunks.append(value)
        if sum(map(len,chunks))>300000:raise ValueError('Wybierz krótsze materiały.')
    body='\n\n'.join(chunks) if paths else arg
    if not body.strip():raise ValueError('Dodaj tekst.')
    if key in {'doc','text_pdf'}:return 'Tekst',{'pdf':project_pack.pdf('Tekst',body.splitlines(),[],'')}
    label={'learn':'Fiszki','quiz':'Sprawdzian','meeting':'Notatki'}.get(key)
    if label:body=personal.study(body,label)
    return label or 'Tekst',{'docx':personal.document(label or 'Tekst',body)}

def copies(start,key,arg,paths):
    from . import comparison
    from .dom_widgets import reveal
    from ..office import director,quick,paperwork
    from .director import snapshot,review
    from PySide6.QtCore import QStandardPaths
    import tempfile
    if key=='letters':
        from .paperwork import mailing
        return mailing(start,list(paths))
    project=start.h.w.project
    before=snapshot(paths)
    def validate():
        if project!=start.h.w.project or paths!=tuple(start.paths) or before!=snapshot(paths):
            raise ValueError('Projekt lub źródła się zmieniły. Ponów polecenie.')
    def job(c,p):
        if key not in ('zip','unzip'):return transform(key,arg,paths,c,p)
        if any(not x.is_file() or x.is_symlink() for x in paths):raise ValueError('Wybierz zwykłe pliki.')
        root=QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
        if not root:raise ValueError('Brak folderu Dokumenty.')
        parent=Path(root)/'Wallfice'
        parent.mkdir(parents=True,exist_ok=True)
        stage=tempfile.TemporaryDirectory(prefix='.wallfice-',dir=parent)
        dst=Path(stage.name)
        try:
            if key=='zip':
                import zipfile
                quick.pack(paths,dst/'Pliki.zip',cancel=c.is_set)
                with zipfile.ZipFile(dst/'Pliki.zip') as archive:
                    if archive.testzip() is not None or len(archive.namelist())!=len(paths):
                        raise ValueError('Niepełny zapis archiwum.')
                count=len(paths)
            else:
                if len(paths)!=1:raise ValueError('Dodaj jedno archiwum.')
                count=quick.unpack(paths[0],dst/'Pliki',False,c.is_set)
            if c.is_set():raise InterruptedError('Anulowano.')
            return stage,count
        except BaseException:
            stage.cleanup()
            raise
    def done(result):
        if key in ('zip','unzip'):
            stage,count=result
            with stage as temp:
                src=Path(temp)/('Pliki.zip' if key=='zip' else 'Pliki')
                parent=src.parent.parent
                validate()
                if not confirm(start,f'Zapisać {src.name} w nowym folderze w {parent}? Liczba plików · {count}'):return
                validate()
                target=Path(tempfile.mkdtemp(prefix='Archiwum-',dir=parent))
                try:src.rename(target/src.name)
                except BaseException:
                    target.rmdir()
                    raise
        else:
            validate()
            root=QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
            if not root:raise ValueError('Brak folderu Dokumenty.')
            parent=Path(root)/'Wallfice'
            title,files=result
            if len(files)>1 and not review(start,parent,title,files,paths):return
            validate()
            parent.mkdir(parents=True,exist_ok=True)
            target=director.save(parent,*result)
        start.h.w.notify('Zapisano kopie · '+str(target));reveal(target)
    return comparison.run_job(start.h.w,start.h,'Przygotowuję kopie',job,lambda r:guarded(start,lambda:done(r))())
