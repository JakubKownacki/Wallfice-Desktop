"""First project: select a source, see ingestion status, then open a real estimate."""
from pathlib import Path
import sqlite3

from PySide6.QtWidgets import QFrame,QHBoxLayout,QVBoxLayout,QFileDialog
from wallfice.office import catalog


def choose_folder(parent,store,project):
    selected=QFileDialog.getExistingDirectory(parent,"Wybierz folder z dokumentami lub wiadomościami EML")
    if not selected:
        return None
    path=Path(selected).resolve()
    if not path.is_dir() or path.is_relative_to(store.home.resolve()):
        raise ValueError("Wybierz istniejący folder poza katalogiem danych Wallfice.")
    return catalog.subscribe(store.db,project,"folder",str(path))


class FirstRun(QFrame):
    def __init__(self,office):
        super().__init__(office)
        from .office import button, caption
        self.office=office
        self.store=office.w.store
        self.setObjectName("officeCard")
        layout=QVBoxLayout(self)
        self.title=caption("Pierwszy kosztorys","paneTitle")
        layout.addWidget(self.title)
        self.message=caption("")
        layout.addWidget(self.message)
        row=QHBoxLayout()
        self.folder_button=button("Wybierz folder",self.folder)
        self.folder_button.setObjectName("primary")
        self.mail_button=button("Połącz Gmail",self.gmail)
        row.addWidget(self.folder_button)
        row.addWidget(self.mail_button)
        row.addStretch()
        layout.addLayout(row)
        self.estimate_button=button("Utwórz kosztorys z ofert projektu",self.estimate)
        layout.addWidget(self.estimate_button)
        end=QHBoxLayout()
        self.demo_button=button("Spróbuj na przykładzie",self.office.estimate_demo)
        self.demo_button.setObjectName("link")
        end.addWidget(self.demo_button)
        end.addStretch()
        end.addWidget(button("Pomiń",self.dismiss))
        layout.addLayout(end)
        self.hide()

    def preference(self):
        return "first_run_16_"+str(self.office.w.project)

    def set_state(self,value):
        with self.store.db:
            self.store.db.execute("INSERT OR REPLACE INTO office_prefs(name,value) VALUES(?,?)",(self.preference(),value))

    def reopen(self):
        self.office.pages.setCurrentIndex(1)
        self.set_state("start")
        self.office.refresh()

    def dismiss(self):
        self.set_state("done")
        self.office.refresh()

    def update_state(self,sources,total):
        row=self.store.db.execute("SELECT value FROM office_prefs WHERE name=?",(self.preference(),)).fetchone()
        state=row[0] if row else None
        visible=state!="done" and (state is not None or not (sources or total))
        self.setVisible(visible)
        if not visible:
            return False
        selected=next((s for s in sources if str(s["id"])==state),None)
        self.estimate_button.setEnabled(bool(total))
        self.estimate_button.setVisible(bool(selected or total))
        if selected is None:
            self.message.setText("Wybierz folder z ofertami lub podłącz pocztę. Po odczycie utworzysz arkusz do pobrania.")
            return True
        count=self.store.db.execute("SELECT count(DISTINCT sid) FROM office_origins WHERE input=? AND active AND sid IS NOT NULL",(selected["id"],)).fetchone()[0]
        if selected["paused"]:
            status="Odczyt wstrzymany. Możesz go wznowić w oknie Foldery i Gmail."
        elif not selected["last_run"] and not selected["status"]:
            status="Czekam na pierwszy odczyt."
        else:
            status=selected["status"] or "Odczyt zakończony."
        self.message.setText(f"{selected['address']}\n{status}  Odczytanych dokumentów z tego źródła: {count}.")
        return True

    def folder(self):
        try:
            idx=choose_folder(self,self.store,self.office.w.project)
        except (OSError,ValueError,sqlite3.Error) as exc:
            self.message.setText(str(exc))
            return
        if idx is not None:
            self.set_state(str(idx))
            self.office.refresh()
            self.office.schedule(0)

    def gmail(self):
        from .mail_connect import connect
        idx=connect(self,self.office,self.office.w.project)
        if idx is not None:
            self.set_state(str(idx))
            self.office.refresh()

    def estimate(self):
        from .sheet_editor import show
        if show(self.office,"Zrób kosztorys",require_rows=True):
            self.dismiss()
