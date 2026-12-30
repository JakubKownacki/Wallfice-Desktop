"""The complete launcher catalog; one key, one existing operation.

The catalog presents applets and editor families. Individual editing commands
stay in their editors; opening a tool never grants AI permission to run it.
"""
import json
from PySide6.QtCore import Qt,QEvent
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,
    QComboBox,QLineEdit,QScrollArea,QSizePolicy)
from .dom_widgets import label,btn,guarded
from .design.guides import GUIDES
from .design.library import read_list
from wallfice.office import hub
from .design import icons, motion, theme
from .word_icons import glyph

PROJECT_TOOLS={
 'project_question':('Zapytaj AI o projekt','MessageSquarePlus','Pytania i praca z dokumentami projektu'),
 'project_plan':('Plan AI','ListChecks','Zaplanuj zadanie z podglądem i zatwierdzeniem'),
 'project_memory':('Pamięć komputera','Search','Wyszukiwanie w lokalnych materiałach'),
 'project_mail':('Asystent poczty','MailCheck','Szkice odpowiedzi, terminy i analiza wiadomości'),
 'project_connections':('Foldery i poczta','FolderOpen','Dodaj lub odłącz foldery i konta. Synchronizacja poczty wymaga internetu'),
 'project_folder':('Dodaj folder do projektu','FolderOpen','Indeksuj wybrany folder'),
 'project_connect_mail':('Podłącz Gmail','MailCheck','Połączenie z kontem wymaga internetu i zgody'),
 'project_library':('Moje zapisane pliki','Files','Biblioteka dokumentów projektu'),
 'project_manage':('Projekty','FolderOpen','Wybierz lub utwórz projekt'),
 'project_calendar':('Kalendarz projektu','Calendar','Terminy i zdarzenia projektu'),
 'project_resume':('Wznów pracę','Repeat2','Ostatnia sesja i zapisane karty'),
 'project_cases':('Sprawy projektu','ListChecks','Zadania, źródła i decyzje'),
 'project_delivery':('Dostawy','ClipboardPaste','Kontrola dostaw i dokumentów'),
 'project_changes':('Historia zmian projektu','History','Historia źródeł i decyzji'),
 'project_automation':('Automatyzacje','Repeat2','Zadania cykliczne i zestawienia'),
 'project_roster':('Grafik pracy','Calendar','Zmiany i plan zespołu'),
 'project_rules':('Reguły automatyczne','Repeat2','Ustaw i sprawdź reguły'),
 'project_studio':('Studio dokumentów AI','FilePenLine','Narzędzia tworzenia i analizy'),
 'project_clients':('Kontrahenci','ContactRound','Kontakty i powiązania'),
 'project_finance':('Finanse i raport roczny','ChartNoAxesColumn','Zestawienia roku'),
 'project_offers':('Aktualizuj oferty','BriefcaseBusiness','Ceny, źródła i porównania'),
 'project_orders':('Koszyki zakupowe','ChartNoAxesColumn','Pełne koszty zakupu'),
 'project_quote':('Przygotuj pakiet oferty','FileText','Wycena i dokumenty dla klienta'),
 'project_estimate':('Kosztorys','Table2','Obliczenia na podstawie ofert'),
 'project_compare':('Porównaj oferty','Table2','Porównanie źródeł i warunków'),
 'project_result':('Wynik porównania ofert','FileText','Otwórz zapisany wynik'),
 'project_reports':('Raporty miesięczne','ChartNoAxesColumn','Raporty projektu'),
 'project_team':('Zespół','ContactRound','Tablica zadań i spraw'),
 'project_waiting':('Czekam na odpowiedź','Clock','Sprawy bez odpowiedzi'),
 'project_backup':('Kopia projektów','Save','Zapisz kopię lokalną'),
 'project_restore':('Przywróć kopię projektów','History','Otwórz kopię w osobnym profilu'),
 'project_profile':('Profil danych','Settings2','Wybierz profil przy następnym starcie'),
 'project_privacy':('Prywatność i tryb offline','Settings2','Ochrona, uprawnienia AI, szyfrowane kopie'),
 'project_update':('Aktualizacja Wallfice','RefreshCw','Informacja o bezpiecznej aktualizacji'),
 'project_help':('Znajdź rozwiązanie','Search','Szukaj odpowiedzi w materiałach'),
 'project_sort':('Porządkowanie folderu projektu','Files','Podgląd, przenoszenie i cofanie'),
 'project_setup':('Konfiguracja kosztorysu','Table2','Wybór źródeł i ustawień kosztorysu'),
 'project_text_size':('Rozmiar tekstu w projekcie','Settings2','Zwiększ lub zmniejsz tekst'),
}
# Every registered operation belongs to exactly one category. New operations
# must be explicitly classified instead of disappearing behind a hidden menu.
GROUPS=(
 ('Dokumenty i biuro',('docx','sheet','slides','blank_pdf','open','letter','cv','letters','versions_doc','merge','text_pdf','gift','project_library','project_studio')),
 ('PDF, zdjęcia i OCR',('pdf','doc','compare','pages','ocr','scan','mask','jpg','png','webp','portrait','retouch','cut','improve','picture_table')),
 ('Film, dźwięk i muzyka',('timeline','captions','video','mp4','mp3','fala','record','meeting','memories')),
 ('AI, nauka i tworzenie',('local_ai','project_question','project_plan','project_memory','project_help','learn','translate','quiz','reader','writer','code','explain')),
 ('Poczta i sprawy',('mail','project_mail','project_connections','project_connect_mail','project_folder','project_waiting','project_cases','project_delivery','project_team','project_changes','project_calendar','project_automation','project_rules','project_roster','project_manage','project_resume')),
 ('Finanse, umowy i zakupy',('brief','service','licence','law','archive','bill','receipts','expense','subs','returns','devices','project_clients','project_finance','project_offers','project_orders','project_quote','project_estimate','project_compare','project_result','project_reports','project_setup')),
 ('Pliki, bezpieczeństwo i system',('rescue','recover','trace','storage','find','cleanup','space','project_sort','names','zip','unzip','check','outbox','send_pack','clip','phone','casepack','visit','agenda','migrate','tomorrow','offline_kit','appearance','project_privacy','project_backup','project_restore','project_profile','project_update','project_text_size','actions','tools','history')),
)
def groups_for(all_tools):
    keys=[key for _,keys in GROUPS for key in keys]
    if len(keys)!=len(set(keys)):
        raise ValueError('Powtórzony klucz narzędzia')
    missing=set(all_tools)-set(keys)
    extra=set(keys)-set(all_tools)
    if missing or extra:
        raise ValueError(f'Niezgodny katalog narzędzi: brak {sorted(missing)}, nadmiar {sorted(extra)}')
    return GROUPS

