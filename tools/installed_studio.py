"""Check installed Windows package integrity, Studio WWW generation and ZIP export."""
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from PySide6.QtWidgets import QApplication, QWidget
from wallfice.storage.workspace import Workspace
from wallfice.office import hub, sites_local
from wallfice.ui.site_studio import Studio

root = Path(sys.argv[1]).resolve()
files = json.loads(Path(sys.argv[2]).read_text('utf-8'))
assert len(files) == 2842
for name, digest in files.items():
    with (root/name).open('rb') as f:
        assert hashlib.file_digest(f, 'sha256').hexdigest() == digest, name
print('Verified all 2842 files in Windows installation')
app = QApplication([])
with TemporaryDirectory() as work:
    owner = QWidget()
    store = owner.store = Workspace(Path(work)/'profile')
    owner.project = store.new_project('Studio WWW')
    hub.init(store.db)
    s = SimpleNamespace(store=store,h=SimpleNamespace(w=owner),windows={})
    w = s.windows['code'] = Studio(s)
    w.resize(1430,920)
    w.show()
    app.processEvents()
    w.prompt.setText('Stwórz sklep z piernikami w ciepłym, ciasteczkowym stylu.')
    w.ai()
    app.processEvents()
    assert len(w.designer.canvas.images) >= 4
    assert not any(img.isNull() for img in w.designer.canvas.images)
    assert not w.grab().isNull()
    w.designer.mobile()
    app.processEvents()
    assert w.designer.canvas.width() <= 375
    with zipfile.ZipFile(io.BytesIO(sites_local.archive(w.files()))) as z:
        page = z.read('index.html').decode('utf-8')
        assert 'Koszyk' in page and 'Piernik' in page and 'data:image/' in page
        assert z.read('app.js') and z.read('style.css') and not z.testzip()
    w.hide()
    store.db.close()
print('Studio WWW: preview, phone, cart markup and ZIP export OK')
