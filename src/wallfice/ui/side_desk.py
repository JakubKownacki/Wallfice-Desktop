"""Right hand panel for home. No folder is read without a user action."""
import json,re,shutil,tempfile,platform,sys
from pathlib import Path
from datetime import date
from PySide6.QtWidgets import QVBoxLayout,QHBoxLayout,QFrame,QDialog,QListWidget,QListWidgetItem,QPlainTextEdit,QComboBox,QLabel,QSizePolicy,QApplication
from PySide6.QtCore import Qt
from .dom_widgets import row,label,btn,save,guarded,confirm
from .comparison import model_path
from wallfice.office import hub,planner

def state(home):
    from .setup_ai import state as status
    return status(home,model_path(home))
def diagnostic(home):
    lines=['Wallfice 1.2.1   ·   '+platform.system()+' '+platform.release(), 'Python '+platform.python_version()]
    try:
        with tempfile.TemporaryDirectory(dir=home) as tmp:
            p=Path(tmp)/'próba.tmp';p.write_bytes(b'Wallfice');p.replace(p.with_suffix('.txt'))
            ok=p.with_suffix('.txt').read_bytes()==b'Wallfice'
            lines.append('Zapis, zamiana i odczyt   ·   '+('OK' if ok else 'błąd'))
        lines.append('Wolne miejsce   ·   %.1f GB'%(shutil.disk_usage(home).free/1e9))
    except OSError:lines.append('Zapis lub odczyt niemożliwy. Sprawdź uprawnienia i wolne miejsce.')
    try:
        from PIL import Image,ImageDraw,ImageFont
        import tesserocr
        path=Path(__file__).parents[1]/'resources'/'tessdata'
        with tesserocr.PyTessBaseAPI(path=str(path),lang='pol',psm=7) as ocr:
            im=Image.new('RGB',(310,70),'white')
            ImageDraw.Draw(im).text((12,8),'12345678',font=ImageFont.load_default(size=40),fill='black')
            ocr.SetImage(im);ok='12345678' in ocr.GetUTF8Text().replace(' ','')
        lines.append('OCR  ·  '+('odczyt próbny OK' if ok else 'sprawdź jakość odczytu'))
    except Exception:lines.append('OCR niedostępny. Sprawdź pakiet polski.')
    lines.extend([state(home),'Edycja ręczna działa bez modelu. Test nie uruchamia modelu.'])
    return '\n'.join(lines)
def report(s):
    d=QDialog(s);d.setWindowTitle('Dane na tym komputerze');d.resize(610,490);v=QVBoxLayout(d)
    v.addWidget(label('Stan Wallfice','heading'))
    body=QPlainTextEdit();body.setReadOnly(True);v.addWidget(body)
    body.setPlainText(diagnostic(s.store.home))
    v.addWidget(label('Poniższa lokalizacja nie trafi do raportu. Kopię profilu trzymaj również na innym dysku.','mini',True))
    path=label(str(s.store.home),'accent',True);path.setTextInteractionFlags(Qt.TextSelectableByMouse);v.addWidget(path)
    v.addLayout(row(btn('Eksportuj raport',lambda:save(d,'Stan Wallfice','.txt',body.toPlainText().encode('utf-8-sig'))),None,btn('Zamknij',d.accept)))
    d.exec();d.deleteLater()
def order(s):
    from .launchpad import TOOLS,PROFILES
    p=s.profile.currentText()
    keys=hub.get(s.store,0,'tiles_'+p,'').split(',')
    return keys if len(set(keys))==len(keys)==8 and all(k in TOOLS for k in keys) else PROFILES[p]
def customize(s):
    from .launchpad import TOOLS,PROFILES
    p=s.profile.currentText()
    d=QDialog(s);d.setWindowTitle('Skróty   ·   '+p);v=QVBoxLayout(d);v.addWidget(label('Przeciągnij skróty. Pierwsze osiem trafi na pulpit.','title'))
    ls=QListWidget();ls.setDragDropMode(QListWidget.InternalMove);v.addWidget(ls);d.resize(475,570)
    def fill(items):
        ls.clear()
        for k in list(items)+[k for k in TOOLS if k not in items]:
            item=QListWidgetItem(TOOLS[k][0]);item.setData(Qt.UserRole,k);ls.addItem(item)
        ls.setCurrentRow(0)
    def move(n):
        pos=ls.currentRow()
        if 0<=pos+n<ls.count():
            item=ls.takeItem(pos);ls.insertItem(pos+n,item);ls.setCurrentRow(pos+n)
    fill(order(s));v.addLayout(row(btn('W górę',lambda:move(-1)),btn('W dół',lambda:move(1)),btn('Domyślne',lambda:fill(PROFILES[p])),None,btn('Zapisz',d.accept,'Check','go')))
    if d.exec():
        hub.put(s.store,0,'tiles_'+p,','.join(ls.item(i).data(Qt.UserRole) for i in range(8)));s.layout_cards()
    d.deleteLater()
