"""Bind an explicit disk destination to one project workbook draft."""
from pathlib import Path
from hashlib import sha256
from PySide6.QtWidgets import QFileDialog,QMessageBox
from wallfice.editors.files import read_file

def target(draft):
    db=draft.db
    db.execute("""CREATE TABLE IF NOT EXISTS sheet_disk_targets(
        project INTEGER,draft INTEGER,path TEXT NOT NULL,digest TEXT NOT NULL,PRIMARY KEY(project,draft))""")
    return db.execute('SELECT path,digest FROM sheet_disk_targets WHERE project=? AND draft=?',
                      (draft.project,draft.id)).fetchone()

def bind(draft,path,digest,rename=False):
    target(draft)
    with draft.db:
        draft.db.execute('INSERT OR REPLACE INTO sheet_disk_targets VALUES(?,?,?,?)',
                         (draft.project,draft.id,str(path.absolute()),digest))
        if rename:
            draft.db.execute('UPDATE sheet_drafts SET title=? WHERE project=? AND id=?',
                             (path.stem,draft.project,draft.id))
            draft.title=path.stem

def save(e,choose=False):
    # A shortcut may be pressed while a cell's delegate still owns the edit.
    e.finish_cell()
    e.flush()
    link=target(e.draft)
    suffix='.xlsm' if e.book.macro else '.xlsx'
    name=''.join(c if c not in '<>:"/\\|?*' else '_' for c in e.draft.title)
    path=Path(link['path']) if link else Path.home()/(name+suffix)
    if link and path.suffix.casefold()!=suffix:
        # Never put a macro-enabled package under an XLSX extension or silently
        # convert a user-supplied XLSM into an XLSX under the original name.
        choose=True
        path=path.with_suffix(suffix)
    if link and not choose and path.exists() and sha256(read_file(path)).hexdigest()!=link['digest']:
        QMessageBox.information(e,'Zmieniony plik','Plik na dysku został zmieniony. Wybierz nazwę swojej wersji.')
        choose=True
        path=path.with_name(path.stem+' – kopia'+suffix)
    if choose or not link:
        name,_=QFileDialog.getSaveFileName(e,'Zapisz skoroszyt jako',str(path),'Skoroszyt (*'+suffix+')')
        if not name:
            e.status.setText('Anulowano zapis pliku. Szkic jest w projekcie.')
            return False
        path=Path(name if name.lower().endswith(suffix) else name+suffix)
    positions={}
    for i in range(e.tabs.count()):
        grid=e.tabs.widget(i)
        idx=grid.currentIndex()
        from .sheet_editor import address
        positions[grid.model().name]=(address(idx.row(),idx.column()),grid.showGrid())
    from tempfile import TemporaryDirectory
    from wallfice.office.preservation import checked_write
    import os
    with TemporaryDirectory(dir=path.parent) as temp:
        result=Path(temp)/('Nowy'+suffix)
        e.book.export(result,view_state=(e.current()[1],positions))
        checked_write(e,path,result.read_bytes(),link['digest'] if link and path.resolve()==Path(link['path']).resolve() else None)
    bind(e.draft,path,sha256(path.read_bytes()).hexdigest(),True)
    from .design.library import remember as track_file
    track_file(e.store,e.project,path)
    e.title.setText(path.name)
    e.setWindowTitle('Arkusz · '+path.name)
    e.status.setText('Zapisano plik · '+str(path))
    return True
