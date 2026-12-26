"""Bundle only the offline reading path. Do not copy developer material or legacy manifests."""
from pathlib import Path
from shutil import copy2
import re,sys
ROOT=Path(__file__).resolve().parents[2]
DOCS=('Instrukcja.md','Funkcje.md','Poczta.md','Zaleznosci.md','Praca-z-plikami.md')
PICTURES=('tools.webp','missing.webp','conflict.webp')
LINK=re.compile(r'\[([^\[\]]+)\]\(([^()]+)\)')
VERSION='3.0.0.11'

def install(root):
    folder=root/'docs'
    (folder/'site').mkdir(exist_ok=True,parents=True)
    for pic in PICTURES:copy2(ROOT/'docs/site'/pic,folder/'site'/pic)
    def replace(m):
        text,target=m.groups()
        if target.split('#')[0] in DOCS:return f'[{text}]({target.split("#")[0]})'
        if target.startswith('site/') and target[5:] in PICTURES:return m.group()
        if target.startswith(('https://','http://')):return text+' (online)'
        return text
    for name in DOCS:
        s=(ROOT/'docs'/name).read_text('utf8')
        if name=='Instrukcja.md':
            s=s.replace(s.splitlines()[2],'[Katalog narzędzi](Funkcje.md) · [Poczta](Poczta.md) · [Instalacja offline](USB.md)')
            s=re.sub(r'\[!\[(.*?)\]\((.*?)\)\]\(.*?\)',r'![\1](\2)',s)
        if name=='Funkcje.md':
            s=s.replace(s.splitlines()[2],'[Instrukcja](Instrukcja.md)')
        s=LINK.sub(replace,s)
        if name=='Instrukcja.md':s=s.replace('· Instalacja offline','· [Instalacja offline](USB.md)')
        (folder/name).write_text(s,'utf8')
    (folder/'USB.md').write_text('''# Wallfice 3.0.0.11 · zestaw testowy bez podpisu

Na komputerze z internetem utwórz pusty folder na nośniku z 5 GB wolnego miejsca. Skopiuj do niego Wallfice-Instaluj.exe z archiwum tej kompilacji. Otwórz Wallfice-3.0.0-USB.exe i wybierz ten folder. Kreator sprawdzi istniejące pliki i pobierze brakujące części. W razie błędu sumy przenieś błędny plik poza folder, zachowaj pozostałe i ponów.

Po sprawdzeniu kompletu dziesięciu plików przenieś cały folder. Na drugim komputerze przygotuj 7 GB wolnego miejsca i uruchom Wallfice-Instaluj.exe. Nie łącz części ręcznie. Przed ponowną instalacją zamknij program i zachowaj osobną kopię profilu.
''','utf8')
    verify(root)

def verify(root):
    folder=root/'docs'
    count=0
    for name in (*DOCS,'USB.md'):
        s=(folder/name).read_text('utf8')
        if name!='Praca-z-plikami.md' and VERSION not in s[:100]:raise ValueError(name)
        for _,target in LINK.findall(s):
            path=(folder/target).resolve()
            if not path.is_relative_to(folder.resolve()) or not path.is_file():raise ValueError((name,target))
            count+=1
    if count<8 or VERSION not in (root/'Pierwsze-kroki.txt').read_text('utf8'):raise ValueError('Niepełna pomoc')
    print('Offline help',VERSION,'links',count)
if __name__=='__main__':verify(Path(sys.argv[1]))
