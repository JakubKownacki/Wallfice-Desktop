"""Generate in the worker, save only after successful completion."""
from pathlib import Path
from PySide6.QtCore import QStandardPaths
from ..office import director
from . import comparison,dom_tools
from .dom_widgets import guarded,reveal,notice

def run(start,text,keys):
    h=start.h
    project=h.w.project
    paths=tuple(start.paths)
    def job(engine,cancel,msg):
        return director.make(engine,text,paths,cancel,msg)
    def save(result):
        if project!=h.w.project or paths!=tuple(start.paths):
            return notice(start,'Zmieniono projekt lub pliki. Ponów polecenie.')
        title,files=result
        folder=QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
        if not folder:raise ValueError('Nie znaleziono folderu Dokumenty.')
        root=Path(folder)/'Wallfice'
        root.mkdir(exist_ok=True,parents=True)
        target=director.save(root,title,files)
        if start.input.text().strip()==text:start.input.clear()
        h.w.notify(f'Gotowe · {len(files)} plików · {target}. Sprawdź treści przed użyciem.')
        reveal(target)
    done=lambda result:guarded(start,lambda:save(result))()
    if not paths and keys & {'photos','merge'}:return notice(start,'Dodaj pliki z menu obok wyszukiwarki.')
    if ('pptx' in keys and director.slide_notes.literal(text)) or keys & {'photos','merge'} or ('xlsx' in keys and 'pptx' not in keys and director.is_estimate(text)):
        return comparison.run_job(h.w,h,'Wallfice',lambda c,p:job(None,c,p),done)
    return dom_tools.ai(h,'Jedno polecenie · lokalne AI',job,done)

def examples(start):
    from PySide6.QtWidgets import QDialog,QVBoxLayout,QPlainTextEdit,QDialogButtonBox
    from .dom_widgets import label,combo
    items={
        'Własne notatki bez modelu':'AI: Prezentacja o literaturze, styl literacki. Materiał: Punkt widzenia: Kto opowiada tę historię? Czy ufasz tej osobie?; Zmiana perspektywy: Wybierz innego bohatera. Jak on zapamięta to samo wydarzenie?',
        'Prezentacja na własny temat':'AI: Stwórz prezentację o uprawie ziół na balkonie, 8 slajdów, ciemny zielony motyw, ilustracje i animacje.',
        'Kosmos ze źródłami':'AI: Stwórz prezentację o kosmosie, 15 slajdów, ciemny motyw, ilustracje, ciekawostki i animacje.',
        'Dokument, prezentacja i strona':'AI: Przygotuj raport DOCX, PDF, HTML i prezentację PPTX na 6 slajdów o oszczędzaniu wody w ogrodzie.',
        'Arkusz z listą zadań':'AI: Przygotuj arkusz XLSX z planem organizacji konkursu fotograficznego w szkole.',
        'CV do dalszej edycji':'AI: CV Błękitny profil, imię: Anna Maj; stanowisko: Grafik; kontakt: anna@example.org; w latach 2020–2023 projektowałam plakaty w studiu Forma. Znam program InDesign.',
        'Kosztorys z cenami':'AI: kosztorys netto 3 h pracy po 60 zł XLSX PDF',
        'Podsumowanie dodanych dokumentów':'AI: podsumuj załączone dokumenty w DOCX i PDF',
        'Łączenie zdjęć lub PDF':'AI: połącz w PDF',
        'Zdjęcia do wysłania':'AI: zmniejsz zdjęcia do JPG do 500 KB 1200x800',
    }
    dlg=QDialog(start)
    dlg.setWindowTitle('Wallfice   /   Jedno polecenie')
    dlg.resize(590,380)
    box=QVBoxLayout(dlg)
    box.setContentsMargins(24,22,24,22)
    box.setSpacing(12)
    box.addWidget(label('Co mam przygotować?','heading'))
    which=combo(list(items))
    box.addWidget(which)
    field=QPlainTextEdit(items[which.currentText()])
    box.addWidget(field)
    which.currentTextChanged.connect(lambda key:field.setPlainText(items[key]))
    box.addWidget(label(f'Dodane pliki · {len(start.paths)}    /    Zapis · Dokumenty / Wallfice','mini',True))
    box.addWidget(label('Zmień dane przykładowe. Generowanie treści wymaga modelu lokalnego. Gotowe pliki sprawdź przed użyciem.','mini',True))
    buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
    buttons.button(QDialogButtonBox.Ok).setText('Wstaw do wyszukiwarki')
    buttons.button(QDialogButtonBox.Cancel).setText('Anuluj')
    buttons.accepted.connect(dlg.accept)
    buttons.rejected.connect(dlg.reject)
    box.addWidget(buttons)
    if dlg.exec():
        value=' '.join(field.toPlainText().split())
        if len(value)>start.input.maxLength():notice(start,'Skróć polecenie do 2000 znaków.')
        else:
            start.input.setText(value)
            start.input.setFocus()
    dlg.deleteLater()
