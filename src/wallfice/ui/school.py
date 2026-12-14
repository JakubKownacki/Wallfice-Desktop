"""Interactive study sessions built only from supplied materials."""
from pathlib import Path
import re,random,datetime,hashlib
from PySide6.QtCore import Qt,QDate
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QPlainTextEdit,QLineEdit,QComboBox,
    QLabel,QFileDialog,QInputDialog,QDateEdit,QProgressBar,QScrollArea,QWidget)
from .dom_widgets import row,label,btn,save,combo,confirm,guarded,STYLE
from wallfice.office import personal,decks
from wallfice.domain.language import fold

def cards(text):
    out=[]
    for n,line in enumerate(re.split(r'\n+|(?<=[.!?])\s+',text),1):
        src=line.strip(' \t•–-')
        if not 6<=len(src)<=650:continue
        parts=re.split(r'\s*(?:[:=]|\s+[–—-]\s+|\s+to\s+|\s+jest\s+)\s*',src,1)
        if len(parts)==2 and 1<=len(parts[0])<130 and parts[1]:
            q,a=parts[0],parts[1]
        else:
            words=re.findall(r'\b\w{4,}\b',src)
            if not words:continue
            a=max(words,key=len);q=src.replace(a,'_____')
        if q and a and not any(q==x[0] for x in out):out.append((q,a,src,n))
        if len(out)==150:break
    return out

def material(s,process):
    d=QDialog(s);d.setWindowTitle("Dodaj materiał");d.resize(610,420);box=QVBoxLayout(d)
    box.addWidget(label("Wklej treść lub odczytaj plik","title"))
    edit=QPlainTextEdit();edit.setPlaceholderText("Wpisz temat i najważniejsze punkty. Do nauki użyj zdań lub par pojęcie – definicja.")
    edit.setPlainText(s.h.source.toPlainText());box.addWidget(edit)
    use=[]
    def select():
        p=QFileDialog.getOpenFileNames(d,'Wybierz materiały')[0]
        if p:use.extend(map(Path,p));d.accept()
    box.addLayout(row(btn('Wybierz plik',select,'FolderOpen'),None,btn('Anuluj',d.reject),btn('Dalej',d.accept,'ChevronRight','go')))
    accepted=d.exec();raw=edit.toPlainText().strip();d.deleteLater()
    if not accepted:return
    if use:
        from .everyday import read_for
        return read_for(s,use,process)
    if not raw:raise ValueError("Dodaj treść lub wybierz plik.")
    process(raw)

