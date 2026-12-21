"""Small, reversible workflows for explicitly selected input files."""
import os,shutil,hashlib,zipfile,tempfile,io,json,re
from pathlib import Path
from . import quick,personal,backup,intent
from .rescue import check,digest,fingerprint

NAMES={'send_pack':'Zmniejsz załączniki','migrate':'Przenieś dane na nowy komputer','tomorrow':'Dokończ jutro','visit':'Przygotuj teczkę na wizytę','returns':'Zakupy i terminy zwrotów','explain':'Wyjaśnij komunikat błędu','space':'Sprawdź duże pliki i duplikaty','appearance':'Wygląd i kontrast','offline_kit':'Przygotuj instalator i model AI'}
def route(q):
    q=intent.clean(q).strip()
    if re.search(r'\b(?:przywroc\w*|odtworz\w*|usuniet\w*|skasowan\w*|znikne\w*)\b',q) and re.search(r'\b(?:pendri\w*|usb|nosnik\w*|dysk\w*|kosz(?:a|u)?|kart\w* pamieci|usuniet\w*|skasowan\w*)\b',q) and 'tekst' not in q:return 'rescue'
    if re.search(r'\b(?:duplikat\w*|powtarzajace sie pliki)\b',q) and not re.search(r'\b(?:usun|skasuj|wykasuj)\b',q):return 'space'
    if re.search(r'\b(?:dodaj|utworz|zaplanuj|zapisz|ustaw)\s+(?:mi\s+)?(?:zadanie|przypomnienie|termin|wydarzenie)\b',q):return 'agenda'
    if re.search(r'\b(?:odzysk\w*|sformatow\w*|usuniet\w* plik|ratunek)\b',q) and not re.search(r'\b(?:tekst\w*|uszkodzon\w* dokument\w*)\b',q):return 'rescue'
    if q in ('poczta','otworz poczte','skrzynka pocztowa','email','e-mail','gmail','otworz gmail','czytaj poczte'):return 'mail'
    if q in ('lokalne ai','ustawienia ai','konfiguracja ai','model ai','wlacz lokalne ai','sprawdz model ai'):return 'local_ai'
    if re.search(r'\b(legitymac\w*|dowod\w* osobist\w*|do dowodu|do dokumentow|do dokumentu|zdjecie biometryczne)\b',q) and ('zdj' in q or 'fot' in q or 'legitymac' in q):return 'portrait'
    if re.search(r'\b(fala|sluchaj|muzyk\w*|audiobook\w*|odtwarzacz|playlist\w*|playlist\b|skladank\w*)\b',q) and not re.search('konwertuj|wyciagnij|wspomnien|pokaz zdjec|album ze|film',q) or (re.search(r'\b(?:odtworz|sluchaj|posluchaj|wlacz|zagraj|otworz)\b',q) and re.search(r'\b(?:mp3|wav|flac|m4a|aac|ogg|opus|audio)\b',q) and not re.search(r'\b(?:film|konwertuj|wyciagnij|napisy)\b',q)) or q in ('mp3','wav','flac'):return 'fala'
    for k,phrases in [
        ('casepack',['teczka','teczke','spakuj sprawe','paczka do urzedu']) if 'wizyt' not in q else ('visit',['teczka','teczke']),
        ('devices',['domowa gwarancja','karta urzadzenia','kartoteka sprzetu','zgloszenie serwisowe','numer seryjny','moje gwarancje']),
        ('memories',['wspomnienia','film ze zdjec','album ze zdjec','pokaz zdjec','album z folderu']),
        ('trace',['stan z wczoraj','wersja z wczoraj','wersje plikow','os czasu zmian','wczorajsza wersje']),
        ('outbox',['co wysylam','co wlasciwie wysylam','sprawdz zalaczniki']),
        ('subs',['kiedy konczy mi sie abonament','kiedy konczy sie abonament','termin wypowiedzenia','moje subskrypcje','moje abonamenty','kontrola subskrypcji','cykliczne platnosci','sprawdz subskrypcje']),
        ('send_pack',['wyslac zalacz','rozmiar zalacz','zmniejsz zalacz','zalaczniki do','za duze do wyslania']),
        ('migrate',['nowy komputer','na nowego kompa','na nowy laptop']),
        ('tomorrow',['dokoncz jutro','dokoncz to jutro','jutro wroc','wznow prace']),
        ('visit',['do wizyty','na wizyte','teczka na']),
        ('returns',['moge zwrocic','jeszcze zwrocic','termin zwrotu','zwrot zakup']),
        ('explain',['na tym ekranie','wyjasnij blad','wyjasnij mi ten blad','co oznacza blad','co to za blad','wyjasnij komunikat']),
        ('space',['malo miejsca','zajmuje miejsce','zajmuje najwiecej','zwolnij miejsce']),
        ('appearance',['tryb nocny','ciemny motyw','tryb ciemny','wysoki kontrast','zmien wyglad']),
        ('check',['co wysylam','co wysle','sprawdz przed wyslaniem']),
        ('find',['gdzie zapisal','w zeszlym tygodniu','z zeszlego tygodnia']),
        ('offline_kit',['instalacje offline','instalator offline'])]:
        if any(s in q for s in phrases):return k