EXTRA_ICONS = {
    'blank_pdf':'FilePlus2', 'letters':'MailCheck', 'versions_doc':'Files',
    'merge':'FileText', 'text_pdf':'FileOutput', 'gift':'PanelsTopLeft',
    'doc':'FileOutput', 'compare':'FileSearch', 'pages':'FileStack', 'ocr':'Scan',
    'scan':'Scan', 'mask':'Square', 'png':'Image', 'webp':'Image', 'cut':'Scissors',
    'improve':'Paintbrush', 'picture_table':'Table2', 'mp4':'Scissors', 'mp3':'Mic',
    'record':'Mic', 'meeting':'MessagesSquare', 'learn':'BookOpen',
    'translate':'CaseSensitive', 'explain':'MessageSquarePlus', 'bill':'Scan',
    'receipts':'Table2', 'expense':'ChartNoAxesColumn', 'returns':'Calendar',
    'recover':'History', 'storage':'Save', 'space':'Files', 'names':'FilePenLine',
    'zip':'Minimize2', 'unzip':'Expand', 'send_pack':'MailCheck', 'clip':'ClipboardPaste',
    'phone':'Link', 'visit':'BriefcaseBusiness', 'migrate':'Copy', 'tomorrow':'Clock',
    'offline_kit':'Save', 'appearance':'Palette', 'actions':'ListChecks',
    'tools':'Grid2X2', 'history':'History',
}

def metadata(key):
    from .launchpad import ALL,TOOLS
    if key in TOOLS:return TOOLS[key][:3]
    if key in PROJECT_TOOLS:return PROJECT_TOOLS[key]
    return (ALL[key],EXTRA_ICONS.get(key,'ChevronRight'),ALL[key])

