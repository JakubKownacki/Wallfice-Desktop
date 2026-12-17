"""Generate an offline reader from real screenshots and the two public CSVs."""
from pathlib import Path
import sys
import base64
import csv
import json
from PIL import Image
from io import BytesIO

def encode(path):
    out=BytesIO()
    with Image.open(path) as im:
        im.thumbnail((1600,1100))
        im.save(out,'WEBP',quality=90,method=3)
    return 'data:image/webp;base64,'+base64.b64encode(out.getvalue()).decode()

def generate(evidence,target):
    root=Path(__file__).resolve().parents[2]
    def data(file):
        return list(csv.reader((root/'docs'/file).open(encoding='utf-8-sig')))[1:]
    tools={row[-1]:row[2] for row in data('Narzedzia.csv')}
    manual=[]
    for row in data('Przeglad.csv'):
        k=row[0]
        if k not in tools:continue
        pictures={}
        for mode,folder in [('Jasny','final'),('Nocny','verified/dark'),('Kontrast','verified/contrast')]:
            view=json.loads((evidence/folder/(k+'.json')).read_text())['views'][0]
            if view[0]=='QFileDialog':continue
            pictures[mode]=encode(evidence/folder/view[1])
        for path in (evidence/'wejscia').glob(k+'*.png'):
            if path.stem in (k,k+'-1'):pictures['Próba z danymi']=encode(path)
        featured={'docx':'docx','sheet':'xlsx','slides':'pptx','project_manage':'projects',
                  'rescue':'rescue','open':'pdf','captions':'subs','timeline':'film',
                  'project_estimate':'estimate','project_library':'files','agenda':'calendar'}
        if k in featured:pictures['Przykład']=encode(evidence/'gallery'/(featured[k]+'.png'))
        if k=='code':
            for n,layout in [('Menu','menu'),('Portfolio','portfolio'),('Katalog','catalog'),('Książka','editorial'),('Wydarzenie','schedule')]:
                pictures[n]=encode(evidence/'sites-usb'/(layout+'-1440.png'))
        assert pictures,k
        manual.append(dict(key=k,title=row[1],category=row[2],status=row[3],trial=row[4],limit=row[5],
                           needs=row[6],step=tools[k],extra=row[11],pictures=pictures))
    assert len(manual)==119
    template=Path(__file__).with_suffix('.html').read_text('utf-8')
    data=json.dumps(manual,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    target.write_text(template.replace('/*DATA*/[]',data),encoding='utf-8')
    print(len(manual),'narzędzi',sum(len(t['pictures']) for t in manual),'zrzutów')

if __name__=='__main__':generate(*map(Path,sys.argv[1:]))