class Side(QFrame):
    def __init__(self,s):
        super().__init__();self.s=s;self.store=s.store;self.setObjectName('card');v=QVBoxLayout(self);v.setContentsMargins(15,13,15,12);v.setSpacing(9)
        v.addWidget(label('Na dziś','title'))
        self.due=btn('Kalendarz',self.show_calendar,'Calendar','tag');v.addWidget(self.due)
        self.note=label('','mini',True);v.addWidget(self.note)
        v.addWidget(label('Wróć do pliku','title'))
        self.recent=[]
        for i in range(3):
            b=btn('Plik',lambda i=i:self.reopen(i));b.setStyleSheet('text-align:left;padding:5px;border:none');b.setMinimumWidth(80);b.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
            x=btn('×',lambda i=i:self.hide_file(i));x.setFixedWidth(27);x.setStyleSheet('padding:1px;border:none');x.setAccessibleName('Ukryj z ostatnich');x.setToolTip('Ukryj bez usuwania pliku')
            v.addLayout(row(b,x));self.recent.append((b,x))
        self.tip=label('Otwórz dokument lub książkę. Tu pojawią się trzy ostatnie pliki.','mini',True);v.addWidget(self.tip)
        v.addStretch();self.model=btn('Stan',lambda:report(s),'Eye');v.addWidget(self.model)
        self.model.setToolTip('Stan programu, test zapisu i OCR. Możesz edytować ręcznie bez AI.')
        v.addWidget(btn('Dane lokalne',lambda:s.run('storage'),'Files'))
        v.addWidget(btn('Dostosuj skróty',lambda:customize(s),'Grid2X2'))
        self.refresh()
    def show_calendar(self):
        old=self.s.paths;self.s.assign([])
        try:self.s.run('agenda')
        finally:
            if all(p.is_file() for p in old):self.s.assign(old)
    def refresh(self):
        self.items=json.loads(hub.get(self.store,0,'recent_v9','[]'))[:3]
        for i,(b,x) in enumerate(self.recent):
            b.setVisible(i<len(self.items));x.setVisible(i<len(self.items))
            if i<len(self.items):
                p=Path(self.items[i]);b.setText(b.fontMetrics().elidedText(p.name,Qt.ElideMiddle,163).replace('&','&&'));b.setToolTip(str(p));b.setAccessibleName(p.name)
        self.tip.setVisible(not self.items)
        rows=[r for r in planner.entries(self.s.h.db) if not r['done']]
        today=date.today().isoformat()
        n=sum(r['day']<=today for r in rows)
        self.due.setText('Kalendarz   ·   '+str(n) if n else 'Otwórz kalendarz')
        self.note.setText((f'Dzisiaj i zaległe   ·   {n}' if n else 'Następny termin   ·   '+rows[0]['day']) if rows else 'Brak zaplanowanych terminów')
        text=state(self.store.home)
        self.model.setText(text);self.model.setAccessibleName(text)
    def update_paths(self,paths):
        hub.put(self.store,0,'recent_v9',json.dumps(paths[:3]));self.refresh()
    def remember(self,p):
        p=Path(p).absolute()
        if p.is_file() and not p.is_relative_to(self.s.h.temp):
            self.update_paths([str(p)]+[v for v in self.items if Path(v)!=p])
    def hide_file(self,i):self.update_paths(self.items[:i]+self.items[i+1:])
    def reopen(self,i):
        p=Path(self.items[i])
        if not p.is_file():raise ValueError('Plik został przeniesiony. Wybierz Otwórz plik, aby wskazać nowe miejsce.')
        if self.s.paths and not confirm(self,'Zastąpić bieżącą listę załączników?'):return
        self.s.assign([p]);self.s.run('open')

