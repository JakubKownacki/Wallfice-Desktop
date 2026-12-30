"""Polish document window and commands, grouped by the task performed."""
from datetime import date

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QFont, QFontDatabase, QKeySequence, QShortcut, QTextCursor
from PySide6.QtWidgets import (QCheckBox, QComboBox, QCompleter, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QScrollArea, QSizePolicy, QTabWidget, QToolButton, QVBoxLayout, QWidget)
from docx.shared import Cm
from wallfice.editors import word, word_features as features
from . import word_commands as command, word_tools
from .word_icons import LABELS
from .design.theme import mark
from . import word_home
from .word_paper import print_doc


STYLE = """
QDialog#wordWindow { background: #f3f5f8; }
QFrame#wordTitle { background:#e9eff8; border:0; border-radius:5px; }
QLabel#wordBadge { background:#23569b; color:white; border-radius:4px; padding:3px 7px; font-size:15px; font-weight:700; }
QLabel#wordName { color:#243850; font-weight:600; }
QLabel#wordState, QLabel#groupCaption, QLabel#wordCount { color:#526478; font-size:11px; }
QTabWidget#wordRibbon::pane { border:1px solid #d5dce5; background:white; border-radius:5px; }
QTabWidget#wordRibbon QTabBar::tab { background:transparent; color:#354353; padding:7px 10px; border:0; border-bottom:3px solid transparent; }
QTabWidget#wordRibbon QTabBar::tab:selected { color:#173d70; font-weight:600; border-bottom-color:#2863aa; }
QFrame#wordGroup { background:white; border:0; border-right:1px solid #e0e5eb; }
QWidget#ribbonPage, QScrollArea#ribbonScroll { background:white; border:0; }
QDialog#wordWindow QPushButton { background:transparent; color:#233b52; border:1px solid transparent; border-radius:4px; padding:3px 5px; }
QDialog#wordWindow QPushButton:hover, QDialog#wordWindow QPushButton:focus { background:#e4edf9; border-color:#abc1dc; }
QDialog#wordWindow QPushButton:checked { background:#d8e6fa; border-color:#91b3da; }
QDialog#wordWindow QPushButton:disabled { color:#9aa3ae; }
QDialog#wordWindow QPushButton#styleTile { background:#fff; border:1px solid #d8dfe8; padding:2px 6px; }
QDialog#wordWindow QComboBox, QDialog#wordWindow QLineEdit { background:white; border:1px solid #c8d3df; padding:3px 5px; }
QWidget#wordStage, QScrollArea#paperScroll { background:#e8ebef; border:0; }
QFrame#wordNav { background:#f7f9fc; border:1px solid #d7dfe9; border-radius:4px; }
QFrame#wordNav QListWidget { background:transparent; border:0; font-size:12px; }
QFrame#wordNav QLabel#navTitle { font-size:16px; font-weight:600; color:#263e59; }
QDialog#wordWindow QSplitter::handle { background:#e3e9f1; }
QTabWidget#wordViews::pane { border:0; }
QTabWidget#wordViews QTabBar::tab { background:transparent; padding:3px 9px; color:#495d72; }
QTabWidget#wordViews QTabBar::tab:selected { color:#194f92; border-bottom:2px solid #406fa8; }

QFrame#wordTitle { background:#28313c; border-radius:4px; }
QFrame#wordTitle QLabel,QFrame#wordTitle QPushButton { color:#e4ebf3; }
QFrame#wordTitle QPushButton:hover,QFrame#wordTitle QPushButton:focus { background:#46566c;color:#fff; }
QFrame#wordTitle QLineEdit { background:#35414f; border:1px solid #546477; color:#f0f3f8; padding:4px 8px; }
QFrame#wordTitle QLabel#wordState { color:#c2cedb; }
QTabWidget#wordRibbon::pane,QWidget#ribbonPage,QScrollArea#ribbonScroll,QFrame#wordGroup { background:#30353d; }
QTabWidget#wordRibbon::pane { border:1px solid #3c4653; }
QFrame#wordGroup { border-right:1px solid #515962; }
QFrame#wordGroup QLabel,QFrame#wordGroup QCheckBox,QFrame#wordGroup QPushButton {color:#f2f4f8;}
QFrame#wordGroup QLabel#groupCaption {color:#b4c0cf; font-size:11px;}
QFrame#wordGroup QToolButton,QFrame#wordGroup QPushButton { background:transparent; border:1px solid transparent; border-radius:3px; padding:3px; }
QFrame#wordGroup QToolButton:hover,QFrame#wordGroup QPushButton:hover,QFrame#wordGroup QToolButton:checked {background:#4b5c70;border-color:#78879a;}
QFrame#wordGroup QToolButton::menu-button {width:11px;border-left:1px solid #56606b;}
QFrame#wordGroup QToolButton[popupMode="1"] { padding-right:12px; }
QFrame#wordGroup QComboBox,QFrame#wordGroup QDoubleSpinBox { background:#242a32;color:#f1f5f9;border:1px solid #677380;border-radius:3px;padding:2px 3px;}
QFrame#wordGroup QLineEdit { background:#242a32;color:#f1f5f9;border:0; }
QFrame#wordGroup QPushButton#styleTile {background:#414b59;border:1px solid #6a7787;color:white;font-weight:600;padding:3px 6px;}
QDialog#wordWindow QMenu {background:#303943;color:#eef3f8;border:1px solid #718092;}
QDialog#wordWindow QMenu::item {padding:6px 21px 6px 6px;}
QDialog#wordWindow QMenu::item:selected {background:#48647e;}
"""


