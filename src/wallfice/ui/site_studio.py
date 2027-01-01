"""Text editor, project snapshots and an offline HTML/CSS/JS designer."""
import re,html,json
from pathlib import Path
from lxml import html as lhtml
from .design.theme import bind as bind_theme, fit
from wallfice import DISPLAY_NAME
from PySide6.QtCore import Qt,QTimer,QUrl,QSignalBlocker
from .edit_actions import Timeline,project_buttons
from PySide6.QtGui import QSyntaxHighlighter,QColor,QFont,QShortcut,QKeySequence,QTextCursor,QDesktopServices
from PySide6.QtWidgets import (QWidget,QPlainTextEdit,QTextBrowser,QTabWidget,QSplitter,QComboBox,QLineEdit,
    QVBoxLayout,QHBoxLayout,QFileDialog,QInputDialog,QApplication,QLabel)
from wallfice.office import sites_local as sites,quick,hub
from .dom_widgets import STYLE,label,btn,row,save,guarded,confirm
from .site_panels import Designer
from wallfice.office import webcraft
from PySide6.QtWidgets import QStackedWidget

class Color(QSyntaxHighlighter):
    rules=[(r'[\w-]+(?=:)|\b(?:if|for|else|function|const|let|var|return|class|async|def|from|import|in|new)\b','#8bcafb'),
           (r'</?[a-zA-Z0-9!]+|[{}]','#71ecc3'),(r'#[a-fA-F0-9]{3,8}\b|\b\d+(px|em|rem|vw|vh|%)?','#ffc998'),
           (r"""("[^"]*"|'[^']*')""",'#f9d98e'),(r'//.*$|<!--.*?-->|/\*.*?\*/','#89a3b6')]
    def highlightBlock(self,text):
        for pattern,color in self.rules:
            for m in re.finditer(pattern,text[:1400]):self.setFormat(m.start(),len(m[0]),QColor(color))

class Source(QPlainTextEdit):
    def __init__(self):
        super().__init__();self.setTabStopDistance(32)
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.syntax=None
        self.setStyleSheet('background:#122335;color:#e3eff7;font:15px Consolas,monospace;padding:12px;border:0;border-radius:9px;selection-background-color:#37629a')
    def showEvent(self,event):
        super().showEvent(event)
        if self.syntax is None:
            with QSignalBlocker(self):
                self.syntax=Color(self.document())
                self.syntax.rehighlight()
    def keyPressEvent(self,ev):
        if ev.key()==Qt.Key_Tab and not ev.modifiers():self.insertPlainText('  ');return
        if ev.key()==Qt.Key_Return and not ev.modifiers():
            before=self.textCursor().block().text()[:self.textCursor().positionInBlock()]
            self.insertPlainText('\n'+re.match(r'\s*',before)[0]+('  ' if before.rstrip().endswith(('{',':')) else ''));return
        super().keyPressEvent(ev)

class LocalView(QTextBrowser):
    def loadResource(self,*_):return None

