"""One reviewed, cancellable export. SQLite and widgets stay on the main thread."""
from pathlib import Path
import json,re
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QWidget,QFileDialog,QFormLayout,QCheckBox,
    QScrollArea,QLineEdit,QComboBox,QPlainTextEdit,QPushButton)
from PySide6.QtCore import QUrl,Qt
from PySide6.QtGui import QDesktopServices
from ..office import launch_kit as kit,hub
from .dom_widgets import row,label,btn,guarded,notice
from . import comparison

def profile_for(st):
    return kit.load(st.s.store,st.workspace_id)

def start_export(start,parent,payload,estimate=False,remember=None):
    owner=start.h.w;pid=owner.project
    if getattr(owner,'ai_worker',None):raise ValueError('Poczekaj na zakończenie trwającej operacji.')
    folder=QFileDialog.getExistingDirectory(parent,'Gdzie zapisać nowy folder?')
    if not folder:return
    def job(c,p):return kit.export(folder,payload,c,p,estimate)
    def done(target):
        from .continue_work import remember as remember_files,file_menu
        from ..office.project_links import export_files
        files=export_files(target,0)
        remember_files(start,pid,files)
        if remember is not None and owner.project==pid:
            try:parent.persist(remember)
            except Exception:notice(parent,'Zapisano pliki. Profilu firmy nie udało się zapamiętać.')
        if parent.isVisible():parent.accept()
        result=QDialog(owner);result.setWindowTitle('Zapisano pliki')
        v=QVBoxLayout(result)
        v.addWidget(label('Zapisano '+str(len(list(target.iterdir())))+' plików','heading'))
        v.addWidget(label(str(target),'mini',True))
        summary=QPlainTextEdit();summary.setReadOnly(True)
        summary.setPlainText('Sprawdź kwoty i dołącz PDF do wiadomości. Nic nie wysłano.' if estimate else (target/'Przed publikacją.txt').read_text('utf-8-sig'))
        v.addWidget(summary)
        def reveal():
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(target))):notice(result,str(target))
        more=btn('Użyj dalej',lambda:file_menu(more,start,pid,files))
        more.setVisible(bool(files) and owner.project==pid)
        v.addLayout(row(btn('Zamknij',result.accept),None,more,btn('Otwórz folder',reveal,'FolderOpen','go')))
        result.resize(550,340);result.exec();result.deleteLater()
    comparison.run_job(owner,parent,'Zapis lokalny',job,done)

def estimate(start,prompt):
    from ..office.project_pack import cash
    project=start.h.w.project
    data=kit.adjusted(start.store,project,prompt)
    title,basis,before,after,pct,key=data
    d=QDialog(start.h.w);d.setWindowTitle('Kopia kosztorysu')
    v=QVBoxLayout(d)
    v.addWidget(label('Kosztorys  ·  '+title,'heading',True))
    v.addWidget(label(f'Zmiana cen jednostkowych o {pct}%   ·   {basis}','mini',True))
    preview=QPlainTextEdit();preview.setReadOnly(True)
    preview.setPlainText('\n'.join(f'{a.name}   ·   {cash(a.price)} → {cash(b.price)} zł   × {a.qty} {a.unit}' for a,b in zip(before,after)))
    v.addWidget(preview)
    v.addWidget(label('Razem    '+cash(sum(i.cost for i in before))+'  →  '+cash(sum(i.cost for i in after))+' zł','title'))
    v.addWidget(label('Nowy arkusz, PDF oraz szkic e-maila. Oryginał zostaje bez zmian. Nic nie wyślę.','mini',True))
    def save():
        if project!=start.h.w.project or data!=kit.adjusted(start.store,project,prompt):raise ValueError('Kosztorys zmienił się. Otwórz podgląd ponownie.')
        start_export(start,d,data,True)
    v.addLayout(row(btn('Anuluj',d.reject),None,btn('Zapisz kopię i ofertę',save,'Save','go')))
    d.resize(620,430);d.exec();d.deleteLater()

