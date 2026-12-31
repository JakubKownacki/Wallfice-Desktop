"""Small first-use actions. No sample is silently saved in a user project."""
from PySide6.QtWidgets import QWidget,QVBoxLayout
from ..dom_widgets import row,label,btn
from .motion import EmptyPanel


def starter(s):
    panel=QWidget()
    col=QVBoxLayout(panel)
    col.setContentsMargins(0,3,0,3)
    col.setSpacing(4)
    col.addWidget(label("Tutaj pojawią się ostatnio używane pliki.", "mini", True))
    col.addStretch()
    return panel


def free_day(s):
    panel=QWidget()
    box=QVBoxLayout(panel)
    box.setContentsMargins(3,8,2,2)
    box.setSpacing(8)
    box.addWidget(EmptyPanel(label("Nie masz zaplanowanych spraw.", "mini", True)),1)
    more=btn("Zaplanuj dzień",lambda:s.run("agenda"),"Calendar")
    more.setToolTip("Otwórz kalendarz i dodaj termin lub przypomnienie")
    box.addLayout(row(None,more,None))
    return panel
