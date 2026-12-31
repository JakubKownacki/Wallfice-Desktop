"""Bundle only the offline reading path. Do not copy developer material or legacy manifests."""
from pathlib import Path
from shutil import copy2
import re,sys
ROOT=Path(__file__).resolve().parents[2]
DOCS=('Instrukcja.md','Funkcje.md','Poczta.md','Zaleznosci.md','Praca-z-plikami.md')
PICTURES=('tools.webp','missing.webp','conflict.webp')
LINK=re.compile(r'\[([^\[\]]+)\]\(([^()]+)\)')
VERSION='Wallfice 1.3.1'

def install(root):
    folder=root/'docs'
    (folder/'site').mkdir(exist_ok=True,parents=True)
    for pic in PICTURES:copy2(ROOT/'docs/site'/pic,folder/'site'/pic)
    def replace(m):
        text,target=m.groups()
        if target.split('#')[0] in (*DOCS,'USB.md'):return f'[{text}]({target.split("#")[0]})'
        if target.startswith('site/') and target[5:] in PICTURES:return m.group()
        if target.startswith(('https://','http://')):return text+' (online)'
        return text
    for name in DOCS:
        s=(ROOT/'docs'/name).read_text('utf8')
        if name=='Instrukcja.md':
            s=re.sub(r'\[!\[(.*?)\]\((.*?)\)\]\(.*?\)',r'![\1](\2)',s)
        if name=='Funkcje.md':
            s=s.replace(s.splitlines()[2],'[Instrukcja](Instrukcja.md)')
        s=LINK.sub(replace,s)
        (folder/name).write_text(s,'utf8')
    copy2(ROOT/'docs/USB.md',folder/'USB.md')
    verify(root)

def verify(root):
    folder=root/'docs'
    count=0
    for name in (*DOCS,'USB.md'):
        s=(folder/name).read_text('utf8')
        if VERSION not in s[:100]:raise ValueError(name)
        for _,target in LINK.findall(s):
            path=(folder/target).resolve()
            if not path.is_relative_to(folder.resolve()) or not path.is_file():raise ValueError((name,target))
            count+=1
    if count<8 or VERSION not in (root/'Pierwsze-kroki.txt').read_text('utf8'):raise ValueError('Niepełna pomoc')
    print('Offline help',VERSION,'links',count)
if __name__=='__main__':verify(Path(sys.argv[1]))
