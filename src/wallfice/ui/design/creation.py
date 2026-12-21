"""Explicit local creation intents. No model-selected destinations or file paths."""
import re
from ...office.intent import clean


def route(text):
    q = clean(text).strip()
    if not re.match(r'^(?:prosze[ ,]+)?(?:napisz|stworz|utworz|zrob|przygotuj|wygeneruj)\b', q):
        return None
    if not re.search(r'\b(?:ksiazke|powiesc|kryminal|opowiadanie|nowele|kosztorys|prezentacje|slajdy|strone|witryne|projekt|biznesplan|pakiet firmowy|pptx|html)\b', q):
        return None
    if re.search(r'\b(?:ksiazke|powiesc|kryminal|opowiadanie|nowele)\b',q):
        q = re.sub(r'\b(?:i )?zapisz (?:jako|w(?: formacie)?) (pdf|docx)\s*[.!]?$' ,r'\1',q)
        q = re.sub(r'\bbez (?=(?:watk|romans|przemoc|wulgaryzm|ilustrac|dialog|rozdzial))','',q)
    if re.search(r'\b(?:strone|witryne)\b',q):
        q = re.sub(r'\bbez (?=(?:formularz|map|animac|galeri|reklam))','',q)
    if re.search(r'\b(?:nie|bez|wyslij|wysylaj|udostepnij|usun|opublikuj|zapisz|nadpisz|potem|nastepnie|anuluj)\b', q):
        return 'clarify'
    if re.search(r"\b(?:projekt firmy|kompletny projekt|pakiet firmowy)\b",q) and not re.search(
            r"\b(?:ksiazke|poczta|mail|usun|opublikuj|przenies|kasuj|zainstaluj|wysylka)\b",q):
        return "pack"
    if len(re.findall(r'\b(?:napisz|stworz|utworz|zrob|przygotuj|wygeneruj)\b', q)) > 1:
        return 'clarify'
    doc = re.search(r'\b(?:docx|wordzie|word|edytorze (?:dokumentow|tekstu)|dokumencie)\b', q)
    pdf = re.search(r'\bpdf\b', q)
    pack = re.search(r'\b(?:prezentacje|slajdy|strone|witryne|projekt|biznesplan|pakiet firmowy|pptx|html)\b', q)
    if pack or (re.search(r'\bkosztorys\b', q) and (doc or pdf)):
        if re.search(r'\b(?:ksiazke|powiesc|kryminal|opowiadanie|nowele|mail|gmail|poczte|wyslania|opublikowac|przenies|kasuj)\b', q):
            return 'clarify'
        if re.search(r'\b(?:strone|witryne)\b', q) and re.search(r'\b(?:pdf|dokumencie|docx)\b', q) and not re.search(r'\b(?:www|internetowa|html|projekt|prezentacje|kosztorys)\b', q):
            return None
        return 'pack'
    if re.search(r'\bkosztorys\b', q):
        if doc or pdf or re.search(r'\b(?:ksiazke|powiesc|kryminal|opowiadanie|nowele)\b', q):
            return 'clarify'
        return 'xlsx'
    if (doc and pdf) or re.search(r'\b(?:xlsx|pptx|arkuszu|prezentacji|excelu)\b', q):
        return 'clarify'
    return 'docx' if doc else 'pdf' if pdf else 'writer'


def create(start, text, target):
    from ..dom_widgets import confirm, notice
    w = start.h.w
    if target == 'clarify':
        return notice(start, 'Doprecyzuj polecenie. Kilka plików połączysz przez „Utwórz projekt”. Dla książki wybierz jeden edytor. Niczego nie utworzono.')
    if target == 'pack':
        from .project import open_project
        return open_project(start, w, text)
    if target == 'xlsx':
        from ..sheet_editor import show
        from ...office.desk_commands import positions
        rows=positions(text)
        if rows:
            from ...office import project_pack as pack
            entries=pack.items(rows)
            basis='netto' if 'netto' in text.lower() else 'brutto'
            message='\n'.join(x.name+'   ·   '+x.factors+' = '+pack.cash(x.cost)+' zł' for x in entries[:12])
            if len(entries)>12:message+=f'\n… oraz {len(entries)-12} innych pozycji.'
            message+=f'\n\nRazem {pack.cash(sum(x.cost for x in entries))} zł {basis}.'
            if not re.search(r'\b(?:netto|brutto)\b',text,re.I):message+='\nPrzyjąłem ceny brutto. Aby użyć netto, dodaj „netto” do polecenia.'
            message+='\nUtworzyć edytowalny arkusz?'
        else:
            message='Utworzyć kosztorys z dostępnych ofert bieżącego projektu? Brakujące dane uzupełnisz w arkuszu. Możesz też wpisać np. „20 m² paneli po 40 zł i 5 l farby po 30 zł”.'
        if confirm(start,message):
            start.h.change(False, False)
            show(w.office, text)
        return
    from .. import comparison
    from ..writer import Writer
    if not comparison.model_path(start.store.home).is_file():
        comparison.settings(w)
        if not comparison.model_path(start.store.home).is_file():
            return
    from .manuscript import ask
    choice = ask(start, text, target)
    if not choice:
        return
    text, count, goal, target, preview = choice
    editor = start.open_window('writer', lambda: Writer(start))
    if editor.busy or getattr(w, 'ai_worker', None):
        return notice(start, 'Poczekaj na zakończenie trwającej pracy modelu.')
    editor.new_book(text, count, goal, target)
    editor.ai('plan' if preview else 'all', target)
