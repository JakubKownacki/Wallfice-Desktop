"""Explicit exchange of a user-selected file with an installed desktop Excel."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
from PySide6.QtWidgets import QFileDialog
from wallfice.sheets.book import LIMIT
from wallfice.sheets.workspace import Draft


def executable():
    return office_executable('excel.exe','Microsoft Excel')


def office_executable(filename,name):
    if os.name == 'nt':
        import winreg
        key = rf'SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{filename}'
        for hive in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
            for view in (winreg.KEY_WOW64_64KEY,winreg.KEY_WOW64_32KEY):
                try:
                    with winreg.OpenKey(hive,key,0,winreg.KEY_READ|view) as reg:
                        path = Path(os.path.expandvars(winreg.QueryValueEx(reg,None)[0].strip('"')))
                    if path.is_absolute() and path.name.casefold()==filename.casefold() and path.is_file():
                        return path
                except OSError:
                    continue
    raise ValueError(f'Ta opcja wymaga zainstalowanego programu {name} dla Windows.')


def open_copy(editor):
    exe = executable()
    editor.flush()
    ext = '.xlsm' if editor.book.macro else '.xlsx'
    title = ''.join(c if c not in '<>:"/\\|?*' else '_' for c in editor.draft.title)
    chosen,_ = QFileDialog.getSaveFileName(editor,'Zapisz kopię do edycji w Microsoft Excel',title+ext,'Excel (*'+ext+')')
    if not chosen:
        return
    path = Path(chosen).resolve()
    if path.suffix.lower()!=ext:
        raise ValueError('Zapisz plik z rozszerzeniem '+ext+'.')
    editor.book.export(path)
    digest = sha256(path.read_bytes()).digest()
    subprocess.Popen([str(exe),str(path)])
    editor.excel_files[editor.draft.id] = (path,editor.draft.revision,digest)
    editor.status.setText('Po zapisaniu w Excelu wybierz Plik → Wczytaj zmiany z Excela.')


def read_back(editor):
    editor.flush()
    session = editor.excel_files.get(editor.draft.id)
    if session is None:
        return editor.open_file()
    path,revision,digest = session
    if path.stat().st_size>LIMIT:
        raise ValueError('Limit importu wynosi 64 MB.')
    data = path.read_bytes()
    updated = sha256(data).digest()
    if updated==digest:
        editor.status.setText('Brak zapisanych zmian w pliku z Excela.')
        return
    if editor.draft.revision!=revision:
        draft = Draft.create(editor.store,editor.project,path.stem+' · z Excela',data)
        editor.switch(draft)
        notice = 'Obie wersje zachowane. Otwarta jest kopia z Excela.'
    else:
        editor.book.replace_package(data)
        editor.rebuild(editor.draft)
        editor.flush()
        notice = 'Wczytano zmiany z Excela.'
    editor.excel_files[editor.draft.id] = (path,editor.draft.revision,updated)
    editor.status.setText(notice)


def working_file(e):
    db=e.store.db
    db.execute("""CREATE TABLE IF NOT EXISTS sheet_working_files(
        project INTEGER,draft INTEGER,filename TEXT NOT NULL,revision INTEGER NOT NULL,
        digest TEXT NOT NULL,PRIMARY KEY(project,draft))""")
    return db.execute('SELECT * FROM sheet_working_files WHERE project=? AND draft=?',
                      (e.project,e.draft.id)).fetchone()

def attach(e,draft,path,data):
    with e.store.db:
        e.store.db.execute('INSERT OR REPLACE INTO sheet_working_files VALUES(?,?,?,?,?)',
                           (e.project,draft.id,path.name,draft.revision,sha256(data).hexdigest()))

def sync_project(e):
    from wallfice.editors.files import read_file
    from wallfice.sheets.book import Book
    row=working_file(e)
    if row is None:return
    path=e.store.home/'excel'/Path(row['filename']).name
    if not path.is_file():return
    stat=path.stat()
    stamp=(path,stat.st_mtime_ns,stat.st_size)
    if getattr(e,'excel_stamp',None)==stamp:return
    data=read_file(path)
    if sha256(data).hexdigest()==row['digest']:
        e.excel_stamp=stamp
        return
    Book(data)
    e.flush()
    if row['draft']==e.draft.id and row['revision']==e.draft.revision:
        _,name,addr=e.current()
        e.book.replace_package(data)
        e.draft.save()
        e.rebuild(e.draft)
        if name in e.book.sheets and e.book.sheets[name].visible:e.focus_cell(name,addr)
        draft=e.draft
        notice='Wczytano zapis z programu Microsoft Excel.'
    else:
        draft=Draft.create(e.store,e.project,e.draft.title+' · z Excela',data)
        notice='Zachowano obie wersje. Wersję z Excela otworzysz w Moje arkusze.'
    with e.store.db:
        e.store.db.execute('DELETE FROM sheet_working_files WHERE project=? AND draft=?',(e.project,row['draft']))
        attach(e,draft,path,data)
    e.excel_stamp=stamp
    e.status.setText(notice)

def edit_project(e):
    from uuid import uuid4
    from wallfice.editors.files import read_file
    exe=executable()
    e.finish_cell();e.flush()
    sync_project(e)
    folder=e.store.home/'excel'
    folder.mkdir(exist_ok=True)
    row=working_file(e)
    path=folder/Path(row['filename']).name if row else None
    if path and path.is_file() and e.draft.revision!=row['revision']:
        data=read_file(path)
        earlier=Draft.create(e.store,e.project,e.draft.title+' · wcześniejsza kopia Excela',data)
        with e.store.db:
            e.store.db.execute('DELETE FROM sheet_working_files WHERE project=? AND draft=?',(e.project,row['draft']))
            attach(e,earlier,path,data)
        path=None
    if not path or not path.is_file():
        path=folder/('Skoroszyt-'+uuid4().hex[:12]+('.xlsm' if e.book.macro else '.xlsx'))
        e.book.export(path,view_state=(e.current()[1],{e.current()[1]:(e.current()[2],e.current()[0].showGrid())}))
        attach(e,e.draft,path,read_file(path))
    subprocess.Popen([str(exe),str(path)])
    e.status.setText('Po zapisaniu w Microsoft Excel zmiany pojawią się w projekcie.')
