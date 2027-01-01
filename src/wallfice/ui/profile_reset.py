"""One explicit, cancel-by-default confirmation for Settings and the uninstaller."""
import os
import sys
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox
from wallfice.storage import profile_reset as profile
from wallfice.storage.workspace import default_home
from .guard import unlock


def confirm(parent, root, uninstall=False):
    box = QMessageBox(parent)
    box.setWindowTitle("Wallfice · Dane na komputerze")
    box.setIcon(QMessageBox.Warning)
    box.setTextFormat(Qt.PlainText)
    box.setText("Odinstalować Wallfice i usunąć dane tego konta?" if uninstall else "Usunąć dane Wallfice z tego komputera?")
    box.setInformativeText(
        "Znikną wszystkie lokalne projekty, szkice, kopie wczytanych plików, historia, "
        "ustawienia, zapisane hasła, pliki robocze, projekty filmowe i pobrane modele.\n\n"
        "Folder danych\n" + str(root) + "\n\n"
        "Pliki i kopie zapasowe poza tym folderem zostaną na dysku. "
        + ("" if uninstall else "Program się zamknie. ") + "Tej operacji nie można cofnąć.")
    safe = box.addButton("Anuluj", QMessageBox.RejectRole)
    erase = box.addButton("Odinstaluj i usuń dane" if uninstall else "Usuń dane", QMessageBox.DestructiveRole)
    box.setDefaultButton(safe)
    box.setEscapeButton(safe)
    box.exec()
    return box.clickedButton() is erase


def request(window):
    try:
        root = profile.validated_root(default_home())
        with profile.exclusive(root, getattr(window, 'profile_session', None)):
            pass
        if not confirm(window, root) or not unlock(root, window):
            return
        window.quitting = True
        if not window.close():  # Respect pending exports, unsaved work and cancellation.
            window.quitting = False
            return
        window.remove_profile = root
        QApplication.quit()
    except Exception as exc:
        QMessageBox.warning(window, "Nie można usunąć danych", str(exc))


def finish(root, uninstall=False):
    try:
        profile.remove_data(root)
    except Exception as exc:
        QMessageBox.critical(None, "Dane Wallfice",
            "Nie udało się zakończyć usuwania danych. Sprawdź folder i zamknij wszystkie "
            "okna Wallfice przed kolejną próbą.\n\n" + str(root) + "\n" + str(exc))
        return 1
    if sys.platform == "win32" and not uninstall:
        from .alarm_task import scheduled
        try:
            if scheduled(["/Query"]).returncode == 0 and scheduled(["/Delete", "/F"]).returncode:
                raise RuntimeError
        except Exception:
            QMessageBox.warning(None, "Usunięto dane Wallfice",
                "Sprawdź przypomnienia w Harmonogramie zadań Windows. "
                "Nie udało się potwierdzić wyłączenia zadania Wallfice-3.0.0-Calendar.")
    return 0


def uninstall_prompt(root, *, silent=False):
    """A cancelled prompt stops the uninstaller. Never skip a partial profile."""
    from wallfice.office.guard import has_lock
    if not os.path.lexists(root):
        return 0
    try:
        root = profile.validated_root(root)
        if silent:
            # A locked profile requires a real unlock, even during removal.
            if has_lock(root):
                return 1
            profile.remove_data(root)
            return 0
        if not confirm(None, root, True) or not unlock(root):
            return 1
        return finish(root, True)
    except (ValueError, RuntimeError, OSError) as exc:
        if not silent:
            QMessageBox.warning(None, "Przerwano odinstalowanie", str(exc))
        return 1


if __name__ == "__main__":
    # Invoked directly by the registered NSIS uninstaller. A file name or
    # shell association passed to Wallfice.exe cannot select silent removal.
    if sys.platform != "win32" or sys.argv[1:] != ["--silent-uninstall"]:
        raise SystemExit(2)
    os.environ.pop("WALLFICE_HOME", None)
    from PySide6.QtCore import QCoreApplication
    app = QCoreApplication([sys.argv[0]])
    raise SystemExit(uninstall_prompt(default_home(), silent=True))
