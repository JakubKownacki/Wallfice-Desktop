"""Visual page indexing, aligned version comparison and selective claim exports."""
from difflib import SequenceMatcher
from io import BytesIO
import json
import re
from pathlib import Path
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED
from PIL import Image, ImageChops, ImageStat, ImageOps, ImageDraw
from docx import Document
import pypdfium2 as pdfium
from . import cases
from .catalog import fold


def visual_part(doc, idx):
    return doc['ext'] in ('.pdf','.png','.jpg','.jpeg') or (
        doc['ext']=='.eml' and bool(re.search(r'\.pdf · Strona \d+$',doc['parts'][idx]['label'],re.I))
    )


def page_image(store, p, sid, idx, size=700):
    doc = cases.scoped(store, p, sid)
    src = store.files / (doc['hash'] + doc['ext'])
    if doc['ext'] == '.pdf' or (doc['ext'] == '.eml' and visual_part(doc, idx)):
        if doc['ext'] == '.eml':
            from wallfice.readers.files import pdf_attachment
            attachment, number = pdf_attachment(src, doc, idx)
            pdf = pdfium.PdfDocument(attachment['data'])
            idx = number - 1
        else:
            pdf = pdfium.PdfDocument(str(src))
        try:
            page = pdf[idx]
            try:
                scale = min(size / max(page.get_size()), 2.5)
                bitmap = page.render(scale=scale)
                try:
                    return bitmap.to_pil().convert('RGB')
                finally:
                    bitmap.close()
            finally:
                page.close()
        finally:
            pdf.close()
    if doc['ext'] not in ('.png', '.jpg', '.jpeg'):
        raise ValueError('Wybierz obraz lub PDF.')
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert('RGB')
        im.thumbnail((size, size))
        return im.copy()


def features(image):
    small = image.resize((96, 120)).convert('RGB')
    zones = []
    for y in range(3):
        part = small.crop((0, y * 40, 96, y * 40 + 40))
        colors = {'niebiesk': 0, 'zielon': 0, 'czerwon': 0}
        for r, g, b in part.getdata():
            if b > r + 22 and b > g + 8:
                colors['niebiesk'] += 1
            if g > r + 18 and g > b + 12:
                colors['zielon'] += 1
            if r > g + 35 and r > b + 30:
                colors['czerwon'] += 1
        gray = part.convert('L')
        mask = gray.point(lambda v: 1 if v < 225 else 0)
        rows = [sum(mask.crop((0, i, 96, i + 1)).getdata()) for i in range(40)]
        cols = [sum(mask.crop((i, 0, i + 1, 40)).getdata()) for i in range(96)]
        zones.append(dict(colors={k:v/3840 for k,v in colors.items()},ink=sum(rows)/3840,
                          grid=sum(v>=50 for v in rows)>=2 and sum(v>=12 for v in cols)>=2,
                          mark=any(2<=v<50 for v in rows)))
    return zones


def search(store, p, query):
    query = fold(query)
    color = next((k for k in ('niebiesk', 'zielon', 'czerwon') if k in query), None)
    table = 'tabel' in query
    mark = any((s in query for s in ('odrecz', 'uwag', 'dopisk', 'podpis')))
    if not any((color, table, mark)):
        return []
    pos = next((i for i, k in enumerate(('gor', 'srodk', 'dol')) if k in query), None)
    mark_zone = 2 if 'dol' in query else pos if pos is not None else 2
    result = []
    for row in store.sources(p):
        if row['ext'] not in ('.pdf', '.jpg', '.jpeg', '.png'):
            continue
        doc = store.source(row['id'])
        if not (store.files / (doc['hash'] + doc['ext'])).exists():
            continue
        for idx, _ in enumerate(doc['parts']):
            cache = store.db.execute('SELECT features FROM dl_page WHERE sid=? AND part=?', (row['id'], idx)).fetchone()
            if cache:
                z = json.loads(cache[0])
            else:
                z = features(page_image(store, p, row['id'], idx))
                with store.db:
                    store.db.execute('INSERT OR REPLACE INTO dl_page VALUES(?,?,?)', (row['id'], idx, json.dumps(z)))
            allowed = [pos] if pos is not None else list(range(3))
            options = []
            for n in allowed:
                if color and z[n]['colors'][color] < 0.006:
                    continue
                if table and (not z[n]['grid']):
                    continue
                if mark and (not z[mark_zone]['mark']):
                    continue
                score = (min(z[n]['colors'][color] * 8, 1) if color else 0) + int(table) + int(mark)
                options.append((score, n))
            if options:
                score, n = max(options)
                result.append((score, row['id'], idx, sorted(set([n] + ([mark_zone] if mark else [])))))
    return sorted(result, key=lambda r: -r[0])