def study(s,text,source=""):
    pack=cards(text)
    if not pack:raise ValueError("Wpisz zdania lub definicje, po jednej w wierszu.")
    dlg=QDialog(s);dlg.setWindowTitle('Wallfice   /   Powtórki');dlg.resize(780,630)
    root=QVBoxLayout(dlg);root.setSpacing(12);root.setContentsMargins(23,20,23,20)
    if source:root.addWidget(label('Źródło  ·  '+source,'mini',True))
    db=s.h.db
    with db:db.execute("CREATE TABLE IF NOT EXISTS learning(card TEXT PRIMARY KEY,level INTEGER,due TEXT)")
    def key(r):return hashlib.sha256((r[0]+'\n'+r[1]).encode()).hexdigest()
    stats={r[0]:(r[1],r[2]) for r in db.execute('SELECT * FROM learning')}
    today=datetime.date.today();due=lambda r:stats.get(key(r),(0,''))[1]<=today.isoformat()
    pack.sort(key=lambda r:(not due(r),stats.get(key(r),(0,''))[0]))
    mode=combo(['Fiszki','Wybierz odpowiedź','Wpisz odpowiedź']);date=QDateEdit(QDate.currentDate().addDays(7))
    date.setCalendarPopup(True);date.setMinimumDate(QDate.currentDate());date.setDisplayFormat('dd.MM.yyyy')
    root.addLayout(row(label('Powtórki','heading'),None,mode,label('Sprawdzian'),date))
    status=label('','mini');root.addWidget(status);progress=QProgressBar();progress.setRange(0,len(pack));root.addWidget(progress)
    question=label('','title',True);question.setTextInteractionFlags(Qt.TextSelectableByMouse);root.addWidget(question)
    answer=QLineEdit();answer.setPlaceholderText("Twoja odpowiedź");root.addWidget(answer)
    buttons=[];choices=[]
    for n in range(4):
        b=btn('',lambda n=n:grade(fold(choices[n])==fold(current()[1])));buttons.append(b);root.addWidget(b)
    result=QPlainTextEdit();result.setReadOnly(True);root.addWidget(result,1)
    show=btn('Pokaż odpowiedź',lambda:reveal(), 'Eye')
    check=btn('Sprawdź',lambda:grade(fold(answer.text().strip())==fold(current()[1])))
    retry=btn('Do powtórki',lambda:grade(False));ok=btn('Umiem',lambda:grade(True),'Check','go')
    nxt=btn('Dalej',lambda:advance(),'ChevronRight','go')
    def schedule():
        from wallfice.office import planner
        day=min((max(today.isoformat(),stats[key(r)][1]) for r in pack if key(r) in stats),default=date.date().toString('yyyy-MM-dd'))
        title='Powtórka  ·  '+pack[0][0][:70]
        if confirm(dlg,'Dodać powtórkę '+day+' o 18:00?'):
            planner.put(db,title,'Termin',day,'18:00',0,body='Powtórka materiału w Nauce.')
            s.side.refresh();status.setText('Dodano powtórkę do kalendarza.')
    root.addLayout(row(show,check,retry,ok,None,btn('Do kalendarza',schedule,'Calendar'),nxt))
    root.addLayout(row(btn('Zacznij od nowa',lambda:restart(),'RefreshCw'),btn('Zapisz test',lambda:save(dlg,'Sprawdzian','.docx',personal.document('Sprawdzian',personal.study(text,'Test'))),'FileText'),None,btn('Zamknij',dlg.accept)))
    state=[0,0,False];wrong=[]
    def current():return pack[state[0]]
    def report(*_):
        remaining=sum(due(r) for r in pack)
        days=max(1,QDate.currentDate().daysTo(date.date()))
        status.setText(f"Zaliczone · {state[1]}   /   {len(pack)}      Do powtórki dziś · {remaining}      Plan · {(remaining+days-1)//days} kart dziennie")
    def draw(*_):
        report();progress.setValue(state[0]);answer.clear();result.clear();state[2]=False
        for b in buttons+[show,check,answer,retry,ok,nxt]:b.hide()
        if state[0]>=len(pack):
            question.setText("Koniec rundy");result.setPlainText("Wróć do tych zagadnień\n\n"+'\n'.join(wrong) if wrong else "Wszystkie odpowiedzi zaliczone.");return
        q,a,src,n=current();question.setText(f"{state[0]+1}.  {q}")
        choices[:]=list(dict.fromkeys(r[1] for r in pack if r[1]!=a and len(r[1])<=70))
        random.shuffle(choices);choices[:]=choices[:3]+[a];random.shuffle(choices)
        if mode.currentIndex()==1 and len(choices)>1 and max(map(len,choices))<=70:
            for i,v in enumerate(choices):buttons[i].setText(chr(65+i)+'   '+v.replace('&','&&'));buttons[i].show()
        elif mode.currentIndex()==2:
            answer.show();check.show();answer.setFocus()
        else:
            show.show();result.setPlainText("Spróbuj odpowiedzieć z pamięci. Potem odsłoń rozwiązanie i oceń się.")
    def reveal():
        _,a,src,n=current();show.hide();ok.show();retry.show()
        result.setPlainText(a+f"\n\nFragment {n}\n"+src)
    def grade(good):
        if state[2] or state[0]>=len(pack):return
        r=current();ident=key(r);state[2]=True
        level=min(6,stats.get(ident,(0,''))[0]+1) if good else 0
        when=(today+datetime.timedelta(days=[0,1,2,4,7,14,30][level])).isoformat()
        with db:db.execute('INSERT OR REPLACE INTO learning VALUES(?,?,?)',(ident,level,when))
        stats[ident]=(level,when);state[1]+=int(good)
        if not good:wrong.append(r[2])
        result.setPlainText(('Dobrze!' if good else 'Do powtórki')+'   ·   kolejna powtórka '+when+'\n\n'+r[1]+f'\n\nFragment {r[3]}\n'+r[2])
        for b in buttons+[show,check,retry,ok]:b.hide()
        nxt.show();nxt.setFocus();report();mode.setEnabled(False)
    def advance():
        state[0]+=1;mode.setEnabled(True);draw()
    def restart():
        state[:]=[0,0,False];wrong.clear();pack.sort(key=lambda r:not due(r));mode.setEnabled(True);draw()
    mode.currentIndexChanged.connect(draw);date.dateChanged.connect(report);answer.returnPressed.connect(check.click)
    draw();dlg.exec();dlg.deleteLater()

def slideshow(text,title,theme,brief=None):
    lines=[x.strip(' •–-') for x in re.split(r'\n+|(?<=[.!?])\s+',text) if x.strip(' •–-')]
    if len(lines)>1 and lines[0]==title:lines.pop(0)
    lines=[part[i:i+165] for part in lines for i in range(0,len(part),165)]
    if not lines or len(lines)>180:raise ValueError("Wybierz od 1 do 180 krótkich punktów.")
    prs=decks.new();decks.add(prs,0,title,[lines[0][:95]],theme)
    if brief:
        who,goal,minutes=brief
        prs.slides[0].notes_slide.notes_text_frame.text=f'{who}\n{goal}\nCzas wystąpienia · {minutes} min'
    for i in range(0,len(lines),3):
        group=lines[i:i+3];head=group[0].split(':')[0]
        heading=head if len(head)<65 and ':' in group[0] else title[:55]+f'   /   {1+i//3}'
        mode=1 if len(group)==1 else (3,7,4)[(i//3)%3]
        if any(re.search(r'\b(?:19|20)\d\d\b',x) for x in group) and len(group)>1:mode=7
        decks.add(prs,mode,heading,group,theme,footer=title[:55])
        prs.slides[-1].notes_slide.notes_text_frame.text='\n'.join(group)
    return decks.dump(prs)

def deck(s,text):
    name,ok=QInputDialog.getText(s,'Prezentacja','Tytuł prezentacji',text=text.strip().splitlines()[0][:64])
    if not ok or not name.strip():return
    theme,ok=QInputDialog.getItem(s,'Wygląd','Wybierz motyw',list(decks.STYLES),0,False)
    if not ok:return
    from .presentation_review import outline
    plan=outline(s,text)
    if not plan:return
    data=slideshow(plan[0],name,theme,plan[1:])
    from wallfice.editors.files import DocumentDraft
    from . import slides,desktop
    h=s.h;h.change(False,False)
    desktop.present(h.w.office,slides.Editor(h.w.office,DocumentDraft(s.store,h.w.project,'pptx',name,data)))

