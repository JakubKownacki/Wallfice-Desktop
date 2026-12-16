"""Explicit local creation intents. No model-selected destinations or file paths."""
import re
from ...office.intent import clean


def route(text):
    q = clean(text).strip()
    if not re.match(r'^(?:prosze[ ,]+)?(?:napisz|stworz|utworz|zrob|przygotuj|wygeneruj)\b', q):
        return None
    if not re.search(r'\b(?:ksiazke|powiesc|kosztorys)\b', q):
        return None
    if re.search(r'\b(?:nie|bez|wyslij|wysylaj|udostepnij|usun|opublikuj|zapisz|nadpisz|potem|nastepnie|anuluj)\b', q):
        return 'clarify'
    if len(re.findall(r'\b(?:napisz|stworz|utworz|zrob|przygotuj|wygeneruj)\b', q)) > 1:
        return 'clarify'
    doc = re.search(r'\b(?:docx|wordzie|word|edytorze (?:dokumentow|tekstu)|dokumencie)\b', q)
    pdf = re.search(r'\bpdf\b', q)
    if re.search(r'\bkosztorys\b', q):
        if doc or pdf or re.search(r'\b(?:ksiazke|powiesc)\b', q):
            return 'clarify'
        return 'xlsx'
    if (doc and pdf) or re.search(r'\b(?:xlsx|pptx|arkuszu|prezentacji|excelu)\b', q):
        return 'clarify'
    return 'docx' if doc else 'pdf' if pdf else 'writer'


def create(start, text, target):
    from ..dom_widgets import confirm, notice
    w = start.h.w
    if target == 'clarify':
        return notice(start, 'Podaj jedno zadanie i jeden format, np. „Napisz książkę o morzu w DOCX”. Niczego nie utworzono.')
    if target == 'xlsx':
        from ..sheet_editor import show
        if confirm(start, 'Utworzyć kosztorys z dostępnych ofert bieżącego projektu? Brakujące dane uzupełnisz w arkuszu.'):
            start.h.change(False, False)
            show(w.office, text)
        return
    from .. import comparison
    from ..writer import Writer
    if not comparison.model_path(start.store.home).is_file():
        comparison.settings(w)
        if not comparison.model_path(start.store.home).is_file():
            return
    dest = {'writer':'Pracownia książek', 'docx':'Dokument DOCX', 'pdf':'PDF'}[target]
    if not confirm(start, f'Napisać nowy rękopis lokalnym modelem?\n{text}\n\nWynik: {dest}. Pisanie może potrwać.'):
        return
    editor = start.open_window('writer', lambda: Writer(start))
    if editor.busy or getattr(w, 'ai_worker', None):
        return notice(start, 'Poczekaj na zakończenie trwającej pracy modelu.')
    editor.new_book(text)
    editor.ai('all', target)
