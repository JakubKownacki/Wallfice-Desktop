"""Atomic exports and recoverable, project-scoped document drafts."""
from pathlib import Path
import os
import hashlib
from tempfile import NamedTemporaryFile

LIMIT = 64 * 1024 * 1024
SCHEMA = """CREATE TABLE IF NOT EXISTS editor_files(
    id INTEGER PRIMARY KEY,project INTEGER NOT NULL,kind TEXT NOT NULL,title TEXT NOT NULL,
    data BLOB NOT NULL,revision INTEGER NOT NULL DEFAULT 0);
    CREATE INDEX IF NOT EXISTS editor_project ON editor_files(project,kind,id);
    CREATE TABLE IF NOT EXISTS sheet_connections(draft INTEGER,sheet TEXT,path TEXT,PRIMARY KEY(draft,sheet));
    CREATE TABLE IF NOT EXISTS sheet_macros(project INTEGER,name TEXT,steps TEXT,PRIMARY KEY(project,name));"""


def read_file(path):
    path = Path(path)
    if path.stat().st_size > LIMIT:
        raise ValueError("Limit edytora wynosi 64 MB.")
    return path.read_bytes()


def write_file(path, data):
    path = Path(path)
    with NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
        temp = Path(tmp.name)
        try:
            if tmp.write(data)!=len(data):raise OSError("Niepełny zapis. Sprawdź miejsce na dysku.")
            tmp.flush()
            os.fsync(tmp.fileno())
        except BaseException:
            tmp.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        with temp.open("rb") as stream:
            if hashlib.file_digest(stream,"sha256").digest()!=hashlib.sha256(data).digest():
                raise OSError("Kopia różni się od przygotowanego pliku. Zapis przerwany.")
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)


class DocumentDraft:
    def __init__(self,store,project,kind,title,data,ident=None,revision=0):
        self.db,self.project,self.kind = store.db,project,kind
        self.title,self.data,self.id,self.revision = title,data,ident,revision
        self.undo_stack,self.redo_stack = [],[]
        if ident is None:
            with self.db:
                self.id=self.db.execute("INSERT INTO editor_files(project,kind,title,data) VALUES(?,?,?,?)",
                                         (project,kind,title,data)).lastrowid

    @classmethod
    def open(cls,store,p,kind,ident):
        r=store.db.execute("SELECT * FROM editor_files WHERE project=? AND kind=? AND id=?",(p,kind,ident)).fetchone()
        if not r: raise ValueError("Brak dokumentu w projekcie.")
        return cls(store,p,kind,r["title"],r["data"],r["id"],r["revision"])

    def _save(self,data):
        if len(data)>LIMIT: raise ValueError("Limit dokumentu wynosi 64 MB.")
        with self.db:
            row=self.db.execute("UPDATE editor_files SET data=?,revision=revision+1 WHERE id=? AND project=? AND revision=?",
                                (data,self.id,self.project,self.revision))
            if row.rowcount:
                from wallfice.office.versions import remember
                remember(self.db,self.project,self.kind,self.id,self.revision,self.data)
                self.revision+=1
            else:
                self.title+=" · kopia zmian"
                self.id=self.db.execute("INSERT INTO editor_files(project,kind,title,data) VALUES(?,?,?,?)",
                                        (self.project,self.kind,self.title,data)).lastrowid
                self.revision=0
        self.data=data

    def change(self,data):
        if data==self.data: return
        before=self.data
        self._save(data)
        self.undo_stack.append(before)
        self.redo_stack.clear()
        while len(self.undo_stack)>1 and (len(self.undo_stack)>18 or sum(map(len,self.undo_stack))>96*1024*1024):
            self.undo_stack.pop(0)

    def history(self,redo=False):
        a,b=(self.redo_stack,self.undo_stack) if redo else (self.undo_stack,self.redo_stack)
        if a:
            before=self.data
            self._save(a[-1])
            a.pop()
            b.append(before)
