"""Common local actions for the command box, file history and editors."""
from pathlib import Path
from io import BytesIO
import base64,re
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout,QFileDialog,QLabel,QCheckBox,QStackedWidget
from .dom_widgets import label,row,btn,save,num,combo,pixmap,confirm
from .caption_studio import work
from ..office import paper_tools as paper,quick,hub
from .design.theme import bind
from .dom_widgets import STYLE

LABELS={'signature':'Podpis graficzny','translate_file':'Przetłumacz dokument','sheets':'Drukuj na A4',
        'mend':'Usuń obiekt ze zdjęcia','restore':'Odnów stare zdjęcie','tint':'Koloryzuj zdjęcie',
        'upscale':'Powiększ zdjęcie 2×','soundfix':'Wyczyść głos','film_edit':'Napisy, lektor i grafiki','clips':'Montaż klipów'}
from ..office import photo_plan
LABELS.update(photo_plan.LABELS)

def detect(command):
    from ..office.intent import clean
    q=clean(command).strip()
    if q.startswith('ai:') or re.search('usuniete|odzysk|z pendrive|trzy krotkie|zgubilem|zniknely|skasowalem',q):return
    if not q or re.search(r'\b(nie|anuluj|zatrzymaj)\b',q):return
    photo=photo_plan.detect(q)
    if photo and (photo!='photo_cut' or re.search('png|jpe?g|webp|popraw|odszum',q)):return photo
    if re.search('podpisz|podpis (graficz|odrecz)|wstaw podpis|dodaj podpis|^podpis$',q) and not re.search('kwalifik|certyfikat|pfx|elektroniczn|mail|poczt|podpisy|podpis pod',q):return 'signature'
    if re.search('tlumacz',q) and re.search('dokument|word|pdf|prezentac|arkusz|excel|docx|xlsx|pptx|caly plik',q):return 'translate_file'
    if re.search('druk|broszur|plakat na .*kart|zdjec.*na (jedn|1 |kart)',q) and not re.search('nadruk|studio druku|naklejk|etykiet|wydrukuj (umow|oferte)',q):return 'sheets'
    if re.search('(wymaz|usun|wytnij|pozbadz).*?(obiekt|osob|przedmiot|element|plam|czlowiek|przechod|ze zdjecia|z fotografii)',q) and not re.search('tlo|tla',q):return 'mend'
    if re.search('odnow|napraw|wyostrz|uratuj|renowac|przywroc|popraw stare',q) and re.search('zdjec|fotogr|fotk',q):return 'restore'
    if re.search('pokoloruj|koloryzuj|dodaj kolor|koloryzacja',q) and re.search('zdjec|fotogr|fotk|obraz',q):return 'tint'
    if re.search('powieksz|zwieksz rozdzielcz|upscal',q) and re.search('zdjec|obraz|fotogr',q):return 'upscale'
    if re.search('odszum|wyczysc|oczysc|usun szum|popraw|wyrownaj|zredukuj szum',q) and re.search('audio|nagran|glos|dzwiek|szum|mikrofon',q):return 'soundfix'
    if re.search('doklej|dodaj|podloz|wstaw|naloz',q) and re.search('audio|nagran|dzwiek|muzyk',q) and re.search('film|wideo|klip',q):return 'film_edit'
    if re.search('srt|napis|lektor|logo|grafik|zdjec|nakladk|tlumacz|kadr|przezroczyst|przytnij|zmien proporcje',q) and re.search(r'film|wideo|nagran|klip|napis.*(srt|kolor|cien)|importuj srt|^(zmien|edytuj|popraw|przesun|wygeneruj|dodaj|przetlumacz).*?(napisy|napisow|lektora)\b',q) and not re.search('reklam|zmontuj|wylacz|usun napis',q):return 'film_edit'
    if re.search('polacz (klip|film)|potnij film|montaz klipow|podziel film|przejscia miedzy',q):return 'clips'

def dialog(w,title):
    d=QDialog(w);d.setObjectName('dom');d.setWindowTitle('Wallfice   /   '+title);bind(d,STYLE)
    v=QVBoxLayout(d);v.setContentsMargins(18,16,18,16);v.addWidget(label(title,'heading'))
    return d,v

