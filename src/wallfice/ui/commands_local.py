"""Quick access to the active editor's own ribbon, including off-screen groups."""
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QKeySequence,QShortcut
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QLabel,QLineEdit,QListWidget,QListWidgetItem,
    QToolButton,QPushButton,QCheckBox)
from wallfice.domain.language import fold

def commands(e):
    r=e.ribbon
    strip=hasattr(r,'stack')
    tabs=r.tabs if strip else r
    pages=r.stack if strip else r
    options={}
    def add(i,name,action,icon):
        name=name.replace('&','').removesuffix(' ▾').strip()
        if name:
            key=name+'   ·   '+(tabs.tabText(i) if i>=0 else 'Plik')
            options[key]=(i,action,icon)
    for i in range(tabs.count()):
        page=pages.widget(i)
        for btn in page.findChildren(QToolButton)+page.findChildren(QPushButton)+page.findChildren(QCheckBox):
            if not btn.isEnabled() or btn.isHidden():continue
            menu=btn.menu() if hasattr(btn,'menu') else None
            if menu:
                for a in menu.actions():
                    if a.isEnabled() and not a.isSeparator():add(i,a.text(),a.trigger,btn.icon())
            else:add(i,btn.accessibleName() or btn.text(),btn.click,btn.icon())
    if strip:
        for i in range(r.top.count()):
            b=r.top.itemAt(i).widget()
            if isinstance(b,QToolButton) and b.isEnabled() and b.accessibleName()!='Polecenia':
                add(-1,b.accessibleName(),b.click,b.icon())
    if getattr(e,'tabhost',None):
        add(-1,'Skupienie · Ctrl+Alt+J',lambda:e.tabhost.space.focus_mode(e.tabhost),e.windowIcon())
    return options

def search(e):
    index=commands(e);r=e.ribbon
    dlg=QDialog(e);dlg.setWindowTitle("Polecenia");dlg.resize(550,445)
    dlg.setStyleSheet("""QDialog {background:#f4f7f9} QLineEdit,QListWidget{background:white;color:#19344a;border:1px solid #c5d3dd;border-radius:7px;padding:8px} QListWidget::item{padding:7px;border-radius:4px} QListWidget::item:selected{color:#064363;background:#daedf9} QLabel{color:#40576c;background:transparent}""")
    box=QVBoxLayout(dlg);query=QLineEdit();query.setPlaceholderText("Wpisz polecenie, np. drukuj")
    box.addWidget(query);items=QListWidget();box.addWidget(items)
    label=QLabel();box.addWidget(label)
    def refresh(q):
        items.clear()
        for k in sorted(index,key=lambda x:(not fold(x).startswith(fold(q)),fold(x))):
            if all(word in fold(k) for word in fold(q).split()):items.addItem(QListWidgetItem(index[k][2],k))
        items.setCurrentRow(0)
        label.setText('↑ ↓   Wybierz      Enter   Wykonaj      Esc   Zamknij' if items.count() else 'Brak wyników. Spróbuj krótszej nazwy.')
    def accept():
        if items.currentItem():dlg.accept()
    for seq,d in [('Up',-1),('Down',1)]:
        QShortcut(QKeySequence(seq),dlg,activated=lambda d=d:items.setCurrentRow(max(0,min(items.count()-1,items.currentRow()+d))))
    query.textChanged.connect(refresh);items.itemActivated.connect(accept)
    items.itemClicked.connect(accept);query.returnPressed.connect(accept)
    refresh('');query.setFocus()
    if dlg.exec() and items.currentItem():
        i,fn,_=index[items.currentItem().text()]
        if i>=0:
            if hasattr(r,'stack'):r.tabs.setCurrentIndex(i);r.stack.show()
            else:r.setCurrentIndex(i)
        fn()
    dlg.deleteLater()

def setup(e,btn):
    btn.setToolTip('Wyszukaj polecenie   ·   Alt+Q')
    shortcut=QShortcut(QKeySequence('Alt+Q'),e)
    shortcut.setContext(Qt.WidgetWithChildrenShortcut)
    shortcut.activated.connect(lambda:search(e))

