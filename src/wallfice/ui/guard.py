from PySide6.QtWidgets import (QInputDialog,QLineEdit,QMessageBox,QDialog,QVBoxLayout,QHBoxLayout,
    QFileDialog,QListWidget,QListWidgetItem,QCheckBox)
from PySide6.QtCore import Qt
from wallfice.office import guard,hub
from wallfice.storage.workspace import default_home,Workspace
from .results import btn,label
from .comparison import run_job
from pathlib import Path

def unlock(root,parent=None):
    try:
        record = guard.startup_record(root)
    except ValueError as exc:
        QMessageBox.warning(parent, "Blokada startu", str(exc))
        return False
    if record is None:return True
    for _ in range(3):
        value,ok=QInputDialog.getText(parent,"Wallfice · blokada okna","Hasło do otwarcia programu. Blokada nie szyfruje plików.",QLineEdit.Password)
        if not ok:return False
        if guard.matches(record,value):
            # Upgrade a legacy profile only after a successful unlock.
            try:
                guard.remember_lock(root)
            except OSError:
                QMessageBox.warning(parent,"Blokada okna","Nie udało się zapisać ustawienia blokady. Sprawdź uprawnienia do profilu.")
                return False
            return True
        QMessageBox.warning(parent,"Dostęp","Nieprawidłowe hasło.")
    return False

def startup(root):
    root.mkdir(exist_ok=True,parents=True)
    from wallfice.office.backup import active_home
    new=not (active_home(root)/"workspace.sqlite").exists()
    guard.network(root,True if new else None)
    if not unlock(root):return False
    if (root/"efs.pending").exists():
        (root/"efs.pending").unlink()
        try:guard.encrypt_profile(root)
        except Exception as e:QMessageBox.warning(None,"EFS",str(e))
        else:QMessageBox.information(None,"EFS","Potwierdzono szyfrowanie EFS. Zachowaj kopię certyfikatu i klucza Windows poza komputerem.")
    return True

