"""One explicit, cancel-by-default confirmation for Settings and the uninstaller."""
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
    box.setText("Usunąć także dane Wallfice?" if uninstall else "Usunąć dane Wallfice z tego komputera?")
    box.setInformativeText(
        "Znikną wszystkie lokalne projekty, szkice, kopie wczytanych plików, historia, "
        "ustawienia, zapisane hasła i modele AI pobrane do profilu.\n\n"
        "Folder danych\n" + str(root) + "\n\n"
        "Pliki i kopie zapasowe poza tym folderem zostaną na dysku. "
        + ("" if uninstall else "Program się zamknie. ") + "Tej operacji nie można cofnąć.")
    safe = box.addButton("Zachowaj dane" if uninstall else "Anuluj", QMessageBox.RejectRole)
    erase = box.addButton("Usuń dane", QMessageBox.DestructiveRole)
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


def uninstall_prompt(root):
    if not ((root / "workspace.sqlite").is_file() or (root / "active-profile.txt").is_file()):
        return 0
    if not confirm(None, root, True):
        return 0
    if not unlock(root):
        return 1
    return finish(root, True)
