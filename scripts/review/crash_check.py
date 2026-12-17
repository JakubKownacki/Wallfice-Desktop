"""Simulate an application failure after the normal editor autosave timeout."""
from pathlib import Path
import tempfile
import subprocess
import sys
import os

SENTENCE = 'Próba niezamkniętego edytora. Zażółć gęślą jaźń.'


def main(root, create):
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    from wallfice.editors import word
    from wallfice.editors.files import DocumentDraft
    from wallfice.storage.workspace import Workspace
    from wallfice.ui.document_editor import WordEditor
    app = QApplication([])
    store = Workspace(root/'profile')
    if create:
        project = store.new_project('Próba')
        editor = WordEditor(None, store, project, 'docx', word.blank(), 'Praca')
        editor.show()
        QTest.qWait(250)
        editor.edit.append(SENTENCE)
        QTest.qWait(1800)
        (root/'ids').write_text(f'{project} {editor.draft.id}', encoding='ascii')
        os._exit(79)
    project, ident = map(int,(root/'ids').read_text('ascii').split())
    draft = DocumentDraft.open(store,project,'docx',ident)
    editor = WordEditor(None,store,project,'docx',None,'Praca',draft=draft)
    editor.show()
    QTest.qWait(150)
    assert SENTENCE in editor.edit.toPlainText()
    assert store.db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
    editor.close()
    store.db.close()
    print('OK  Reopened autosaved DOCX after abrupt exit, text and SQLite integrity checked')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    if len(sys.argv)==3:
        main(Path(sys.argv[1]), sys.argv[2]=='create')
    else:
        with tempfile.TemporaryDirectory() as root:
            env = dict(os.environ, WALLFICE_HOME=root, QT_QPA_PLATFORM='offscreen')
            cmd = [sys.executable,'-B',__file__,root]
            status = subprocess.run(cmd+['create'], env=env, timeout=100)
            assert status.returncode==79
            subprocess.run(cmd+['reopen'], env=env, check=True, timeout=100)
