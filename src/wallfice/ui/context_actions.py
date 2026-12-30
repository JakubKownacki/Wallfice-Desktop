"""Specific editor gestures and file actions, before generic document generation."""
from pathlib import Path
import re

from .tool_commands import norm


# The catalogue remains a single list of 119 tools. These actions enter a
# specific mode of an existing tool instead of opening a second copy.
GUIDED = {
    "kit": ("project_studio", "Materiały dla firmy", "Sprawdź dane i zapisz gotowe pliki na komputerze."),
    "code": ("code", "Studio WWW", "Otwórz projekt z podglądem. Zmiany możesz cofnąć."),
    "pdf_note": ("open", "Przypnij notatkę w PDF", "Kliknij miejsce na stronie i wpisz notatkę."),
    "pdf_highlight": ("open", "Zakreśl tekst w PDF", "Kliknij tekst lub przeciągnij po stronie. Esc wyłącza zakreślacz."),
    "detach_estimate": ("project_estimate", "Kosztorys w nowym oknie", "Przenieś otwartą kartę z bieżącego projektu. Edycja zostanie zachowana."),
    "project_backup": ("project_backup", "Kopia projektów", "Wybierz folder na kopię dokumentów i projektów."),
    "unzip": ("unzip", "Rozpakuj ZIP", "Wybierz jedno archiwum i sprawdź folder docelowy."),
}


from ..office.transfer import ACTIONS
for _code,(_tool,_title,_inputs,_output) in ACTIONS.items():
    GUIDED[_code]=(_tool,_title,'Lokalnie · '+(('zaznaczenie w otwartym arkuszu' if _code=='formula' else 'utwórz nowy projekt bez wysyłania danych') if not _inputs else _inputs+' → '+(_output or 'edytowalna strona')))

GUIDED['lesson']=('quiz','Pakiet do nauki','Wybierz jeden PDF, dokument, slajdy lub tekst. Wszystko zapiszę lokalnie w nowym folderze.')
def route(text, paths):
    from ..office.transfer import route as convert
    action=convert(text,paths)
    if action:return action
    from ..office.launch_kit import route as kit_route
    if kit_route(text,paths):return "kit"
    q = norm(re.sub(r"^ai:\s*", "", text.strip(), flags=re.I))
    if re.fullmatch(r"(?:zrob|utworz|zapisz|wykonaj|przygotuj) (?:mi )?(?:backup|kopie(?: zapasowa| bezpieczenstwa)?) (?:wszystkich |moich )?projektow", q):
        return "project_backup"
    if re.fullmatch(r"(?:otworz|przenies|pokaz|odlacz) (?:ten |aktualny |moj )?kosztorys (?:w (?:nowym|osobnym) oknie|do (?:nowego|osobnego) okna|jako (?:nowe|osobne) okno)", q):
        return "detach_estimate"
    if re.fullmatch(r"(?:rozpakuj|wypakuj|wyodrebnij)(?: mi)?(?: ten| to| te)?(?: archiwum| zalacznik| plik| pliki)?(?: z)?(?: zip)?", q):
        return "unzip"
    # Do not let a generic "PDF" match select the merge tool for an annotation.
    pdf = any(Path(p).suffix.lower() == ".pdf" for p in paths)
    if pdf or "pdf" in q.split():
        if re.fullmatch(r"(?:zakresl|podswietl|zaznacz)(?: (?:mi|tekst|fragment|w|na|zolto|kolorem|zoltym|tym|pliku|dokumencie|pdf|pdfie|ie|a|u)){0,12}", q):
            return "pdf_highlight"
        if re.fullmatch(r"(?:dodaj|przypnij|wstaw|zrob|napisz) (?:mi )?(?:notatke|komentarz|adnotacje)(?: (?:w|na|do|tym|tego|pliku|dokumencie|dokumentu|stronie|strony|pdf|pdfie|ie|a|u)){0,10}", q):
            return "pdf_note"


