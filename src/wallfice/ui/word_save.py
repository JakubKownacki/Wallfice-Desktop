"""Explicit document disk saves. Project autosave has a separate destination."""
from hashlib import sha256
from pathlib import Path
from PySide6.QtWidgets import QFileDialog, QMessageBox
from wallfice.editors.files import read_file
from .edit_actions import cancelled,saved,chosen_path


def target(editor):
    db = editor.store.db
    db.execute("""CREATE TABLE IF NOT EXISTS word_disk_targets(
        project INTEGER, draft INTEGER, path TEXT NOT NULL, digest TEXT NOT NULL,
        PRIMARY KEY(project,draft))""")
    return db.execute("SELECT path,digest FROM word_disk_targets WHERE project=? AND draft=?",
                      (editor.project,editor.draft.id)).fetchone()


def remember(editor,path,data,rename=False):
    target(editor)
    with editor.store.db:
        editor.store.db.execute("INSERT OR REPLACE INTO word_disk_targets VALUES(?,?,?,?)",
            (editor.project,editor.draft.id,str(path),sha256(data).hexdigest()))
        if rename:
            editor.store.db.execute("UPDATE editor_files SET title=? WHERE project=? AND id=?",
                (path.stem,editor.project,editor.draft.id))
            editor.draft.title=path.stem


def save(editor,choose=False):
    editor.commit()
    ext = "." + editor.kind
    description = {"docx":"Dokument DOCX (*.docx)", "pdf":"Dokument PDF (*.pdf)",
                   "pptx":"Prezentacja PowerPoint (*.pptx)"}[editor.kind]
    status=editor.note if editor.kind=="pptx" else editor.status
    linked = target(editor)
    path = Path(linked["path"]) if linked else None
    name="".join("_" if c in '<>:"/\\|?*' else c for c in editor.draft.title)
    initial = str(path or (Path.home() / (name + ext)))
    if path and not choose and path.exists():
        digest = sha256(read_file(path)).hexdigest()
        if digest != linked["digest"] and digest != sha256(editor.draft.data).hexdigest():
            QMessageBox.information(editor,"Plik został zmieniony",
                "Plik na dysku ma nowszą lub inną treść. Wybierz nazwę dla swojej wersji.")
            initial = str(path.with_name(path.stem+" – kopia"+ext))
            choose = True
    if path is None or choose:
        name,_ = QFileDialog.getSaveFileName(editor,"Zapisz dokument jako",initial,description)
        if not name:
            cancelled(editor)
            return False
        path=chosen_path(name,ext)
    try:
        # Atomic replacement also handles saving a previously deleted target.
        from wallfice.office.preservation import checked_write
        checked_write(editor,path,editor.draft.data,linked['digest'] if linked and path.resolve()==Path(linked['path']).resolve() else None)
    except (OSError,ValueError) as exc:
        status.setText("Nie udało się zapisać pliku · "+path.name)
        QMessageBox.warning(editor,"Nie udało się zapisać "+editor.kind.upper(),
            f"{path}\n\n{exc}\n\nSprawdź, czy plik jest otwarty w innym programie, lub użyj „Zapisz jako”.")
        return False
    remember(editor,path,editor.draft.data,rename=True)
    from .design.library import remember as track_file
    track_file(editor.store,editor.project,path)
    editor.setWindowTitle(path.stem+" · Wallfice "+{"docx":"Dokumenty","pdf":"PDF","pptx":"Prezentacje"}[editor.kind])
    if editor.kind=="pptx":
        editor.file=path
        editor.file_hash=sha256(editor.draft.data).digest()
    if editor.kind == "docx":
        editor.document_name.setText(path.name+"  ·  Wallfice")
        editor.document_name.setToolTip(str(path))
    saved(editor,path)
    return True

def close_note(editor):
    draft=getattr(editor,'draft',None)
    if not draft:return ''
    if hasattr(editor,'book'):
        return 'Arkusz pozostał w projekcie. Plik na dysku aktualizujesz przez Ctrl+S.'
    if getattr(editor,'kind',None) not in ('docx','pptx','pdf') or not hasattr(draft,'data'):return ''
    link=target(editor)
    if link and sha256(draft.data).hexdigest()==link['digest']:
        return 'Zamknięto · ostatni zapis pliku · '+str(link['path'])
    return 'Szkic pozostał w projekcie. Nie zapisano zmian do pliku na dysku. Wróć przez Projekty.'
