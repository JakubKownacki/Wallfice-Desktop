from datetime import date,datetime,timedelta
from pathlib import Path
from .design.theme import bind as bind_theme
from PySide6.QtCore import QDate,QTime,QTimer,Qt,QLocale
from PySide6.QtGui import QTextCharFormat,QColor
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QListWidget,QListWidgetItem,QCalendarWidget,
    QDateEdit,QTimeEdit,QDialog,QPlainTextEdit,QSystemTrayIcon,QCheckBox,QFileDialog,QInputDialog,QFormLayout,QMenu)
from wallfice.office import planner as plan,hub,personal,intent
from .dom_widgets import row,label,btn,edit,card,combo,num,guarded,notice,confirm,save,STYLE
from . import comparison

def _lead_label(days):
    if not days:
        return "W dniu wydarzenia"
    return "1 dzień wcześniej" if days == 1 else f"{days} dni wcześniej"


def tick(home):
    if not hasattr(home,'start'):return
    rows=plan.entries(home.db)
    n=sum(not r['done'] and r['day']<=(date.today()+timedelta(days=7)).isoformat() for r in rows)
    home.due.setAccessibleDescription(f'Kalendarz · {n} terminów w najbliższym tygodniu lub zaległych')
    home.due.setToolTip('Zaległe oraz w ciągu 7 dni')
    if hub.get(home.w.store,0,'personal_alerts','1')!='1':return
    arr=plan.claim(home.db)
    if not arr:return
    message=f'Terminy wymagające uwagi · {arr}. Otwórz kalendarz.'
    home.status.setText(message)
    if QSystemTrayIcon.isSystemTrayAvailable() and QSystemTrayIcon.supportsMessages():
        if not hasattr(home,'alarm_icon'):
            icon=home.alarm_icon=QSystemTrayIcon(home.w.windowIcon(),home)
            icon.setToolTip('Wallfice · Kalendarz')
            def show(*_):
                home.w.showNormal();home.w.raise_();home.start.run('agenda')
            icon.messageClicked.connect(show);icon.activated.connect(show)
        home.alarm_icon.show();home.alarm_icon.showMessage('Wallfice   ·   Dom',message)


