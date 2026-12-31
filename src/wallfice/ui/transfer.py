"""A conversion snapshots one source, writes a new verified file, then offers to open it."""
from pathlib import Path
from PySide6.QtWidgets import QFileDialog,QInputDialog,QMessageBox
from PySide6.QtCore import QUrl,Qt
from PySide6.QtGui import QDesktopServices
from ..office.transfer import ACTIONS,make,formula
from .dom_widgets import notice,guarded,confirm
from . import comparison

def owner_of(editor):
    w=editor
    while w and not hasattr(w,'dom'):w=w.parentWidget()
    if not w:w=getattr(getattr(editor,'office',None),'w',None)
    if not w or not getattr(w,'dom',None):raise ValueError('Wróć do głównego okna projektu.')
    return w.dom.start

def from_editor(e,action):
    return run(owner_of(e),action,editor=e)

def active(start):
    w=start.h.w
    if w.mode_stack.currentIndex()==1:return None
    tabs=getattr(getattr(w.views,'space',None),'active',w.views)
    e=tabs.currentWidget()
    if hasattr(e,'draft') and getattr(e,'project',getattr(e.draft,'project',None))==w.project:return e

def choose(start):
    actions=[k for k in ACTIONS if ACTIONS[k][2] or k=='budget']
    titles=[ACTIONS[k][1] for k in actions]
    title,ok=QInputDialog.getItem(start,'Przekształć plik','Co chcesz przygotować?',titles,0,False)
    if ok:run(start,actions[titles.index(title)])

