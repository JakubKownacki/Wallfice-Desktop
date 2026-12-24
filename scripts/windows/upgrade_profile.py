"""Cross-version smoke test on a synthetic profile in the runner's temp folder."""
import hashlib
import os
import sys
from contextlib import closing
from email.message import EmailMessage
from pathlib import Path

from wallfice.office import backup
from wallfice.storage.workspace import Workspace

step, = sys.argv[1:]
home = Path(os.environ["WALLFICE_HOME"])
if not home.resolve().is_relative_to(Path(os.environ["RUNNER_TEMP"]).resolve()):
    raise ValueError("Isolated profile required")
root = home / "profil"
archive = home / "backup.zip"
source = home / "Pismo źródłowe.eml"
draft = "Zachowaj tę ręczną poprawkę."
name = "Próba Łódź"
if step == "create":
    home.mkdir(parents=True, exist_ok=True)
    message = EmailMessage()
    message["Subject"] = name
    message["From"] = "biuro@example.test"
    message.set_content("Próba wersji ze źródłem.")
    source.write_bytes(message.as_bytes())
    store = Workspace(root)
    with closing(store.db) as db:
        project = store.new_project(name)
        store.import_path(project, source)
        with db:
            db.execute("INSERT INTO local_drafts VALUES(?,?,?,?)", (project, "demo", "1", draft))
        backup.create(store, archive)
elif step == "verify":
    from wallfice.office import mail_retention
    assert callable(mail_retention.inspect)
elif step == "restore":
    root = backup.restore(home / "Oddzielne", archive)
else:
    raise ValueError(step)

store = Workspace(root)
with closing(store.db) as db:
    assert db.execute("pragma integrity_check").fetchone()[0] == "ok"
    row = db.execute("SELECT p.name,d.draft FROM projects p JOIN local_drafts d ON p.id=d.project WHERE d.slot='demo'").fetchone()
    assert tuple(row) == (name, draft)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    assert db.execute("SELECT hash FROM sources").fetchone()[0] == digest
    assert (store.files / (digest + ".eml")).read_bytes() == source.read_bytes()
print("OK", step, "profile, draft, source and SQLite integrity")
