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
    return assemble(objs)

def assemble(objs):
    pdf = bytearray(b'%PDF-1.4\n')
    offsets = []
    for i, obj in enumerate(objs, 1):
        offsets.append(len(pdf))
        pdf += f'{i} 0 obj\n'.encode() + obj + b'\nendobj\n'
    end = len(pdf)
    pdf += b'xref\n0 %d\n0000000000 65535 f \n'%(len(objs)+1)
    for pos in offsets:
        pdf += b'%010d 00000 n \n'%pos
    return bytes(pdf)+b'trailer\n<</Size %d /Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n'%(len(objs)+1,end)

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

def training_pdf(pages, table=(), *, decoration='', rotate=0):
    """Fictional offers with searchable Polish glyphs. No external fonts or network."""
    letters = 'ąćęłńóśźżĄĆĘŁŃÓŚŹŻ'
    glyphs = 'aogonek cacute eogonek lslash nacute oacute sacute zacute zdotaccent'
    names = glyphs.split() + [word.capitalize() for word in glyphs.split()]
    encoding = dict(zip(letters, range(128, 128+len(letters))))
    def text(x, y, line):
        raw = bytes(encoding[c] if c in encoding else ord(c) for c in line)
        return f'BT /F1 13 Tf {x} {y} Td <{raw.hex()}> Tj ET'
    def stream(code):
        raw = code.encode('ascii')
        return b'<</Length %d>>\nstream\n'%len(raw)+raw+b'\nendstream'
    pairs = '\n'.join(f'<{v:02x}> <{ord(k):04x}>' for k,v in encoding.items())
    unicode_map = stream('/CIDInit /ProcSet findresource begin 12 dict begin begincmap\n'
        '/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n'
        '/CMapName /Demo def /CMapType 2 def\n1 begincodespacerange\n<00> <ff>\nendcodespacerange\n'
        f'{len(letters)} beginbfchar\n{pairs}\nendbfchar\nendcmap CMapName currentdict /CMap defineresource pop end end')
    kids = ' '.join(f'{5+2*i} 0 R' for i in range(len(pages)))
    objs = [b'<</Type /Catalog /Pages 2 0 R>>',
            f'<</Type /Pages /Count {len(pages)} /Kids [{kids}]>>'.encode(),
            ('<</Type /Font /Subtype /Type1 /BaseFont /Helvetica /ToUnicode 4 0 R '
             '/Encoding <</Type /Encoding /BaseEncoding /WinAnsiEncoding /Differences [128 /'+' /'.join(names)+']>>>>').encode(), unicode_map]
    for i, lines in enumerate(pages):
        cmds = [decoration] + [text(48,760-j*26,line) for j,line in enumerate(lines)]
        if table and i==0:
            cmds.extend(f'{x} 480 m {x} 640 l S' for x in range(40,521,120))
            cmds.extend(f'40 {y} m 520 {y} l S' for y in range(480,641,40))
            cmds.extend(text(47+c*120,615-r*40,val) for r,row in enumerate(table) for c,val in enumerate(row))
        objs.extend([(f'<</Type /Page /Parent 2 0 R /Rotate {rotate} /MediaBox [0 0 595 842] /Resources '
                      f'<</Font <</F1 3 0 R>>>> /Contents {6+2*i} 0 R>>').encode(), stream('\n'.join(cmds))])
    return assemble(objs)

def offers(put, prefix):
    for letter,price in [('A','1 200,00 zł netto rocznie'),('B','110,00 zł netto miesięcznie'),('C','920,00 zł netto')]:
        pages = [[f'Firma Demo {letter} | Oferta {letter}-17', 'Pakiet dla 3 stanowisk']]
        if letter=='B':
            pages.append(['Rozliczenie pakietu'])
        pages[-1].append('Cena: '+price)
        put(prefix+'Oferta_'+letter+'.pdf', training_pdf(pages))
    message = EmailMessage()
    message['From']='demo@example.invalid'
    message['To']='test@example.invalid'
    message['Subject']='Korekta oferty A-17'
    message.set_content('Firma Demo A | Oferta A-17\nPakiet dla 3 stanowisk\nKorekta ceny: 1 080,00 zł netto rocznie.')
    put(prefix+'Korekta_A.eml',message.as_bytes())

