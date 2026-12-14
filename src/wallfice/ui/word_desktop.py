"""Exchange a DOCX working copy with an installed desktop Word."""
from hashlib import sha256
from pathlib import Path
import subprocess
from PySide6.QtWidgets import QFileDialog
from wallfice.editors import word
from wallfice.editors.files import DocumentDraft,read_file,write_file
from .excel_desktop import office_executable


def open_copy(e):
    exe=office_executable('WINWORD.EXE','Microsoft Word')
    e.commit()
    title=''.join(c if c not in '<>:"/\\|?*' else '_' for c in e.draft.title)
    name,_=QFileDialog.getSaveFileName(e,'Zapisz kopię do pracy w Wordzie',title+'.docx','Word (*.docx)')
    if not name:return
    path=Path(name).resolve()
    if path.suffix.lower()!='.docx': raise ValueError('Wybierz rozszerzenie .docx.')
    write_file(path,e.draft.data)
    subprocess.Popen([str(exe),str(path)])
    e.word_sessions[e.draft.id]=(path,e.draft.revision,sha256(e.draft.data).digest())
    e.status.setText('Po zapisaniu w Wordzie wybierz Plik → Wczytaj zmiany z Worda.')


def import_copy(e):
    e.commit()
    item=e.word_sessions.get(e.draft.id)
    if not item:return e.open_file()
    path,version,digest=item
    data=read_file(path)
    new_digest=sha256(data).digest()
    if new_digest==digest:
        e.status.setText('Brak nowych zmian zapisanych w pliku.')
        return
    word.load(data)
    if version!=e.draft.revision:
        e.draft=DocumentDraft(e.store,e.project,'docx',path.stem+' · z Worda',data)
    else:
        e.draft.change(data)
    e.word_sessions[e.draft.id]=(path,e.draft.revision,new_digest)
    e.refresh()


def session_row(e):
    with e.store.db:
        e.store.db.execute("""CREATE TABLE IF NOT EXISTS word_working_files(
            project INTEGER, draft INTEGER, filename TEXT NOT NULL, revision INTEGER NOT NULL,
            digest TEXT NOT NULL, PRIMARY KEY(project,draft))""")
    return e.store.db.execute("SELECT * FROM word_working_files WHERE project=? AND draft=?",
                              (e.project,e.draft.id)).fetchone()


def sync_project(e):
    """Import only an externally saved file. A concurrent local edit gets its own branch."""
    row = session_row(e)
    if row is None:
        return
    path = e.store.home / "word" / row["filename"]
    if not path.is_file():
        return
    stat = path.stat()
    stamp = (path,stat.st_mtime_ns,stat.st_size)
    if getattr(e,"word_stamp",None) == stamp:
        return
    data = read_file(path)
    digest = sha256(data).hexdigest()
    if digest == row["digest"]:
        e.word_stamp = stamp
        return
    word.load(data)
    e.commit()
    if row["revision"] == e.draft.revision:
        draft = e.draft
        draft.change(data)
    else:
        draft = DocumentDraft(e.store,e.project,"docx",e.draft.title+" · z Worda",data)
    with e.store.db:
        e.store.db.execute("UPDATE word_working_files SET draft=?, revision=?, digest=? WHERE project=? AND draft=?",
                           (draft.id,draft.revision,digest,e.project,row["draft"]))
    e.word_stamp = stamp
    if draft is e.draft:
        e.refresh(e.current_index)
        e.status.setText("Wczytano zapis z programu Microsoft Word.")
    else:
        e.status.setText("Zachowano obie wersje. Wersję z Worda znajdziesz w ostatnich dokumentach.")


def edit_project(e):
    from uuid import uuid4
    exe = office_executable("WINWORD.EXE","Microsoft Word")
    e.commit()
    sync_project(e)
    row = session_row(e)
    folder = e.store.home / "word"
    folder.mkdir(exist_ok=True)
    path = folder / row["filename"] if row else None
    if path is not None and path.is_file() and e.draft.revision != row["revision"]:
        # Keep the older external working file attached to its own project draft.
        data = read_file(path)
        word.load(data)
        with e.store.db:
            other = e.store.db.execute("INSERT INTO editor_files(project,kind,title,data) VALUES(?,?,?,?)",
                (e.project,"docx",e.draft.title+" · wcześniejsza kopia Word",data)).lastrowid
            e.store.db.execute("UPDATE word_working_files SET draft=?,revision=0 WHERE project=? AND draft=?",
                (other,e.project,e.draft.id))
        path = None
    if path is None or not path.is_file():
        path = folder / ("Dokument-" + uuid4().hex[:12] + ".docx")
        write_file(path,e.draft.data)
        with e.store.db:
            e.store.db.execute("INSERT OR REPLACE INTO word_working_files VALUES(?,?,?,?,?)",
                (e.project,e.draft.id,path.name,e.draft.revision,sha256(e.draft.data).hexdigest()))
    subprocess.Popen([str(exe),str(path)])
    e.status.setText("Edytuj dokument w Wordzie i naciśnij Ctrl+S. Wallfice wczyta zapis do projektu.")
