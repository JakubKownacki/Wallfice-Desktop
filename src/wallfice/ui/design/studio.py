"""Common compact editing surface. The advanced controls retain their shortcuts."""
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QScrollArea, QWidget
from .icons import paper
from .theme import mark
from .motion import HoverButton
from .toolbox import Categories


def badge(label, kind):
    label.setObjectName("studioMark")
    label.setAccessibleName(kind.upper())
    label.setPixmap(paper(kind).pixmap(34, 34))


def compact(e, layout, kind):
    strip = e.ribbon
    panel = QFrame()
    panel.setObjectName("studio")
    row = QHBoxLayout(panel)
    row.setContentsMargins(8, 4, 8, 4)
    area = QScrollArea()
    area.setFrameShape(QFrame.NoFrame)
    area.setWidgetResizable(True)
    area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    area.setFixedHeight(43)
    inner = QWidget()
    inner.setObjectName("studioInner")
    area.setWidget(inner)
    row.addWidget(area, 1)
    tools = QHBoxLayout(inner)
    tools.setContentsMargins(0, 0, 0, 0)
    tools.setSpacing(6)
    tools.setAlignment(Qt.AlignLeft)
    layout.insertWidget(layout.indexOf(strip), panel)
    strip.hide()

    def action(name, icon, callback):
        button = HoverButton(name)
        button.setAutoDefault(False)
        button.setToolTip({"Pogrubienie":"Pogrubienie  ·  Ctrl+B","Kursywa":"Kursywa  ·  Ctrl+I",
                           "Podkreślenie":"Podkreślenie  ·  Ctrl+U","Suma":"Wstaw sumę zaznaczonych liczb",
                           "Średnia":"Oblicz średnią zaznaczonych liczb","Obraz":"Wstaw obraz z pliku",
                           "Tabela":"Wstaw tabelę","Wypełnienie":"Zmień tło komórek"}.get(name,name))
        mark(button,icon)
        button.setIconSize(QSize(18, 18))
        button.clicked.connect(lambda: callback())
        tools.addWidget(button)

    if kind == "docx":
        from .. import word_commands
        action("Pogrubienie", "Bold", lambda: e.format_range("bold"))
        action("Kursywa", "Italic", lambda: e.format_range("italic"))
        action("Podkreślenie", "Underline", lambda: e.format_range("underline"))
        action("Tabela", "Table2", lambda: e.safe(lambda: e.mutate(e.table, last=True)))
        action("Obraz", "Image", lambda: e.safe(lambda: word_commands.add_picture(e)))
    else:
        from .. import sheet_commands
        action("Suma", "Sigma", lambda: e.perform(lambda: sheet_commands.aggregate(strip, "SUM")))
        action("Średnia", "Sigma", lambda: e.perform(lambda: sheet_commands.aggregate(strip, "AVERAGE")))
        action("Kwota w PLN", "Hash", lambda: e.perform(lambda: strip.number_format("Waluta PLN")))
        action("Procent", "Baseline", lambda: e.perform(lambda: strip.number_format("Procent")))
        action("Wypełnienie", "PaintBucket", lambda: e.perform(lambda: strip.color("fill")))


    more = QPushButton("Więcej  ▾")
    more.setObjectName("moreTools")
    more.setAutoDefault(False)
    more.setCheckable(True)
    more.setToolTip("Pokaż lub zwiń pełny pasek narzędzi")
    row.addWidget(more)

    categories = Categories(strip, more)
    navigation = QScrollArea()
    navigation.setFrameShape(QFrame.NoFrame)
    navigation.setWidgetResizable(True)
    navigation.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    navigation.setFixedHeight(45)
    navigation.setWidget(categories)
    navigation.hide()
    row.insertWidget(1, navigation, 1)
    e.categories = categories

    def toggle(visible):
        area.setVisible(not visible)
        navigation.setVisible(visible)

        strip.setVisible(visible)
        more.setText("Zwiń  ▴" if visible else "Więcej  ▾")
        if kind == "docx":
            e.command_search.setVisible(visible)
        else:
            e.command_panel.setVisible(visible and e.command_switch.isChecked())
            e.command_switch.setVisible(visible)

    more.toggled.connect(toggle)
    if kind == "docx":
        e.command_search.hide()
        e.show_commands = lambda: (more.setChecked(True), e.command_search.setFocus())
        strip.currentChanged.connect(lambda i: more.setChecked(True) if i > 1 else None)
    else:
        e.command_panel.hide()
        e.command_panel.setObjectName("sheetActions")
        e.command_switch=categories.button("Polecenie", "TextCursorInput")
        e.command_switch.setCheckable(True)
        e.command_switch.toggled.connect(e.command_panel.setVisible)
        e.command_switch.toggled.connect(lambda on: e.prompt.setFocus() if on else None)