def highlighted(img, zones):
    out = img.copy()
    draw = ImageDraw.Draw(out)
    for n in zones:
        draw.rectangle((2,n*out.height//3+2,out.width-3,(n+1)*out.height//3-3),outline='#a43c08',width=4)
    return out


def compare(store, p, left, right):
    a = cases.scoped(store, p, left)
    b = cases.scoped(store, p, right)
    def pages(doc):
        return [(part['text'], page_image(store, p, doc['id'], i, 360)) for i, part in enumerate(doc['parts'])]
    old, new = (pages(a), pages(b))
    def thumb(im):
        return ImageOps.pad(im.convert('L'), (48, 64), color=255)
    lefts = [thumb(img) for _, img in old]
    rights = [[thumb(img.rotate(r, expand=True)) for r in (0, 90, 180, 270)] for _, img in new]
    def distance(i, j):
        values = [ImageStat.Stat(ImageChops.difference(lefts[i], t)).mean[0] / 255 for t in rights[j]]
        v = min(values)
        text = SequenceMatcher(None, old[i][0][:4000], new[j][0][:4000], autojunk=False).ratio() if old[i][0] and new[j][0] else None
        return ((min(1, v * 3) + (1 - text if text is not None else min(1, v * 3))) / 2, values.index(v) * 90)
    n, m = (len(old), len(new))
    costs = {(0, 0): 0}
    prev = {}
    for i in range(n + 1):
        for j in range(m + 1):
            if not (i or j):
                continue
            opts = []
            if i and j:
                d, r = distance(i - 1, j - 1)
                opts.append((costs[i - 1, j - 1] + d, i - 1, j - 1, r))
            if i:
                opts.append((costs[i - 1, j] + 0.42, i - 1, j, 0))
            if j:
                opts.append((costs[i, j - 1] + 0.42, i, j - 1, 0))
            cost, ii, jj, rot = min(opts, key=lambda x: x[0])
            costs[i, j] = cost
            prev[i, j] = (ii, jj, rot)
    rows = []
    while n or m:
        i, j, rot = prev[n, m]
        if i == n:
            rows.append((None, j, 0, 'Dodana strona'))
        elif j==m:
            rows.append((i, None, 0, 'Usunięta strona'))
        else:
            aa, bb = (old[i][0].splitlines(), new[j][0].splitlines())
            changes = []
            for tag, x, y, u, v in SequenceMatcher(None, aa, bb, autojunk=False).get_opcodes():
                if tag != 'equal':
                    changes.extend(('− ' + s for s in aa[x:y]))
                    changes.extend(('+ ' + s for s in bb[u:v]))
            aimg = old[i][1]
            bimg = new[j][1].rotate(rot, expand=True).resize(aimg.size)
            visual = ImageChops.difference(aimg, bimg).convert('L').point(lambda x: 255 if x > 22 else 0).getbbox()
            if visual:
                changes.append('Zmiana obrazu strony. Porównaj podglądy.')
            if rot:
                changes.append('Obrócono podgląd o ' + str(rot) + '°.')
            for doc, k in ((a, i), (b, j)):
                part = doc['parts'][k]
                if part.get('ocr') in ('error', 'empty') or part.get('confidence', 100) < 70:
                    changes.append('Niepewny odczyt OCR · ' + doc['name'] + ' · ' + part['label'])
            rows.append((i, j, rot, '\n'.join(changes) or 'Bez wykrytych różnic'))
        n, m = (i, j)
    return list(reversed(rows))


def export_claim(store, p, c, path, draft, selected, notes=()):
    case = cases.get(store.db, p, c)
    if not selected or not draft.strip():
        raise ValueError('Wybierz dowód i wpisz treść reklamacji.')
    path = Path(path)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        package = Path(tmp) / 'reklamacja.zip'
        with ZipFile(package, 'w', ZIP_DEFLATED) as z:
            docx = Document()
            docx.add_heading('Reklamacja · ' + case['code'], 0)
            for paragraph in draft.splitlines():
                docx.add_paragraph(paragraph)
            docx.add_heading('Chronologia i dowody', 1)
            for n, (sid, idx, quote) in enumerate(selected, 1):
                source = cases.scoped(store, p, sid)
                part = source['parts'][idx]
                if not quote or quote not in part['text']:
                    raise ValueError('Zmieniony fragment dowodu.')
                label = f"{n}. {source['name']} · {part['label']}"
                stamp = source['meta'].get('date', '')
                docx.add_paragraph((stamp + ' · ' if stamp else '') + label)
                docx.add_paragraph(quote)
                if visual_part(source, idx):
                    b = BytesIO()
                    page_image(store, p, sid, idx, 2200).save(b, 'PNG')
                    z.writestr(f'Dowody/{n:02}-strona-{idx + 1}.png', b.getvalue())
                else:
                    z.writestr(f'Dowody/{n:02}-fragment.txt', label + '\n\n' + quote)
            for nid in notes:
                note = store.db.execute('SELECT * FROM dl_note WHERE id=? AND case_id=?', (nid, c)).fetchone()
                if not note:
                    raise ValueError('Notatka poza sprawą.')
                docx.add_paragraph('Notatka z rozmowy · ' + note['stamp'] + ' · ' + note['author'])
                docx.add_paragraph(note['kind'] + ' · ' + note['text'])
            body = BytesIO()
            docx.save(body)
            z.writestr('Reklamacja.docx', body.getvalue())
        package.replace(path)
