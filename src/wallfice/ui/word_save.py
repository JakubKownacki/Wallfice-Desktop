"""Explicit document disk saves. Project autosave has a separate destination."""
from hashlib import sha256
from pathlib import Path
from PySide6.QtWidgets import QFileDialog, QMessageBox
from wallfice.editors.files import read_file, write_file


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
    description = "Dokument DOCX (*.docx)" if editor.kind == "docx" else "Dokument PDF (*.pdf)"
    linked = target(editor)
    path = Path(linked["path"]) if linked else None
    initial = str(path or (Path.home() / (editor.draft.title + ext)))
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
            editor.status.setText("Anulowano zapis pliku. Szkic jest w projekcie.")
            return
        path = Path(name if name.lower().endswith(ext) else name+ext).absolute()
    try:
        # Atomic replacement also handles saving a previously deleted target.
        from wallfice.office.preservation import checked_write
        checked_write(editor,path,editor.draft.data,linked['digest'] if linked and path.resolve()==Path(linked['path']).resolve() else None)
    except (OSError,ValueError) as exc:
        editor.status.setText("Nie udało się zapisać pliku · "+path.name)
        QMessageBox.warning(editor,"Nie udało się zapisać "+editor.kind.upper(),
            f"{path}\n\n{exc}\n\nSprawdź, czy plik jest otwarty w innym programie, lub użyj „Zapisz jako”.")
        return
    remember(editor,path,editor.draft.data,rename=True)
    from .design.library import remember as track_file
    track_file(editor.store,editor.project,path)
    editor.setWindowTitle(path.stem+" · Wallfice "+("Dokumenty" if editor.kind=="docx" else "PDF"))
    if editor.kind == "docx":
        editor.document_name.setText(path.name+"  ·  Wallfice")
        editor.document_name.setToolTip(str(path))
    editor.status.setText("Zapisano plik · "+path.name)
    editor.status.setToolTip(str(path))