def requirements(key):
    if key=='offline_kit':return 'Instalator Offline i zweryfikowany model GGUF'
    if key=='project_compare':return 'Dokumenty projektu i lokalny model Qwen'
    if key=='project_connect_mail':return 'Gmail • internet i zgoda'
    if key in ('phone',):return 'Zaufana sieć lokalna i zgoda'
    if key in ('mail','project_mail','project_connections'):return 'Lokalne kopie • synchronizacja wymaga sieci'
    if key in ('project_question','local_ai'):return 'Lokalny model Qwen i silnik llama.cpp'
    if key in ('project_plan','project_studio'):return 'Projekt • część działań wymaga modelu'
    if key=='record':return 'Nagrywanie ekranu lub głosu po potwierdzeniu zgody'
    if key in ('meeting',):return 'Nagrywanie wymaga mikrofonu • rozpoznawanie mowy lokalnie'
    if key in ('captions','timeline'):return 'Plik filmu lub dźwięku • automatyczne napisy z modeli lokalnych'
    if key=='translate':return 'Tłumaczenie PL i EN • modele lokalne'
    if key in ('pdf','compare','pages','ocr','scan','mask'):return 'Dokumenty PDF lub obrazy zależnie od operacji'
    if key.startswith('project_'):return 'Aktywny projekt lokalny'
    return 'Na komputerze'

