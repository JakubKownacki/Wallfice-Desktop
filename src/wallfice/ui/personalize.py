"""Optional, local first-run profiles. Personal files and favourites stay untouched."""
import json

from PySide6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel, QMessageBox
from wallfice.office import hub
from . import desk_layout
from .results import btn

# Four shortcuts, four more starter tools, visible widgets in reading order.
PROFILES = {
    "Uczeń lub student": ("slides quiz docx learn open pdf scan cv", (0, 3, 1, 2, 6)),
    "Użytkownik domowy": ("pdf scan jpg expense open docx sheet memories", (3, 2, 0, 1)),
    "Pracownik biurowy": ("docx sheet pdf mail open agenda slides compare", (1, 3, 2, 0, 4)),
    "Przedsiębiorca": ("project_estimate project_clients sheet receipts open pdf project_offers agenda", (3, 1, 0, 2, 6)),
    "Twórca internetowy": ("captions retouch video code open slides record fala", (3, 0, 6, 2)),
}
KEY = "desktop_role"


def starter(store, default):
    name = hub.get(store, 0, KEY) if store is not None else ""
    return frozenset(PROFILES[name][0].split()) if name in PROFILES else default


def apply(d, name):
    tools, order = PROFILES[name]
    layout = [[n, n in order, False] for n in (*order, *[i for i in range(len(desk_layout.NAMES)) if i not in order])]
    settings = {KEY: name, "quick3": json.dumps(tools.split()[:4]),
                desk_layout.KEY: json.dumps(layout), "role_pending": "0"}
    store = d.s.store
    with store.db:
        store.db.executemany("INSERT OR REPLACE INTO hub_setting VALUES(?,?,?)",
                             [(0, key, val) for key, val in settings.items()])
    d.arrangement = desk_layout.read(store)
    d.mode = None
    d.reflow(d.width())
    d.shortcuts()
    d.tagline.setText(name + "   ·   Twój pulpit")
    d.s.catalog.refresh()
    d.refresh()


def offer(d, first=False):
    from .tool_catalog import metadata
    store = d.s.store
    if first and hub.get(store, 0, "role_pending") != "1":
        return
    if getattr(d, "role_panel", None) is not None:
        d.role_panel.hide()
        d.role_panel.deleteLater()
    d.role_panel = panel = QFrame()
    panel.setObjectName("surface")
    bar = QHBoxLayout(panel)
    combo = QComboBox()
    combo.addItems(PROFILES)
    combo.setAccessibleName("Jak korzystasz z Wallfice?")
    combo.setCurrentIndex(combo.findText(hub.get(store, 0, KEY, "")))
    combo.setPlaceholderText("Wybierz profil…")
    info = QLabel()
    info.setWordWrap(True)
    info.setMinimumWidth(120)

    def finish():
        panel.hide()
        if first:
            from .tour import KEY as lesson_key
            if not hub.get(store, 0, lesson_key, ""):
                hub.put(store, 0, lesson_key, "-1")

    def practice():
        skip()
        from .tour import start
        start(d, 0)

    def choose():
        if not first and QMessageBox.question(d, "Zastosować profil?",
                "Zmieni się układ pulpitu, cztery skróty i propozycje narzędzi. Twoje pliki i ulubione pozostaną bez zmian.") != QMessageBox.Yes:
            return
        apply(d, combo.currentText())
        finish()

    def skip():
        hub.put(store, 0, "role_pending", "0")
        finish()

    def describe(name):
        accept.setEnabled(name in PROFILES)
        info.setText("Wybierz skróty do pracy lub pomiń ten krok." if name not in PROFILES else
                     "Skróty   ·   " + "   /   ".join(metadata(k)[0] for k in PROFILES[name][0].split()[:4]))

    accept = btn("Dopasuj pulpit", choose)
    combo.currentTextChanged.connect(describe)
    describe(combo.currentText())
    bar.addWidget(combo)
    bar.addWidget(info, 1)
    bar.addWidget(accept)
    if first:
        bar.addWidget(btn("Jak zacząć?", practice))
    bar.addWidget(btn("Pomiń" if first else "Anuluj", skip))
    d.layout().insertWidget(0, panel)