class Agenda(QWidget):
    def __init__(self,s):
        super().__init__(s.h.w,Qt.Window);self.setObjectName('dom')
        self.s=s;self.db=s.h.db;self.setWindowTitle('Wallfice   /   Kalendarz');self.resize(1120,700)
        bind_theme(self,STYLE+"""
            QCalendarWidget QWidget#qt_calendar_navigationbar{background:#12354c;border-radius:8px;padding:5px}
            QCalendarWidget QToolButton{background:#12354c;color:white;padding:7px;border:0}
            QCalendarWidget QAbstractItemView{font:15px 'Segoe UI';selection-background-color:#087568;selection-color:white;outline:none}
            QTimeEdit{border:1px solid #d6e0e9;background:white;border-radius:6px;padding:7px;color:#163247}""")
        root=QVBoxLayout(self);root.setContentsMargins(18,16,18,16)
        root.addLayout(row(label('Kalendarz','heading'),None,btn('Folder terminów',self.inbox,'FolderOpen'),btn('Zapisz ICS',self.ics,'Save'),btn('Odczytaj plik',self.choose,'Scan'),btn('Dodaj termin',lambda:self.form(),'Calendar','go')))
        self.info = label("", "accent", True)
        self.today_filter = btn("Dzisiaj", lambda: self.filter_dates(5), role="tag")
        self.overdue_filter = btn("Zaległe", lambda: self.filter_dates(6), role="tag")
        root.addLayout(row((self.info, 1), self.today_filter, self.overdue_filter))
        left,a=card('card',14);right,b=card('card',14);root.addLayout(row((left,5),(right,6)),1)
        self.cal=QCalendarWidget();self.cal.setLocale(QLocale('pl_PL'));self.cal.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        a.addWidget(self.cal,1)
        a.addLayout(row(btn('Dziś',self.today),btn('Ten miesiąc',lambda:self.mode.setCurrentIndex(2)),btn('Cała lista',lambda:self.mode.setCurrentIndex(0))))
        self.push=QCheckBox('Powiadomienia o terminach domowych');self.push.setChecked(hub.get(s.store,0,'personal_alerts','1')=='1')
        self.push.toggled.connect(lambda v:hub.put(s.store,0,'personal_alerts','1' if v else '0'));a.addWidget(self.push)
        self.tray=QCheckBox('Po zamknięciu pozostaw program w zasobniku')
        self.tray.setChecked(hub.get(s.store,s.h.w.project,'tray')=='1')
        self.tray.toggled.connect(lambda v:hub.put(s.store,s.h.w.project,'tray','1' if v else '0'));a.addWidget(self.tray)
        from .alarm_task import settings
        a.addWidget(btn('Harmonogram Windows',lambda:settings(self),'Calendar'))
        a.addWidget(label('System obsługuje alerty. Sprawdź też ustawienia powiadomień w Windows.' if QSystemTrayIcon.isSystemTrayAvailable() and QSystemTrayIcon.supportsMessages() else 'Brak powiadomień systemowych. Zaległości są na liście.', 'mini',True))
        self.costs=label('','accent',True);a.addWidget(self.costs)
        self.search=edit('Szukaj w tytułach i źródłach');self.search.setClearButtonEnabled(True)
        self.mode=combo(['Aktywne','Wybrany dzień','Miesiąc','7 dni i zaległe','Załatwione','Dzisiaj','Zaległe']);self.mode.setMinimumWidth(146)
        b.addLayout(row((self.search,1),self.mode));self.list=QListWidget();b.addWidget(self.list,1)
        self.details=QPlainTextEdit();self.details.setReadOnly(True);self.details.setMaximumHeight(120);b.addWidget(self.details)
        self.edu_open=btn("Otwórz zestaw",self.open_edu)
        self.edu_open.hide()
        b.addWidget(self.edu_open)
        self.snooze = btn("Odłóż", lambda: None)
        self.snooze.setAccessibleName("Odłóż przypomnienie")
        menu = QMenu(self.snooze)
        self.snooze.setMenu(menu)
        for text, delay in [("O 15 minut", 15), ("O godzinę", 60), ("O 3 godziny", 180), ("Do jutra, 09:00", None)]:
            menu.addAction(text, guarded(self, lambda delay=delay: self.later(delay)))
        b.addLayout(row(btn('Edytuj',lambda:self.form(self.selected())),self.snooze,
                        btn('Zakończ / wznów',self.finish),btn('Usuń datę',self.remove)))
        self.mode.currentIndexChanged.connect(self.refresh);self.search.textChanged.connect(self.refresh)
        self.cal.clicked.connect(self.day);self.cal.currentPageChanged.connect(self.page)
        self.list.currentItemChanged.connect(self.detail);self.list.itemDoubleClicked.connect(guarded(self,lambda:self.form(self.selected())))
        self.refresh()
    def filter_dates(self, index):
        self.search.clear()
        self.mode.setCurrentIndex(0 if self.mode.currentIndex() == index else index)

    def today(self):self.cal.setSelectedDate(QDate.currentDate());self.day()
    def day(self,*_):self.mode.setCurrentIndex(1);self.refresh()
    def page(self,*_):
        if self.mode.currentIndex()==2:self.refresh()
    def selected(self):
        if not self.list.currentItem():raise ValueError('Wybierz termin z listy.')
        return self.list.currentItem().data(Qt.UserRole)
    def study_link(self):
        if not self.list.currentItem():return
        if not self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='edu_links'").fetchone():return
        link=self.db.execute("SELECT deck FROM edu_links WHERE item=?",(self.selected()["id"],)).fetchone()
        return link[0] if link else None
    def open_edu(self):
        from .edu import open_edu
        open_edu(self.s,uid=self.study_link())
    def detail(self,*_):
        self.edu_open.setVisible(bool(self.study_link()))
        self.snooze.setEnabled(bool(self.list.currentItem()) and not self.selected()["done"])
        if not self.list.currentItem():self.details.clear();return
        r=self.selected()
        self.details.setPlainText('\n'.join(filter(None,[f"{r['kind']}   ·   {r['day']}   ·   {r['at_time']}   ·   {_lead_label(r['lead'])}",('Powtarzaj co '+str(r['cycle'])+' mies. po potwierdzeniu' if r['cycle'] else ''),('Odłożone do '+r['later'].replace('T',' ') if r['later'] else ''),'Dodatkowe alarmy (dni)  ·  '+r['extra'] if r['extra'] else '',('%.2f zł'%(r['cents']/100)) if r['cents'] else '',r['path'],r['body']])))
    def refresh(self,*_):
        selected_id = self.selected()["id"] if self.list.currentItem() else None
        self.list.clear();day=self.cal.selectedDate().toString('yyyy-MM-dd');now=date.today()
        rows=plan.entries(self.db);self.shown=[]
        mth,yr,once=plan.budget(rows)
        self.costs.setText((f'Stałe opłaty  ·  średnio {mth:.2f} zł/mies.\nRocznie {yr:.2f} zł  ·  jednorazowe {once:.2f} zł').replace('.',',').rstrip(','))
        self.cal.setDateTextFormat(QDate(),QTextCharFormat())
        style=QTextCharFormat();style.setBackground(QColor('#c7f1e4'));style.setForeground(QColor('#006353'));style.setFontWeight(700)
        m=self.mode.currentIndex();key=self.search.text().strip()
        for r in rows:
            if not r['done']:self.cal.setDateTextFormat(QDate.fromString(r['day'],'yyyy-MM-dd'),style)
            if bool(r['done'])!=(m==4):continue
            if m==1 and r['day']!=day:continue
            if m==2 and not r['day'].startswith(f'{self.cal.yearShown():04}-{self.cal.monthShown():02}'):continue
            gap=(date.fromisoformat(r['day'])-now).days
            if m==3 and gap>7:continue
            if m==5 and gap!=0:continue
            if m==6 and gap>=0:continue
            if key and not personal.score(' '.join([r['title'],r['kind'],r['body'],r['day']]),key):continue
            self.shown.append(r)
            desc='załatwione' if r['done'] else 'zaległy' if gap<0 else 'dzisiaj' if gap==0 else 'jutro' if gap==1 else f'za {gap} dni'
            item=QListWidgetItem(r['title']+f"\n{r['day']}   ·   {r['at_time']}   ·   {desc}")
            item.setData(Qt.UserRole,r);self.list.addItem(item)
        today_count = sum(not r["done"] and r["day"] == now.isoformat() for r in rows)
        overdue_count = sum(not r["done"] and r["day"] < now.isoformat() for r in rows)
        self.today_filter.setText(f"Dzisiaj  ·  {today_count}")
        self.overdue_filter.setText(f"Zaległe  ·  {overdue_count}")
        self.info.setText(f"Na liście  ·  {len(self.shown)}" if self.shown else
                          "Brak pasujących terminów. Zmień filtr lub dodaj termin.")
        if self.shown:
            pos = next((i for i, r in enumerate(self.shown) if r["id"] == selected_id), 0)
            self.list.setCurrentRow(pos)
        else:
            self.snooze.setEnabled(False)
            self.details.clear()
    def inbox(self):
        from PySide6.QtCore import QFileSystemWatcher
        from wallfice.office import personal,organizer
        if getattr(self,'watch',None):
            if confirm(self,'Zakończyć nasłuchiwanie folderu? '+str(self.folder)):
                self.watch.deleteLater();self.watch=None;self.delay.stop();self.refresh()
            return
        selected=QFileDialog.getExistingDirectory(self,'Folder z umowami i rachunkami')
        if not selected:return
        self.folder=organizer.check_root(self.s.store,Path(selected))
        if not confirm(self,'Czytać dokumenty w tym folderze, także po dodaniu nowych, do zamknięcia okna kalendarza? Daty zostaną pokazane przed zapisem. Bez podfolderów.'):return
        self.watch=QFileSystemWatcher([str(self.folder)],self);self.delay=QTimer(self);self.delay.setSingleShot(True)
        self.seen={}
        def changed():
            if not self.watch:return
            if getattr(self.s.h.w,'ai_worker',None):self.delay.start(1800);return
            paths=[]
            for path in personal.files(self.folder):
                if path.suffix.lower() not in ('.pdf','.txt','.docx','.jpg','.png','.jpeg'):continue
                sig=path.stat().st_mtime_ns
                if self.seen.get(path)!=sig:paths.append(path)
                if len(paths)>=25:break
            if paths:
                self.query('',paths)
                for path in paths:self.seen[path]=path.stat().st_mtime_ns
        self.delay.timeout.connect(guarded(self,changed))
        if not self.watch.directories():
            self.watch.deleteLater();self.watch=None;raise ValueError("Nie udało się rozpocząć obserwacji folderu.")
        self.watch.directoryChanged.connect(lambda *_:self.delay.start(1500))
        changed()
    def choose(self):
        paths=QFileDialog.getOpenFileNames(self,'Odczytaj dokumenty')[0]
        if paths:self.query('',list(map(Path,paths)))
    def query(self,text,paths):
        self.mode.setCurrentIndex(0);self.search.clear();self.refresh()
        if paths:
            if len(paths)>25:raise ValueError('Dodaj do 25 plików jednocześnie.')
            def job(c,p):
                data=[]
                for path in paths:
                    if c.is_set():raise InterruptedError('Przerwano odczyt.')
                    p('Sprawdzam daty   ·   '+path.name)
                    for record in plan.candidates(personal.text_from(path,c.is_set)):
                        data.append((path,*record))
                        if len(data)>100:raise ValueError('Zbyt wiele dat. Wybierz mniej dokumentów.')
                return data
            comparison.run_job(self.s.h.w,self,'Terminy z dokumentów',job,guarded_result(self,self.proposals));return
        import re
        q=intent.clean(text)
        if re.search(r'\b(?:dodaj|utworz|zaplanuj|zapisz|ustaw)\s+(?:mi\s+)?(?:zadanie|przypomnienie|termin|wydarzenie)\b',q) and re.search(r'\b(?:dzis|dzisiaj|jutro|pojutrze)\b',q):
            day=date.today()+timedelta(days=2 if 'pojutrze' in q else int('jutro' in q))
            meeting=re.search(r'\b(?:o |godz\.? )?((?:[01]?\d|2[0-3])[:.][0-5]\d)\b',q)
            at=meeting[1].replace('.',':').zfill(5) if meeting else '09:00'
            desc=re.sub(r'^.*?\b(?:zadanie|przypomnienie|termin|wydarzenie)\b','',text,flags=re.I)
            desc=re.sub(r'\b(?:(?:na )?(?:dzi[sś]|dzisiaj|jutro|pojutrze)|(?:o |godz\.? )?\d\d?[:.][0-5]\d)\b','',desc,flags=re.I)
            self.cal.setSelectedDate(QDate(day.year,day.month,day.day))
            return self.form(seed=('',day.isoformat(),'Termin',' '.join(desc.strip(' :-,').split()),at))
        dates=plan.candidates(text)
        if dates:self.proposals([('',*record) for record in dates]);return
        t=intent.clean(text)
        term=next((k for stem,k in [('gwaranc','gwarancja'),('licenc','licencja'),('umow','umowa'),('subskry','subskrypcja'),('rachun','rachunek')] if stem in t),'')
        matches=plan.pick_service(self.shown,text)
        if matches:
            self.search.setText(matches[0]['title'] if len(matches)==1 else '')
            self.list.setCurrentRow(self.shown.index(matches[0]))
            self.info.setText('Dopasowane usługi  ·  '+str(len(matches))+'   Sprawdź treść źródła poniżej.')
            return
        if term:
            self.search.setText(term)
            if len(self.shown)>1:
                self.info.setText('Jest kilka możliwych terminów. Wybierz właściwą usługę i porównaj fragment dokumentu.')
                return
            if self.shown:
                when=next((x for x in self.shown if x['day']>=date.today().isoformat()),self.shown[-1])
                self.list.setCurrentRow(self.shown.index(when))
                self.info.setText('Najbliższy wpis   ·   '+when['title']+'   ·   '+when['day']+'   ·   '+when['at_time'])
        elif 'przypom' in t or 'dodaj' in t:self.form(seed=('',date.today().isoformat(),'Termin',text,'09:00'))
    def proposals(self,arr):
        if not arr:return notice(self,'Nie udało się wskazać daty z rokiem. Dodaj termin ręcznie.')
        if len(arr)==1:return self.form(seed=arr[0])
        dlg=QDialog(self);dlg.setWindowTitle('Sprawdź daty przed zapisaniem');dlg.resize(750,420)
        box=QVBoxLayout(dlg);box.addWidget(label('Wybierz datę i sprawdź jej znaczenie w dokumencie.','title'))
        lst=QListWidget();box.addWidget(lst,1)
        for path,day,k,quote,at in arr:lst.addItem(f'{day}  ·  {Path(path).name}\n{quote}')
        for i,(path,day,k,quote,at) in enumerate(arr):
            item=lst.item(i);item.setCheckState(Qt.Unchecked)
            similar=[r for r in plan.entries(self.db) if path and (Path(path).stem.casefold() in r['title'].casefold() or (r['day']==day and r['kind']==k))]
            if similar:item.setText(item.text()+'\nPorównaj z wpisem   ·   '+similar[0]['title']+'   '+similar[0]['day'])
        def batch():
            chosen=[i for i in range(len(arr)) if lst.item(i).checkState()==Qt.Checked]
            if not chosen or not confirm(self,'Dodać wybrane terminy z alarmem dzień wcześniej? Zachowam wcześniejsze wpisy.'):return
            for i in chosen:
                path,day,k,quote,at=arr[i]
                name=(Path(path).stem+' · '+k) if path else quote[:95]
                if not any(r['day']==day and r['title'].casefold()==name.casefold() for r in plan.entries(self.db)):
                    plan.put(self.db,name,k,day,at,body=quote,path=path)
            self.sync();dlg.accept()
        def choose():
            i=lst.currentRow()
            if i>=0 and self.form(seed=arr[i]):lst.item(i).setText('Dodano   ·   '+lst.item(i).text())
        box.addLayout(row(btn('Zamknij',dlg.accept),btn('Dodaj zaznaczone',batch),None,btn('Sprawdź wybrany',choose,'Calendar','go')))
        lst.setCurrentRow(0);dlg.exec();dlg.deleteLater()
    def form(self,r=None,seed=None):
        d=QDialog(self);d.setWindowTitle('Sprawdź termin' if seed else 'Termin');d.resize(520,440)
        path,day,kind,quote,at=seed or ('',self.cal.selectedDate().toString('yyyy-MM-dd'),'Termin','','09:00')
        title=edit('Tytuł wydarzenia');title.setMaxLength(180)
        title.setText(r['title'] if r else (Path(path).stem+' · '+kind if path else quote[:95]))
        ks=combo(plan.KINDS);ks.setCurrentText(r['kind'] if r else kind)
        dt=QDateEdit();dt.setCalendarPopup(True);dt.setDisplayFormat('dd.MM.yyyy')
        dt.setDate(QDate.fromString(r['day'] if r else day,'yyyy-MM-dd'));tm=QTimeEdit();tm.setDisplayFormat('HH:mm')
        tm.setTime(QTime.fromString(r['at_time'] if r else at,'HH:mm'))
        before = num(0, 365, r['lead'] if r else 1)
        before.setSpecialValueText("W dniu wydarzenia")

        def day_unit(days):
            before.setSuffix(" dzień" if days == 1 else " dni")

        before.valueChanged.connect(day_unit)
        day_unit(before.value())
        cycle=combo(['Jednorazowo','Co miesiąc','Co kwartał','Co rok'])
        cycle.setCurrentIndex([0,1,3,12].index(r['cycle'] if r else 0))
        v=QVBoxLayout(d);v.addWidget(label('Co ma się wydarzyć?','title'));v.addWidget(title)
        form=QFormLayout();v.addLayout(form);form.addRow('Rodzaj',ks);form.addRow('Kiedy',row(dt,tm));form.addRow('Przypomnij wcześniej',before);form.addRow('Po oznaczeniu jako załatwione',cycle)
        warning = label("", "accent", True)
        warning.setObjectName("timeWarning")
        suggest = btn("", lambda: pick_time(), role="tag")
        suggest.setObjectName("nextTime")
        form.insertRow(2, row((warning, 1), suggest))

        def check_time(*_):
            conflicts, alternative = plan.time_conflicts(
                self.db, dt.date().toString("yyyy-MM-dd"), tm.time().toString("HH:mm"),
                ks.currentText(), r["id"] if r else None
            )
            warning.setVisible(bool(conflicts))
            suggest.setVisible(bool(alternative))
            if conflicts:
                names = ", ".join(conflicts[:2])
                warning.setText("Ten sam termin · " + names[:110] +
                                ("…" if len(names) > 110 or len(conflicts) > 2 else ""))
                warning.setToolTip("\n".join(conflicts))
            if alternative:
                suggest.setText("Wybierz " + alternative)
            return conflicts, alternative

        def pick_time():
            _, alternative = check_time()
            if alternative:
                tm.setTime(QTime.fromString(alternative, "HH:mm"))

        dt.dateChanged.connect(check_time)
        tm.timeChanged.connect(check_time)
        ks.currentIndexChanged.connect(check_time)
        check_time()
        cost=edit('Kwota w zł');extra=edit('Liczba dni przed terminem')
        if r:
            cost.setText('%.2f'%(r['cents']/100) if r['cents'] else '')
            extra.setText(r['extra'])
        form.addRow('Kwota za okres w zł',cost);form.addRow('Dodatkowe alarmy w dniach',extra)
        body=QPlainTextEdit();body.setPlaceholderText('Notatka');body.setPlainText(r['body'] if r else quote);body.setReadOnly(bool(r or seed));v.addWidget(body,1)
        v.addWidget(label('Sprawdź źródło i godzinę. Zapisany termin pojawi się także w archiwum.','mini',True))
        def apply():
            day=dt.date().toString('yyyy-MM-dd')
            money=plan.amount(cost.text());periods=plan.leads(extra.text())
            if check_time()[0] and not confirm(d, "Inny termin zaczyna się o tej samej godzinie. Zapisać oba?"):
                return
            ident=plan.put(self.db,title.text(),ks.currentText(),day,tm.time().toString('HH:mm'),before.value(),[0,1,3,12][cycle.currentIndex()],body.toPlainText(),path,r['id'] if r else None,r['anchor'] if r and r['day']==day else None)
            with self.db:
                self.db.execute('UPDATE dom_items SET cents=? WHERE id=?',(money,ident))
                self.db.execute('INSERT OR REPLACE INTO home_lead VALUES(?,?)',(ident,','.join(map(str,periods))))
            d.accept()
        v.addLayout(row(btn('Anuluj',d.reject),None,btn('Zapisz termin',apply,'Calendar','go')))
        ok=d.exec();d.deleteLater()
        if ok:self.mode.setCurrentIndex(0);self.search.clear();self.sync()
        return ok
    def sync(self):
        self.s.side.refresh()
        self.refresh()
        self.s.h.reload_archive()
        self.s.dashboard.refresh()

    def later(self, minutes=60):
        r=self.selected()
        if r['done']:raise ValueError('Wznów termin.')
        plan.snooze(self.db, r, minutes=minutes)
        self.sync()
    def finish(self):
        r=self.selected()
        if r['cycle'] and not confirm(self,'Zakończyć bieżący termin i wyznaczyć kolejny?'):return
        plan.complete(self.db,r);self.sync()
    def remove(self):
        r=self.selected()
        if not confirm(self,'Usunąć datę i przypomnienie? Wpis pozostanie w archiwum.'):return
        with self.db:self.db.execute("UPDATE dom_items SET day='' WHERE id=?",(r['id'],))
        self.sync()
    def ics(self):
        if not self.shown:raise ValueError('Lista jest pusta.')
        save(self,'Terminy','.ics',plan.ics(self.shown))
    def closeEvent(self,ev):
        if getattr(self,'watch',None):
            self.delay.stop();self.watch.deleteLater();self.watch=None
        if getattr(self.s.h.w,'ai_worker',None):ev.ignore();return
        super().closeEvent(ev)
def guarded_result(w,fn):return lambda data:guarded(w,lambda:fn(data))()