def sign(editor):
    from .word_ink import Pad
    from .transfer import owner_of
    from .word_commands import require_edit,inline
    docx=editor.kind=='docx'
    if docx:require_edit(editor)
    start=owner_of(editor);pid=editor.project
    if start.h.w.project!=pid:raise ValueError('Wróć do właściwego projektu.')
    region=None if docx else editor.region
    if not docx and int(editor.doc.pages[editor.current_index].rotation)%360:
        raise ValueError('Przed podpisaniem ustaw obrót strony na 0°.')
    d,v=dialog(editor,'Podpis graficzny')
    v.addWidget(label('To obraz podpisu. Nie jest kwalifikowanym podpisem elektronicznym.','mini',True))
    stack=QStackedWidget();v.addWidget(stack,1)
    pad=Pad(d);stack.addWidget(pad)
    preview=QLabel();preview.setAlignment(Qt.AlignCenter);stack.addWidget(preview)
    def use(data):
        from PySide6.QtGui import QPixmap
        pm=QPixmap()
        if not pm.loadFromData(data,'PNG'):raise ValueError('Nie można odczytać obrazu podpisu.')
        d.raw=data;preview.setPixmap(pm.scaled(440,200,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        stack.setCurrentIndex(1)
    def photo():
        path=QFileDialog.getOpenFileName(d,'Ciemny podpis na jasnym papierze','','Obraz (*.png *.jpg *.jpeg *.webp *.bmp)')[0]
        if path:use(quick.encode(paper.signature(quick.pic(Path(path)))))
    def clear():
        pad.strokes.clear();pad.update();stack.setCurrentIndex(0)
    def forget():
        if confirm(d,'Usunąć obraz podpisu z profilu projektu? Podpisy już wstawione do plików pozostaną.'):
            hub.put(start.store,pid,'signature_png','');saved.hide();remove.hide();clear()
    def recall():use(base64.b64decode(hub.get(start.store,pid,'signature_png'),validate=True))
    saved=btn('Z projektu',recall);remove=btn('Usuń zapisany',forget)
    for b in (saved,remove):b.setVisible(bool(hub.get(start.store,pid,'signature_png')))
    v.addLayout(row(btn('Rysuj od nowa',clear),btn('Ze zdjęcia',photo),saved,remove,None))
    keep=QCheckBox('Zapamiętaj obraz lokalnie w tym projekcie');v.addWidget(keep)
    width=num(15,100,45,' mm')
    if not region:
        pos=combo(['Prawy dół','Lewy dół','Środek strony'])
        if not docx:pos.setMinimumWidth(155)
        v.addLayout(row('Szerokość',width,None,*([] if docx else [pos])))
    v.addWidget(label('Podpis trafi w miejsce kursora.' if docx else 'Podpis trafi w zaznaczony obszar.' if region else 'Aby wybrać inne miejsce, wróć do PDF i zaznacz obszar myszką z Ctrl.','mini',True))
    def accept():
        if stack.currentIndex()==0:
            if not any(len(pts)>1 for _,_,pts in pad.strokes):raise ValueError('Narysuj podpis lub wybierz obraz.')
            d.raw=pad.png()[0]
        d.accept()
    v.addLayout(row(btn('Anuluj',d.reject),None,btn('Wstaw podpis',accept,'PenLine','go')))
    d.resize(636,532)
    try:
        if not d.exec():return
        if start.h.w.project!=pid:raise ValueError('Zmieniono projekt.')
        from PIL import Image
        im=Image.open(BytesIO(d.raw))
        if docx:
            from docx.shared import Mm
            def picture(doc):
                p=doc.add_paragraph()
                p.add_run().add_picture(BytesIO(d.raw),width=Mm(width.value()))
                p._p.getparent().remove(p._p)
                return p.runs[0]._r
            inline(editor,picture)
        else:
            if not region:
                from ..editors.pdf import reader
                page=reader(editor.draft.data).pages[editor.current_index].cropbox
                w,h=float(page.width),float(page.height)
                amount=min(w*.82,width.value()*72/25.4,h*.3*im.width/im.height)
                tall=amount*im.height/im.width
                l=float(page.left)+[w*.91-amount,w*.09,(w-amount)/2][pos.currentIndex()]
                b=float(page.bottom)+(h*.09 if pos.currentIndex()!=2 else (h-tall)/2)
                region=(l,b,l+amount,b+tall)
            editor.apply(paper.pdf_signature(editor.draft.data,editor.current_index,region,d.raw))
        if keep.isChecked():hub.put(start.store,pid,'signature_png',base64.b64encode(d.raw).decode())
    finally:d.deleteLater()

def translated(w,name,raw,command):
    from ..office import lingua
    from ..office.intent import clean
    ext=Path(name).suffix.lower()
    d,v=dialog(w,'Przetłumacz dokument')
    sources,languages=paper.languages()
    source=combo([lingua.LANGS[k] for k in sources]);dest=combo([lingua.LANGS[k] for k in languages])
    src,targets,*_=lingua.preferences(command)
    if src in sources:source.setCurrentIndex(sources.index(src))
    out=next(iter(targets),None) or ('en' if source.currentIndex()==0 else 'pl')
    if out not in languages:raise ValueError('Brak lokalnego pakietu dla języka '+lingua.LANGS[out]+'. Zainstalowane języki znajdziesz w „Przetłumacz dokument”.')
    dest.setCurrentIndex(languages.index(out))
    if not src and out=='pl':source.setCurrentIndex(sources.index('en'))
    v.addWidget(label(name,'mini',True));v.addLayout(row('Z',source,'Na',dest))
    v.addWidget(label('W kopii PDF będzie można wyszukiwać i zaznaczać tekst. Przetłumaczę wykryte wiersze. Układ i wielkość liter mogą się zmienić. Skany wymagają OCR.' if ext=='.pdf' else 'Zapiszę osobną kopię. Sprawdź dłuższe napisy, szerokość kolumn i podział stron. Nie zmieniam zdjęć ani formuł.','mini',True))
    scan=QCheckBox('Rozpoznaj tekst ze skanów przed tłumaczeniem')
    if ext=='.pdf':
        v.addWidget(scan)
    v.addLayout(row(btn('Anuluj',d.reject),None,btn('Przetłumacz',d.accept,'','go')))
    d.resize(475,225)
    try:
        if d.exec():
            a,b=sources[source.currentIndex()],languages[dest.currentIndex()]
            recognize=ext=='.pdf' and scan.isChecked()
            def job(c,p):
                original=raw
                if recognize:
                    from ..editors import pdf_extra
                    def page(i,n):
                        if c.is_set():raise InterruptedError()
                        p(f'Rozpoznaję tekst • strona {i+1} z {n}')
                    original,_=pdf_extra.recognize(raw,page,allow_text=True)
                return paper.translate(original,ext,a,b,c.is_set,p)
            data=work(w,'Tłumaczę na komputerze',job)
            if data:return save(w,Path(name).stem+' - '+b.upper(),ext,data)
    finally:d.deleteLater()

def print_layout(w,paths,command=''):
    from ..office.intent import clean
    from PySide6.QtPrintSupport import QPrinter,QPrintDialog
    from PySide6.QtGui import QPageLayout,QPageSize
    import pypdfium2 as pdfium
    d,v=dialog(w,'Przygotuj wydruk')
    modes=['single','two','four','six','nine','poster','book']
    mode=combo(['Jedna strona','2 na stronie','4 na stronie','6 na stronie','9 na stronie','Plakat 2 × 2','Broszura'])
    q=clean(command);mode.setCurrentIndex(6 if 'broszur' in q else 5 if 'plakat' in q else 2 if len(paths)>1 else 0)
    margin=num(3,30,10,' mm');eco=QCheckBox('Oszczędzaj tusz')
    duplex=QCheckBox('Druk dwustronny');duplex.setChecked('dwustron' in q or mode.currentIndex()==6)
    v.addLayout(row('Układ',mode,'Margines',margin,eco,duplex))
    view=QLabel();view.setMinimumSize(320,200);view.setAlignment(Qt.AlignCenter);v.addWidget(view,1)
    status=label('','mini',True);v.addWidget(status)
    def move(n=0):
        if not getattr(d,'output',None):return
        data,total=d.output;d.page=max(0,min(total-1,d.page+n))
        with pdfium.PdfDocument(data) as f:
            im=f[d.page].render(scale=min(1.7,max(.2,(view.height()-10)/max(f[d.page].get_size())))).to_pil().copy()
        view.setPixmap(pixmap(im));status.setText(f'A4   •   Strona {d.page+1} z {total}'+('   •   Złóż kartki na pół. Drukuj po krótszej krawędzi.' if mode.currentIndex()==6 else ''))
        prev.setEnabled(d.page>0);after.setEnabled(d.page+1<total)
    def build():
        if getattr(d,'output',None):return True
        settings=modes[mode.currentIndex()],margin.value(),eco.isChecked()
        d.output=work(d,'Przygotowuję podgląd',lambda c,p:paper.sheets(paths,*settings,c.is_set,p))
        d.page=0;move()
        return bool(d.output)
    def change(*_):
        d.output=None;view.clear();prev.setDisabled(True);after.setDisabled(True)
        status.setText('Wybierz „Podgląd”, aby sprawdzić nowy układ.')
    def print_now():
        if not build():return
        from .pdf_studio import print_pages
        printer=QPrinter(QPrinter.HighResolution)
        printer.setPageSize(QPageSize(QPageSize.A4))
        side=mode.currentIndex()==6
        printer.setPageOrientation(QPageLayout.Landscape if side else QPageLayout.Portrait)
        printer.setDuplex((QPrinter.DuplexShortSide if side else QPrinter.DuplexLongSide) if duplex.isChecked() else QPrinter.DuplexNone)
        dlg=QPrintDialog(printer,d);dlg.setMinMax(1,d.output[1])
        if dlg.exec():
            print_pages(d.output[0],printer,range(max(0,printer.fromPage()-1),printer.toPage() or d.output[1]))
            status.setText('Przekazano wydruk do systemu.')
    prev=btn('Poprzednia',lambda:move(-1));after=btn('Następna',lambda:move(1))
    v.addLayout(row(prev,after,btn('Podgląd',build),None,btn('Zapisz PDF',lambda:build() and save(w,'Wydruk','.pdf',d.output[0])),btn('Drukuj',print_now,'','go')))
    mode.currentIndexChanged.connect(change);mode.currentIndexChanged.connect(lambda i:duplex.setChecked(True) if i==6 else None)
    eco.toggled.connect(change);margin.valueChanged.connect(change)
    d.resize(760,min(695,w.screen().availableGeometry().height()-55))
    try:
        from PySide6.QtCore import QTimer
        from .dom_widgets import guarded
        QTimer.singleShot(100,d,guarded(d,build));d.exec()
    finally:d.deleteLater()

def editor_action(e,key,command=''):
    if key=='signature':return sign(e)
    e.commit() if not hasattr(e,'book') else e.finish_cell()
    if hasattr(e,'book'):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'Dane.xlsx';e.flush();e.book.export(file);raw=file.read_bytes()
        kind='xlsx'
    else:kind=e.kind;raw=e.draft.data
    if key=='translate_file':return translated(e,e.draft.title+'.'+kind,raw,command)
    if key=='sheets' and kind=='pdf':
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'Dokument.pdf';f.write_bytes(raw)
            return print_layout(e,[f],command)

def run(start,key,command='',paths=None):
    from .transfer import active
    from ..office import project_links as flow
    w=start.h.w;paths=list(start.paths if paths is None else paths)
    if key in photo_plan.LABELS:
        from .retouch import open_photo
        return open_photo(start,key,command,paths)
    e=active(start)
    allowed={'signature':{'.docx','.pdf'},'translate_file':flow.OFFICE,'sheets':flow.IMAGES|{'.pdf'},
             'film_edit':flow.VIDEO|flow.SOUND,'clips':flow.VIDEO,'soundfix':flow.VIDEO|flow.SOUND}.get(key,flow.IMAGES)
    if not paths and e is not None and key in ('signature','translate_file','sheets') and ('.'+('xlsx' if hasattr(e,'book') else getattr(e,'kind',''))) in allowed:
        return editor_action(e,key,command)
    if not paths:
        filt='Pliki ('+' '.join('*'+x for x in sorted(allowed))+')'
        if key in ('sheets','clips'):paths=QFileDialog.getOpenFileNames(w,LABELS[key],'',filt)[0]
        else:
            single=QFileDialog.getOpenFileName(w,LABELS[key],'',filt)[0]
            paths=[single] if single else []
    if not paths:return
    paths=list(map(Path,paths))
    if any(p.suffix.lower() not in allowed or not p.is_file() for p in paths):
        raise ValueError('Wybierz plik w formacie '+', '.join(sorted(allowed))+'.')
    if key=='sheets':return print_layout(w,paths,command)
    if key=='clips':
        from .timeline import timeline
        return timeline(start,paths)
    if len(paths)>1:raise ValueError('Wybierz jeden plik.')
    target=paths[0]
    if key=='signature':
        task=start.h.editor(target)
        if hasattr(task,'done') and hasattr(task,'timer'):task.then_sign=True
        elif task:
            e=active(start)
            if e:sign(e)
        return
    if key=='translate_file':
        from ..readers.files import file_bytes
        return translated(w,target.name,file_bytes(target),command)
    if key=='soundfix':
        from ..office import dom_media
        from .dom_widgets import folder
        from .saved_notice import show
        out=QFileDialog.getSaveFileName(w,'Zapisz oczyszczone nagranie',str(quick.free_path(folder(),target.stem+' - głos','.wav')),'WAV (*.wav)')[0]
        if not out:return
        dst=Path(out if out.lower().endswith('.wav') else out+'.wav')
        def job(c,p):
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                f=Path(tmp)/'głos.wav'
                dom_media.clean_audio(target,f,'noise',c.is_set,p)
                if not c.is_set():return quick.write_new(dst,f)
        if work(w,'Oczyszczam i wyrównuję głos',job):show(w,dst)
        return
    if key=='film_edit':
        from .design.media import Media
        dlg=Media(w,target,command)
        try:return dlg.exec()
        finally:dlg.deleteLater()
    from .retouch import Retouch
    win=start.open_window('retouch',lambda:Retouch(w))
    win.add([target])
    if key=='mend':win.tool.setCurrentIndex(6)
    else:win.apply((key,0))
    return win
