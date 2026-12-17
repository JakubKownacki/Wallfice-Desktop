"""Cross-check installer contents and catalogue actual local distribution inputs."""
import csv
from pathlib import Path
import sys
import json
import re
from beta_inventory import PY_LICENSES
from scripts.windows import offline_verify as ov

def inventory(usb,out):
    inputs=json.loads((usb/'components.json').read_text())
    declarations=json.loads(Path('tools/pypi.json').read_text())
    languages=json.loads(Path('tools/media-lock.json').read_text())
    payload=json.loads((usb/'offline-sha256.json').read_text())
    rows=[['Składnik','Wersja lub plik','Suma SHA-256 źródła','Wpisy w aplikacji','Informacja z projektu do sprawdzenia','Pochodzenie']]
    for name,item in inputs.items():
        key=re.sub('[-_.]+','-',item['project']).lower()
        assert all(payload[rel]==sha for rel,_,_,sha in item['files'])
        if name.endswith('.whl'):
            assert all(item[k]==v for k,v in declarations[name].items())
            note=PY_LICENSES.get(key) or 'Sprawdź dołączone informacje'
            if key=='spylls':note='Niespójność danych MIT i pliku MPL-2.0. Wyjaśnić przed publikacją.'
        else:
            note='Sprawdź THIRD-PARTY-NOTICES.md i docs/Zaleznosci.md'
        rows.append([item['project'],item.get('version',name),item['sha256'],str(len(item['files'])),note,item['url']])
    for name,(url,sha) in languages.items():
        rows.append([name,'Pakiety Mowa',sha,'Osobne archiwa','Sprawdź warunki modelu lub głosu dla każdego pliku',url])
    rows.append(['Qwen3 4B Instruct 2507 Q4_K_M',ov.MODEL,ov.SHA,'Po połączeniu 5 części','Sprawdź licencję oryginalnego modelu oraz konwersji','docs/Zaleznosci.md'])
    for rel,sha in payload.items():
        if rel.endswith(('.ttf','.otf','.woff','.woff2','.traineddata','.ico','.svg')):
            rows.append([Path(rel).name,'Zasób instalatora',sha,'1','Do sprawdzenia z właścicielem zasobu',rel])
    with (out/'Skladniki.csv').open('w',encoding='utf-8-sig',newline='') as f:
        csv.writer(f,lineterminator='\n').writerows(rows)
    print(len(inputs),'źródeł,',len(declarations),'wheel,',len(languages),'dodatkowych pakietów lub modeli')
    print('Wpisów po instalacji zgodnych z deklaracją',sum(len(i['files']) for i in inputs.values()))

if __name__=='__main__':inventory(*map(Path,sys.argv[1:]))
