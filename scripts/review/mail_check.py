"""Pair a temporary local project with the Gmail DOM fixture. No account required."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from wallfice.storage.workspace import Workspace
from wallfice.office import bridge

with TemporaryDirectory() as h:
    store=Workspace(h)
    p=store.new_project('Próba')
    for f in sorted(Path('examples/Sprawa-LT-4').iterdir()):
        store.import_path(p,f)
    service=bridge.Service(h)
    try:
        temporary=bridge.pair(store,p)
        subprocess.run(['node','tests/gmail_extension.cjs'],check=True,timeout=90,
                        env=dict(os.environ,WALLFICE_TEST_TOKEN=temporary))
        assert store.db.execute('SELECT count(*) FROM follow_goals WHERE project=?',(p,)).fetchone()[0]==1
    finally:
        bridge.unpair(store,p)
        service.close()
        store.db.close()