def run(start,action,query='',editor=None,source_path=None):
    from ..office import quick
    from ..readers import files
    from tempfile import TemporaryDirectory
    if action not in ACTIONS:raise ValueError('Wybierz jedną czynność.')
    w=start.h.w;pid=w.project
    if getattr(w,'ai_worker',None):raise ValueError('Poczekaj na zakończenie trwającej operacji.')
    _,title,allowed,ext=ACTIONS[action]
    if action=='resume':
        from .template_library import from_brief
        return from_brief(start,query)
    if action=='atlas':
        from ..office import director as core
        from .director import run as produce
        return produce(start,query,core.plan(query))
    if source_path is None and editor is None and not start.paths:editor=active(start)
    if action=='formula':
        if not editor or not hasattr(editor,'book'):raise ValueError('W arkuszu zaznacz liczby i wywołaj Ctrl+K.')
        if not query:
            query,ok=QInputDialog.getText(editor,title,'Jakie obliczenie wykonać?')
            if not ok:return
        key=formula(query)
        if not key:raise ValueError('Wybierz sumę, średnią, minimum, maksimum lub liczbę wartości.')
        from .sheet_commands import aggregate
        return aggregate(editor.ribbon,key)
    raw=None;path=None
    kind='xlsx' if hasattr(editor,'book') else getattr(editor,'kind','')
    if action=='budget':
        name='Wydatki.xlsx'
    elif editor is not None and '.'+kind in allowed.split():
        if getattr(editor,'project',getattr(editor.draft,'project',None))!=pid:raise ValueError('Wróć do właściwego projektu.')
        from ..office.guard import check_draft
        check_draft(start.store,pid,kind,editor.draft.id)
        name=editor.draft.title+'.'+kind
        if kind=='xlsx':
            editor.finish_cell();editor.flush()
            if editor.current()[1]!=next(n for n,sh in editor.book.sheets.items() if sh.visible):
                raise ValueError('Raport obejmuje pierwszy widoczny arkusz. Uaktywnij go lub zapisz osobną kopię danych.')
            with TemporaryDirectory() as tmp:
                copy=Path(tmp)/'arkusz.xlsx';editor.book.export(copy);raw=files.file_bytes(copy)
        else:
            if kind=='docx' and editor.edit.textCursor().hasSelection():
                raw=editor.edit.textCursor().selectedText().replace('\u2029','\n').encode()
                name=editor.draft.title+' — zaznaczenie.txt'
            else:
                editor.commit();raw=editor.draft.data
    else:
        if source_path is not None:
            path=Path(source_path)
            if path.suffix.lower() not in allowed.split():raise ValueError('Niewłaściwy typ pliku.')
        elif start.paths:
            if len(start.paths)!=1 or Path(start.paths[0]).suffix.lower() not in allowed.split():
                raise ValueError('Wybierz jeden plik w formacie '+allowed+' lub odłącz załączniki.')
            path=Path(start.paths[0])
        else:
            file,_=QFileDialog.getOpenFileName(w,title,'','Dane ('+' '.join('*'+k for k in allowed.split())+')')
            if not file:return
            path=Path(file)
        if str(path).startswith(('\\\\','//')):raise ValueError('Wskaż lokalną kopię pliku.')
        name=path.name
    if not ext and 'code' in start.windows:
        raise ValueError('Zapisz i zamknij otwartą stronę, zanim utworzysz następną.')
    visible_only=False
    if action in ('chart_slides','report','months'):
        label='Data i Kwota' if action=='months' else 'Kategoria i Kwota lub Nazwa i Cena'
        opt,ok=QInputDialog.getItem(w,title,'Pierwszy widoczny arkusz · nagłówki '+label+'\nKtóre zapisane wiersze zsumować?',
                                     ['Wszystkie, także ukryte','Tylko widoczne wiersze'],1 if 'widoczn' in query.lower() else 0,False)
        if not ok:return
        visible_only=opt.startswith('Tylko')
    if action=='lesson':
        from ..office.lesson_pack import plan
        count,slides=plan(query)
        title=f'Pakiet do nauki · do {slides} slajdów i {count} fiszek'
    if ext:
        folder=QFileDialog.getExistingDirectory(w,'Gdzie zapisać nowy plik?  ·  '+title)
        if not folder:return
    generation=getattr(start,'_transfer_id',0)+1;start._transfer_id=generation
    checks=[]
    def job(c,p):
        def stop():
            if c.is_set():raise InterruptedError('Anulowano. Oryginał pozostał bez zmian.')
            return False
        if action=='budget':
            from ..office.transfer import budget
            result=budget()
        else:
            data=raw if raw is not None else files.file_bytes(path)
            if action=='lesson':
                from ..office.lesson_pack import export
                return export(folder,name,data,query,stop,p)
            result=make(action,name,data,stop,p,visible_only)
        stop()
        if action in ('doc_slides','slides_pdf','pdf_text','pdf_short','facts'):
            from ..office.quality import conversion_notes
            checks.extend(conversion_notes(action,name,data,result))
        if not ext:return result
        p('Sprawdzam i zapisuję kopię')
        from ..office.business_kit import review
        review(ext[1:],result);stop()
        return quick.write_new(quick.free_path(Path(folder),Path(name).stem+' — '+title,ext),result)
    def done(result):
        if pid!=w.project or generation!=start._transfer_id:
            return notice(w,'Zmieniono projekt. '+('Kopia jest w '+str(result) if ext else 'Uruchom polecenie ponownie.'))
        if not ext:
            if 'code' in start.windows:return notice(w,'Zachowano otwartą stronę. Zamknij ją i spróbuj ponownie.')
            previous=list(start.paths)
            if previous:start.assign([])
            try:start.run('code')
            except Exception:
                if previous:start.assign(previous)
                raise
            if previous and (source_path is not None or editor is not None):start.assign(previous)
            studio=start.windows['code']
            studio.prompt.setText('Projekt z pliku '+name)
            studio.apply(result,'')
            studio.info.setText('Kopia · '+name+'   /   Sprawdź treść przed eksportem. Układ dokumentu i ilustracje nie są kopiowane.' if action=='doc_site' else 'Zdjęcie dodano. Zmień nagłówek i opis na karcie Treść.')
            return
        from .continue_work import remember
        from ..office.project_links import export_files
        remember(start,pid,export_files(result) if action=='lesson' else [result])
        if action=='lesson':
            box=QMessageBox(w);box.setTextFormat(Qt.PlainText);box.setWindowTitle('Materiały gotowe')
            box.setText((result/'Zacznij tutaj.txt').read_text('utf8')+'\n\n'+str(result))
            study=box.addButton('Ucz się',QMessageBox.AcceptRole)
            slide=box.addButton('Otwórz slajdy',QMessageBox.ActionRole)
            reveal=box.addButton('Pokaż folder',QMessageBox.ActionRole)
            box.addButton('Zamknij',QMessageBox.RejectRole);box.exec()
            if pid!=w.project:return
            if box.clickedButton()==reveal:QDesktopServices.openUrl(QUrl.fromLocalFile(str(result)))
            if box.clickedButton()==slide:start.h.editor(result/'Prezentacja.pptx')
            if box.clickedButton()==study:
                from .edu_quick import run_flashcards
                run_flashcards(start,'Utwórz fiszki',paths=[result/'Fiszki.txt'])
            return
        if not checks:
            from .saved_notice import show
            show(w,result)
            return
        box=QMessageBox(w);box.setWindowTitle('Zapisano kopię');box.setText(str(result))
        box.setTextFormat(Qt.PlainText)
        if checks:box.setInformativeText('\n'.join(checks))
        opening=box.addButton('Otwórz w Wallfice',QMessageBox.AcceptRole)
        more=box.addButton('Użyj dalej',QMessageBox.ActionRole)
        reveal=box.addButton('Pokaż folder',QMessageBox.ActionRole)
        box.addButton('Zamknij',QMessageBox.RejectRole);box.exec()
        if box.clickedButton()==opening and pid==w.project:start.h.editor(result)
        if box.clickedButton()==more:
            from .continue_work import file_menu
            file_menu(w,start,pid,[result],point=w.mapToGlobal(w.rect().center()))
        if box.clickedButton()==reveal:QDesktopServices.openUrl(QUrl.fromLocalFile(str(result.parent)))
    comparison.run_job(w,w,'Praca lokalna · '+title,job,lambda result:guarded(w,lambda:done(result))())
