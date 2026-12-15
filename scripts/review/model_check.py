"""Use an already verified local llama.cpp binary and a local Qwen GGUF. No sending."""
import sys
import tempfile
from pathlib import Path
from threading import Event
from io import BytesIO
from email import message_from_bytes
import time
from PySide6.QtWidgets import QApplication
from docx import Document
from pypdf import PdfReader
from openpyxl import load_workbook
from wallfice.ai.engine import Server
from wallfice.office import guard,operator,desk_commands as desk,catalog,sync,quotes,hub
from wallfice.storage.workspace import Workspace
from wallfice.sheets.workspace import Draft
from wallfice.ui.word_paper import pdf_bytes

COST='Przygotuj kosztorys remontu w Excelu z podsumowaniem wydatków'
QUOTE='Stwórz profesjonalną ofertę handlową, zapisz ją jako DOCX i PDF oraz przygotuj szkic maila'

def run(engine,model,out,temp):
    out.mkdir(parents=True,exist_ok=True)
    guard.network(temp,True)
    now=time.monotonic()
    with Server(model,Event(),lambda msg:None,engine) as server:
        for prompt,expected in [(COST,'estimate'),(QUOTE,'bundle')]:
            result=operator.steps(prompt,server)
            print(prompt,result,round(time.monotonic()-now,2),flush=True)
            assert result==[expected]
    store=Workspace(temp/'store')
    try:
        for i,body in enumerate(['Robocizna\nMalowanie: 40 m² × 35 zł/m² netto\nMateriały\nFarba: 7 l × 35 zł/l netto\n','Paleta EUR – 45 zł netto za sztukę']):
            p=store.new_project('Próba '+str(i))
            folder=temp/str(i)
            folder.mkdir()
            source=catalog.subscribe(store.db,p,'folder',str(folder))
            (folder/('Oferta remontu.txt' if i==0 else 'Ceny.txt')).write_text(body,encoding='utf8')
            cfg=store.db.execute('SELECT * FROM office_inputs WHERE id=?',(source,)).fetchone()
            while sync.folders(store,cfg,lambda:False,lambda msg:None):
                continue
            if i==0:
                kind,ident=desk.create(store,p,operator.request(COST,'estimate'))
                dest=out/'Kosztorys.xlsx'
                Draft.open(store,p,ident).book.export(dest)
                x=load_workbook(dest,data_only=True)
                assert x['Podsumowanie']['F5'].value==1645
                x.close()
                print('OK XLSX 1645')
            else:
                # Supply the missing quantity, recipient, transport and margin explicitly.
                query='Przygotuj ofertę dla firmy Delta na 10 palet. Wybierz najtańszego dostawcę i dolicz transport 100 zł i 20% marży'
                rows=quotes.candidates(store,p,desk.plan(query))
                calc=quotes.calculate(rows[0],100,20)
                sheet,doc,pdf=quotes.save(store,p,rows,0,calc,hub.client_name(query),None,quotes.body(rows[0],calc),pdf_bytes)
                for ident,suffix in [(doc,'docx'),(pdf,'pdf')]:
                    data=store.db.execute('SELECT data FROM editor_files WHERE project=? AND id=?',(p,ident)).fetchone()[0]
                    (out/('Oferta.'+suffix)).write_bytes(data)
                    if suffix=='docx':
                        assert Document(BytesIO(data)).paragraphs
                    else:
                        assert PdfReader(BytesIO(data)).pages[0].extract_text().strip()
                mail=store.db.execute('SELECT * FROM quote_exports WHERE project=?',(p,)).fetchone()[-1]
                assert message_from_bytes(mail)['Subject']
                (out/'Szkic.eml').write_bytes(mail)
                print('OK DOCX PDF EML po uzupełnieniu warunków, bez wysyłania')
    finally:
        store.db.close()

if __name__=='__main__':
    app=QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        run(*(Path(x).resolve() for x in sys.argv[1:]),Path(tmp))
