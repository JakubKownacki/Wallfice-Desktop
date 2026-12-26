"""Independent book editor. Only the GUI thread mutates the user's database."""
import copy,threading,uuid
from .design.theme import bind as bind_theme, fit
from PySide6.QtCore import Qt,QTimer,Signal
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QListWidget,QPlainTextEdit,QInputDialog,QCheckBox,QTabWidget,
    QSplitter,QDialog,QFormLayout,QComboBox,QLineEdit,QMenu,QMessageBox)
from PySide6.QtGui import QKeySequence,QShortcut
from wallfice.office import books,book_sample,quick,book_tools
from .dom_widgets import row,label,btn,edit,card,combo,num,guarded,notice,confirm,save,STYLE
from . import comparison

def area(hint):
    x=QPlainTextEdit();x.setPlaceholderText(hint);x.setMinimumHeight(52);return x
class Writer(QWidget):
    checkpoint=Signal(object)
    def __init__(self,start):
        super().__init__(start.h.w,Qt.Window)
        self.s=start;self.db=start.h.db;books.init(self.db);self.i=0;self.block=False;self.busy=False
        self.setWindowTitle('Wallfice   /   Pracownia książek');fit(self,1270,810);self.setObjectName('dom')
        bind_theme(self,STYLE+"""
        QPlainTextEdit#story{background:#fffcf6;color:#302d28;border:1px solid #e5dfd4;padding:20px;font:18px Georgia,serif;selection-background-color:#177460}
        QLineEdit#chapter{font-size:21px;font-weight:650;border:0;background:transparent;padding:5px}
        QLineEdit#book{background:#153348;color:white;font-size:18px;font-weight:650;padding:12px}
        QTabBar::tab{background:#e2ebef;color:#39576a;padding:10px;border-radius:4px}QTabBar::tab:selected{color:white;background:#13675e}
        QTabWidget::pane{background:white;border:1px solid #dde5e9;border-radius:9px}
        """)
        root=QVBoxLayout(self);root.setContentsMargins(17,15,17,14);root.setSpacing(10)
        self.state=label('','accent')
        export=btn('Eksportuj',self.export,'FileOutput','go')
        from .easy_start import BarTitle
        from .edit_actions import workspace
        from PySide6.QtWidgets import QSizePolicy
        local=btn('Zapisz',self.manual,'Save')
        save_as=btn('',self.save_copy,'SaveAs')
        undo=btn('',lambda:self.history(False),'Undo2')
        redo=btn('',lambda:self.history(True),'Redo2')
        root.addLayout(row((BarTitle('Pracownia książek'),1),btn('Moje książki',self.pick,'FolderOpen'),
                           btn('Nowa',self.new_book,'FileText'),local,save_as,undo,redo,export))
        self.state.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.focus_btn=btn('Skupienie',self.focus_mode)
        self.focus_btn.setToolTip('Ukryj lub pokaż panele • F11')
        root.addLayout(row((self.state,1),self.focus_btn,btn('Czytaj',self.read,'BookOpen'),
                           btn('Do dokumentu',lambda:self.to_editor('docx'),'FileText'),
                           btn('Do PDF',lambda:self.to_editor('pdf'),'FileOutput')))
        self.title=edit('Tytuł książki');self.title.setObjectName('book');self.title.setMaxLength(140)
        self.author=edit('Autor lub pseudonim');self.author.setMaxLength(120)
        root.addLayout(row((self.title,2),(self.author,1)))
        split=QSplitter()
        workspace(root,split)
        rail,side=card('card',12);rail.setMinimumWidth(212);rail.setMaximumWidth(310)
        side.addWidget(label('Rozdziały','title'));self.list=QListWidget();side.addWidget(self.list,1)
        side.addLayout(row(btn('+',self.add),btn('↑',lambda:self.move(-1)),btn('↓',lambda:self.move(1)),btn('Usuń',self.remove)))
        for j,t in enumerate(('Dodaj rozdział','Przesuń wyżej','Przesuń niżej','Usuń rozdział')):
            button=side.itemAt(2).layout().itemAt(j).widget();button.setToolTip(t);button.setAccessibleName(t)
        from .manuscript import menu
        side.addWidget(menu(self))
        side.addWidget(btn('Sprawdź książkę',self.check,'ListChecks'))
        from .book_map import browse
        side.addWidget(btn('Mapa i wyszukiwanie',lambda:browse(self),'FileSearch'))
        self.examples=btn('Książki przykładowe',lambda:None,'BookOpen')
        menu=QMenu(self.examples);self.examples.setMenu(menu)
        menu.addAction('Próbny nakład • opowieść o umowie',guarded(self,self.guide))
        menu.addAction('Cztery minuty ciszy • kryminał',guarded(self,self.demo))
        side.addWidget(self.examples)
        self.rail=rail
        QShortcut(QKeySequence('Ctrl+F'),self,activated=guarded(self,lambda:browse(self)))
        QShortcut(QKeySequence('F11'),self,activated=guarded(self,self.focus_mode))
        side.addWidget(btn('Usuń rękopis…',self.delete_book))
        split.addWidget(rail)
        page,paper=card('card',13);page.setMinimumWidth(335);split.addWidget(page)
        self.name=edit('Tytuł rozdziału');self.name.setObjectName('chapter');self.name.setMaxLength(160)
        self.lock=QCheckBox('Zablokuj')
        self.body=area('Pisz tutaj. Plan książki możesz wygenerować w panelu „Pomysł”.');self.body.setObjectName('story')
        paper.addLayout(row((self.name,1),self.lock));paper.addWidget(self.body,1)
        self.counter=label('','mini',True)
        paper.addLayout(row((self.counter,1),btn('Wersja',self.versions,'History')))
        self.tabs=QTabWidget();split.addWidget(self.tabs)
        self.tabs.setMinimumWidth(281);self.tabs.setMaximumWidth(390)
        def panel(name):
            w=QWidget();v=QVBoxLayout(w);v.setSpacing(7);v.setContentsMargins(12,13,12,13);self.tabs.addTab(w,name);return v
        v=panel('Pomysł')
        self.prompt=area('Np. Napisz kryminał o ostatnim seansie w starym kinie. Zakończenie ma zmienić znaczenie pierwszej sceny.')
        v.addWidget(label('O czym piszemy?','title'));v.addWidget(self.prompt,1)
        self.genre=combo(list(books.GENRES));self.tone=combo(books.TONES);self.voice=combo(books.VOICES)
        for t,x in [('Gatunek',self.genre),('Styl',self.tone),('Perspektywa',self.voice)]:
            v.addLayout(row(t,(x,1)))
        self.count=num(3,24,7);self.word_goal=num(160,4800,370);self.word_goal.setSingleStep(30)
        v.addLayout(row('Rozdziały w nowym planie',None,self.count))
        v.addLayout(row('Cel słów na rozdział',None,self.word_goal))
        v.addWidget(btn('Przygotuj plan z AI',lambda:self.ai('plan'),'ListChecks'))
        self.write_all=btn('Napisz książkę z AI',lambda:self.ai('all',self.b.get('destination','writer')),'PenLine','go')
        v.addWidget(self.write_all)
        v.addWidget(label('AI wymaga lokalnego modelu. Po przerwaniu wróć tutaj, aby dopisać puste rozdziały.','mini',True))
        v=panel('Fabuła')
        self.bible=area('Postaci, relacje, świat, chronologia i zasady.');self.ending=area('Tajemnica lub rozwiązanie. Widoczne tylko w pracowni.')
        v.addWidget(label('Pamięć książki','title'));v.addWidget(self.bible,2);v.addWidget(label('Prywatny finał','accent'));v.addWidget(self.ending,1)
        v.addWidget(label('Notatki pomagają w pisaniu kolejnych scen. Czytelnik nie zobaczy ich w eksporcie.','mini',True))
        v=panel('Scena')
        self.plan=area('Cel, przeszkoda i zmiana w rozdziale.');self.memo=area('Co wie każda postać po tej scenie?')
        self.review=area('Uwagi redaktora i własne polecenia do zmian.')
        for name,x in [('Plan rozdziału',self.plan),('Fakty do zapamiętania',self.memo),('Uwagi do redakcji',self.review)]:
            v.addWidget(label(name,'accent'));v.addWidget(x,1)
        v.addWidget(btn('Napisz ten rozdział',lambda:self.ai('write'),'PenLine','go'))
        v.addLayout(row(btn('Oceń z AI',lambda:self.ai('review')),btn('Przeredaguj',lambda:self.ai('revise'))))
        split.setSizes([225,637,335]);split.setStretchFactor(1,1)
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(guarded(self,self.flush))
        self.checkpoint.connect(self.commit)
        self.list.currentRowChanged.connect(self.switch)
        for field in [self.title,self.author,self.prompt,self.bible,self.ending,self.name,self.body,self.plan,self.memo,self.review]:
            field.textChanged.connect(self.dirty)
        for field in (self.tone,self.genre,self.voice):field.currentTextChanged.connect(self.dirty)
        self.word_goal.valueChanged.connect(self.dirty);self.lock.toggled.connect(self.freeze)
        from .edit_actions import bind
        self.writing_fields=(self.title,self.author,self.prompt,self.bible,self.ending,
                             self.name,self.body,self.plan,self.memo,self.review)
        bind(self,dict(save=local,save_as=save_as,undo=undo,redo=redo),self.writing_fields)
        rows=books.listing(self.db)
        self.show_book(books.load(self.db,rows[0][0]) if rows else books.new())
    def history(self,redo):
        from PySide6.QtWidgets import QApplication
        field=QApplication.focusWidget()
        if field not in self.writing_fields:field=self.body
        if not field.isReadOnly():
            if redo:field.redo()
            else:field.undo()
    def dirty(self,*_):
        if self.block:return
        self.state.setText('Zapisywanie…');self.stats();self.timer.start(550)
    def stats(self):
        n=len(self.body.toPlainText().split())
        total=n+sum(len(c['body'].split()) for j,c in enumerate(self.b['chapters']) if j!=self.i)
        ready=sum(bool(c['body'].strip()) for c in self.b['chapters'])
        self.counter.setText(f'{n} / {self.word_goal.value()} słów   ·   razem {total}')
        partial=ready or any(c.get('pending') for c in self.b['chapters'])
        self.write_all.setText('Wznów pisanie' if partial and ready<len(self.b['chapters']) else 'Napisz książkę z AI')
        self.write_all.setToolTip(f"Gotowe rozdziały: {ready} z {len(self.b['chapters'])}. Zapisane teksty pozostaną bez zmian.")
    def show_book(self,b,i=0):
        self.block=True;self.timer.stop();self.b=b;self.i=i
        for field,key in [(self.title,'title'),(self.author,'author')]:field.setText(b[key])
        for field,key in [(self.prompt,'prompt'),(self.bible,'bible'),(self.ending,'ending')]:field.setPlainText(b[key])
        for field,key in [(self.genre,'genre'),(self.tone,'tone'),(self.voice,'voice')]:field.setCurrentText(b[key])
        self.count.setValue(len(b['chapters']));self.word_goal.setValue(b['words'])
        self.list.clear()
        for j,c in enumerate(b['chapters']):self.list.addItem(self.caption(j,c))
        self.list.setCurrentRow(i);self.display();self.state.setText('Szkic lokalny')
    def caption(self,j,c):return f'{j+1:02}   '+c['name']+('   ◆' if c['lock'] else '')
    def display(self):
        self.block=True;c=self.b['chapters'][self.i]
        self.name.setText(c['name']);self.lock.setChecked(c['lock'])
        for field,key in [(self.body,'body'),(self.plan,'plan'),(self.memo,'memo'),(self.review,'review')]:field.setPlainText(c[key])
        if c.get('pending'):
            q=c['pending'];self.state.setText(f"Wstrzymano · {len(q['items'])}/{q['total']} fragmentów. Powtórz polecenie.")
        self.saved_body=c['body'];self.freeze();self.stats();self.block=False
    def freeze(self,*_):
        for f in (self.body,self.plan,self.memo,self.name):f.setReadOnly(self.lock.isChecked())
        self.dirty()
    def flush(self):
        if self.block:return
        self.timer.stop();b=self.b;c=b['chapters'][self.i]
        b.update(title=self.title.text().strip(),author=self.author.text(),prompt=self.prompt.toPlainText(),genre=self.genre.currentText(),tone=self.tone.currentText(),voice=self.voice.currentText(),words=self.word_goal.value(),bible=self.bible.toPlainText(),ending=self.ending.toPlainText())
        if self.saved_body and self.saved_body!=self.body.toPlainText():
            books.history(c);self.saved_body=''
        c.update(name=self.name.text(),body=self.body.toPlainText(),plan=self.plan.toPlainText(),memo=self.memo.toPlainText(),review=self.review.toPlainText(),lock=self.lock.isChecked())
        self.list.item(self.i).setText(self.caption(self.i,c))
        books.save(self.db,b);self.state.setText('Zapisano lokalnie')
    def manual(self):
        self.flush();self.saved_body=self.body.toPlainText()
    def save_copy(self):
        if self.busy:raise ValueError("Poczekaj na zakończenie pracy nad książką.")
        name,ok=QInputDialog.getText(self,"Zapisz jako","Tytuł kopii w Moich książkach",
                                     text=self.title.text()[:130]+" – kopia")
        if not ok:return
        if not name.strip() or len(name)>140:
            raise ValueError("Wpisz tytuł do 140 znaków.")
        self.flush()
        duplicate=copy.deepcopy(self.b)
        duplicate.update(id=uuid.uuid4().hex,title=name.strip())
        books.save(self.db,duplicate)
        self.show_book(duplicate,self.i)
        self.state.setText("Zapisano kopię w Moich książkach")
    def switch(self,i):
        if self.block or i<0 or i==self.i:return
        try:self.flush()
        except Exception as e:
            self.block=True;self.list.setCurrentRow(self.i);self.block=False;return notice(self,str(e))
        self.i=i;self.display()
    def pick(self):
        self.flush();rows=books.listing(self.db)
        titles=[f'{i+1}   ·   {r[1] or "Bez tytułu"}' for i,r in enumerate(rows)]
        k,ok=QInputDialog.getItem(self,'Moje książki','Wybierz rękopis',titles,0,False)
        if ok:self.show_book(books.load(self.db,rows[titles.index(k)][0]))
    def delete_book(self):
        if not confirm(self,'Usunąć cały bieżący rękopis i jego historię z profilu? Wyeksportowane pliki pozostaną na dysku.'):return
        self.timer.stop()
        with self.db:self.db.execute('DELETE FROM manuscripts WHERE id=?',(self.b['id'],))
        rows=books.listing(self.db)
        self.show_book(books.load(self.db,rows[0][0]) if rows else books.new())
    def add(self):
        self.flush();items=self.b['chapters']
        if len(items)>=24:raise ValueError('Maksymalnie 24 rozdziały w tej książce.')
        old=items.copy();items.insert(self.i+1,books.chapter('Nowa scena',''));book_tools.rearrange(self.b,old);self.show_book(self.b,self.i+1);self.flush()
    def remove(self):
        self.flush();items=self.b['chapters']
        if len(items)<2 or items[self.i]['lock']:raise ValueError('Zostaw jeden rozdział. Zablokowane rozdziały są chronione.')
        if confirm(self,'Usunąć ten rozdział wraz z jego historią?'):
            old=items.copy();items.pop(self.i);book_tools.rearrange(self.b,old);self.show_book(self.b,min(len(items)-1,self.i));self.flush()
    def move(self,d):
        self.flush();i=self.i;j=i+d;items=self.b['chapters']
        if 0<=j<len(items):
            old=items.copy();items[j],items[i]=items[i],items[j];book_tools.rearrange(self.b,old);self.show_book(self.b,j);self.flush()
    def versions(self):
        self.flush();c=self.b['chapters'][self.i]
        if not c['versions']:return notice(self,'Po zmianie istniejącego tekstu możesz przywrócić do sześciu wcześniejszych wersji.')
        if confirm(self,'Przywrócić poprzedni zapis tego rozdziału i zastąpić bieżącą wersję?'):
            books.restore(c);self.display();self.flush()
    def new_book(self,prompt='',count=7,goal=370,target='writer'):
        if self.timer.isActive():self.flush()
        if not prompt:
            prompt,ok=QInputDialog.getMultiLineText(self,'Nowa książka','Pomysł na książkę')
            if not ok:return
        draft=books.new(prompt,n=count)
        draft.update(words=goal,destination=target)
        self.show_book(draft);self.flush();self.tabs.setCurrentIndex(0)
    def resizeEvent(self,event):
        super().resizeEvent(event)
        narrow=self.width()<910
        if hasattr(self,"tabs") and getattr(self,"narrow",None)!=narrow:
            self.narrow=narrow
            if not getattr(self,"custom_panels",False):
                self.set_panels(narrow)

    def focus_mode(self):
        if self.busy:return
        self.custom_panels=True
        self.set_panels(not self.rail.isHidden())
        self.body.setFocus()

    def set_panels(self,hide):
        self.rail.setVisible(not hide);self.tabs.setVisible(not hide)
        self.focus_btn.setText('Rozdziały i AI' if hide else 'Skupienie')
    def guide(self):
        from ..office.print_run import sample
        if self.timer.isActive():self.flush()
        self.show_book(sample());self.flush();self.tabs.setCurrentIndex(2)
    def demo(self):
        if self.timer.isActive():self.flush()
        self.show_book(book_sample.sample());self.flush();self.tabs.setCurrentIndex(2)
    def check(self):
        from .manuscript import audit
        self.flush();issues=audit(self.b.get('cards',{}))+books.check(self.b)
        notice(self,'\n'.join(issues[:20]) if issues else 'Nie znaleziono pustych rozdziałów, powtórzonych długich zdań ani typowych braków. Sens i spójność fabuły sprawdź podczas lektury.')
    def read(self):
        self.flush();path=quick.free_path(self.s.h.temp,self.b['title'],'.epub')
        quick.write_new(path,books.export(self.b,'EPUB'))
        from .library_view import Reader
        r=self.s.open_window('reader',lambda:Reader(self.s));r.open(path)
    def export(self):
        self.flush();fmt,ok=QInputDialog.getItem(self,'Eksport książki','Format',['EPUB','PDF','DOCX','TXT'],0,False)
        if ok:
            if fmt=='PDF' and self.b.get('cover') and not confirm(self,'PDF do korekty ma tekstową stronę tytułową. Grafikę zachowają EPUB i DOCX. Kontynuować?'):return
            p=save(self,self.b['title'],'.'+fmt.lower(),books.export(self.b,fmt))
            if p:self.state.setText('Książka zapisana')
    def commit(self,event):
        b,i,signal,errors=event
        try:
            books.save(self.db,b);self.show_book(b,i);self.state.setText('Zapisano lokalnie')
        except Exception as exc:errors.append(str(exc))
        finally:signal.set()
    def to_editor(self, kind, manuscript=None):
        from .document_editor import show
        if manuscript is None:
            self.flush()
            manuscript = self.b
        if not all(ch["body"].strip() for ch in manuscript['chapters']):
            return notice(self,'Uzupełnij wszystkie rozdziały przed otwarciem w edytorze.')
        if not self.s.h.ready_to_open():
            return
        data = books.export(manuscript, kind.upper())
        self.s.h.change(False, False)
        show(self.s.h.w.office, kind, data, manuscript['title'])
        self.s.h.w.raise_()
        self.s.h.w.activateWindow()

    def ai(self,mode,target='writer'):
        project=self.s.h.w.project
        if self.busy:return
        n=self.count.value();self.flush();data=copy.deepcopy(self.b);i=self.i;current=data['chapters'][i]
        full=mode in ('plan','all')
        if not data['prompt'].strip() and mode in ('plan','all','write'):raise ValueError('Najpierw wpisz pomysł w zakładce Pomysł.')
        if mode in ('review','revise') and not current['body'].strip():raise ValueError('Wybierz rozdział z tekstem.')
        if mode in ('write','revise') and current['lock']:raise ValueError('Najpierw odblokuj rozdział.')
        if mode=='write' and current['body'] and not confirm(self,'Zapisać obecną wersję w historii i napisać rozdział od nowa?'):return
        home=self.s.store.home;w=self.s.h.w
        needs_plan=mode=='plan' or (mode=='all' and not data['bible'].strip() and not any(c['body'] for c in data['chapters']))
        if needs_plan:
            if any(c['lock'] for c in data['chapters']) or (mode=='plan' and (any(c['body'] for c in data['chapters']) or data['bible'])):
                if not confirm(self,'Utworzyć nowy projekt z innym planem? Bieżąca książka pozostanie na liście.'):return
                data['id']=uuid.uuid4().hex
            if len(data['chapters'])!=n:data['chapters']=books.new(n=n,g=data['genre'])['chapters']
        if mode=='all' and not needs_plan and not any(not c['body'].strip() and not c['lock'] for c in data['chapters']):
            raise ValueError('Nie ma pustych, odblokowanych rozdziałów. Redaguj wybraną scenę.')
        if getattr(w,'ai_worker',None):raise ValueError('Poczekaj na ukończenie bieżącej operacji.')
        if not comparison.model_path(home).is_file():
            comparison.settings(w)
            if not comparison.model_path(home).is_file():return
        self._before=current['body']
        def job(cancel,progress):
            def checkpoint(index):
                if cancel.is_set():raise InterruptedError('Zatrzymano pisanie.')
                sig=threading.Event();errors=[]
                preview=copy.deepcopy(data)
                if mode=='revise':preview['chapters'][index]['body']=self._before
                self.checkpoint.emit((preview,index,sig,errors))
                if not sig.wait(25) or errors:raise ValueError(errors[0] if errors else 'Nie potwierdzono zapisu rozdziału.')
            with comparison.server(home,cancel,progress) as engine:
                if needs_plan:
                    planned=books.outline(data,engine,progress);data.update(planned);checkpoint(0)
                if mode=='plan':return
                if full:
                    from ..ai.cpu import Pace
                    pace=Pace(sum(not c['lock'] and not c['body'].strip() for c in data['chapters']))
                    saved=0
                    eta=''
                    def writing(message):
                        progress(message+('   ·   '+eta if eta else ''))
                    for j,ch in enumerate(data['chapters']):
                        if not ch['lock'] and not ch['body'].strip():
                            if cancel.is_set():raise InterruptedError('Przerwano pisanie.')
                            books.generate(data,j,engine,writing,checkpoint=checkpoint);checkpoint(j)
                            saved+=1
                            eta=pace.saved(len(ch['body'].split()),saved)
                            if eta:progress(eta)
                else:
                    result=books.generate(data,i,engine,progress,mode,current['review'],checkpoint)
                    if mode=='review':current['review']=result
                    if mode=='revise':return data
                    checkpoint(i)
        def complete(result):
            if mode=='revise':
                d=QDialog(self);d.setWindowTitle('Propozycja redakcji  ·  porównaj tekst');d.resize(980,640)
                v=QVBoxLayout(d);pair=QHBoxLayout();v.addLayout(pair)
                for txt in (self._before,result['chapters'][i]['body']):
                    field=QPlainTextEdit();field.setPlainText(txt);field.setReadOnly(True);pair.addWidget(field)
                v.addLayout(row(btn('Zostaw oryginał',d.reject),None,btn('Zastosuj wersję z prawej',d.accept,'Save','go')))
                if d.exec():
                    books.save(self.db,result);self.show_book(result,i)
                d.deleteLater()
            if mode=='all' and target in ('docx','pdf'):
                if self.s.h.w.project != project or self.s.h.w.store is not self.s.store:
                    return notice(self,'Projekt się zmienił. Rękopis zachowano w Pracowni książek.')
                if any(not c['body'].strip() for c in data['chapters']):
                    return notice(self,'Nie wszystkie rozdziały mają tekst. Sprawdź zapisany rękopis.')
                issues = books.check(data,generated=True)
                if issues and not confirm(self,"Szkic wymaga redakcji.\n"+"\n".join(issues[:6])+
                        "\nOtworzyć roboczą kopię mimo uwag? Oryginał zostaje w Pracowni książek."):
                    self.state.setText("Szkic zapisany · sprawdź uwagi w Pracowni książek")
                    return
                try:
                    self.to_editor(target, data)
                except Exception:
                    return notice(self,'Nie udało się otworzyć kopii. Rękopis pozostał w Pracowni książek. Spróbuj eksportu.')
            self.tabs.setCurrentIndex(2 if mode!='plan' else 1)
            if mode=='plan':
                self.state.setText('Plan gotowy. Wybierz Pomysł, aby rozpocząć pisanie.')
            elif mode=='all':
                total=sum(len(c['body'].split()) for c in data['chapters'])
                warnings = books.check(data,generated=True)
                note = f"{len(warnings)} uwag do sprawdzenia" if warnings else "sprawdź spójność tekstu"
                self.state.setText(f"Szkic · {total} słów · {note}")
            else:self.state.setText('Zapisano lokalnie')
        comparison.run_job(w,self,'Pracownia książek',job,complete)
        if getattr(w,'ai_worker',None):
            self.busy=True
            for field in self.findChildren(QWidget):
                if field.parentWidget() is self and not isinstance(field,QDialog):
                    if field.isEnabled():field.setProperty('restoreAfterWrite',True);field.setEnabled(False)
            w.ai_worker.finished.connect(self.finished)
    def finished(self):
        self.busy=False
        for field in self.findChildren(QWidget):
            if field.property('restoreAfterWrite'):field.setEnabled(True);field.setProperty('restoreAfterWrite',False)
        if self.b['chapters'][self.i].get('pending'):self.state.setText('Zapisano fragmenty. Powtórz polecenie, aby wznowić.')
    def closeEvent(self,ev):
        if self.busy:ev.ignore();return
        try:
            if self.timer.isActive():self.flush()
        except Exception as e:notice(self,str(e));ev.ignore();return
        super().closeEvent(ev)