def inventory(root,stop,msg):
    root=Path(root).resolve(strict=True)
    found=[];missed=[]
    def error(e):missed.append(str(e.filename))
    for folder,dirs,files in os.walk(root,onerror=error):
        check(stop);base=Path(folder)
        for d in dirs[:]:
            k=base/d
            if k.is_symlink() or getattr(k,'is_junction',lambda:False)():
                dirs.remove(d);missed.append(str(k.relative_to(root)))
        for file in files:
            p=base/file
            if p.is_symlink() or not p.is_file():missed.append(str(p.relative_to(root)));continue
            try:stamp=fingerprint(p)
            except OSError:missed.append(str(p.relative_to(root)));continue
            found.append((p,stamp))
            if len(found)%500==0:msg(f'Sprawdzono {len(found)} plików')
    return sorted(found,key=lambda r:-r[1][2]),missed

def duplicates(items,stop,msg):
    groups={};matches={};savings=0
    for p,s in items:
        if s[2]:groups.setdefault(s[2],[]).append((p,s))
    for size,group in groups.items():
        if len(group)<2:continue
        for p,stamp in group:
            check(stop);msg('Porównuję  ·  '+p.name)
            if fingerprint(p)!=stamp:raise ValueError('Pliki zmieniły się podczas porównania.')
            key=digest(p,stop)
            if fingerprint(p)!=stamp:raise ValueError('Pliki zmieniły się podczas porównania.')
            members=matches.setdefault(key,{})
            members.setdefault(stamp[:2],p)
    return [list(v.values()) for v in matches.values() if len(v)>1]

def migrate(root,items,target,stop,msg):
    target=Path(target).resolve(strict=True);root=Path(root).resolve(strict=True)
    if target.is_relative_to(root):raise ValueError('Wybierz folder poza źródłem.')
    if shutil.disk_usage(target).free<sum(v[2] for _,v in items):raise ValueError('Za mało wolnego miejsca.')
    dest=Path(tempfile.mkdtemp(prefix='Przenosiny-',dir=target))
    with (dest/'Weryfikacja.jsonl').open('x',encoding='utf8') as report:
        for i,(p,stamp) in enumerate(items,1):
            check(stop);msg(f'{i}/{len(items)} · '+p.name)
            if p.resolve()!=p or fingerprint(p)!=stamp:raise ValueError('Plik uległ zmianie. Powtórz przegląd.')
            rel=p.relative_to(root);out=dest/'Pliki'/rel;out.parent.mkdir(parents=True,exist_ok=True)
            temp=out.with_name(out.name+'.wpart');sha=hashlib.sha256()
            with p.open('rb') as src,temp.open('xb') as f:
                while data:=src.read(2**20):
                    check(stop);f.write(data);sha.update(data)
                f.flush();os.fsync(f.fileno())
            if fingerprint(p)!=stamp or digest(temp,stop)!=sha.hexdigest():raise ValueError('Nie potwierdzono poprawności kopii '+p.name)
            os.utime(temp,ns=(stamp[3],stamp[3]));temp.rename(out)
            report.write(json.dumps([str(rel),stamp[2],sha.hexdigest()],ensure_ascii=False)+'\n');report.flush()
    return dest

