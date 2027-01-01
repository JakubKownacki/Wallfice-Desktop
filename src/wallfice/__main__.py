"""Desktop entry point: python -m wallfice."""

import sys
from pathlib import Path

from wallfice import DISPLAY_NAME, __version__
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QMessageBox

from wallfice.office.backup import active_home
from wallfice.readers.files import read_file
from wallfice.storage.workspace import Workspace, default_home
from wallfice.ui.icons import icon
from wallfice.ui.window import Window


def open_workspace(home, *, include_examples=False):
    store = Workspace(home)
    if include_examples and not store.projects():
        pid = store.new_project("Zakupy")
        samples = Path(__file__).parent / "resources"
        for name in ("Oferta_A.pdf", "Oferta_B.pdf", "Oferta_C.pdf", "Korekta_A.eml"):
            store.ingest(pid, read_file(samples / name))
    return store


def unexpected_image_math(runtime):
    """Check installed and portable Windows copies after upgrades, not development venvs."""
    if not (runtime.parent / "components.json").is_file():
        return False
    pil = runtime / "Lib" / "site-packages" / "PIL"
    return any(path.name.casefold().startswith(("imagemath.", "_imagingmath."))
               for path in pil.rglob("*") if path.is_file())


def main():
    if sys.platform == "win32":
        from ctypes import windll

        windll.shell32.SetCurrentProcessExplicitAppUserModelID("Wallfice.Desktop")
        if unexpected_image_math(Path(sys.executable).parent):
            windll.user32.MessageBoxW(None,
                "W folderze programu wykryto pozostałości ImageMath. "
                "Zainstaluj Wallfice w nowym folderze lub rozpakuj czystą kopię programu. "
                "Twoje dokumenty pozostają bez zmian.", "Wallfice", 0x10)
            raise SystemExit(1)
    if sys.argv[1:]==["--rescue"]:
        from .ui import rescue
        return rescue.main()
    flags = sys.argv[1:]
    setup=flags[1] if len(flags)==2 and flags[0]=='--setup-ai' else None
    if setup is not None:flags=[]
    from .ui.file_choices import FLAGS
    action=flags[0] if flags and flags[0] in (*FLAGS,"--quick","--pdf2","--jpg500","--actions","--read","--code","--write","--fala","--portrait","--ask") else ""
    quick=bool(action)
    args = flags[1:] if quick else flags
    paths = [Path(s).absolute() for s in args if s] if quick else [Path(s).absolute() for s in args if Path(s).is_file()]
    app = QApplication([sys.argv[0]])
    app.setStyle("Fusion")
    app.setApplicationName("Wallfice")
    app.setApplicationVersion(__version__)
    app.setApplicationDisplayName(DISPLAY_NAME)
    app.setWindowIcon(icon("brand"))
    app.setFont(QFont("Segoe UI", 10))
    from .ui.design.icons import family
    family()  # Load bundled fallback fonts on the GUI thread before any export worker.
    try:
        from .ui.guard import startup
        from .ui import dom
        from .office import hub
        from .storage.profile_reset import register, configure_temporary_files
        if flags == ["--uninstall-data"]:
            # Neither the environment of the invoking shell nor project data
            # may redirect the installed uninstaller to an arbitrary folder.
            import os
            os.environ.pop("WALLFICE_HOME", None)
            from .ui.profile_reset import uninstall_prompt
            return uninstall_prompt(default_home())
        root=default_home()
        if flags==['--alarm-check']:
            from .ui.alarm_task import check
            return check(app,root)
        if (quick or len(paths)>1) and dom.handoff(root,paths,action):return 0
        session = register(root)
        new=not (active_home(root)/"workspace.sqlite").exists()
        if not startup(root):return 0
        configure_temporary_files(root)
        store = open_workspace(active_home(default_home()))
    except Exception as e:
        QMessageBox.critical(None, "Wallfice · uruchomienie", str(e))
        return 1
    pref = store.db.execute(
        "SELECT value FROM office_prefs WHERE name='project'"
    ).fetchone()
    ids = {r["id"] for r in store.projects()}
    if pref and pref[0].isdigit() and int(pref[0]) in ids:
        project = int(pref[0])
    else:
        project = next(
            (r["id"] for r in store.projects() if r["name"] != "Zakupy"), None
        ) or store.new_project("Moje dokumenty")
    w = Window(store, dashboard=True, project=project,tabbed=True)
    w.profile_session = session
    preferred=hub.get(store,0,"desktop_mode","home" if new else "office")
    if new:
        hub.put(store,0,"desktop_mode","home")
        hub.put(store,0,"role_pending","1")
    basic=not quick and len(paths)==1 and paths[0].suffix.lower() in dom.quick.DOCUMENTS
    home=dom.install(w, not (basic and not quick and preferred=="office"))
    dom.listen(home,root)
    w.show()
    from wallfice.ui.resume import start as start_desk
    start_desk(w,restore_previous=not paths)
    from PySide6.QtCore import QTimer
    if paths or action in ("--code","--read","--write","--fala","--portrait","--ask"):
        if basic and not quick and preferred=="office":QTimer.singleShot(100,lambda:w.office.simple.open_path(paths[0]))
        else:QTimer.singleShot(100,dom.guarded(home,lambda:home.editor(paths[0]) if basic and not quick else home.external(paths,action)))
    if setup is not None:
        from .ui.setup_ai import start
        QTimer.singleShot(230,dom.guarded(home,lambda:start(w,setup)))
    code = app.exec()
    store.db.close()
    session.unlock()
    if getattr(w, "remove_profile", None):
        from .ui.profile_reset import finish
        return finish(w.remove_profile)
    return code


if __name__ == "__main__":
    sys.exit(main())
