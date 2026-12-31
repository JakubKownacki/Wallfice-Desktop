"""Guided entry for creative tools. Keep editable legacy formats on disk."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QLineEdit, QPlainTextEdit,
    QDialogButtonBox, QTabWidget, QScrollArea, QWidget, QListWidget, QHBoxLayout)
from .dom_widgets import label, btn, row, confirm
from .design.theme import fit




class BarTitle(QWidget):
    """Give the actions priority over a title already present in the window frame."""
    def __init__(self, text, role='heading'):
        from PySide6.QtWidgets import QSizePolicy
        super().__init__()
        self.caption = label(text, role)
        self.caption.setParent(self)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def sizeHint(self):
        return self.caption.sizeHint()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        size = self.caption.sizeHint()
        self.caption.setVisible(self.width() >= size.width())
        self.caption.setGeometry(0, 0, self.width(), self.height())


class Brief(QPlainTextEdit):
    def __init__(self, kind, value=''):
        super().__init__()
        self.kind = kind
        self.setTabChangesFocus(True)
        self.setFixedHeight(94 if self.screen().availableGeometry().height()<700 else 112)
        self.setAccessibleName({'slides':'Temat i odbiorcy', 'cv':'Doświadczenie i umiejętności',
                                'code':'Opis strony'}[kind])
        self.setPlaceholderText({'slides':'O czym opowiesz i komu? Wklej też swoje notatki.',
            'cv':'Jakiej pracy szukasz? Co robisz dobrze? Pomiń dane kontaktowe.',
            'code':'Dla kogo jest strona? Wpisz nazwę i opisz ofertę.'}[kind])
        self.setPlainText(value)

    def setText(self, value):
        self.setPlainText(value)

    def text(self):
        return self.toPlainText().strip()


def ai_hint(start):
    from .comparison import model_path
    if model_path(start.store.home).is_file():
        return 'Lokalne AI jest gotowe. Sprawdź treść przed udostępnieniem.'
    return 'Aby używać AI, dodaj model w ustawieniach. Ręczna edycja działa offline.'


def section(tabs, name):
    scroll = QScrollArea()
    scroll.setFrameShape(QScrollArea.NoFrame)
    scroll.setWidgetResizable(True)
    area = QWidget()
    area.setObjectName("proof")
    scroll.setWidget(area)
    body = QVBoxLayout(area)
    body.setContentsMargins(10, 10, 10, 10)
    body.setSpacing(8)
    tabs.addTab(scroll, name)
    return body


def records(raw, key):
    """Preserve existing free text until a user explicitly changes an entry."""
    import re
    return [s.strip() for s in re.split(r'\n' if key == 'pages' else r'\n\s*\n', raw) if s.strip()]


class Entries(QDialog):
    def __init__(self, parent, key, raw):
        super().__init__(parent)
        self.slide = key == 'pages'
        self.sep = '\n' if self.slide else '\n\n'
        self.setWindowTitle({'pages':'Slajdy po okładce', 'jobs':'Doświadczenie', 'school':'Wykształcenie'}[key])
        fit(self, 780, 500)
        self.items = records(raw, key)
        self.active = -1
        box = QVBoxLayout(self)
        box.addWidget(label(self.windowTitle(), 'title'))
        split = QHBoxLayout()
        box.addLayout(split, 1)
        left = QVBoxLayout()
        self.list = QListWidget()
        self.list.setAccessibleName(self.windowTitle())
        self.list.setMinimumWidth(140)
        left.addWidget(self.list)
        left.addWidget(btn('Dodaj slajd' if self.slide else 'Dodaj wpis', self.append, role='go'))
        left.addLayout(row(btn('Wyżej', lambda: self.move(-1)), btn('Niżej', lambda: self.move(1))))
        left.addWidget(btn('Usuń slajd' if self.slide else 'Usuń wpis', self.remove))
        split.addLayout(left, 2)
        form = QVBoxLayout()
        split.addLayout(form, 3)
        titles = ['Tytuł slajdu'] if self.slide else ['Okres', 'Stanowisko' if key == 'jobs' else 'Kierunek',
                                                      'Firma' if key == 'jobs' else 'Szkoła']
        self.fields = []
        for title in titles:
            edit = QLineEdit()
            edit.setAccessibleName(title)
            from PySide6.QtGui import QRegularExpressionValidator
            from PySide6.QtCore import QRegularExpression
            edit.setValidator(QRegularExpressionValidator(QRegularExpression(r'[^|]*'),edit))
            form.addWidget(label(title, 'accent'))
            form.addWidget(edit)
            self.fields.append(edit)
        self.body = QPlainTextEdit()
        self.body.setTabChangesFocus(True)
        self.body.setAccessibleName('Treść' if self.slide else 'Opis')
        form.addWidget(label(self.body.accessibleName(), 'accent'))
        form.addWidget(self.body, 1)
        self.error = label('', 'mini', True)
        box.addWidget(self.error)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText('Zastosuj')
        buttons.button(QDialogButtonBox.Cancel).setText('Anuluj')
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        box.addWidget(buttons)
        self.list.currentRowChanged.connect(self.select)
        for field in [*self.fields, self.body]:
            field.textChanged.connect(self.update_entry)
        self.reset(0) if self.items else self.append()

    def caption(self, i):
        parts = self.items[i].splitlines()
        name = parts[0].split('|')[0 if self.slide else min(1, parts[0].count('|'))].strip() if parts else ''
        return f'{i + 1}   {name or "Nowy wpis"}'

    def reset(self, index):
        self.active = -1
        self.list.clear()
        for i in range(len(self.items)):
            self.list.addItem(self.caption(i))
        self.list.setCurrentRow(index)
        if not self.items:
            self.select(-1)

    def select(self, index):
        self.active = -1
        raw = self.items[index] if index >= 0 else ''
        header, _, desc = raw.partition('\n')
        parts = header.split('|', 1 if self.slide else 2)
        for field, part in zip(self.fields, parts + [''] * 3):
            field.setEnabled(index >= 0)
            field.setText(part.strip())
        self.body.setEnabled(index >= 0)
        self.body.setPlainText(parts[-1].strip() if self.slide and len(parts) == 2 else desc)
        self.active = index

    def update_entry(self):
        if self.active < 0:
            return
        text = self.body.toPlainText().strip()
        fields = [f.text().strip() for f in self.fields]
        if self.slide:
            fields.append(' '.join(text.splitlines()))
        if not self.slide:
            import re
            text = re.sub(r'\n\s*\n', '\n', text)
        self.items[self.active] = ' | '.join(fields) + ('\n' + text if text and not self.slide else '')
        self.list.item(self.active).setText(self.caption(self.active))
        self.error.clear()

    def append(self):
        if self.slide and len(self.items) >= 60:
            self.error.setText('W tej prezentacji jest już 60 slajdów treści.')
            return
        self.items.append('')
        self.reset(len(self.items) - 1)
        self.fields[0].setFocus()

    def remove(self):
        if self.active >= 0:
            i = self.active
            del self.items[i]
            self.reset(min(i, len(self.items) - 1))

    def move(self, step):
        i = self.active
        j = i + step
        if i >= 0 and 0 <= j < len(self.items):
            self.items[i], self.items[j] = self.items[j], self.items[i]
            self.reset(j)

    def accept(self):
        for i, raw in enumerate(self.items):
            line = raw.partition('\n')[0]
            title, _, body = line.partition('|')
            if self.slide and (not title.strip() or not body.strip()):
                self.list.setCurrentRow(i)
                self.error.setText('Dodaj tytuł i treść lub usuń pusty slajd.')
                return
            if not self.slide and not line.replace('|', '').strip():
                self.list.setCurrentRow(i)
                self.error.setText('Wpisz okres, nazwę albo stanowisko lub usuń pusty wpis.')
                return
        super().accept()


def slide_notes(text):
    """Use one title and an editable slide for each nonempty note. No generated facts."""
    import re
    lines=[line.strip() for line in text.splitlines() if line.strip()]
    if len(lines)<2:
        raise ValueError('W pierwszym wierszu wpisz tytuł. Poniżej dodaj po jednej notatce na slajd.')
    if len(lines)>61 or len(lines[0])>220 or len(text)>28000:
        raise ValueError('Wpisz do 60 notatek, tytuł do 220 znaków i łącznie do 28 000 znaków.')
    result=[]
    for i, line in enumerate(lines[1:], 1):
        parts=re.split(r'\s*(?:\||: )\s*|\s+[—–]\s+',line,maxsplit=1)
        if len(parts)==2 and all(parts):
            title,body=parts
        else:
            title,body=f'Punkt {i}',line
        result.append(f'{title} | {body}')
    return {'name':lines[0], 'pages':'\n'.join(result)}


def edit_entries(parent, key, index=None):
    field = parent.inputs[key]
    dlg = Entries(parent, key, field.toPlainText())
    if index is not None and 0<=index<len(dlg.items):dlg.list.setCurrentRow(index)
    if dlg.exec():
        field.setPlainText(dlg.sep.join(dlg.items))
        if key == 'pages':
            parent.index = max(0, dlg.active + 1)
        parent.render()
    dlg.deleteLater()


# Only actions which accept input here get a parameter field. For other tools
# the guide describes the existing editor, including any required confirmation.
INPUT_FIELDS = {
    'slides': 'Temat, odbiorcy i liczba slajdów',
    'gift': 'Temat lub materiał',
    'cv': 'Dane i prawdziwe doświadczenie',
    'code': 'Nazwa strony i oferta',
    'docx': 'Co chcesz napisać?',
    'sheet': 'Co ma zawierać arkusz?',
    'project_estimate': 'Ilości i stawki',
    'translate': 'Tekst do tłumaczenia',
    'find': 'Nazwa lub fragment tekstu',
    'quiz': 'Materiał do quizu',
    'learn': 'Materiał do powtórki',
    'text_pdf': 'Tekst dokumentu',
    'merge': 'Treść do dokumentu',
    'meeting': 'Notatki ze spotkania',
}
CREATIVE = {'slides','cv','gift','code','docx','sheet','project_estimate'}


class Guide(QDialog):
    def __init__(self, start, key=None):
        from .dom_widgets import STYLE, card
        from .design.theme import bind
        from .tool_catalog import groups_for
        from .launchpad import ALL
        from PySide6.QtWidgets import QComboBox
        super().__init__(start)
        self.start = start
        self.setWindowTitle('Wallfice   /   Asystent')
        self.setObjectName('dom')
        bind(self, STYLE)
        fit(self, 890, 610, min_height=275)
        self.groups = groups_for(ALL)
        self.drafts = {}
        self.key = None
        self.insert = False
        self.corrected = False
        root = QVBoxLayout(self)
        root.setContentsMargins(18,16,18,16)
        root.setSpacing(12)
        root.addWidget(label('Co chcesz zrobić?', 'heading', True))
        self.search = QLineEdit()
        self.search.setAccessibleName('Szukaj zadania')
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText('Wyszukaj narzędzie lub opisz zadanie')
        self.flash = False
        self.study_paths = list(start.paths)
        self.setAcceptDrops(True)
        self.search.setAcceptDrops(False)
        self.category = QComboBox()
        self.category.setAccessibleName('Kategoria narzędzi')
        self.category.addItems([f'Wszystkie narzędzia ({len(ALL)})']+[n for n,_ in self.groups])
        root.addLayout(row((self.search,1), self.category))
        main = QHBoxLayout()
        root.addLayout(main,1)
        self.list = QListWidget()
        self.list.setAccessibleName('Wybierz zadanie')
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.ElideRight)
        self.list.setMinimumWidth(166)
        main.addWidget(self.list, 4)
        scroll = QScrollArea()
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setWidgetResizable(True)
        main.addWidget(scroll,6)
        self.content, body = card('card',14)
        scroll.setWidget(self.content)
        self.group = label('', 'accent',True)
        self.title = label('', 'title',True)
        self.step = label('', '',True)
        self.needs = label('', 'mini',True)
        self.what = label('', 'accent',True)
        self.text = QPlainTextEdit()
        self.text.setTabChangesFocus(True)
        self.text.setFixedHeight(90)
        self.text.setAcceptDrops(False)
        self.add_study = btn("Dodaj dokument", self.pick_study, 'FolderOpen')
        self.clear_study = btn("Wyczyść", lambda: self.set_study([]))
        for w in (self.add_study,self.clear_study):
            w.setAutoDefault(False)
            w.hide()
        self.study_row=QWidget()
        self.study_row.setLayout(row(self.add_study,self.clear_study,None))
        self.study_row.layout().setContentsMargins(0,0,0,0)
        self.study_row.hide()
        self.info = label('', 'mini',True)
        for widget in (self.group,self.title,self.step,self.study_row,self.needs,self.what,self.text,self.info):
            body.addWidget(widget)
        body.addStretch()
        self.back = btn('Zamknij',self.reject)
        self.copy = btn('Wstaw polecenie',lambda:self.choose(True))
        self.open = btn('Otwórz narzędzie',self.choose,role='go')
        for widget in (self.back,self.copy,self.open):
            widget.setAutoDefault(False)
        root.addLayout(row(self.back,None,self.copy,self.open))
        self.search.textChanged.connect(self.refresh)
        self.category.currentIndexChanged.connect(self.refresh)
        self.search.returnPressed.connect(lambda: self.choose() if self.flash or self.workshop is not None or self.local_action else self.list.setFocus())
        self.list.currentRowChanged.connect(self.select)
        self.list.itemActivated.connect(lambda *_: self.choose())
        self.text.textChanged.connect(self.describe)
        self.refresh()
        if key in self.keys:
            self.list.setCurrentRow(self.keys.index(key))
        self.search.setFocus()

    def set_study(self, paths):
        from .edu_quick import check_paths
        try:
            check_paths(paths)
        except ValueError as exc:
            self.info.setText(str(exc))
            return
        self.study_paths = list(dict.fromkeys(paths))
        self.describe()

    def pick_study(self):
        from .edu_quick import choose_files
        paths=choose_files(self)
        if paths:self.set_study(self.study_paths+paths)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and all(u.isLocalFile() for u in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        from pathlib import Path
        files = [Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile()]
        if not files:return
        if not self.search.text().strip():
            self.search.setText("Zrób mi fiszki")
        if not self.flash:return
        self.set_study(self.study_paths+files)
        event.acceptProposedAction()

    def refresh(self,*_):
        from .launchpad import ALL, tool_results
        from .design.guides import GUIDES
        from .tool_commands import norm
        from PySide6.QtWidgets import QListWidgetItem
        from .tool_catalog import metadata
        from .word_icons import glyph
        current = self.key
        idx = self.category.currentIndex()
        pool = list(self.groups[idx-1][1]) if idx else list(ALL)
        preferred = ['slides','code','cv','docx','sheet','pdf','merge','captions','translate']
        pool.sort(key=lambda k:preferred.index(k) if k in preferred else len(preferred))
        query = self.search.text().strip()
        import re
        cleaned = re.sub(r'^(?:(?:chce|chcialbym|chcialabym|prosze|mi|zrob|stworz|utworz|zrobic|stworzyc|przygotuj|otworz|potrzebuje) +)+','',norm(query))
        cleaned = re.sub(r'\b(prezentacj|stron|zdjeci|notatk|faktur)(e|i|a|y)\b',
                         lambda m: {'prezentacj':'prezentac','stron':'stron','zdjeci':'zdjec','notatk':'notatk','faktur':'faktur'}[m[1]],cleaned)
        keys, self.corrected = tool_results(query, pool)
        if not keys and cleaned and cleaned!=norm(query):
            keys, self.corrected=tool_results(cleaned,pool)
        if query and not keys and norm(query):
            keys = [k for k in pool if all(w in norm(GUIDES[k]) for w in norm(query).split())]
        from .context_actions import GUIDED, route
        self.action = route(query, self.start.paths)
        from .launchpad import website_request
        self.edit_site=False
        if not self.action and query:
            edit_site=getattr(self.start,'site_change',None)
            self.edit_site=callable(edit_site) and edit_site(query) is True
            if self.edit_site or website_request(query,self.start.paths):
                self.action='code'
        if self.action:
            key = GUIDED[self.action][0]
            keys = [key] if key in pool else []
            self.corrected = False
        from .edu_quick import flash_request
        self.flash = self.action!='lesson' and flash_request(query)
        if self.flash:
            keys = ['quiz']
            self.action = None
            self.corrected = False
        from ..office.workshop import route as workshop_route,NAMES
        self.workshop=workshop_route(query,self.start.paths)
        if self.workshop is not None:
            self.action=None;self.flash=False;self.corrected=False
            keys=['workshop']
        from .paper_tools import detect
        self.local_action=detect(query)
        if self.local_action:
            self.workshop=None;self.action=None;self.flash=False;self.corrected=False
            keys=['local_action']
        if query and not (self.workshop is not None or self.flash or self.local_action or self.action):
            from ..office.requests_pl import problem
            from .paper_tools import LABELS
            suggestion=problem(query)
            if suggestion in LABELS:
                self.local_action=suggestion
                self.corrected=False
                keys=['local_action']
            elif suggestion in pool:
                keys=[suggestion]
                self.corrected=False
        self.keys = keys
        self.list.setVisible(not self.flash)
        self.copy.setVisible(not self.flash)
        self.study_row.setVisible(self.flash)
        self.add_study.setVisible(self.flash)
        self.category.setVisible(not self.flash)
        self.group.setVisible(not self.flash)
        from .design.theme import current
        ink=current().accent
        self.list.blockSignals(True)
        self.list.clear()
        for k in keys:
            if k=='local_action':
                from .paper_tools import LABELS
                self.list.addItem(QListWidgetItem(glyph('FileText',ink),LABELS[self.local_action]))
                continue
            if k=='workshop':
                self.list.addItem(QListWidgetItem(glyph('BriefcaseBusiness',ink),NAMES[self.workshop]))
                continue
            _, icon, _ = metadata(k)
            name, hint = GUIDED[self.action][1:] if self.action else (ALL[k], GUIDES[k])
            item = QListWidgetItem(glyph(icon,ink), name)
            item.setToolTip(name+' — '+hint)
            self.list.addItem(item)
        self.list.blockSignals(False)
        if keys:
            self.list.setCurrentRow(keys.index(current) if current in keys else 0)
        else:
            self.select(-1)

    def select(self, index):
        from .launchpad import ALL
        from .design.guides import GUIDES
        from .tool_catalog import requirements
        if self.key:
            self.drafts[self.key] = self.text.toPlainText()
        key = self.key = self.keys[index] if index >= 0 else None
        self.open.setEnabled(bool(key))
        self.copy.setEnabled(bool(key))
        for w in (self.what,self.text):
            w.setVisible(key in INPUT_FIELDS)
        if not key:
            self.title.setText('Brak pasujących narzędzi')
            self.group.clear()
            self.step.setText('Skróć zapytanie lub wybierz wszystkie kategorie.')
            self.needs.clear()
            self.info.clear()
            return
        if key=='local_action':
            from .paper_tools import LABELS
            self.group.setText('Na tym komputerze')
            self.title.setText(LABELS[self.local_action])
            self.step.setText('Użyj otwartego materiału albo wybierz plik z dysku.')
            self.needs.setText('Załączniki · '+str(len(self.start.paths)))
            self.info.setText('Oryginał pozostanie bez zmian.')
            self.open.setText('Otwórz narzędzie')
            return
        if key=='workshop':
            from .workshop import HINTS
            from ..office.workshop import NAMES
            self.group.setText('Pracownia')
            self.title.setText(NAMES[self.workshop])
            self.step.setText(HINTS[self.workshop])
            self.needs.setText('Załączniki · '+str(len(self.start.paths)))
            self.info.setText('Wynik zapiszesz w nowym folderze na tym komputerze.')
            self.open.setText('Otwórz narzędzie')
            return
        self.group.setText(next(n for n,keys in self.groups if key in keys))
        if self.action:
            from .context_actions import GUIDED
            _, title, step = GUIDED[self.action]
            self.title.setText(title)
            self.step.setText(step)
            self.needs.setText("Załączniki · "+str(len(self.start.paths)))
            for widget in (self.what,self.text):
                widget.hide()
            if self.action=='code':
                self.open.setText("Zmień stronę" if self.edit_site else "Zrób z AI")
                self.info.setText("Zmienisz ostatnią stronę tego profilu." if self.edit_site else "Otrzymasz edytowalną stronę. Dane kontaktowe dodasz później.")
            else:
                self.open.setText("Dalej")
                self.info.setText("Otworzysz wskazaną czynność w bieżącym projekcie.")
            return
        if self.flash:
            self.title.setText("Fiszki z materiału")
            self.step.setText("Przeciągnij plik lub wklej tekst. Zestaw zapisze się w Wallfice Edu i od razu zaczniesz naukę.")
            self.what.setText("Tekst do nauki")
            self.text.setPlaceholderText("Wklej notatki zamiast pliku lub uzupełnij materiał…")
            self.text.setAccessibleName("Treść fiszek")
            self.text.setPlainText(self.drafts.get(key,''))
            self.describe()
            return
        self.title.setText(ALL[key])
        self.step.setText(GUIDES[key])
        self.needs.setText(requirements(key)+'   ·   Załączniki '+str(len(self.start.paths)))
        if key in INPUT_FIELDS:
            title = INPUT_FIELDS[key]
            self.what.setText(title)
            self.text.setAccessibleName(title)
            self.text.setPlaceholderText(title)
            self.text.setPlainText(self.drafts.get(key,''))
        self.describe()

    def detail(self):
        if self.key not in INPUT_FIELDS:return ''
        text=self.text.toPlainText().strip()
        return ' '.join(text.split()) if self.key in CREATIVE else text

    def describe(self):
        if not self.key:
            return
        if self.flash:
            from .continue_work import current_text_editor
            names=[p.name for p in self.study_paths]
            current=None if names or self.detail() or "|" in self.search.text() else current_text_editor(self.start)
            if current is not None:
                self.needs.setText("Otwarty plik · "+current.draft.title[:50])
                self.open.setText("Utwórz fiszki z otwartej karty")
                self.info.setText("W dokumencie pierwszeństwo ma zaznaczony tekst. Możesz też wybrać inny plik.")
                return
            self.needs.setText("  ·  ".join(n if len(n)<=48 else n[:37]+'…'+n[-8:] for n in names[:3])+ (f"  i {len(names)-3} więcej" if len(names)>3 else "")
                              if names else "PDF, Word, prezentacja, EPUB, tekst lub zdjęcie")
            self.needs.setToolTip("\n".join(names))
            self.clear_study.setVisible(bool(names))
            self.open.setText("Utwórz fiszki" if names or self.detail() or "|" in self.search.text() else "Wybierz plik i utwórz fiszki")
            self.info.setText("W polu polecenia możesz też podać liczbę fiszek.")
            return
        draft = bool(self.detail())
        self.open.setText('Przygotuj z AI' if self.key in CREATIVE and draft else
                          'Dalej' if draft else 'Otwórz narzędzie')
        if self.corrected:
            text = 'Podobna nazwa. Sprawdź wybór przed otwarciem.'
        elif self.key in CREATIVE:
            text = ('Sprawdź dane przed zapisaniem. Generowanie może wymagać modelu lokalnego.' if draft
                    else 'Wpisz opis dla AI lub otwórz narzędzie bez opisu.')
        elif self.key in INPUT_FIELDS:
            text = 'Możesz wpisać treść tutaj albo uzupełnić ją w narzędziu.'
        else:
            text = 'W kolejnym oknie wybierz dane i ustawienia.'
        self.info.setText(text)

    def command(self):
        from .launchpad import ALL
        if self.action or self.key in ('workshop','local_action'):
            return self.search.text().strip()
        arg = self.detail()
        return 'AI: '+ALL[self.key]+(' | '+' '.join(arg.split()) if arg else '')

    def choose(self, insert=False):
        if not self.key:
            return
        if self.flash:
            if not self.study_paths and not self.detail() and not self.search.text().partition("|")[2].strip():
                from .continue_work import current_text_editor
                if current_text_editor(self.start) is not None:
                    self.accept()
                    return
                self.pick_study()
                if not self.study_paths:return
            from .edu_quick import check_paths
            try:check_paths(self.study_paths)
            except ValueError as exc:
                self.info.setText(str(exc))
                return
            self.accept()
            return
        if len(self.command()) > self.start.input.maxLength():
            self.info.setText('Skróć treść. Całe polecenie może mieć 2000 znaków.')
            return
        self.insert = insert
        self.accept()
