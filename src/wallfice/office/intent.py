"""Local command layer. The model may suggest a tool, never a path or a command line."""
import re
from wallfice.domain.language import fold
from . import quick

def clean(text):
    return fold(text).translate(str.maketrans('łŁ','ll')).lower()

def video_action(text):
    x=clean(text)
    if re.search(r"\bnapis(?:y|ow|ami|ach)\b|\b(?:srt|vtt)\b|subtitl",x) and "bez napis" not in x:return "words"
    for k,options in (
        ('gif',('gif',)),('still',('klatk','kadr z','zdjecie z filmu')),
        ('words',('transkry','rozpoznaj mow','wygeneruj napis','stworz napis','automatyczne napis','zrob napis')),
        ('silence',('usun cisz','skroc cisz')),('noise',('odszum','usun szum','ogranicz szum')),
        ('mute',('bez dzwieku','bez glosu','wycisz','usun dzwiek','usun audio')),
        ('blur',('rozmyj','zamaz film')),('portrait',('pionow','9:16','w pionie')),
        ('square',('kwadrat','1:1')),('wide',('poziom','16:9'))):
        if any(v in x for v in options):return k
    return 'join'

def understand(text,paths=()):
    x=clean(text)
    ext={p.suffix.lower() for p in paths}
    def has(*parts):return any(t in x for t in parts)
    if has('korespondencja seryjna','korespondencje seryjna','pisma z arkusza','listy seryjne'):return 'letters'
    if has('porownaj','roznice') and (has('pisma','pism','docx','umowy') or ext=={'.docx'}):return 'versions_doc'
    if has('miejsce na dysku','dane lokalne','zajmuje miejsce','rozmiar folder'):return 'storage'
    if has('os czasu','montaz','zmontuj','przetnij film','edytor wideo','edytor filmu'):return 'timeline'
    if (ext & quick.MEDIA or has("film","mp4","wideo","video")) and has("efekt","czarno-bial","kinow","wytnij cisz","rolk","tiktok","cieple kolor","wygasz"):return 'timeline'
    if video_action(text)=='words':return 'video'
    if len(paths)==1 and ext <= quick.DOCUMENTS and has("edytuj","otworz","popraw ten","pokaz plik"):return 'open'
    if has('rachunk','faktur','paragon') and has('tabel','xlsx','zestaw','zsumuj','podsumuj','arkusz'):return 'receipts'
    if not x.strip():return 'actions' if paths else 'all'
    if re.fullmatch(r'=?\s*\$?[a-z]{1,3}\$?\d+\s*[-+*/^]\s*\$?[a-z]{1,3}\$?\d+\s*',x):return 'sheet'
    if has('pracownia ksia','generator ksia','napisz krym','stworz krym','napisz powies','napisz bajk','napisz romans','napisz opowiad','napisz thriller') or (has('ksiazk','powies','opowiadanie','kryminal','basn','bajk') and has('stworz','napisz','pisac','pisz','generuj','nowa','zrob','zaprojektuj')):return 'writer'
    if has('kalendar','przypom','terminy','kiedy','wygasa','wygasnie','konczy sie','do kiedy','koniec umowy','data waznosci','odnowien','termin platnosci','termin w','termin na'):return 'agenda'
    if has('tabel','arkusz','excel') and has('zdjec','skan','obraz','zrzut','do xlsx'):return 'picture_table'
    if video_action(text)!='join' and (ext & quick.MEDIA or has('wideo','video','film','mp4','gif','klatk','kadr z','wycisz','usun dzwiek','usun audio','szum','cisz','nagran','transkry','rozpoznaj mow','napis')):return 'video'
    if has('film','mp4','wideo','video') and has('polacz','scal','usun dzwiek','sklej','bez dzwieku','pionow','rozmyj'):return 'video'
    if has('usun metadan','bez metadan'):return 'improve'
    if has('wydatk','faktur','paragon','rachunk') and has('policz','dodaj','zsumuj','zestaw','odczytaj','oblicz','wczytaj'):return 'bill'
    if has('zrob skan','skanuj dokument','wyprostuj'):return 'scan'
    if has('z notatek','z tekstu','z material','na podstaw') and has('pokaz','prezentac','slajd'):return 'gift'
    if has('znajdz','wyszuk','gdzie jest','gdzie mam','odszuk','szukaj','podobne zdj','najwieksze'):return 'find'
    if has('www','html','witryn','strone internet','edytor kod','pisz kod','kodowanie','koduj','landing','stronke','stworz stron','zrob stron','stworz mi stron','zrob mi stron','zaprojektuj stron') and not has('pdf'):return 'code'
    if has('czytel','ksiazk','epub','czytaj mi','czytnik','poczyta'):return 'reader'
    if has('metadan','przed wysla','prywatn','sprawdz plik'):return 'check'
    if has('przywr','odzysk','uszkodzon'):return 'recover'
    if has('podobn','zajmuje','miejsce na dysku','duze pliki'):return 'find'
    if has('porzad','duplikat','posortuj pliki','pulpit','balagan'):return 'cleanup'
    if has('wklej','schow','zrzut','screenshot','wycinek'):return 'clip'
    if has('telefon','przez qr','przeslij'):return 'phone'
    if has('reklamac','reklamow','zareklam','podanie','wypowiedzen','oswiadczen'):return 'letter'
    if re.search(r'\bcv\b|zyciorys',x):return 'cv'
    if has('nagraj','nagryw','dyktuj','mikrofon','spotkanie'):return 'record'
    if has('tlumacz','angielsk','niemieck','na polski'):return 'translate'
    if has('wyciagnij tekst','odczytaj','skopiuj tekst','ocr','przepisz','tekst ze','tekst z '):return 'ocr'
    if has('fisz','sprawdzian','quiz','egzamin','naucz','nauk','kartkow','powtor'):return 'quiz'
    if has('stres','notatk','wyjasnij','podsumuj tekst'):return 'learn'
    if has('budzet','paragon','gwarancj','archiw','platnosc','rachunk','zakup','przypom','wydatk','termine','terminy','faktur','subskrypc','kalendarz'):return 'archive'
    if has('gif','polacz film','scal film','zlacz film','wycisz','usun dzwiek','usun audio','kadr z','klatk','pionow','odszum','usun cisz','zamaz film'):return 'video'
    if has('mp3','wyciagnij dzwiek','sam dzwiek'):return 'mp3'
    if has('film','mp4','wideo','video','przytnij','napisy','nagran'):return 'mp4'
    if has('prezentac','slajd','pptx','powerpoint'):return 'slides'
    if has('arkusz','excel','xlsx','tabele','tabelke','tabeli'):return 'sheet'
    if has('porownaj','roznice'):return 'compare'
    if has('zmien nazw','nazwij','nazwa plik','ponazyw','przemianuj'):return 'names'
    if has('rozpak','wypak'):return 'unzip'
    if has('zip','spakuj'):return 'zip'
    if has('zaslon','zamaz','zakryj','ukryj dane'):return 'mask'
    if has('usun tlo','wytnij tlo','bez tla'):return 'cut'
    if has('popraw','wyostrz','wyprostuj','skan dokument','rozjasnij','skanuj dokument'):return 'improve'
    if has('podpis','rozdziel','podziel','numerac','usun stron','wytnij stron','edytuj','otworz','wypelnij'):return 'open'
    if has('na docx','do docx','na word','do word','na edytowalny'):return 'merge'
    if has('na pdf','do pdf','jeden pdf','w pdf','zrob pdf','polacz','scal','pdf') and not has('na jpg','na png','do jpg','do png'):
        if not paths and has('nowy pdf','pusty pdf'):return 'blank_pdf'
        return 'doc' if '.docx' in ext else 'pdf'
    if has('docx','word','dokument tekst','napisz','pismo','dokument'):return 'docx'
    for k in ('png','jpg','jpeg','webp'):
        if k in x:return 'pages' if '.pdf' in ext else k.replace('jpeg','jpg')
    if has('zmniejsz','kompres','rozmiar',' zdj','zdjeci','obraz','kb','mb'):
        if '.pdf' in ext:return 'pdf'
        if ext & quick.MEDIA:return 'mp4'
        return 'jpg'
    if has('format','konwert','zamien'):return 'actions'
    return ''

def terms(text):
    return re.sub(r'\b(znajdz|szukaj|odszukaj|pokaz|wyszukaj|gdzie|jest|mam|mi|m[oó]j|wszystkie|plik|pliki|podobne|zdjecia|najwieksze)\b',' ',clean(text)).strip()