class Studio(QWidget):
    def __init__(self,start):
        super().__init__(start.h.w,Qt.Window);self.setWindowTitle(DISPLAY_NAME + "   /   Studio WWW");fit(self,1270,810,min_height=275)
        self.s=start;self.workspace_id=int(getattr(start.h.w,'project',0) or 0);self.setObjectName("dom");bind_theme(self,STYLE+"""
            QTabBar::tab{padding:10px 16px;background:#dfe9f0;color:#31506a}
            QTabBar::tab:selected{background:#122335;color:white} QTabWidget::pane{border:none}
            QLabel[role="heading"]{font-size:21px}""")
        self.tabs=QTabWidget();self.tabs.setTabsClosable(False);self.edits={};self.dirty=False;self.manual_change=False
        box=QVBoxLayout(self);box.setContentsMargins(9,8,9,8);box.setSpacing(6)
        from . import site_actions
        self.mode=btn("Edytuj kod",self.toggle,"Braces")
        self.mode.setVisible(hub.get(start.store,0,"ui_complexity","simple")!="simple")
        from .easy_start import BarTitle
        box.addLayout(row((BarTitle('Studio WWW'),1),site_actions.menu(self),btn('Nowy',self.reset_project,'FilePlus2'),btn("Otwórz",self.choose,"FolderOpen"),
            self.mode,btn("Sprawdź",self.audit,"ListChecks"),btn("Zapisz ZIP",lambda:self.export(),"FileStack","go")))
        from .easy_start import Brief
        self.prompt=Brief('code')
        self.applied_prompt=''
        self.generation=0
        self.refiner=None
        self.kind=QComboBox()
        self.kind.addItems(['Automatycznie']+list(sites.STYLES))
        self.kind.setAccessibleName("Rodzaj strony")
        self.palette=QComboBox()
        self.palette.addItems(list(sites.PALETTES))
        self.palette.setAccessibleName("Kolory strony")
        self.search=QLineEdit();self.search.setPlaceholderText("Znajdź w kodzie");self.search.setClearButtonEnabled(True)
        self.rep=QLineEdit();self.rep.setPlaceholderText("Zamień na…")
        self.search.returnPressed.connect(self.find)
        self.deferred = {}
        self.pages=QStackedWidget();box.addWidget(self.pages,1)
        self.designer=Designer(self);self.pages.addWidget(self.designer)
        advanced=QWidget();code=QVBoxLayout(advanced);code.setContentsMargins(0,0,0,0);self.pages.addWidget(advanced)
        code.addLayout(row((self.search,1),btn("Znajdź",self.find,"Search"),(self.rep,1),btn("Zamień",self.replace,"Replace"),
                          btn("Zapisz plik",self.single,"Save"),btn("Podgląd F5",self.browser,"Eye")))
        split=QSplitter();split.setMinimumHeight(115);code.addWidget(split);split.addWidget(self.tabs)
        self.view=LocalView();self.view.setOpenLinks(False);self.view.setOpenExternalLinks(False)
        self.view.setStyleSheet("border:0;background:white;padding:12px;border-radius:9px")
        split.addWidget(self.view);split.setSizes([630,530]);split.setStretchFactor(0,1);split.setStretchFactor(1,1)
        self.info=label("","mini",True);self.pos=label("","mini")
        self.project_name=""
        self.timeline=Timeline(budget=24_000_000)
        buttons=project_buttons(self,self.save_current,self.save_named,self.undo_design,
                                lambda:self.undo_design(True),self.designer.inputs.values())
        box.addLayout(row((self.info,1),self.pos,*buttons))
        self.pages.currentChanged.connect(self.materialize)
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(guarded(self,self.snapshot))
        for f in sites.FILES:self.editor(f)
        self.mail='';self.data=sites.plan('','Portfolio')
        self.tabs.currentChanged.connect(self.cursor)
        raw=hub.get(start.store,self.workspace_id,'site_scratch','')
        if raw:
            state=json.loads(raw);self.mail=state['mail'];self.data=state['copy']
            self.palette.setCurrentText(state['palette']);self.set_files(state['files'])
            self.applied_prompt=state.get('prompt','')
            self.prompt.setText(self.applied_prompt)
            self.dirty=True;self.manual_change=state.get('manual',True)
            if self.manual_change:self.mode.show();self.pages.setCurrentIndex(1);self.mode.setText('Projekt')
        else:self.set_files(sites.render(self.data,'Sosna'))
        self.base=(state.get('base') if raw else None) or (sites.render(self.data,self.palette.currentText(),self.mail) if self.manual_change else self.files())
        self.designer.load(self.data,self.mail)
        self.designer.canvas.first_use=not raw
        if not raw:
            self.info.setText('Opisz, jaką stronę chcesz utworzyć.')
        self.palette.currentIndexChanged.connect(self.designer.dirty)
        self.record(self.serialize())
        for key,fn in [('Ctrl+O',self.choose),
                       ('Ctrl+F',self.search_code),('F3',self.find),('F5',self.browser)]:
            QShortcut(QKeySequence(key),self,activated=guarded(self,fn))
        self.setAcceptDrops(True)
    def ensure(self):return self.designer.update_page()
    def save_current(self):
        from wallfice.office.web_projects import save_project
        if not self.ensure():return
        name=self.project_name or self.data['brand'].strip()[:90] or "Moja strona"
        self.snapshot()
        save_project(self.s.store,name,self.workspace_id)
        self.project_name=name
        self.info.setText("Zapisano lokalnie w Projektach · "+name)
    def save_named(self):
        from .site_actions import store
        if self.ensure():store(self)
    def search_code(self):
        if self.pages.currentIndex()==0:self.toggle()
        self.search.setFocus()
    def toggle(self):
        if not self.ensure():return
        idx=1-self.pages.currentIndex()
        self.mode.setVisible(bool(idx) or hub.get(self.s.store,0,'ui_complexity','simple')!='simple')
        self.pages.setCurrentIndex(idx);self.mode.setText("Projekt" if idx else "Edytuj kod")
        self.refresh()
    def audit(self):
        if not self.ensure():return
        from ..office.site_tasks import checks
        problems=webcraft.audit(self.files())+checks(self.data,self.mail)
        from .dom_widgets import notice
        notice(self,'Przed publikacją\n\n'+'\n'.join('• '+e for e in problems) if problems else 'Podstawowa kontrola HTML nie wykazała problemów. Sprawdź treści, zdjęcia, linki i dane kontaktowe w przeglądarce.')
    def reset_project(self):
        if not confirm(self,'Usunąć lokalny szkic i zacząć nowy projekt? Zapisane pliki na dysku pozostaną bez zmian.'):return
        from wallfice.office.web_projects import save_project
        if self.ensure():
            self.snapshot();save_project(self.s.store,'Przed nowym projektem',self.workspace_id)
        else:return
        self.stop_design()
        self.designer.instruction.clear()
        self.timer.stop()
        hub.put(self.s.store,self.workspace_id,'site_scratch','')
        hub.put(self.s.store,self.workspace_id,'site_last_preview','')
        for f in list(self.edits):
            if f not in sites.FILES:
                e=self.edits.pop(f);self.tabs.removeTab(self.tabs.indexOf(e));e.deleteLater()
        self.applied_prompt='';self.prompt.clear();self.search.clear();self.rep.clear();self.palette.setCurrentIndex(0);self.kind.setCurrentIndex(0);self.designer.initial.setCurrentIndex(0)
        self.dirty=False;self.timeline.clear();self.project_name="";self.mail='';self.data=sites.plan('','Portfolio')
        self.manual_change=False;self.pages.setCurrentIndex(0);self.mode.setText('Edytuj kod')
        self.designer.load(self.data,'');self.base=sites.render(self.data,'Sosna');self.set_files(self.base);self.designer.tabs.setCurrentIndex(0);self.prompt.setFocus()
        self.designer.canvas.first_use=True
        self.record(self.serialize())
        return True
    def editor(self,name):
        if name not in self.edits:
            edit=Source();self.edits[name]=edit;self.tabs.addTab(edit,name)
            edit.installEventFilter(self.edit_filter)
            edit.textChanged.connect(self.changed);edit.cursorPositionChanged.connect(self.cursor)
        return self.edits[name]
    def cursor(self,*_):
        if self.tabs.currentWidget():
            cur=self.tabs.currentWidget().textCursor()
            self.pos.setText(f"Wiersz {cur.blockNumber()+1}    Kolumna {cur.positionInBlock()+1}")
    def files(self):
        return {f:self.deferred[f] if f in self.deferred else e.toPlainText()
                for f,e in self.edits.items()}

    def materialize(self,index):
        # The designer and export work directly on source strings. Only the
        # code view needs Qt to lay out and highlight long inline images.
        if index != 1:
            return
        for name,source in self.deferred.items():
            if name in self.edits:
                with QSignalBlocker(self.edits[name]):
                    self.edits[name].setPlainText(source)
        self.deferred.clear()

    def set_files(self,files):
        self.deferred.clear()
        for f,t in files.items():
            editor=self.editor(f)
            if self.pages.currentIndex()==0 and len(t)>65536:
                self.deferred[f]=t
            else:
                with QSignalBlocker(editor):
                    editor.setPlainText(t)
        self.tabs.setCurrentIndex(0);self.cursor();self.refresh()
    def changed(self):
        if getattr(self,'closing',False):return
        self.designer.canvas.first_use=False
        self.dirty=True;self.manual_change=True;self.timer.start(420)
    def serialize(self):
        files=self.files()
        if sum(map(len,files.values()))>3_000_000:raise ValueError("Projekt jest za duży. Zapisz pliki oddzielnie.")
        return json.dumps({'prompt':self.applied_prompt,'files':files,'base':self.base if self.manual_change else None,'manual':self.manual_change,'copy':self.data,'mail':self.mail,'palette':self.palette.currentText()},ensure_ascii=False)
    def record(self,raw):
        self.timeline.record(raw,4*len(raw))
    def snapshot(self):
        self.timer.stop()
        self.designer.canvas.first_use=False
        raw=self.serialize()
        if not getattr(self,'preview_invalidated',False):
            hub.put(self.s.store,self.workspace_id,'site_last_preview','')
            self.preview_invalidated=True
        hub.put(self.s.store,self.workspace_id,'site_scratch',raw)
        if self.data['brand']!=getattr(self,'remembered_brand',None):
            self.remembered_brand=self.data['brand']
            hub.put(self.s.store,self.workspace_id,'site_last_brand',self.remembered_brand)
        self.record(raw)
        self.refresh()
    def refresh(self):
        if not self.pages.currentIndex():
            self.designer.canvas.load(self.data,self.palette.currentText(),self.mail)
            self.pos.clear()
            self.info.setText('Szkic projektu sprzed ręcznych zmian w kodzie. F5 pokazuje bieżącą stronę.' if self.manual_change else 'Zmiany zapisują się lokalnie. F5 otwiera pełny widok w przeglądarce.')
            return
        files=self.files();src=files['index.html'];css=files['style.css']
        try:
            if len(src)>500000:
                src=re.sub(r'data:image/(?:jpeg|png);base64,[a-zA-Z0-9+/=]+','',src)
            root=lhtml.fromstring(src[:500000],parser=lhtml.HTMLParser(no_network=True))
            for el in root.xpath('//head|//script|//style|//svg|//iframe|//object|//form|//img'):el.drop_tree()
            for el in root.iter():
                if isinstance(el.tag,str):el.attrib.clear()
            colors=re.findall(r'#[0-9a-fA-F]{6}\b',css)
            bg,ink=(colors[:2] if len(colors)>1 else ['#f4f7f8','#17374d'])
            def txt(x):return html.escape(' '.join(x.text_content().split()))
            sections=root.xpath('//header|//section|//footer')
            if sections:
                out=''
                for i,block in enumerate(sections):
                    dark=i%2==1;fg=bg if dark else ink
                    out+=f'<table width="100%" cellpadding="20" bgcolor="{ink if dark else bg}"><tr><td style="color:{fg}">'
                    for x in block.xpath('.//b|.//p|.//h1|.//h2|.//h3|.//a|.//small'):
                        size={'h1':30,'h2':23,'h3':17,'small':11}.get(x.tag,14)
                        v=txt(x)
                        out+=f'<div style="font-size:{size}px;font-weight:{600 if x.tag in ("h1","h2","h3","b") else 400};margin:6px;color:{fg}">{v}</div>'
                    out+='</td></tr></table>'
                self.view.setHtml(out)
            else:self.view.setPlainText(root.text_content())
        except Exception:self.view.setPlainText("Zacznij od nagłówka i akapitu w index.html.")
        self.info.setText("Szkic lokalny  ·  Po prawej podgląd tekstu. F5 pokazuje układ CSS i JavaScript w przeglądarce. ZIP zawiera trzy pliki strony.")
    def choose(self):
        f=QFileDialog.getOpenFileName(self,'Otwórz kod','','Kod (*.html *.htm *.css *.js *.py *.ts *.md *.json *.txt *.xml)')[0]
        if f:self.import_source(Path(f))
    def dragEnterEvent(self,ev):
        if ev.mimeData().hasUrls():ev.acceptProposedAction()
    def dropEvent(self,ev):
        paths=[Path(u.toLocalFile()) for u in ev.mimeData().urls() if u.isLocalFile()]
        if not paths:return
        def drop():
            if all(p.suffix.lower() in ('.png','.jpg','.jpeg','.webp') for p in paths):
                if len(paths)>12:raise ValueError('Wybierz do 12 zdjęć.')
                photos=[webcraft.photo(p,'Zdjęcie '+str(i)) for i,p in enumerate(paths,1)]
                if self.data.get('_art'):
                    self.revise('Dodaj galerię zdjęć',photos)
                else:
                    if not self.prompt.text():self.prompt.setText('Portfolio fotograficzne z galerią')
                    self.ai(photos=photos)
            else:
                if len(paths)>1:raise ValueError('Upuść jeden plik kodu lub do 12 zdjęć.')
                self.import_source(paths[0])
            ev.acceptProposedAction()
        guarded(self,drop)()
    def import_source(self,p):
        if not self.ensure():return
        self.pages.setCurrentIndex(1);self.mode.setText('Projekt')
        name={'.html':'index.html','.htm':'index.html','.css':'style.css','.js':'app.js'}.get(p.suffix.lower(),p.name)
        if p.stat().st_size>2500000:raise ValueError('Limit pliku źródłowego to 2,5 MB.')
        if name in self.edits and not confirm(self,'Zastąpić treść karty '+name+'? Oryginał na dysku pozostanie bez zmian.'):return
        src=p.read_text('utf-8-sig')
        if '\0' in src:raise ValueError("Wybierz tekst w UTF-8.")
        if len(self.edits)>14 and name not in self.edits:raise ValueError("Limit otwartych plików.")
        if sum(len(v) for k,v in self.files().items() if k!=name)+len(src)>2800000:raise ValueError('Brak miejsca w szkicu.')
        self.backup();e=self.editor(name);e.setPlainText(src);self.tabs.setCurrentWidget(e);self.snapshot()
    def single(self):
        if not self.ensure():return
        name=self.tabs.tabText(self.tabs.currentIndex())
        save(self,Path(name).stem,Path(name).suffix,self.files()[name].encode('utf-8'))
    def approve_export(self):
        from ..office.site_tasks import checks
        from PySide6.QtWidgets import QMessageBox
        issues=list(dict.fromkeys(checks(self.data,self.mail)+webcraft.audit(self.files())))
        if not issues:return True
        box=QMessageBox(self);box.setWindowTitle('Sprawdź przed udostępnieniem')
        box.setTextFormat(Qt.PlainText);box.setText('\n\n'.join('• '+str(x) for x in issues[:6]))
        if len(issues)>6:box.setDetailedText('\n'.join(issues))
        target=next((key for key,condition in [
            ('weburl',self.data.get('_download_expected') and not (self.data.get('weburl') or self.data.get('usburl'))),
            ('phone',self.data.get('_call') and not self.data.get('phone')),
            ('mail',not self.mail and (self.data.get('_request') or self.data.get('_art',{}).get('shop')))] if condition),None)
        fix=box.addButton({'weburl':'Wklej link do pliku','phone':'Dodaj telefon','mail':'Dodaj e-mail'}.get(target,'Wróć do edycji'),QMessageBox.ActionRole)
        go=box.addButton('Zapisz mimo to',QMessageBox.AcceptRole)
        box.addButton('Anuluj',QMessageBox.RejectRole);box.setDefaultButton(fix);box.exec()
        if box.clickedButton()==fix and target:
            self.pages.setCurrentIndex(0)
            self.designer.tabs.setCurrentIndex(3)
            if target=='weburl':self.designer.download_option.setChecked(True)
            field=self.designer.inputs[target]
            self.designer.tabs.currentWidget().ensureWidgetVisible(field)
            field.setFocus()
        return box.clickedButton()==go
    def export(self,standalone=False):
        if self.prompt.text() and self.prompt.text()!=self.applied_prompt:
            if not confirm(self,'Nowy opis nie został użyty. Zapisać stronę widoczną w podglądzie?'):return
        if not self.ensure():return
        self.snapshot()
        if not self.approve_export():return
        if standalone:
            result=save(self,'Moja strona','.html',sites.standalone(self.files()))
        else:
            result=save(self,'Moja strona','.zip',sites.archive(self.files()))
        if result:self.info.setText('Zapisano '+str(result))
    def browser(self,width=None):
        if not self.ensure():return
        if not confirm(self,'Uruchomić podgląd HTML i JavaScript w ograniczonej ramce w przeglądarce? Otwieraj wyłącznie zaufany kod.'):return
        p=quick.free_path(self.s.h.temp,'Podgląd','.html')
        q=sites.preview(self.files())
        if width:q=q.replace('width:100vw;',f'width:{width}px;margin:auto;')
        quick.write_new(p,q.encode('utf8'))
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(p))):raise ValueError("Nie można otworzyć przeglądarki.")
    def backup(self):
        if self.timer.isActive():self.snapshot()
    def undo_design(self,redo=False):
        if not self.ensure():return
        self.backup()
        def restore(raw):
            self.stop_design()
            state=json.loads(raw)
            active=self.tabs.tabText(self.tabs.currentIndex())
            for name in set(self.edits)-set(state['files']):
                e=self.edits.pop(name)
                self.tabs.removeTab(self.tabs.indexOf(e))
                e.deleteLater()
            self.data=state['copy']
            self.mail=state['mail']
            self.manual_change=state['manual']
            self.base=state['base'] or (sites.render(self.data,state['palette'],self.mail) if self.manual_change else dict(state['files']))
            with QSignalBlocker(self.palette):
                self.palette.setCurrentText(state['palette'])
            self.designer.load(self.data,self.mail)
            self.set_files(state['files'])
            if active in self.edits:self.tabs.setCurrentWidget(self.edits[active])
            self.dirty=True
            self.applied_prompt=state.get('prompt','')
            self.prompt.setText(self.applied_prompt)
            hub.put(self.s.store,self.workspace_id,'site_scratch',raw)
            self.remembered_brand=self.data['brand']
            hub.put(self.s.store,self.workspace_id,'site_last_brand',self.remembered_brand)
        if not self.timeline.move(redo,restore):
            self.info.setText("Brak zmian do ponowienia." if redo else "Brak zmian do cofnięcia.")
    def apply(self,data,mail=None,*,refining=False):
        if not self.ensure():return
        data.setdefault("_style",self.data.get("_style","Usługi"))
        if not data.get('_art') and self.designer.initial.currentIndex()>0:
            data=dict(data,_layout=self.designer.initial.currentText())
        new=sites.render(data,self.palette.currentText(),self.mail if mail is None else mail)
        if self.dirty and not refining and (self.manual_change or not data.get('_art')) and not confirm(self,"Wygenerować od nowa HTML, CSS i JS? Ręczne zmiany zastąpi nowy projekt. Można przywrócić poprzedni projekt."):return
        from wallfice.office.web_projects import save_project
        if self.dirty and not refining:
            self.snapshot();save_project(self.s.store,'Przed generowaniem',self.workspace_id)
        self.backup();self.data=data.copy();self.base=new
        if mail is not None:self.mail=mail
        self.manual_change=False;self.pages.setCurrentIndex(0);self.mode.setText('Edytuj kod')
        self.applied_prompt=self.prompt.text()
        self.designer.load(self.data,self.mail);self.set_files(new);self.dirty=True;self.snapshot()
        if not refining:
            self.designer.tabs.setCurrentIndex(0 if data.get('_art') else 1)
            self.designer.preview.verticalScrollBar().setValue(0)
        self.info.setText('Projekt gotowy. Możesz go edytować lub zapisać ZIP.')
        return True

    def request(self):
        text=self.prompt.text()
        if len(text)>1400:
            raise ValueError('Skróć opis strony do 1400 znaków.')
        return text

    def design(self):
        self.apply(sites.plan(self.request(),self.kind.currentText()),'')
    def stop_design(self):
        self.generation+=1
        if self.refiner is not None:
            self.refiner.cancel.set()
            self.refiner=None
        self.designer.stop.hide()
        self.info.setText('Zachowano bieżącą wersję strony.')

    def revise(self,command,photos=()):
        from ..office import site_edits
        from .site_actions import diff
        if not self.ensure():return False
        mode=site_edits.action(command)
        if mode in ('undo','redo'):
            self.undo_design(mode=='redo')
            return True
        source=self.data
        if photos:
            added=list(self.data.get('_photos',()))+list(photos)
            if len(added)>12:raise ValueError('W jednym projekcie można umieścić do 12 własnych zdjęć.')
            source=dict(self.data,_photos=added)
        data,summary=site_edits.apply(source,command)
        palette=self.palette.currentText()
        if mode=='color':data['_base_palette']=palette
        base=sites.render(data,palette,self.mail)
        self.stop_design()
        self.snapshot()
        files=diff(self,base) if self.manual_change else base
        if files is None:return False
        if sum(map(len,files.values()))>3_000_000:raise ValueError("Projekt jest za duży. Zmniejsz zdjęcia.")
        self.data=data
        self.base=base
        self.manual_change=files!=base
        self.dirty=True
        self.designer.load(data,self.mail)
        self.pages.setCurrentIndex(0)
        self.mode.setText('Edytuj kod')
        self.set_files(files)
        self.snapshot()
        if mode=='mobile' and not self.designer.canvas.mobile:self.designer.mobile()
        if mode=='gallery':
            bar=self.designer.preview.verticalScrollBar()
            QTimer.singleShot(100,self,lambda:bar.setValue(bar.maximum()))
        else:self.designer.preview.verticalScrollBar().setValue(0)
        from ..office.site_tasks import checks
        issues=checks(data,self.mail)
        self.info.setText((issues[0] if issues else summary)+'  ·  Cofnij Ctrl+Z')
        return True

    def ai(self,photos=()):
        from ..office.site_brief import compose
        from . import comparison
        prompt=self.request()
        from ..office.site_edits import action
        if action(prompt):
            self.prompt.setText(self.applied_prompt)
            return self.revise(prompt,photos)
        if not prompt:
            self.designer.tabs.setCurrentIndex(0)
            self.prompt.setFocus()
            self.info.setText('Opisz, jaką stronę chcesz utworzyć.')
            return
        if not self.ensure():
            return
        owner=self.s.h.w
        home=owner.store.home
        palette=self.palette.currentText()
        from ..office.launch_kit import load,apply_profile
        profile=load(self.s.store,self.workspace_id)
        draft=apply_profile(compose(prompt,photos=photos),profile,prompt)
        draft['_base_palette']=palette
        if not self.apply(draft,draft['_mail']):
            return
        self.stop_design()
        from ..ai.cpu import capacity
        if comparison.model_path(home).is_file() and 0<capacity()<3200*1024**2:
            self.info.setText('Projekt gotowy. Pominięto dodatkowe dopracowanie przez Qwen, bo jest mało wolnej pamięci.')
            return
        if not comparison.model_path(home).is_file():
            from ..office.site_tasks import checks
            issues=checks(draft,self.mail)
            self.info.setText('Automatycznie · bez modelu   /   '+(issues[0] if issues else 'Kliknij tekst lub zdjęcie, żeby je zmienić. F5 otwiera stronę.'))
            return
        if getattr(owner,'ai_worker',None):
            self.info.setText('Gotowy projekt lokalny. Model wykonuje inne zadanie.')
            return
        current=self.data
        project=owner.project
        generation=self.generation
        def job(cancel,progress):
            try:
                with comparison.server(home,cancel,progress) as engine:
                    return apply_profile(compose(prompt,engine,photos=photos),profile,prompt)
            except (OSError,ValueError,RuntimeError,TimeoutError):
                return None

        def done(result):
            if self.s.windows.get('code') is not self or self.generation!=generation:
                return
            self.refiner=None
            self.designer.stop.hide()
            if (owner.project!=project or current is not self.data or self.prompt.text()!=prompt
                    or self.palette.currentText()!=palette or self.manual_change or self.designer.pending):
                self.info.setText('Zachowano Twoje zmiany. Odpowiedź AI nie zastąpiła projektu.')
                return
            if result is None or not result.get('_ai'):
                self.info.setText('Model nie zwrócił pełnej odpowiedzi. Szybki projekt jest gotowy do zapisu.')
                return
            result['_base_palette']=palette
            self.apply(result,result['_mail'],refining=True)
            self.info.setText('Gotowe. Sprawdź przykładową ofertę i zdjęcia przed publikacją. F5 otwiera pełny widok.')

        self.info.setText('Pierwszy projekt gotowy. Qwen dopracowuje go lokalnie. Możesz już zacząć edycję.')
        comparison.run_job(owner,owner,'Studio WWW',job,lambda result: guarded(self,lambda: done(result))(),background=True)
        self.refiner=getattr(owner,'ai_worker',None)
        self.designer.stop.setVisible(self.refiner is not None)
    def find(self):
        e=self.tabs.currentWidget();q=self.search.text()
        if q and not e.find(q):
            e.moveCursor(QTextCursor.Start)
            if not e.find(q):self.info.setText("Nie znaleziono tekstu w tej karcie.")
    def replace(self):
        e=self.tabs.currentWidget();c=e.textCursor()
        if c.hasSelection() and c.selectedText()==self.search.text():c.insertText(self.rep.text())
        self.find()
    def closeEvent(self,ev):
        if not self.ensure() and not confirm(self,'Szkic zawiera niepoprawne pola. Porzucić ostatnie niezatwierdzone zmiany?'):ev.ignore();return
        if self.dirty:
            try:self.snapshot()
            except Exception:
                if not confirm(self,"Nie zapisano szkicu. Zamknąć bez zapisu?"):ev.ignore();return
        self.stop_design()
        if hasattr(self.s,'dashboard'):
            from .design.thumbnails import site_preview
            if self.dirty:
                try:site_preview(self)
                except Exception:pass
            self.preview_invalidated=False
            self.s.dashboard.refresh_files()
        self.closing=True
        self.timer.stop()
        self.designer.clock.stop()
        super().closeEvent(ev)
    def showEvent(self,event):
        self.closing=False
        super().showEvent(event)

