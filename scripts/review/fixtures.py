"""Generate disposable synthetic test inputs outside the production manifest."""
from io import BytesIO
from pathlib import Path
import sys
from docx import Document
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts/windows'))
from demo_data import offers, training_pdf


def generate(root):
    def put(rel, data):
        file=root/rel
        file.parent.mkdir(parents=True,exist_ok=True)
        if file.exists():
            raise FileExistsError(f'Use a clean test tree. Already exists: {rel}')
        file.write_bytes(data)
    offers(put, 'offers/')
    doc=Document()
    doc.add_heading('Wymagania', 1)
    row=doc.add_table(rows=1,cols=2).rows[0]
    row.cells[0].text='Liczba stanowisk'
    row.cells[1].text='3'
    buf=BytesIO()
    doc.save(buf)
    put('offers/Wymagania.docx',buf.getvalue())
    rows=[['Pakiet','Kod','Cena','Osoby'],['Dom','0016','45 PLN','3'],
          ['Biuro','0017','79,50 PLN','8'],['Firma','0018','120 PLN','12']]
    put('Pakiety_biurowe.pdf',training_pdf([['Pakiety biurowe','Oferta do 31.03.2027'],
        ['Wdrożenie: 250 PLN','Od 15.01.2027']],rows))
    img=Image.new('RGB',(1654,2339),'white')
    painter=ImageDraw.Draw(img)
    try:
        font=ImageFont.truetype('DejaVuSans.ttf',53)
    except OSError:
        font=ImageFont.truetype('arial.ttf',53)
    for i,line in enumerate(['Pracownia Łąka | Oferta SK-41','Pakiet dla 4 stanowisk.',
                              'Cena: 185,50 zł netto miesięcznie.', 'Płatność przelewem.']):
        painter.text((110,180+i*100),line,fill='black',font=font)
    buf=BytesIO()
    img.save(buf,format='PDF',resolution=200,quality=96)
    put('ocr/Oferta-skan.pdf',buf.getvalue())

if __name__=='__main__':
    generate(ROOT/'examples')
