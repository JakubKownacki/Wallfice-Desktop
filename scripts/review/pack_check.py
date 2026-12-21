"""Check editable project assets, archive portability and actual sheet recalculation."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import zipfile
from PySide6.QtWidgets import QApplication
from wallfice.office import business_kit as b,project_pack as p
from wallfice.sheets.book import Book,user_value

NAME="Dąb i Len"
PLAN="Pracownia mebli na wymiar dla małych mieszkań.\nOmówienie projektu i pomiar u klienta.\nPrzygotowanie próbki drewna i akceptacja wykończenia.\nMontaż i odbiór zamówienia."
ROWS=[("Stół dębowy","2","szt.","1350,50","Materiały"),("Krzesło","6","szt.","315,00","Materiały"),("Montaż","2,5","h","120","Robocizna")]


def check(out):
    files=p.render(NAME,PLAN,ROWS,'netto',p.FORMATS)
    data=b.extend(files,NAME,PLAN,ROWS,'netto')
    paths=p.save(out,NAME,data,business=True)
    src=paths['zip'].parent
    assert not b.changed(src)
    assert 'Logo.svg' in paths['html'].read_text('utf8')
    with TemporaryDirectory() as d:
        d=Path(d)
        with zipfile.ZipFile(src/"Projekt.zip") as z:
            assert not z.testzip() and len(z.namelist())==11
            for x in z.namelist():
                assert Path(x).name==x
                assert z.read(x)==(src/x).read_bytes()
                (d/x).write_bytes(z.read(x))
        assert not b.changed(d)
        print('11/11 plików z ZIP zgodnych z oryginałami. Kontrola zestawu OK.')
        sheet=Book((d/"Kosztorys.xlsx").read_bytes())
        print(sheet.value('Podsumowanie','F5'))
        assert float(sheet.value('Podsumowanie','F5'))==4891.0
        sheet.set_cells({('Materiały','B5'):user_value('3')})
        print(sheet.value('Podsumowanie','F5'))
        assert float(sheet.value('Podsumowanie','F5'))==6241.5
        sheet.export(d/"Kosztorys.xlsx")
        assert float(Book((d/"Kosztorys.xlsx").read_bytes()).value('Podsumowanie','F5'))==6241.5
        assert b.changed(d)==['Kosztorys.xlsx']
        print("OK wersja po zmianie, po eksporcie oraz wykrycie rozbieżności.")
        book=Book((d/'Prognoza.xlsx').read_bytes())
        assert book.value('Prognoza','E2') in ('',None)
        book.set_cells({('Prognoza','B2'):user_value('10000'),('Prognoza','C2'):user_value('3500,50')})
        print('Saldo po uzupełnieniu',book.value('Prognoza','E2'))
        assert float(book.value('Prognoza','E2'))==1608.5
        print('OK')


if __name__=='__main__':
    app=QApplication([])
    check(Path(sys.argv[1]))