def one_file(start, ext):
    from PySide6.QtWidgets import QFileDialog
    if start.paths:
        if len(start.paths) != 1 or start.paths[0].suffix.lower() != ext:
            raise ValueError(f"Wybierz jeden plik {ext[1:].upper()}. Usuń pozostałe załączniki.")
        return start.paths[0]
    name = ext[1:].upper()
    value, _ = QFileDialog.getOpenFileName(start, "Wybierz plik " + name, "", f"{name} (*{ext})")
    if value:
        if Path(value).suffix.lower() != ext:
            raise ValueError("Wybierz plik " + name + ".")
        return Path(value)


def set_pdf_mode(editor, action):
    tabs = editor.ribbon.tabs
    if action == "pdf_sign":
        for i in range(tabs.count()):
            if tabs.tabText(i) == "Edycja i podpis":
                tabs.setCurrentIndex(i)
                editor.ribbon.stack.show()
                editor.status.setText("Ctrl + przeciągnięcie wskazuje miejsce. Wybierz Podpis → Odręczny lub Certyfikat PFX.")
                return
        raise ValueError("Nie znaleziono narzędzi podpisu.")
    for i in range(tabs.count()):
        if tabs.tabText(i) == "Notatki":
            tabs.setCurrentIndex(i)
            editor.ribbon.stack.show()
            break
    mode = editor.pin_mode if action == "pdf_note" else editor.highlighter
    mode.setChecked(True)
    mode.setFocus()


def annotate(start, action):
    from .document_editor import PdfEditor
    from .workpanes import hosts, editors
    from .word_save import target
    w = start.h.w
    if getattr(w, "tabbed", False):
        # Reuse the open draft, including edits that have not reached disk.
        if start.paths:
            path = one_file(start, ".pdf")
            for host in hosts(w):
                for editor in editors(host):
                    if not isinstance(editor, PdfEditor) or editor.project != w.project:
                        continue
                    linked = target(editor)
                    if linked and Path(linked[0]) == path.absolute():
                        _focus(start, editor)
                        return set_pdf_mode(editor, action)
        else:
            editor = w.views.space.active.currentWidget()
            if isinstance(editor, PdfEditor) and editor.project == w.project:
                _focus(start, editor)
                return set_pdf_mode(editor, action)
    path = one_file(start, ".pdf")
    if path:
        return start.h.editor(path, pdf_mode=action)


def _focus(start, editor):
    host = editor.tabhost
    if host.space.root is start.h.w.views:
        start.h.change(False, False)
    host.setCurrentWidget(editor)
    host.space.activate(host)
    if host.window().isMinimized():
        host.window().showNormal()
    host.window().raise_()
    host.window().activateWindow()
    host.space.focus_editor(editor)
    start.assign([])
    start.input.clear()


def detach_estimate(start):
    from PySide6.QtWidgets import QInputDialog
    from .workpanes import hosts, editors, move
    w = start.h.w
    if start.paths:
        raise ValueError("Odłączanie dotyczy otwartej karty. Najpierw otwórz plik w edytorze lub usuń załączniki.")
    if not getattr(w, "tabbed", False):
        raise ValueError("Otwórz kosztorys na karcie w głównym oknie.")
    options = [editor for host in hosts(w) for editor in editors(host)
               if editor.project == w.project and getattr(editor, "is_estimate", False)]
    if not options:
        raise ValueError("Otwórz kosztorys w bieżącym projekcie, a następnie wybierz ↗ na jego karcie.")
    selected = options[0]
    if len(options) > 1:
        labels = [f"{i}. {item.draft.title}" for i, item in enumerate(options, 1)]
        choice, ok = QInputDialog.getItem(start, "Nowe okno", "Który kosztorys otworzyć?", labels, 0, False)
        if not ok:
            return
        selected = options[labels.index(choice)]
    host = selected.tabhost
    if host.space.root is not w.views:
        _focus(start, selected)
    elif move(host, host.indexOf(selected), None):
        start.input.clear()