def packs(paths,limit,stop,msg):
    if not 100000<=limit<=100000000:raise ValueError('Wybierz między 100 KB a 100 MB.')
    if not paths or len(paths)>120:raise ValueError('Wybierz od 1 do 120 plików.')
    result=[];group=[];used=0;total=0
    for i,p in enumerate(paths):
        check(stop);msg('Przygotowuję kopię · '+p.name)
        if p.suffix.lower() in quick.PHOTOS:
            name=p.stem+'.jpg';raw=quick.photo_bytes(quick.pic(p),'jpg',max(60000,(limit-2000)//min(len(paths),5)))
        elif p.stat().st_size<=limit-2000:name=p.name;raw=p.read_bytes()
        elif p.suffix.lower()=='.pdf':
            name=p.name;raw,_=quick.pdf_bundle(quick.pages([p]),limit-2000,False,stop,msg)
        else:raise ValueError(p.name+' nie mieści się w limicie. Zmień rozmiar lub podziel ten plik.')
        cost=len(raw)+len(name.encode())*2+190
        if cost+128>limit:raise ValueError('Zwiększ limit dla '+p.name)
        if group and used+cost+128>limit:result.append(group);used=0;group=[]
        group.append((f'{i+1:03d}-'+name,raw));used+=cost;total+=cost
        if total>250000000:raise ValueError('Podziel zaznaczenie na mniejsze grupy do 250 MB.')
    result.append(group)
    out=[]
    for group in result:
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,'w',zipfile.ZIP_STORED) as z:
            for name,data in group:z.writestr(name,data)
        if stream.tell()>limit:raise ValueError('Archiwum przekracza limit.')
        out.append(stream.getvalue())
    return out

def return_rows(paths,stop,msg):
    from .planner import candidates
    out=[]
    for path in paths:
        check(stop);msg(path.name)
        txt=personal.text_from(path,stop)
        dates=[(d,line) for d,_,line,_ in candidates(txt) if re.search('zwrot|odesla|odstap',intent.clean(line))]
        number=re.search(r'(?:nr\.? zamówienia|zamówienie nr|numer zamówienia)\s*[:#]?\s*([\w/-]{2,44})',txt,re.I)
        if not dates:dates=[('','Brak daty zwrotu. Sprawdź warunki u sprzedawcy.')]
        out.extend((path,day,number[1] if number else '',line) for day,line in dates)
    return out

def explain(text):
    txt=intent.clean(text)
    for clues,result in [
        (['odmowa dostepu','access denied','permission denied','0x80070005'],'Brakuje uprawnień do pliku lub folderu. Sprawdź konto i spróbuj zapisać osobną kopię w Dokumentach.'),
        (['0x80070070','brak miejsca','disk full','not enough space','insufficient space'],'Brakuje miejsca. Wybierz inny dysk lub sprawdź duże pliki w Wallfice.'),
        (['uzywany przez inny','sharing violation','being used','0x80070020'],'Inny program może mieć otwarty ten plik. Zapisz pracę i zamknij drugą kopię.'),
        (['nie znaleziono','not found','0x80070002'],'Sprawdź nazwę pliku i folder. Jeśli używasz pendrive’a, sprawdź czy jest podłączony.'),
        (['timeout','timed out','przekroczono czas'],'Upłynął czas oczekiwania. Sprawdź stan połączenia i zapisanej pracy przed ponowieniem.'),
        (['uszkodzon','corrupt','crc'],'Możliwy problem z odczytem. Zostaw oryginał bez zmian i sprawdź kopie zapasowe. Przy błędach nośnika przerwij próby.')]:
        if any(k in txt for k in clues):return result
    return 'Nie rozpoznano przyczyny. Sprawdź dokładny kod i nazwę programu. Możesz poprosić lokalny model o wyjaśnienie zaznaczonego tekstu.'

