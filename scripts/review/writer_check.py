"""Generate three short scenes from a controlled outline. This is not a full novel."""
import sys
import sqlite3
import time
import threading
import zipfile
import tempfile
from pathlib import Path
from contextlib import closing
from PySide6.QtWidgets import QApplication
from docx import Document
from pypdf import PdfReader
from wallfice.office import books
from wallfice.ai.engine import Server


def run(binary,model,out):
    out.mkdir()
    t=time.monotonic()
    def log(x):
        print(round(time.monotonic()-t,1),x,flush=True)
    b=books.new('Kryminał o Jakubie, który ma noże zamiast palców. W bibliotece nad jeziorem ginie rękopis.',n=3)
    b.update(title='Ostatnia karta',words=160,bible='Jakub jest bibliotekarzem. Jego siostra Anna bada historię miasta. Rękopis wypożyczyła czytelnia.',ending='Anna schowała rękopis, by ochronić list matki przed publicznym odczytem. Zwraca go Jakubowi.')
    b['chapters']=[books.chapter(a,c) for a,c in [
        ('Puste pudełko','Jakub odkrywa brak rękopisu i niebieską nitkę w gablocie.'),
        ('Karta czytelnika','Jakub odnajduje podpis siostry i rozpoznaje nitkę z jej szala.'),
        ('List','Anna oddaje rękopis i wyjaśnia, dlaczego schowała list. Jakub przekłada odczyt.')]]
    with tempfile.TemporaryDirectory() as temp, Server(model,threading.Event(),log,binary=binary) as engine:
        for i in range(3):
            books.generate(b,i,engine,log)
            with closing(sqlite3.connect(Path(temp)/'writer.sqlite')) as db:
                books.init(db)
                books.save(db,b)
            with closing(sqlite3.connect(Path(temp)/'writer.sqlite')) as db:
                b=books.load(db,b['id'])
            log((i+1,len(b['chapters'][i]['body'].split())))
    log(books.check(b))
    for fmt in ['DOCX','PDF','EPUB']:
        file=out/('Szkic.'+fmt.lower())
        file.write_bytes(books.export(b,fmt))
        if fmt=='DOCX':
            txt='\n'.join(p.text for p in Document(file).paragraphs)
            assert all(ch['body'].split()[0] in txt and ch['name'] in txt for ch in b['chapters'])
        if fmt=='PDF':
            pdf=PdfReader(file)
            assert len(pdf.pages)>=3
            log(('PDF pages',len(pdf.pages)))
        if fmt=='EPUB':
            with zipfile.ZipFile(file) as z:
                assert not z.testzip() and z.read('mimetype')==b'application/epub+zip'
                assert len([x for x in z.namelist() if x.endswith('.xhtml')])>=3
        log(fmt+' OK')


if __name__=='__main__':
    app=QApplication([])
    run(*(Path(x).resolve() for x in sys.argv[1:]))