class KitDialog(QDialog):
    def __init__(self,start,prompt=''):
        super().__init__(start.h.w)
        self.start=start;self.pid=start.h.w.project
        self.saved=kit.load(start.store,self.pid)
        self.paths=[Path(p) for p in start.paths if Path(p).suffix.lower() in kit.IMAGES]
        self.logo=self.saved.get('_logo','')
        self.setWindowTitle('Wallfice   /   Materiały dla firmy')
        self.setObjectName('companyKit')
        self.resize(min(730,self.screen().availableGeometry().width()-55),min(540,self.screen().availableGeometry().height()-72))
        root=QVBoxLayout(self);root.setSpacing(10);root.setContentsMargins(18,16,18,16)
        root.addWidget(label('Materiały dla firmy','heading'))
        root.addWidget(label('Strona, logo, wizytówka, plakat, cennik, oferta, prezentacja, koszty i posty. Wszystko na tym komputerze.','mini',True))
        self.prompt=QLineEdit(prompt or self.saved.get('brief',''));self.prompt.setMaxLength(1400)
        self.prompt.setPlaceholderText('Nazwa firmy i rodzaj działalności')
        self.prompt.setAccessibleName('Opis firmy')
        root.addLayout(row((self.prompt,1),btn('Przygotuj',self.fill,'MessagesSquare','go')))
        self.prompt.returnPressed.connect(guarded(self,self.fill))
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);self.scroll.setFrameShape(QScrollArea.NoFrame)
        pad=QWidget();pad.setObjectName("kitForm");self.scroll.setWidget(pad);root.addWidget(self.scroll,1)
        v=QVBoxLayout(pad);v.setContentsMargins(11,10,12,9)
        self.fields={}
        def add(container,fields):
            form=QFormLayout();form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow);container.addLayout(form)
            for k,title,limit in fields:
                field=QLineEdit();field.setMaxLength(limit);field.setAccessibleName(title)
                self.fields[k]=field;form.addRow(title,field)
        add(v,[('brand','Nazwa',90),('line','Hasło',140),('location','Miejscowość',90),('phone','Telefon',23),('_mail','E-mail',120)])
        self.media=btn('Wybierz zdjęcie',self.picture,'FilePlus2')
        self.more=btn('Więcej ustawień',self.toggle,'Settings2')
        v.addLayout(row(self.media,None,self.more))
        self.details=QWidget();v.addWidget(self.details)
        extra=QVBoxLayout(self.details);extra.setContentsMargins(0,0,0,0)
        add(extra,[('intro','Opis',490)])
        self.color=QComboBox()
        for title,hue in [('Automatycznie',None),('Granat',223),('Zieleń',147),('Ciepły brąz',26),('Turkus',176),('Bordo',346),('Fiolet',270)]:self.color.addItem(title,hue)
        self.color.setAccessibleName('Kolor marki')
        self.logo_btn=btn('Zmień logo' if self.logo else 'Własne logo',lambda:self.picture(True))
        extra.addLayout(row(label('Kolor marki'),self.color,self.logo_btn,btn('Usuń logo',self.remove_logo)))
        self.offers=QPlainTextEdit();self.offers.setAccessibleName('Oferta i ceny');self.offers.setFixedHeight(104)
        extra.addWidget(label('Oddziel nazwę od ceny znakiem |. Każda pozycja w osobnym wierszu.','mini',True));extra.addWidget(self.offers)
        self.import_mode=QComboBox()
        self.import_mode.addItems(['Zastąp ofertę arkuszem','Zaktualizuj i zachowaj pozostałe'])
        self.import_mode.setAccessibleName('Sposób importu cennika')
        self.import_mode.setToolTip('Zastąpienie pozostawia wyłącznie wiersze z arkusza. Drugi tryb zachowuje także wcześniejsze pozycje.')
        extra.addLayout(row(self.import_mode,btn('Wczytaj cennik XLSX',self.import_xlsx),None))
        extra.addWidget(btn('Odłącz zdjęcie',self.clear_image))
        self.only=QCheckBox('Zapisz tylko wybrane materiały jako nową wersję')
        extra.addWidget(self.only)
        group=QWidget();choices=QVBoxLayout(group)
        choices.addWidget(label('Wybierz pliki do odtworzenia z aktualnych danych. Poprzedni folder zostanie zachowany. Poprawki naniesione poza Wallfice pozostaną tylko w poprzednim folderze.','mini',True))
        self.outputs={}
        for file in ('Oferta.pdf','Prezentacja.pptx','Strona.html','Oferta.docx','Cennik.pdf','Cennik i koszty.xlsx','Plakat.png','Wizytówka.png','Posty.txt','Logo.png'):
            box=QCheckBox(file);box.setChecked(len(self.outputs)<3)
            choices.addWidget(box);self.outputs[file]=box
        group.hide();extra.addWidget(group);self.only.toggled.connect(group.setVisible)
        self.details.hide();v.addStretch()
        self.status=label('','mini',True);root.addWidget(self.status)
        self.remember=QCheckBox('Zapamiętaj dane, logo i ofertę tylko w tym projekcie')
        self.remember.setChecked(bool(self.saved));root.addWidget(self.remember)
        root.addLayout(row(btn('Anuluj',self.reject),btn('Zapisz profil',self.save_profile,'Save'),None,btn('Wybierz folder i zapisz',self.export,'Save','go')))
        self.fill();self.describe()
        for b in self.findChildren(QPushButton):b.setAutoDefault(False)
        self.prompt.textEdited.connect(lambda *_:self.status.setText('Kliknij Przygotuj, aby odświeżyć treści po zmianie opisu.'))
    def check(self):
        if self.pid!=self.start.h.w.project:raise ValueError('Wróć do właściwego projektu.')
    def describe(self):
        self.media.setText('Zdjęcia · '+str(len(self.paths)) if self.paths else 'Wybierz zdjęcie')
        self.media.setToolTip('\n'.join(p.name for p in self.paths) or 'Dodaj zdjęcia do strony i pierwsze do plakatu')
    def picture(self,logo=False):
        paths=QFileDialog.getOpenFileNames(self,'Wybierz grafikę','','Zdjęcia (*.png *.jpg *.jpeg *.webp)')[0]
        if not paths:return
        if logo:
            from ..office.webcraft import photo
            self.logo=photo(Path(paths[0]),'Logo')[0];self.logo_btn.setText('Zmień logo')
        else:self.paths=list(map(Path,paths));self.describe()
    def clear_image(self):
        self.paths=[];self.describe()
    def remove_logo(self):
        self.logo='';self.logo_btn.setText('Własne logo')
    def import_xlsx(self):
        from ..office.web_projects import prices
        path=QFileDialog.getOpenFileName(self,'Kolumna A z nazwami, B z cenami','','Arkusz (*.xlsx)')[0]
        if not path:return
        incoming=prices(path)
        from .dom_widgets import confirm
        lines=[s.strip() for s in self.offers.toPlainText().splitlines() if s.strip()]
        from ..office.quality import price_plan
        previous=[(s.partition('|')[0].strip(),s.partition('|')[2].strip()) for s in lines]
        updated,diff=price_plan(previous,incoming,bool(self.import_mode.currentIndex()))
        changed=[(a,b,c,e) for a,b,c,e in diff if a!='Bez zmian']
        if previous and changed:
            from PySide6.QtWidgets import QMessageBox
            counts=' · '.join(f'{a} {sum(row[0]==a for row in changed)}' for a in dict.fromkeys(x[0] for x in changed))
            details='\n'.join(f'{a}   {b}    {c} → {e}' for a,b,c,e in changed)
            if len(changed)<=8:
                if not confirm(self,self.import_mode.currentText()+'?\n'+counts+'\n\n'+details+'\n\nPoprzednie pliki pozostaną bez zmian.'):return
            else:
                box=QMessageBox(self);box.setTextFormat(Qt.PlainText);box.setWindowTitle('Sprawdź cennik')
                box.setText(self.import_mode.currentText()+'?\n'+counts+'\nRozwiń szczegóły, aby sprawdzić każdą pozycję.')
                box.setDetailedText(details);yes=box.addButton('Zastosuj',QMessageBox.AcceptRole);box.addButton('Anuluj',QMessageBox.RejectRole);box.exec()
                if box.clickedButton()!=yes:return
        self.offers.setPlainText('\n'.join(n+' | '+p for n,p in updated))
        # Refresh only our initial copy. Never replace a custom description.
        if (not self.saved and self.fields['intro'].text()==getattr(self,'auto_intro',None)
                and not self.import_mode.currentIndex()):
            names=[name for name,price in updated[:3]]
            self.auto_intro='W ofercie znajdziesz '+(', '.join(names) if len(names)==1 else ', '.join(names[:-1])+' i '+names[-1])+'.'
            if len(self.auto_intro)>460:self.auto_intro='Zapoznaj się z aktualną ofertą i sprawdź ceny poniżej.'
            self.fields['intro'].setText(self.auto_intro)
        self.sample_offers=None
        self.status.setText(f'Wczytano cennik. Liczba pozycji w ofercie: {len(updated)}. Sprawdź listę przed zapisem.')
    def fill(self):
        from ..office.site_products import entries
        self.source=self.prompt.text().strip()
        self.prompt.setCursorPosition(0)
        self.page=kit.suggested(self.source,self.saved)
        if self.paths and not self.saved and not self.source:
            title=re.sub(r'[_-]+',' ',self.paths[0].stem).strip()[:65]
            if re.match(r'(?i)^(IMG|DSC|PXL|photo|image|zdjęcie|\d+)',title):title='Nowość'
            self.page.update(brand='Moja firma',line=title.capitalize(),intro='Poznaj szczegóły oferty i zapytaj o dostępność.')
        for k,f in self.fields.items():f.setText(self.page.get(k,''))
        self.offers.setPlainText('\n'.join(n+(' | '+p if p else '') for n,t,p in entries(self.page)))
        from ..office.intent import clean
        default=clean(self.fields['intro'].text())
        explicitly_given=default in clean(self.source)
        self.auto_intro=self.fields['intro'].text() if (not self.saved and not explicitly_given and any(clean(name) in default for name,_,_ in entries(self.page))) else None
        self.sample_offers=self.offers.toPlainText() if not self.saved.get('offers') else None
        self.color.setCurrentIndex(max(0,self.color.findData(self.saved.get('hue'))))
        self.status.setText('Sprawdź propozycje w „Więcej ustawień”. Brakujących danych kontaktowych nie pokażę.')
    def toggle(self):
        self.details.setVisible(self.details.isHidden())
        self.resize(self.width(),min(730 if self.details.isVisible() else 540,self.screen().availableGeometry().height()-72))
        self.more.setText('Mniej ustawień' if self.details.isVisible() else 'Więcej ustawień')
        self.scroll.ensureWidgetVisible(self.more)
    def data(self):
        from ..office import webcraft,site_products
        from ..office.intent import clean as clean_name
        self.check()
        if self.prompt.text().strip()!=self.source:
            self.fill();raise ValueError('Odświeżono projekt. Sprawdź propozycję i zapisz ponownie.')
        d=dict(self.page,**{k:f.text().strip() for k,f in self.fields.items()})
        d['_logo']=self.logo
        if not self.saved and d.get('brand')==self.page.get('brand') and clean_name(d.get('brand')) not in clean_name(self.source):
            d['_check_name']=True
        desc={n.casefold():t for n,t,p in site_products.entries(d)}
        rows=[]
        for line in self.offers.toPlainText().splitlines():
            if not line.strip():continue
            n,_,p=line.partition('|');n=n.strip();p=p.strip()
            if p and not site_products.PRICE.fullmatch(p):raise ValueError('Sprawdź cenę dla '+n+', np. 12,50 zł.')
            rows.append((n,desc.get(n.casefold(),''),p))
        d=site_products.set_rows(d,rows)
        d['_suggested']=bool(self.sample_offers and self.sample_offers==self.offers.toPlainText())
        if rows and 'offer' not in d['_order']:d['_order']=['offer',*d['_order']]
        hue=self.color.currentData()
        if hue is not None:d['_art']=dict(d['_art'],hue=hue);d['_button_hue']=hue
        profile={k:d[k] for k in self.fields}
        profile.update(hue=hue,_logo=self.logo,offers=rows,brief=d['brief'])
        webcraft.validate(webcraft.defaults(d),d['_mail'])
        return d,profile
    def persist(self,profile):
        prior=kit.load(self.start.store,self.pid)
        profile=dict(prior,**profile)
        state=json.loads(hub.get(self.start.store,self.pid,'atelier13') or '{}')
        brand=state.setdefault('0',{})
        for k in ('brand','line','phone','location','_mail'):
            if k in profile and (k not in brand or brand[k]==prior.get(k,'')):brand[k]=profile[k]
        hub.put(self.start.store,self.pid,'atelier13',json.dumps(state,ensure_ascii=False))
        hub.put(self.start.store,self.pid,'brand_local',json.dumps(profile,ensure_ascii=False))
        self.saved=profile;self.remember.setChecked(True)
        self.status.setText('Zapisano w bieżącym projekcie. Studio WWW użyje danych przy tworzeniu nowej strony.')
    def save_profile(self):
        self.persist(self.data()[1])
    def export(self):
        d,profile=self.data()
        if len(self.paths)>12:raise ValueError('Dodaj maksymalnie 12 zdjęć.')
        d['_local_paths']=self.paths[:]
        if self.only.isChecked():
            d['_deliver']=[k for k,x in self.outputs.items() if x.isChecked()]
            if not d['_deliver']:raise ValueError('Zaznacz co najmniej jeden materiał.')
        from ..office import intent,site_art
        d['_sample_color']=self.color.currentData() is None and not any(k in intent.clean(self.source) for k in site_art.HUES)
        start_export(self.start,self,d,remember=profile if self.remember.isChecked() else None)

def open_kit(start,prompt=''):
    if kit.route(prompt,start.paths)=='estimate':return estimate(start,prompt)
    dialog=KitDialog(start,prompt)
    try:dialog.exec()
    finally:dialog.deleteLater()
