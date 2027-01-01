"""Read the packaged manual without browser, account or network."""
from pathlib import Path
from wallfice import DISPLAY_NAME
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QDialog,QTextBrowser,QPushButton,QVBoxLayout,QHBoxLayout,QMessageBox

def show(parent):
    folder=Path(__file__).resolve().parents[3]/'docs'
    path=folder/'Instrukcja.md'
    if not path.is_file():
        QMessageBox.warning(parent,'Pomoc','Nie znaleziono instrukcji w folderze docs.')
        return
    window=QDialog(parent)
    window.setWindowTitle(DISPLAY_NAME + ' · Pomoc lokalna')
    window.resize(890,675)
    box=QVBoxLayout(window)
    view=QTextBrowser()
    view.setAccessibleName('Treść instrukcji')
    view.setOpenLinks(False)
    view.setOpenExternalLinks(False)
    view.setSearchPaths([str(folder)])
    box.addWidget(view)
    def visit(url):
        if url.isRelative():url=view.source().resolved(url)
        if url.isLocalFile():
            target=Path(url.toLocalFile()).resolve()
            if target.is_relative_to(folder.resolve()) and target.suffix=='.md' and target.is_file():
                view.setSource(url)
                return
        QMessageBox.information(window,'Pomoc lokalna','Ten odnośnik jest poza zakresem instrukcji offline.')
    view.anchorClicked.connect(visit)
    bar=QHBoxLayout();box.addLayout(bar)
    for name,action in [('Wstecz',view.backward),('Spis treści',view.home),('Zamknij',window.accept)]:
        button=QPushButton(name)
        button.clicked.connect(action)
        bar.addWidget(button)
    view.setSource(QUrl.fromLocalFile(str(path)))
    window.exec()
    window.deleteLater()
