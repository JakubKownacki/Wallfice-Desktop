"""HiDPI pictograms for the Word ribbon. The packaged masks are from Lucide."""
from functools import lru_cache
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap, QColor

ROOT=Path(__file__).resolve().parents[1]/"resources"/"word-icons"

LABELS={
    "Zapisz":"Save","Cofnij":"Undo2","Ponów":"Redo2","Nowy":"FilePlus2","Z szablonu":"PanelsTopLeft",
    "Otwórz":"FolderOpen","Ostatnie":"History","Zapisz jako DOCX":"SaveAs","Eksportuj PDF":"FileOutput",
    "Drukuj":"Printer","Podgląd wydruku":"FileSearch","Edytuj w Microsoft Word":"ExternalLink","Kopia zewnętrzna":"Files",
    "Wklej":"ClipboardPaste","Kopiuj":"Copy","Wytnij":"Scissors","Zaznacz wszystko":"Scan","Malarz formatów":"Paintbrush",
    "Pogrubienie":"Bold","Kursywa":"Italic","Podkreślenie":"Underline","Przekreślenie":"Strikethrough",
    "Zwiększ czcionkę":"AArrowUp","Zmniejsz czcionkę":"AArrowDown","Wyczyść formatowanie":"RemoveFormatting",
    "Wyróżnienie tekstu":"Highlighter","Kolor czcionki":"Baseline","Zmień wielkość liter":"CaseSensitive",
    "Indeks górny":"Superscript","Indeks dolny":"Subscript","Punktory":"List","Numerowanie":"ListOrdered",
    "Lista wielopoziomowa":"ListTree","Zmniejsz wcięcie":"IndentDecrease","Zwiększ wcięcie":"IndentIncrease",
    "Interlinia":"ListChevronsUpDown","Obramowania":"SquareDashed","Cieniowanie akapitu":"PaintBucket",
    "Do lewej":"AlignLeft","Do prawej":"AlignRight","Wyśrodkuj":"AlignCenter","Wyjustuj":"AlignJustify",
    "Pokaż lub ukryj znaki formatowania":"Pilcrow","Znajdź":"Search","Zamień":"Replace","Redaktor":"SpellCheck",
    "Akapit":"Pilcrow","Podział strony":"FileStack","Tabela":"Table2","Obrazy":"Image","Hiperłącze":"Link",
    "Nagłówek":"PanelTop","Stopka":"PanelBottom","Numer strony":"Hash","Data":"Calendar","Równanie":"Sigma",
    "Symbol":"Omega","Dodaj wiersz":"Rows3","Dodaj kolumnę":"Columns3","Edytuj tabelę":"TableProperties",
    "Pióro":"PenLine","Zakreślacz":"Highlighter","Biurowy":"BriefcaseBusiness","Klasyczny":"BookOpen","Nowoczesny":"Palette",
    "Zwarte":"Minimize2","Standardowe":"AlignJustify","Swobodne":"Expand","Marginesy":"Frame","Orientacja":"RotateCw",
    "Rozmiar":"Ruler","Marginesy i kolumny":"Columns2","Wcięcia i odstępy":"IndentIncrease",
    "Podział kolumny":"Columns3","Wstaw spis treści":"ListTree","Aktualizuj spis":"RefreshCw","Wstaw przypis dolny":"Footprints",
    "Wybierz adresatów":"ContactRound","Wstaw pole":"Braces","Podgląd wyników":"Eye","Zakończ i scal":"MailCheck",
    "Nowy komentarz":"MessageSquarePlus","Pokaż komentarze":"MessagesSquare","Poprzednia":"ChevronLeft","Następna":"ChevronRight",
    "Akceptuj":"Check","Odrzuć":"X","Pisownia (polski)":"SpellCheck","Statystyka wyrazów":"ChartNoAxesColumn",
    "Edycja":"FilePenLine","Okienko nawigacji":"PanelLeft","Linijka":"Ruler","Znaki formatowania":"Pilcrow",
    "Usuń":"Trash2","Scal komórki":"TableCellsMerge","Cieniowanie":"PaintBucket","Styl tabeli":"TableProperties",
    "Położenie":"AlignCenter","Powtarzaj wiersz nagłówka":"Repeat2","Dopasuj do strony":"Maximize","Rozmiar oryginalny":"Image",
    "Dyktuj":"Mic","Obramowanie komórek":"Grid2X2","Wszystkie obramowania":"Grid2X2","Zewnętrzne":"Square",
    "Brak obramowania":"SquareDashed","Dolne":"PanelBottom","Górne":"PanelTop","Lewe":"PanelLeft","Prawe":"PanelRight",
    "Linie wewnętrzne":"Rows2","Ustawienia obramowania":"Settings2","Kropka":"Circle","Kółko":"CircleDot",
    "Kwadrat":"Square","Zastosuj rozmiar":"Scaling","Lista kontrolna":"ListChecks","Redagowanie":"SpellCheck",
}

@lru_cache(maxsize=256)
def glyph(name,tint="#e8eef5"):
    image=QPixmap(str(ROOT/(name+".png")))
    if image.isNull():
        raise ValueError("Brak ikony w paczce: "+name)
    pm=QPixmap(image.size())
    pm.fill(Qt.transparent)
    p=QPainter(pm)
    p.drawPixmap(0,0,image)
    p.setCompositionMode(QPainter.CompositionMode_SourceIn)
    p.fillRect(pm.rect(),QColor(tint))
    p.end()
    return QIcon(pm)


def label_icon(label,tint="#e8eef5",default=None):
    key=LABELS.get(label.rstrip("…"),default)
    return glyph(key,tint) if key else QIcon()

LABELS.update({'Kontrola pisma':'ListChecks'})
LABELS.update({"Asystent lokalny":"MessagesSquare", "Wersje":"History"})