class ToolCard(motion.HoverButton):
    """Native button semantics, full text for screen readers and two visible lines."""
    def __init__(self, key, start, group=0):
        from PySide6.QtCore import QSize
        name,art,desc=metadata(key)
        super().__init__(name)
        self.guide=GUIDES[key]
        self.setProperty("role","catalog")
        self.setAccessibleName(name)
        self.setAccessibleDescription(self.guide+" · "+requirements(key))
        self.setCursor(Qt.PointingHandCursor)
        self.setIconSize(QSize(23,23))
        self.setMinimumHeight(68)
        self.tone = icons.GROUP_COLOURS[group % len(icons.GROUP_COLOURS)]
        self.art = art
        self.setIcon(glyph(art, icons.INK))
        self.clicked.connect(guarded(self,lambda:start.run(key)))
        from PySide6.QtWidgets import QToolButton
        self.star = QToolButton(self)
        self.star.setObjectName("favoriteStar")
        self.star.setCheckable(True)
        self.star.setFixedSize(30, 30)
        self.star.setCursor(Qt.PointingHandCursor)
        self.star.setFocusPolicy(Qt.StrongFocus)
        self.set_favorite(False)

    def set_favorite(self, active):
        self.star.setChecked(active)
        self.star.setText("★" if active else "☆")
        prompt = "Usuń z ulubionych" if active else "Dodaj do ulubionych"
        self.star.setAccessibleName(prompt + " · " + self.text())
        self.star.setToolTip(prompt + "   Ctrl+D")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.star.move(self.width() - 38, (self.height() - 30) // 2)

    def sizeHint(self):
        from PySide6.QtCore import QSize
        m=self.fontMetrics()
        return QSize(max(340,m.horizontalAdvance(self.text())+111),max(62,m.height()*2+24))

    def paintEvent(self, ev):
        from PySide6.QtWidgets import QStyleOptionButton,QStylePainter,QStyle
        from PySide6.QtGui import QIcon,QColor
        from PySide6.QtCore import QRect
        opt=QStyleOptionButton()
        self.initStyleOption(opt)
        opt.text=""
        opt.icon=QIcon()
        painter=QStylePainter(self)
        painter.drawControl(QStyle.CE_PushButton,opt)
        c=theme.current()
        y=self.height()//2
        painter.setPen(Qt.NoPen)
        painter.setRenderHint(QStylePainter.Antialiasing)
        painter.save()
        painter.translate(31, y - 2*self.lift())
        painter.rotate(-6*self.lift())
        painter.setBrush(QColor(c.rail if c == theme.HIGH else self.tone))
        painter.drawRoundedRect(QRect(-19,-19,38,38),9,9)
        icon = glyph(self.art,c.accent) if c == theme.HIGH else self.icon()
        icon.paint(painter,QRect(-11,-11,22,22))
        painter.restore()
        width=max(0,self.width()-105)
        font=self.font()
        for title,txt in ((True,self.text()),(False,self.guide)):
            font.setBold(title)
            font.setPixelSize(max(font.pixelSize(),14 if title else 13))
            painter.setFont(font)
            m=painter.fontMetrics()
            painter.setPen(QColor(c.ink if title else c.muted))
            box=QRect(61,y-2-m.height() if title else y+2,width,m.height())
            painter.drawText(box,Qt.AlignLeft | Qt.AlignVCenter,m.elidedText(txt,Qt.ElideRight,width))
        painter.end()


ESSENTIALS = frozenset(('open','docx','sheet','slides','cv','pdf','scan','captions'))


class Catalog(QWidget):
    def __init__(self,start):
        super().__init__(start)
        from .launchpad import ALL
        self.start=start
        self.store = getattr(start, "store", None)
        self.groups=groups_for(ALL)
        self.buttons={}
        self.blocks=[]
        self.columns=2
        self.setObjectName('completeCatalog')
        root=QVBoxLayout(self);root.setContentsMargins(0,0,0,0);root.setSpacing(8)
        head=QHBoxLayout()
        head.addWidget(label('Wszystkie narzędzia','heading'),1)
        self.total=label('','mini');head.addWidget(self.total);root.addLayout(head)
        filters=QHBoxLayout()
        self.search=QLineEdit();self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName('Szukaj we wszystkich narzędziach')
        self.search.setPlaceholderText('Szukaj: MP3, OCR, umowy, poczta…')
        self.category=QComboBox();self.category.setAccessibleName('Kategoria narzędzi')
        self.category.addItem('Wszystkie kategorie')
        for title,_ in self.groups:self.category.addItem(title)
        if self.store is not None:
            self.category.addItems(['Ulubione','Ostatnio używane'])
        self.simple_index = self.category.count()
        self.category.addItem('Na początek')
        self.switch = btn('Pokaż wszystkie', self.toggle_simple)
        head.insertWidget(1, self.switch)
        filters.addWidget(self.search,1);filters.addWidget(self.category);root.addLayout(filters)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setMinimumHeight(48);self.scroll.setMaximumHeight(16777215)
        self.scroll.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
        content=QWidget();self.scroll.setWidget(content)
        content.setObjectName('surface');body=QVBoxLayout(content);body.setContentsMargins(6,5,6,6);body.setSpacing(9)
        for group,(title,keys) in enumerate(self.groups):
            section=QWidget();section.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Maximum)
            stack=QVBoxLayout(section);stack.setContentsMargins(0,0,0,0);stack.setSpacing(5)
            stack.addWidget(label(title,'accent'))
            grid=QGridLayout();grid.setSpacing(6)
            stack.addLayout(grid)
            for key in keys:
                name,art,desc=metadata(key)
                b=ToolCard(key,start,group)
                b.setObjectName('catalog_'+key)
                b.setToolTip(name+'\n'+GUIDES[key]+' · '+requirements(key)+'\nPrawy przycisk myszy — szybkie działania')
                if self.store is None:
                    b.star.hide()
                else:
                    b.setContextMenuPolicy(Qt.CustomContextMenu)
                b.customContextMenuRequested.connect(lambda pt,k=key:self.favorite(k,pt))
                b.star.clicked.connect(guarded(self, lambda k=key: self.toggle_favorite(k)))
                b.installEventFilter(self)
                b.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
                self.buttons[key]=b
            body.addWidget(section);self.blocks.append((section,grid,keys))
        body.addStretch();root.addWidget(self.scroll)
        self.empty=label('Nie znaleziono narzędzia. Zmień wyszukiwanie lub kategorię.','mini',True)
        root.addWidget(self.empty)
        self.info=label('Gwiazdka dodaje do ulubionych. Prawym przyciskiem myszy przypiszesz skrót na pulpicie.','mini',True)
        root.addWidget(self.info)
        self.info.setAccessibleName('Opis wybranego narzędzia')
        from PySide6.QtGui import QShortcut
        QShortcut("Ctrl+F",self,activated=self.focus,context=Qt.WidgetWithChildrenShortcut)
        self.search.textChanged.connect(self.refresh)
        self.category.currentIndexChanged.connect(self.refresh)
        self.search.returnPressed.connect(self.activate_first)
        self.refresh()
    def eventFilter(self,obj,event):
        kind=event.type()
        if kind == QEvent.KeyPress and event.key() == Qt.Key_D and event.modifiers() == Qt.ControlModifier:
            if not event.isAutoRepeat():
                self.toggle_favorite(obj.objectName()[8:])
            return True
        # A mouse press must not move its own target before the matching release.
        if kind==QEvent.FocusIn and event.reason()!=Qt.MouseFocusReason:
            self.scroll.ensureWidgetVisible(obj,2,2)
        if kind in (QEvent.Enter,QEvent.FocusIn) and hasattr(self,'info'):
            k=obj.objectName()[8:]
            if k in self.buttons:self.info.setText(GUIDES[k]+'   ·   '+requirements(k))
        return False

    def toggle_favorite(self, key):
        store = self.store
        if store is None:
            return
        pins = read_list(store, 0, 'favorite3')
        if key in pins:
            pins.remove(key)
        else:
            pins.append(key)
        hub.put(store, 0, 'favorite3', json.dumps(pins))
        self.buttons[key].set_favorite(key in pins)
        self.refresh()

    def favorite(self, key, pos):
        from PySide6.QtWidgets import QMenu
        card = self.buttons[key]
        menu = QMenu(self)
        favorite = menu.addAction("Usuń z ulubionych" if card.star.isChecked() else "Dodaj do ulubionych")
        slots = menu.addMenu("Szybkie działania na pulpicie")
        dashboard = self.start.dashboard
        choices = {}
        for i, current in enumerate(dashboard.keys):
            choice = slots.addAction(f"{i+1}.  {metadata(current)[0]}")
            choice.setEnabled(key != current)
            choices[choice] = i
        selected = menu.exec(card.mapToGlobal(pos))
        menu.deleteLater()
        if selected == favorite:
            self.toggle_favorite(key)
        elif selected in choices:
            i = choices[selected]
            dashboard.set_shortcut(key, i)
            self.info.setText(f"Na pulpicie w miejscu {i+1} jest teraz „{card.text()}”.")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Account for the longest translated label, icon, margins and scrollbar.
        width=max(b.sizeHint().width() for b in self.buttons.values())
        columns=2 if self.scroll.width() >= 2*width + 48 else 1
        if columns!=self.columns:
            self.columns=columns
            self.refresh()
    def toggle_simple(self):
        self.search.clear()
        self.category.setCurrentIndex(0 if self.category.currentIndex() == self.simple_index else self.simple_index)
        self.focus()

    def refresh(self,*_):
        from .launchpad import ALL,tool_results
        query=self.search.text();category=self.category.currentIndex()
        simple = category == self.simple_index
        self.switch.setText('Pokaż wszystkie' if simple else 'Na początek')
        self.search.setPlaceholderText('Szukaj we wszystkich narzędziach…' if simple else 'Szukaj: MP3, OCR, umowy, poczta…')
        if simple:
            category = 0
        from .personalize import starter
        special = starter(self.store, ESSENTIALS) if simple and not query.strip() else None
        if category>len(self.groups):
            special=read_list(self.store,0,'favorite3' if category==len(self.groups)+1 else 'local_actions')
        pins = set(read_list(self.store, 0, "favorite3")) if self.store is not None else set()
        state=(query,category,self.columns,frozenset(special or ()),frozenset(pins),simple)
        if getattr(self,'last_filter',None)==state:
            return
        self.last_filter=state
        self.visible_keys=[]
        candidates = [k for i, (_, keys) in enumerate(self.groups, 1)
                      if not category or special is not None or category == i
                      for k in keys if special is None or k in special]
        results, self.corrected = tool_results(query, candidates)
        matches = set(results)
        for k in results:
            if self.buttons[k].star.isChecked() != (k in pins):
                self.buttons[k].set_favorite(k in pins)
        # Retain the grid when a whole group is filtered out. Hiding the parent
        # is enough. Reflow individual buttons only if their positions change.
        for i,(section,grid,keys) in enumerate(self.blocks,1):
            if category and special is None and category!=i:
                section.hide()
                continue
            shown=tuple(k for k in keys if k in matches)
            if not shown:
                section.hide()
                continue
            previous=getattr(section,'positions',{})
            current={k:divmod(n,self.columns) for n,k in enumerate(shown)}
            for k,pos in previous.items():
                if current.get(k)!=pos:
                    grid.removeWidget(self.buttons[k])
                    if k not in current:self.buttons[k].hide()
            if not previous:
                for k in set(keys).difference(current):self.buttons[k].hide()
            grid.setColumnStretch(0,1)
            grid.setColumnStretch(1,int(self.columns==2))
            for k,pos in current.items():
                if previous.get(k)!=pos:
                    grid.addWidget(self.buttons[k],*pos)
                    self.buttons[k].show()
            section.positions=current
            section.show()
            self.visible_keys.extend(shown)
        prefix = "Podobne wyniki   ·   " if self.corrected else ""
        self.total.setText(prefix + f'{len(self.visible_keys)} / {len(ALL)}')
        self.empty.setVisible(not self.visible_keys)
        self.scroll.verticalScrollBar().setValue(0)
    def activate_first(self):
        if not self.corrected and len(self.visible_keys)==1:self.buttons[self.visible_keys[0]].click()
        elif self.visible_keys:
            b=self.buttons[self.visible_keys[0]];self.scroll.ensureWidgetVisible(b);b.setFocus()
    def focus(self):
        self.search.setFocus();self.search.selectAll()
