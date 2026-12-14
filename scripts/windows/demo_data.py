"""Generate fictional, offline tutorial data. No external documents or profiles."""
from pathlib import Path
from email.message import EmailMessage
from io import BytesIO

def sample_pdf(caption):
    stream = f'BT /F1 14 Tf 50 730 Td (Wallfice DEMO - {caption}) Tj ET'.encode('ascii')
    objs = [b'<</Type /Catalog /Pages 2 0 R>>', b'<</Type /Pages /Count 1 /Kids [3 0 R]>>',
            b'<</Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources <</Font <</F1 4 0 R>>>> /Contents 5 0 R>>',
            b'<</Type /Font /Subtype /Type1 /BaseFont /Helvetica>>',
            b'<</Length %d>>\nstream\n'%len(stream)+stream+b'\nendstream']
    pdf = bytearray(b'%PDF-1.4\n')
    offsets = []
    for i, obj in enumerate(objs, 1):
        offsets.append(len(pdf))
        pdf += f'{i} 0 obj\n'.encode() + obj + b'\nendobj\n'
    end = len(pdf)
    pdf += b'xref\n0 6\n0000000000 65535 f \n'
    for pos in offsets:
        pdf += b'%010d 00000 n \n'%pos
    return bytes(pdf)+b'trailer\n<</Size 6 /Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n'%end

def mail(text, attachment=False):
    m=EmailMessage()
    m['From']='demo@example.invalid'
    m['To']='test@example.invalid'
    m['Subject']='LT-4 / przykład szkoleniowy'
    m.set_content(text)
    if attachment:
        m.add_attachment(sample_pdf('LT-4 demo'), maintype='application',subtype='pdf',filename='Demo.pdf')
        m.set_boundary('wallfice-training-only')
    return m.as_bytes()

def generate(root):
    def put(rel,data):
        dest=root/rel
        dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.exists():
            with dest.open('xb') as f:
                f.write(data.encode('utf-8') if isinstance(data,str) else data)
    extra='src/wallfice/resources/'
    for letter,price in zip("ABC",[110,150,180]):
        put(extra+'Oferta_'+letter+'.pdf',sample_pdf(f'Pakiet {letter} - {price} PLN netto za miesiac'))
    put(extra+'Korekta_A.eml',mail('Korekta A. Nowa cena pakietu to 140 PLN netto.'))
    put(extra+'Album-oferta.txt','Przykład. Licencja na druk 100 albumów przez 12 miesięcy.')
    put(extra+'Album-projekt.txt','Projekt ćwiczeniowy. Druk 200 albumów przez 24 miesiące.')
    ex='examples/'
    for rel,body in {
        'Sprawa-LT-4/01-Zamowienie.txt':'Zamówienie LT-4. Pakiet dla czterech stanowisk. 110 PLN netto miesięcznie.',
        'Dostawy-0.12/Pozycja-LT-4.txt':'LT-4. PK-4. Jeden pakiet. 140 PLN netto miesięcznie.',
        'Dostawy-0.12/Zamowienie-MAG-27.txt':'Zamówienie MAG-27. Tuleja stalowa TU-8. 100 szt.',
        'Biuro-0.13/Test.txt':'Przykładowy wydatek na papier wynosi 40 PLN.',
        'Kosztorys-0.14/Oferta-remontu-biura.csv':'Pozycja;Ilość;Jednostka;Cena netto\nMalowanie;32;m2;20\n',
    }.items(): put(ex+rel,body)
    put(ex+'Biuro-0.18/Oferta-i-protokol.eml',mail('Proszę sprawdzić próbny załącznik.',True))
    put(ex+'Kontrola-wysylki/LT-4-oferta-pierwotna.pdf',sample_pdf('LT-4 - 110 PLN netto'))
    from openpyxl import Workbook
    w=Workbook()
    w.active.title='Koszty'
    w.active.append(['Pakiet','Cena'])
    w.active.append(['LT-4',140])
    buf=BytesIO()
    w.save(buf)
    put(ex+'Dostawy-0.12/Kosztorys.xlsx',buf.getvalue())

if __name__=='__main__':
    generate(Path(__file__).resolve().parents[2])
