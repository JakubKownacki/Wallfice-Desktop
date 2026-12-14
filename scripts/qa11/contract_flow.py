"""Synthetic agreement in PDF (native and scan), DOCX, and text; no client files."""
import os, tempfile, time, io, random
from pathlib import Path
from docx import Document
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
import fitz
from wallfice.office import law_pl as pl,briefs
from PIL import Image

def work(root):
    font=Path(os.environ.get('WALLFICE_FONTS','/usr/share/fonts/truetype/artifacts'))/'inter/Inter_400Regular.ttf'
    pdfmetrics.registerFont(TTFont('Polish',str(font)))
    phrases=['UMOWA TESTOWA', 'Wynagrodzenie: 8400 zł brutto', 'Termin płatności: 90 dni od doręczenia faktury.',
             'Kara umowna za brak zapłaty wynosi 500 zł.', 'Licencja wyłączna.', 'Wystawa na pływalni pozostaje dozwolona.']
    text=root/'warunki.txt'
    text.write_text('\n'.join(phrases),encoding='utf-8-sig')
    pdf=root/'warunki.pdf'
    c=Canvas(str(pdf),pagesize=(595,842));c.setFont('Polish',16)
    doc=Document()
    for i,phrase in enumerate(phrases):
        c.drawString(46,737-i*48,phrase);doc.add_paragraph(phrase)
    c.save();word=root/'warunki.docx';doc.save(word)
    with fitz.open(str(pdf)) as p:
        rendered=p[0].get_pixmap(matrix=fitz.Matrix(3,3))
        im=Image.frombytes('RGB',(rendered.width,rendered.height),rendered.samples)
        scan=root/'skan.pdf';im.save(scan,'PDF',resolution=216,quality=95)
    def inspect(path,ocr=False):return briefs.inspect(path,lambda:False,ocr)
    try:inspect(scan)
    except ValueError:print('Scan without OCR • rejected')
    else:raise AssertionError('Scan must not be approved as readable')
    for f in [text,word,pdf,scan]:
        source=inspect(f,f==scan)
        marks=pl.source_review([source],mode=2)
        print(f.name,len(source.lines),[(m.code,m.where) for m in marks])
        assert {'time','penalty','exclusive'}<={m.code for m in marks}
        if f==scan:assert any(m.code=='ocr' for m in marks)
        briefs.fresh([source])
    assert not pl.compare_numbers([inspect(pdf),inspect(word)])
    print('OK • PDF + scan + DOCX + TXT')
    for k in (1,2):
        fields=briefs.LICENSE if k==2 else briefs.SERVICE
        for num in range(25):
            vals={key:'Łódź – '+key+' & <próba> '+str(num) for key in fields}
            vals.update(price=f'{8500+num} zł brutto',term='01.01.2027 – 20.02.2027')
            if k==2:vals.update(exclusive='wyłączna' if num%2 else 'niewyłączna')
            raw=briefs.produce(k,[],[],'',0,vals,{},bool(num%2))
            reread=Document(io.BytesIO(raw))
            assert (b'PK'==raw[:2])
            for para in reread.paragraphs:
                if para.text.startswith('Wynagrodzenie   '):
                    para.runs[-1].text='999 999 zł';break
            buf=io.BytesIO();reread.save(buf)
            try:pl.verify_docx(buf.getvalue(),k,vals)
            except ValueError as exc:assert 'Wynagrodzenie' in str(exc)
            else:raise AssertionError('Zmiana ceny powinna zostać wykryta.')
    print('OK • 50 odczytów i 50 wykrytych podmian kwoty w wygenerowanych projektach')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:work(Path(d))