class DocumentTitle(QFrame):
    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "details"):
            state,badge,name=self.details
            state.setVisible(self.width() >= 955)
            badge.setVisible(self.width() >= 605)
            name.setVisible(self.width() >= 775)
            for button, title in self.commands:
                if not button.icon().isNull():
                    button.setText(title if self.width() >= 520 else "")


def quickbar(e, bar):
    e.setObjectName("wordWindow")
    from .design.theme import bind
    bind(e,STYLE,True)
    panel = DocumentTitle()
    panel.commands = []
    panel.setObjectName("wordTitle")
    bar.addWidget(panel)
    row = QHBoxLayout(panel)
    row.setContentsMargins(10,4,10,4)
    badge = QLabel("DOCX")
    from .design.studio import badge as set_badge
    set_badge(badge,"docx")
    row.addWidget(badge)
    from .edit_actions import ACTIONS
    e.edit_actions={}
    for key, action in zip(ACTIONS,(e.save_file,e.export,lambda:e.history(False),lambda:e.history(True))):
        title,icon,_=ACTIONS[key]
        b = e.button(row, title, action)
        b.setAccessibleName(title)
        b.setToolTip(title)
        panel.commands.append((b,title))
        if title=="Zapisz": b.setObjectName("saveLocal")
        e.edit_actions[key]=b
        mark(b,icon)
        b.setIconSize(QSize(16,16))
    from . import file_search
    find=e.button(row,"Szukaj w pliku",lambda:file_search.open_search(e,"docx"))
    file_search.shortcut(e,"docx",find)
    row.addSpacing(5)
    e.document_name = QLabel()
    e.document_name.setObjectName("wordName")
    e.document_name.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    row.addWidget(e.document_name,2)
    row.addStretch()
    e.command_search=QLineEdit()
    e.command_search.setPlaceholderText("Wyszukaj polecenie  (Alt+Q)")
    e.command_search.setAccessibleName("Wyszukaj polecenie na wstążce")
    e.command_search.setClearButtonEnabled(True)
    e.command_search.setMaximumWidth(330)
    row.addWidget(e.command_search,1)
    row.addStretch()
    state = QLabel("Autozapis w projekcie")
    state.setObjectName("wordState")
    row.addWidget(state)
    panel.details = (state, badge, e.document_name)


class Group:
    def __init__(self, editor, page, title):
        self.editor = editor
        panel = QFrame()
        panel.setObjectName("wordGroup")
        page.insertWidget(page.count()-1, panel)
        from .design.toolbox import group
        self.rows = group(panel, title)

    def button(self, text, action, row=0, tip=None):
        b = self.editor.button(self.rows[row], text, action)
        b.setSizePolicy(QSizePolicy.Minimum,QSizePolicy.Fixed)
        b.setFocusPolicy(Qt.NoFocus)
        b.setToolTip(tip or text)
        b.setAccessibleName(tip or text)
        mark(b,LABELS.get((tip or text).rstrip("…")))
        b.setIconSize(QSize(17,17))
        return b

    def menu(self, text, items, row=0):
        b = word_tools.menu(self.editor,self.rows[row],text,items)
        b.setAccessibleName(text)
        mark(b,LABELS.get((text).rstrip("…")))
        b.setIconSize(QSize(17,17))
        for action in b.menu().actions():
            mark(action,LABELS.get((action.text()).rstrip("…")))
        b.setFocusPolicy(Qt.NoFocus)
        return b