def settings(parent,office):
    root=default_home()
    w=office.w
    store,p=w.store,w.project
    dlg=QDialog(parent)
    dlg.setWindowTitle("Ochrona i kopie")
    dlg.resize(740,640)
    box=QVBoxLayout(dlg)
    def row(*items):
        bar=QHBoxLayout()
        box.addLayout(bar)
        for text,act in items:bar.addWidget(btn(text,lambda act=act:call(act)))
    def call(act):
        try:act()
        except Exception as e:QMessageBox.warning(dlg,"Ochrona",str(e))
    def info(t):QMessageBox.information(dlg,"Ochrona",t)
    def ask(confirm=True):
        first,ok=QInputDialog.getText(dlg,"Hasło","Minimum 10 znaków. Zachowaj je poza komputerem." if confirm else "Hasło kopii",QLineEdit.Password)
        if not ok:return None
        if confirm:
            second,ok=QInputDialog.getText(dlg,"Hasło","Powtórz hasło",QLineEdit.Password)
            if not ok:return None
            if first!=second or len(first)<10:raise ValueError("Powtórz identyczne hasło długości co najmniej 10 znaków.")
        return first
    box.addWidget(label("Sieć i dostęp do danych","paneTitle"))
    off=QCheckBox("Tryb offline dla wszystkich projektów")
    off.setChecked(guard.offline)
    box.addWidget(off)
    tray=QCheckBox("Po zamknięciu okna tego projektu kontynuuj pracę w zasobniku systemowym")
    tray.setChecked(hub.get(store,p,"tray")=="1")
    box.addWidget(tray)
    box.addWidget(label("Blokuje połączenia sieciowe modułów Pythona poza tym komputerem. Możesz osobno zezwolić na pobranie modelu lub głosu. Osobne programy i dyski sieciowe mają własne ustawienia."))
    box.addWidget(label("Zaznacz źródła dla analizy AI w tle, podpowiedzi pocztowych i zapytań do modelu o projekt. Zmiana pozostawia wcześniejsze wyniki, raporty i ręczne operacje w edytorach."))
    box.addWidget(label("Po lewej źródła dla AI. Po prawej źródła dla poleceń tworzących raporty, arkusze, prezentacje i oferty."))
    line=QHBoxLayout()
    box.addLayout(line)
    listing,outputs=QListWidget(),QListWidget()
    line.addWidget(listing)
    line.addWidget(outputs)
    for r in store.db.execute("""SELECT i.id,i.address,COALESCE(h.ai,1) enabled FROM office_inputs i
         LEFT JOIN hub_rights h ON h.project=i.project AND h.input=i.id WHERE i.project=?""",(p,)):
        item=QListWidgetItem(r["address"],listing)
        item.setData(Qt.UserRole,r["id"])
        item.setCheckState(Qt.Checked if r["enabled"] else Qt.Unchecked)
        out=QListWidgetItem(r["address"],outputs)
        allowed=store.db.execute("SELECT allowed FROM output_rights WHERE project=? AND input=?",(p,r["id"])).fetchone()
        out.setCheckState(Qt.Checked if not allowed or allowed[0] else Qt.Unchecked)
    def apply():
        if office.job or office.index_job or getattr(w,"ai_worker",None):
            raise ValueError("Poczekaj na zakończenie trwającej analizy.")
        guard.network(root,off.isChecked())
        hub.put(store,p,"tray",int(tray.isChecked()))
        if guard.offline and office.service:
            office.service.close()
            office.service=None
        with store.db:
            for i in range(listing.count()):
                item=listing.item(i)
                store.db.execute("INSERT OR REPLACE INTO output_rights VALUES(?,?,?)",(p,item.data(Qt.UserRole),int(outputs.item(i).checkState()==Qt.Checked)))
                store.db.execute("INSERT OR REPLACE INTO hub_rights VALUES(?,?,?)",(p,item.data(Qt.UserRole),int(item.checkState()==Qt.Checked)))
            hub.log(store.db,p,"Ochrona","Zmieniono zakres analizy. Tryb offline "+("włączony" if guard.offline else "wyłączony"))
        info("Zapisano ustawienia. Po wyłączeniu trybu offline rozszerzenie poczty wróci po restarcie.")
    row(("Zastosuj ustawienia sieci i źródeł",apply))
    box.addWidget(label("Blokada okna programu","paneTitle"))
    box.addWidget(label("Hasło zatrzymuje otwieranie okna. Nie szyfruje plików ani poczty na dysku. Osoba z dostępem do folderu profilu może zmienić blokadę. Do ochrony danych służą osobne szyfrowane kopie lub Windows EFS."))
    def password(remove=False):
        if not unlock(root,dlg):return
        value="" if remove else ask()
        if value is not None:
            guard.set_password(root,value)
            info("Usunięto hasło." if remove else "Ustawiono blokadę okna. Pliki na dysku nie zostały zaszyfrowane.")
    def efs():
        if QMessageBox.question(dlg,"Windows EFS","Zaszyfrować cały lokalny katalog Wallfice przy następnym starcie? Wymagany NTFS i obsługa EFS. Utrata klucza Windows może pozbawić Cię dostępu do danych. Najpierw wykonaj kopię poza profilem i zachowaj certyfikat EFS.",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
            (root/"efs.pending").touch()
            info("Zlecono szyfrowanie. Sprawdź komunikat przy ponownym uruchomieniu.")
    row(("Ustaw lub zmień blokadę okna",password),("Usuń blokadę",lambda:password(True)),("Szyfrowanie EFS…",efs))
    box.addWidget(label("Szyfrowane kopie projektów · AES-256-GCM","paneTitle"))
    status=label("")
    box.addWidget(status)
    def refresh():
        status.setText(("Włączono" if (store.home/"daily.settings").exists() else "Wyłączono")+" kopię dzienną przy odczycie źródeł. Hasło harmonogramu chroni konto Windows. Stare kopie zostają do ręcznego usunięcia.")
    refresh()
    def schedule():
        folder=QFileDialog.getExistingDirectory(dlg,"Lokalny katalog kopii")
        if not folder:return
        key=ask()
        if key:
            guard.schedule(store.home,folder,key)
            refresh()
    def seal():
        path=QFileDialog.getSaveFileName(dlg,"Zapisz kopię","Wallfice.wfs","Zaszyfrowane kopie (*.wfs)")[0]
        if not path:return
        key=ask()
        if not key:return
        def job(cancel,progress):
            db=Workspace(store.home)
            try:guard.seal(db,path,key)
            finally:db.db.close()
        run_job(w,dlg,"Zapis kopii",job,lambda _:info("Zapisano zaszyfrowaną kopię."))
    def restore():
        path=QFileDialog.getOpenFileName(dlg,"Odtwórz kopię","","Zaszyfrowane kopie (*.wfs)")[0]
        if not path:return
        if QMessageBox.question(dlg,"Odtwarzanie","Otworzyć odtworzony profil po restarcie? Bieżące dane zostaną zachowane.",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        key=ask(False)
        if key:run_job(w,dlg,"Weryfikacja i odtwarzanie",lambda c,t:guard.restore(root,path,key),lambda _:info("Odtworzono kopię. Uruchom program ponownie."))
    row(("Zapisz kopię…",seal),("Odtwórz…",restore),("Ustaw codzienną…",schedule),("Wyłącz codzienną",lambda:(guard.schedule(store.home),refresh())))
    dlg.exec()
