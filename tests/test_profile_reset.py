"""Always run against a disposable simulated Windows user profile."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from wallfice.storage import profile_reset as reset
from wallfice.storage.workspace import Workspace
from wallfice.office.backup import active_home


class Reset(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).absolute()
        env = patch.dict(os.environ, LOCALAPPDATA=str(self.base), WALLFICE_HOME="")
        env.start()
        self.addCleanup(env.stop)
        self.root = self.base / "Wallfice"
        db = Workspace(self.root)
        db.new_project("Projekt testowy")
        db.db.close()
        self.db = self.root / "workspace.sqlite"
        self.other = self.base / "Własne dokumenty"
        self.other.mkdir()
        (self.other / "raport.docx").write_bytes(b"keep")

    def test_reset_and_restart(self):
        for name in ("sources", "excel", "word", "wyniki", "models"):
            p = self.root / name
            p.mkdir(exist_ok=True)
            (p / "test").write_bytes(b"abc")
        for name in ("start.lock", "offline.flag", "daily.settings", "ai-cpu.txt", "local-ai.json"):
            (self.root / name).write_text("data")
        reset.remove_data(self.root)
        self.assertFalse(self.root.exists())
        self.assertEqual((self.other / "raport.docx").read_bytes(), b"keep")
        fresh = Workspace(self.root)
        self.addCleanup(fresh.db.close)
        self.assertFalse(fresh.projects())

    def test_restored_profiles(self):
        for name in ("f" * 32, "1" * 32):
            db = Workspace(self.root / "profiles" / name)
            db.db.close()
        (self.root / "active-profile.txt").write_text(name)
        self.assertNotEqual(active_home(self.root), self.root)
        reset.remove_data(self.root)
        self.assertFalse(self.root.exists())

    def test_unknown_files_survive(self):
        doc = self.root / "zachowaj.pdf"
        doc.write_bytes(b"test")
        reset.remove_data(self.root)
        self.assertEqual(doc.read_bytes(), b"test")
        self.assertFalse(self.db.exists())

    def test_two_instances(self):
        a = reset.register(self.root)
        b = reset.register(self.root)
        try:
            with self.assertRaises(RuntimeError):
                with reset.exclusive(self.root, a):
                    self.fail("other session was not detected")
            with self.assertRaises(RuntimeError):
                reset.remove_data(self.root)
            self.assertTrue(self.db.exists())
        finally:
            a.unlock()
            b.unlock()
        with reset.exclusive(self.root):
            with self.assertRaises(RuntimeError):
                reset.register(self.root)
        reset.remove_data(self.root)

    def test_arbitrary_target_refused(self):
        for path in (self.base, self.other, Path.home()):
            with self.assertRaises(ValueError):
                reset.remove_data(path)
        with patch.dict(os.environ, WALLFICE_HOME=str(self.other)):
            with self.assertRaises(ValueError):
                reset.remove_data(self.other)
        self.assertTrue(self.db.exists())

    def test_no_follow(self):
        link = self.root / "sources" / "link"
        try:
            link.symlink_to(self.other, target_is_directory=True)
        except OSError:
            self.skipTest("directory symlinks unavailable")
        with self.assertRaises(ValueError):
            reset.remove_data(self.root)
        self.assertTrue(self.db.exists())
        self.assertTrue((link / "raport.docx").exists())
        link.unlink()

    def test_uninstaller_cancel_aborts_program_removal(self):
        from wallfice.ui import profile_reset as ui
        with patch.object(ui, "confirm", return_value=False):
            self.assertNotEqual(ui.uninstall_prompt(self.root), 0)
        self.assertTrue(self.db.exists())

    def test_uninstaller_password_and_remove(self):
        from wallfice.ui import profile_reset as ui
        with patch.object(ui, "confirm", return_value=True):
            with patch.object(ui, "unlock", return_value=False):
                self.assertNotEqual(ui.uninstall_prompt(self.root), 0)
            self.assertTrue(self.db.exists())
            with patch.object(ui, "unlock", return_value=True):
                self.assertEqual(ui.uninstall_prompt(self.root), 0)
        self.assertFalse(self.db.exists())

    def test_busy_or_veto_never_marks_exit_for_deletion(self):
        from wallfice.ui import profile_reset as ui
        from types import SimpleNamespace
        w = SimpleNamespace(close=lambda:False)
        with patch.object(ui, "confirm", return_value=True):
            ui.request(w)
        self.assertFalse(hasattr(w, "remove_profile"))
        self.assertTrue(self.db.exists())


if __name__ == "__main__":
    unittest.main()


def test_production_uninstaller_cannot_delete_private_test_profile(tmp_path,monkeypatch):
    from wallfice.ui.profile_reset import uninstall_prompt
    from wallfice.storage.workspace import default_home
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    monkeypatch.delenv('WALLFICE_HOME', raising=False)
    stable = default_home()
    assert stable == tmp_path/'Wallfice'
    private = tmp_path/'Wallfice-Test-134'
    private.mkdir()
    target = private/'workspace.sqlite'
    target.write_bytes(b'other profile')
    assert uninstall_prompt(stable,silent=True) == 0
    stable.mkdir()
    (stable/'start-error.txt').write_text('startup failed')
    assert uninstall_prompt(stable,silent=True) == 0
    assert not stable.exists() and target.read_bytes() == b'other profile'


def test_uninstall_without_database_and_all_nested_projects(tmp_path, monkeypatch):
    from wallfice.ui.profile_reset import uninstall_prompt
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    monkeypatch.delenv('WALLFICE_HOME', raising=False)
    root = tmp_path/'Wallfice'
    for folder in (root,root/'profiles'/('c'*32)):
        for name in reset.FOLDERS:
            sub=folder/name/'projekt ą'
            sub.mkdir(parents=True)
            (sub/'próba.bin').write_bytes(b'local')
        (folder/'workspace.sqlite-wal').write_bytes(b'log')
    sibling=tmp_path/'moje CV.pdf'
    sibling.write_bytes(b'keep')
    assert uninstall_prompt(root,silent=True)==0
    assert not root.exists() and sibling.read_bytes()==b'keep'


def test_uninstall_rejects_protected_or_busy_profile(tmp_path, monkeypatch):
    from wallfice.ui.profile_reset import uninstall_prompt
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    monkeypatch.delenv('WALLFICE_HOME', raising=False)
    root=tmp_path/'Wallfice'
    session=reset.register(root)
    db=root/'workspace.sqlite'
    db.write_bytes(b'keep')
    try:
        assert uninstall_prompt(root,silent=True)!=0
    finally:
        session.unlock()
    (root/'start.required').touch()
    assert uninstall_prompt(root,silent=True)!=0
    assert db.read_bytes()==b'keep'