def build(e):
    r = e.ribbon = QTabWidget()
    r.setObjectName("wordRibbon")
    r.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
    r.setFixedHeight(131)
    r.setUsesScrollButtons(True)
    e.tools.addWidget(r)
    pages = {}
    for tab in ("Plik","Narzędzia główne","Wstawianie","Rysowanie","Projektowanie","Układ","Odwołania","Korespondencja","Recenzja","Widok","Tabela","Format obrazu"):
        from .design.toolbox import page
        pages[tab]=page(r, tab, stretch=True)
    def group(page, title):
        return Group(e,pages[page],title)
    file = group("Plik","Dokumenty projektu")
    file.button("Nowy",e.new)
    from .daily import history
    file.button("Wersje",lambda:history(e,"docx"))
    file.button("Z szablonu…",lambda:command.template(e))
    file.button("Otwórz…",e.open_file,1)
    file.button("Ostatnie…",e.recent,1)
    from .transfer import from_editor
    file.menu("Przekształć",[("Na prezentację",lambda:from_editor(e,'doc_slides')),("Na stronę WWW",lambda:from_editor(e,'doc_site'))],1)
    save = group("Plik","Zapisywanie i drukowanie")
    save.button("Zapisz jako…",e.export)
    save.button("Eksportuj PDF…",lambda:word_tools.export_pdf(e),1)
    save.button("Drukuj…",lambda:print_doc(e))
    save.button("Podgląd wydruku",lambda:e.views.setCurrentIndex(1),1)
    word_home.home(e,group)

    ins="Wstawianie"
    pages_group=group(ins,"Strony i tabele")
    pages_group.button("Akapit",lambda:e.mutate(lambda d:d.add_paragraph(),last=True))
    pages_group.button("Podział strony",lambda:command.add_break(e,"page"))
    pages_group.button("Tabela…",lambda:e.mutate(e.table,last=True),1)
    art=group(ins,"Ilustracje i łącza")
    art.button("Obrazy…",lambda:command.add_picture(e))
    art.button("Hiperłącze…",lambda:command.add_link(e),1)
    margins=group(ins,"Nagłówek i stopka")
    for kind,label,at in [("header","Nagłówek…",0),("footer","Stopka…",1)]:
        margins.button(label,lambda k=kind:e.mutate(lambda d:e.marginal(d,k)),at)
    margins.button("Numer strony",lambda:e.mutate(lambda d:word.page_number(d,e.section(d))))
    text=group(ins,"Tekst i symbole")
    text.button("Data",lambda:command.type_text(e,date.today().strftime("%d.%m.%Y")))
    text.button("Równanie…",lambda:command.add_equation(e))
    text.button("Symbol…",lambda:command.choose_symbol(e),1)
    tools=group(ins,"Narzędzia tabel")
    tools.button("Dodaj wiersz",lambda:e.table_action("row"))
    tools.button("Dodaj kolumnę",lambda:e.table_action("column"),1)
    tools.button("Edytuj tabelę",lambda:e.views.setCurrentIndex(2))

    from .word_ink import draw
    ink=group("Rysowanie","Narzędzia pisma odręcznego")
    from .paper_tools import sign
    ink.button("Podpis…",lambda:sign(e))
    ink.button("Pióro…",lambda:draw(e))
    ink.button("Zakreślacz…",lambda:draw(e,True),1)

    design=group("Projektowanie","Zestaw stylów dokumentu")
    for i,name in enumerate(features.DESIGNS):
        design.button(name,lambda n=name:e.mutate(lambda d:features.design(d,n)),i%2)
    spacing=group("Projektowanie","Odstępy akapitów")
    for i,(name,pt) in enumerate([("Zwarte",0),("Standardowe",6),("Swobodne",12)]):
        from docx.shared import Pt
        spacing.button(name,lambda pt=pt:e.mutate(lambda d:setattr(d.styles["Normal"].paragraph_format,"space_after",Pt(pt))),i%2)
    layout=group("Układ","Ustawienia strony")
    layout.menu("Marginesy",[(n,lambda m=m:command.set_margins(e,m)) for n,m in
                            [("Normalne · 2,54 cm",(2.54,)*4),("Wąskie · 1,27 cm",(1.27,)*4),("Szerokie",(2.54,2.54,5.08,5.08))]])
    layout.menu("Orientacja",[("Pionowa",lambda:command.set_orientation(e,False)),("Pozioma",lambda:command.set_orientation(e,True))])
    layout.menu("Rozmiar",[(n,lambda n=n,v=v:command.set_paper(e,n,v)) for n,v in
                           [("A4",(21,29.7)),("A5",(14.8,21)),("A3",(29.7,42)),("Letter",(21.59,27.94)),("Legal",(21.59,35.56))]],1)
    layout.button("Marginesy i kolumny…",lambda:e.mutate(e.page_setup),1)
    paragraph=group("Układ","Akapit")
    paragraph.button("Wcięcia i odstępy…",lambda:command.paragraph_form(e))
    paragraph.button("Podział kolumny",lambda:command.add_break(e,"column"),1)
    refs=group("Odwołania","Spis treści")
    refs.button("Wstaw spis treści",lambda:e.mutate(lambda d:features.contents_table(d,e.current_index)))
    refs.button("Aktualizuj spis",lambda:e.mutate(lambda d:features.contents_table(d,e.current_index,True)),1)
    note=group("Odwołania","Przypisy")
    note.button("Wstaw przypis dolny…",lambda:command.add_note(e))
    mail=group("Korespondencja","Listy seryjne")
    mail.button("Wybierz adresatów…",lambda:command.select_recipients(e))
    mail.button("Wstaw pole…",lambda:command.add_merge_field(e),1)
    finish=group("Korespondencja","Wyniki")
    finish.button("Podgląd wyników…",lambda:command.merge_preview(e))
    finish.button("Zakończ i scal…",lambda:command.merge_finish(e),1)
    from .cross_office import word_review
    prep=group("Recenzja","Przed wysłaniem")
    prep.button("Kontrola pisma",lambda:word_review(e))
    from .law_review import from_word
    prep.button("Sprawdź umowę",lambda:from_word(e),1)
    review=group("Recenzja","Komentarze")
    review.button("Nowy komentarz…",lambda:word_tools.add_comment(e))
    review.button("Pokaż komentarze",lambda:word_tools.list_comments(e),1)
    changes=group("Recenzja","Śledzenie i zmiany tekstu")
    e.track=QCheckBox("Śledź zmiany")
    e.track.clicked.connect(lambda enabled:e.safe(lambda:e.tracking(enabled)))
    changes.rows[0].addWidget(e.track)
    changes.button("Poprzednia",lambda:command.next_change(e,-1))
    changes.button("Następna",lambda:command.next_change(e,1))
    for title,take in [("Akceptuj",True),("Odrzuć",False)]:
        changes.button(title,lambda yes=take:e.mutate(lambda d:word.resolve(d,e.current_index,yes)),1)
    inspect=group("Recenzja","Sprawdzanie")
    from .word_spelling import check
    from .editor_ai import ask
    inspect.button("Asystent lokalny…",lambda:ask(e,"docx"))
    inspect.button("Pisownia (polski)…",lambda:check(e))
    inspect.button("Statystyka wyrazów",lambda:command.count(e),1)
    view=group("Widok","Widoki dokumentu")
    view.button("Edycja",lambda:e.views.setCurrentIndex(0))
    view.button("Podgląd wydruku",lambda:e.views.setCurrentIndex(1),1)
    panel=group("Widok","Pokaż")
    panel.button("Okienko nawigacji",lambda:e.navigation.setVisible(e.navigation.isHidden()))
    panel.button("Linijka",lambda:e.ruler.setVisible(e.ruler.isHidden()))
    panel.button("Znaki formatowania",lambda:command.symbol_marks(e),1)
    from .word_table import selected_operation
    from docx.enum.table import WD_TABLE_ALIGNMENT
    table=group("Tabela","Wiersze i kolumny")
    table.button("Dodaj wiersz",lambda:e.table_action("row"))
    table.button("Dodaj kolumnę",lambda:e.table_action("column"),1)
    table.menu("Usuń",[("Wiersze",lambda:selected_operation(e,"delete_row")),("Kolumny",lambda:selected_operation(e,"delete_column"))])
    cells=group("Tabela","Komórki")
    from . import word_paragraph_ui as para
    cells.menu("Obramowanie komórek",[(t,lambda k=k:para.borders(e,k)) for t,k in word_home.BORDER_MODES])
    cells.button("Scal komórki",lambda:selected_operation(e,"merge"))
    cells.button("Cieniowanie…",lambda:selected_operation(e,"fill"),1)
    table_design=group("Tabela","Projekt tabeli")
    table_design.menu("Styl tabeli",[(n,lambda k=k:selected_operation(e,"style",k)) for n,k in
                          [("Siatka","Table Grid"),("Jasne cieniowanie","Light Shading Accent 1"),("Kolorowa lista","Colorful List Accent 1")]])
    table_design.menu("Położenie",[(n,lambda k=k:selected_operation(e,"align",k)) for n,k in
                          [("Do lewej",WD_TABLE_ALIGNMENT.LEFT),("Na środku",WD_TABLE_ALIGNMENT.CENTER),("Do prawej",WD_TABLE_ALIGNMENT.RIGHT)]],1)
    table_design.button("Powtarzaj wiersz nagłówka",lambda:selected_operation(e,"header"))
    word_home.picture_tab(e,group)
    e.picture_tab=r.count()-1
    r.setTabVisible(e.picture_tab,False)
    e.table_tab=r.count()-2
    r.setTabVisible(e.table_tab,False)
    r.setCurrentIndex(1)
    # The index invokes the same QAction or button as the visible ribbon.
    commands={}
    for i in range(r.count()):
        tab=r.tabText(i)
        for button in r.widget(i).findChildren(QPushButton)+r.widget(i).findChildren(QToolButton):
            menu=button.menu()
            choices=[(a.text(),a.trigger) for a in menu.actions()] if menu else []
            if not menu or isinstance(button,QToolButton):
                choices.append((button.accessibleName() or button.text(),button.click))
            for title,run in choices:
                if title:
                    commands[title+"  ·  "+tab]=(i,run)
    def focus_document():
        if getattr(e,"tabhost",None):
            e.tabhost.space.focus_mode(e.tabhost)
        else:
            e.status.setText("Otwórz dokument w karcie, aby włączyć skupienie.")
    commands["Skupienie · Ctrl+Alt+J"]=(0,focus_document)
    completion=QCompleter(sorted(commands),e.command_search)
    completion.setFilterMode(Qt.MatchContains)
    completion.setCaseSensitivity(Qt.CaseInsensitive)
    e.command_search.setCompleter(completion)
    def run_command(label):
        if label not in commands:
            return
        tab,run=commands[label]
        if tab==e.picture_tab and not e.edit.picture():
            e.status.setText("Kliknij zdjęcie w tekście, aby użyć tego polecenia.")
            return
        if tab==e.table_tab and not e.views.isTabEnabled(2):
            e.status.setText("Wstaw tabelę, aby użyć tego polecenia.")
            return
        if tab==e.table_tab and e.edit.textCursor().currentTable() is None:
            e.views.setCurrentIndex(2)
        r.setCurrentIndex(tab)
        e.command_search.clear()
        e.edit.setFocus()
        run()
    completion.activated[str].connect(run_command)
    e.shortcuts=[]
    for key,fn in [("Alt+Q",lambda:e.show_commands()),("Ctrl+B",lambda:e.format_range("bold")),("Ctrl+I",lambda:e.format_range("italic")),
        ("Ctrl+U",lambda:e.format_range("underline")),
        ("Ctrl+O",e.open_file),("Ctrl+N",e.new),("Ctrl+P",lambda:print_doc(e)),("Ctrl+Shift+K",lambda:command.add_link(e)),
        ("Ctrl+F",lambda:word_tools.search(e,False)),("Ctrl+H",lambda:word_tools.search(e,True)),
        ("Ctrl+Return",lambda:command.add_break(e,"page")),("Ctrl+Shift+Return",lambda:command.add_break(e,"column")),
        ("F7",lambda:check(e)),("Ctrl+Alt+M",lambda:word_tools.add_comment(e)),("Ctrl+L",lambda:word_tools.align(e,Qt.AlignLeft)),
        ("Ctrl+R",lambda:word_tools.align(e,Qt.AlignRight)),("Ctrl+E",lambda:word_tools.align(e,Qt.AlignHCenter)),
        ("Ctrl+J",lambda:word_tools.align(e,Qt.AlignJustify))]:
        shortcut=QShortcut(QKeySequence(key),e)
        shortcut.activated.connect(lambda fn=fn:e.safe(fn))
        e.shortcuts.append(shortcut)
