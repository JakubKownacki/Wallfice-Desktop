"""Non-destructive next steps for the current attachment selection."""
from ..office.intent import clean
from ..office.launch_kit import IMAGES
from .dom_widgets import guarded

def choices(paths):
    if not paths:return []
    names=clean(' '.join(p.stem for p in paths[:10]))
    types={p.suffix.lower() for p in paths}
    if types<=IMAGES|{'.pdf'}:
        if any(s in names for s in ('faktur','paragon','rachunek','invoice')):return [('bill','Odczytaj kwoty'),('ocr','Odczytaj tekst')]
        if types<=IMAGES:
            if 'skan' in names or 'scan' in names:return [('ocr','Odczytaj tekst'),('pdf','Zapisz PDF')]
            return [('kit','Zrób plakat'),('webp','Zmniejsz zdjęcia')]
        if len(paths)>1:return [('merge','Połącz PDF'),('compare','Porównaj') if len(paths)==2 else ('zip','Spakuj')]
        return [('open','Czytaj PDF'),('law','Sprawdź umowę') if 'umow' in names else ('pages','Wybierz strony')]
    if types<={'.mp4','.avi','.mov','.webm','.mkv','.m4v'}:return [('timeline','Zmontuj film'),('captions','Dodaj napisy')]
    if types<={'.mp3','.wav','.m4a','.ogg','.flac'}:return [('fala','Odtwórz'),('captions','Utwórz napisy')]
    if types<={'.txt','.docx','.md','.epub'}:return [('reader','Czytaj'),('quiz','Utwórz fiszki')]
    if types=={'.xlsx'}:return [('open','Otwórz arkusz'),('check','Sprawdź plik')]
    return []

def refresh(start):
    options=choices(start.paths)
    for i,b in enumerate(start.h.choices):
        b.setVisible(i<len(options))
        if i<len(options):
            key,title=options[i];b.setText(title)
            b.setToolTip('Propozycja na podstawie nazwy i rodzaju pliku. Zawsze możesz wpisać własne polecenie.')
            b.clicked.disconnect()
            b.clicked.connect(guarded(b,lambda k=key:start.run(k,start.h.search.text() if k=='kit' else '')))