def generate(root):
    def put(rel,data):
        dest=root/rel
        dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.exists():
            with dest.open('xb') as f:
                f.write(data.encode('utf-8') if isinstance(data,str) else data)
    extra='src/wallfice/resources/'
    offers(put,extra)
    put(extra+'Album-oferta.txt','Przykład. Licencja na druk 100 albumów przez 12 miesięcy.\nWynagrodzenie: 600 zł.')
    put(extra+'Album-projekt.txt','Projekt ćwiczeniowy. Druk 200 albumów przez 24 miesiące.\nWynagrodzenie: 800 zł.\nTermin płatności 90 dni od faktury.\nKara umowna za brak zapłaty.\nUmowa powierzenia przetwarzania danych.\nWszelkie pola eksploatacji.')
    ex='examples/'
    def correspondence(subject, text, day=9):
        message=EmailMessage()
        message['From']='Dostawy Demo <dostawy@example.invalid>'
        message['To']='biuro@example.invalid'
        message['Date']=f'{day} Dec 2026 10:00:00 +0100'
        message['Subject']=subject
        message.set_content(text)
        return message.as_bytes()
    for rel,body in {
        'Sprawa-LT-4/01-Zamowienie.txt':'Zamówienie LT-4\nPakiet dla 4 stanowisk.\nTermin dostawy: 12.12.2026',
        'Sprawa-LT-4/02-Oferta.txt':'Firma Transport | Oferta LT-4\nPakiet dla 4 stanowisk.\nCena: 140,00 zł netto miesięcznie.\nTermin dostawy: 15.12.2026',
        'Sprawa-LT-4/03-Faktura.txt':'Faktura VAT nr FV/88/2026\nZamówienie LT-4\nUsługa transportowa\nData wystawienia: 18.11.2026\nDo zapłaty: 1 230,50 PLN',
        'Sprawa-LT-4/Korekta-i-pytanie.eml':correspondence('Korekta oferty LT-4','Firma Transport | Oferta LT-4\nPakiet dla 4 stanowisk.\nKorekta ceny: 110,00 zł netto miesięcznie.\nCzy potwierdzisz termin dostawy?'),
        'Kolejny-mail-LT-4/Prosba-o-piatek.eml':correspondence('Re: Korekta oferty LT-4','Czy możemy przesunąć termin dostawy LT-4 na piątek?',10),
        'Uzupelnienie-LT-4/WZ.txt':'WZ 512\nZamówienie LT-4\nPakiet dla 4 stanowisk',
        'Dostawy-0.12/Uzgodnienie-LT-4.txt':'Zamówienie LT-4\nPK-4 | 1 pakiet | 110 PLN netto | 2026-12',
        'Dostawy-0.12/FV-pakiet.txt':'Faktura FV/51\nZamówienie LT-4\nPK-4 | 1 pakiet | 140 PLN netto | 2026-12',
        'Dostawy-0.12/Dostawa-LT-7.txt':'Zamówienie LT-7\nTermin dostawy: 10.12.2026',
        'Dostawy-0.12/Dwie-sprawy.eml':correspondence('Uzgodnienia','LT-4 kosztuje 110 PLN.\nCzy możemy przełożyć dostawę LT-7 na piątek?\nDziękuję.'),
        'Dostawy-0.12/WZ-401.txt':'WZ 401\nZamówienie MAG-27\nTU-8 | 40 szt.',
        'Dostawy-0.12/WZ-402.txt':'WZ 402\nZamówienie MAG-27\nTU-8 | 35 szt.',
        'Dostawy-0.12/FV-towar.txt':'Faktura FV/35\nZamówienie MAG-27\nTU-8 | 80 szt. | 12 PLN netto',
        'Dostawy-0.12/Korekta-WZ-402.txt':'Korekta WZ 402\nZamówienie MAG-27\nTU-8 | -5 szt.',
        'Dostawy-0.12/Pozycja-LT-4.txt':'LT-4. PK-4. Jeden pakiet. 140 PLN netto miesięcznie.',
        'Dostawy-0.12/Zamowienie-MAG-27.txt':'Zamówienie MAG-27. Tuleja stalowa TU-8. 100 szt.',
        'Biuro-0.13/Test.txt':'Przykładowy wydatek na papier wynosi 40 PLN.',
        'Kosztorys-0.14/Oferta-remontu-biura.csv':'Pozycja;Ilość;Jednostka;Cena netto;Waluta;Kategoria\nMalowanie ścian;40;m²;35;PLN;Robocizna\nFarba;7;l;35;PLN;Materiały\nTaśma;2;szt.;;PLN;Materiały\n',
    }.items(): put(ex+rel,body)
    put(ex+'Biuro-0.18/Oferta-i-protokol.eml',mail('Proszę sprawdzić próbny załącznik.',True))
    original=training_pdf([['Firma Transport | Oferta LT-4','ENIGMA'],['Cena: 140 PLN netto miesięcznie.','Termin dostawy: 15.12.2026']])
    revised=training_pdf([['Firma Transport | Oferta LT-4'],['Cena: 110,00 zł netto miesięcznie.','Termin dostawy: 18.12.2026'],['Nowe warunki']])
    put(ex+'Kontrola-wysylki/LT-4-oferta-pierwotna.pdf',original)
    put(ex+'Kontrola-wysylki/LT-4-oferta-po-korekcie.pdf',training_pdf([['Firma Transport | Oferta LT-4'],['Cena: 110,00 zł netto miesięcznie.']]))
    grid=' '.join(f'{x} 615 m {x} 810 l S' for x in range(55,536,60))
    grid+=' '+' '.join(f'55 {y} m 535 {y} l S' for y in range(615,811,39))
    ink='90 70 m 140 122 l 130 90 l 200 130 l 165 65 l 248 110 l S'
    blue=f'q 0 0.25 0.9 RG 5 w {grid} {ink} Q'
    for name,color in [('A17',blue),('B04',f'q 0 0.65 0.2 RG 5 w {grid} Q')]:
        put(ex+'Dostawy-0.12/Skanowanie/'+name+'.pdf',training_pdf([['Rejestr przesyłek']],decoration=color))
    for name,angle in [('a',0),('b',90)]:
        put(ex+'Dostawy-0.12/Obrot/'+name+'.pdf',training_pdf([['Rejestr dostaw']],decoration=blue,rotate=angle))
    put(ex+'Dostawy-0.12/Pierwotna/Oferta.pdf',original)
    put(ex+'Dostawy-0.12/Nowa/Oferta.pdf',revised)
    from openpyxl import Workbook
    w=Workbook()
    w.active.title='Koszty'
    w.active.append(['Pakiet','Cena'])
    w.active.append(['LT-4',140])
    w.active['B2'].number_format='0.00 "zł"'
    w.active['C2']='=B2*12'
    w.create_sheet('Opis')['A1']='Pakiet miesięczny'
    buf=BytesIO()
    w.save(buf)
    put(ex+'Dostawy-0.12/Kosztorys.xlsx',buf.getvalue())

if __name__=='__main__':
    generate(Path(__file__).resolve().parents[2])
