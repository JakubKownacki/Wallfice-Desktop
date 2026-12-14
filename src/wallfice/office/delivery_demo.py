from pathlib import Path
import shutil
from . import cases, delivery, delivery_files
from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[3] / 'examples'


def demo(store):
    row = store.db.execute("SELECT value FROM office_prefs WHERE name='demo_delivery12'").fetchone()
    p = int(row[0]) if row else store.new_project('Przykład 0.12 · Kontrola dostaw')
    with store.db:
        store.db.execute("INSERT OR REPLACE INTO office_prefs VALUES('demo_delivery12',?)", (str(p),))
    for src in sorted((ROOT / 'Sprawa-LT-4').iterdir()):
        store.import_path(p, src)
    for src in sorted((ROOT / 'Dostawy-0.12').iterdir()):
        if src.suffix in ('.txt', '.eml', '.pdf'):
            store.import_path(p, src)
    ids = {r['name']: r['id'] for r in store.sources(p)}
    def setup(code, name, item, title, kind, unit, qty):
        c = store.db.execute('SELECT id FROM work_cases WHERE project=? AND code=?', (p, code)).fetchone()[0]
        if not delivery.lines(store, p, c):
            d = store.source(ids[name])
            ev = cases.evidence(d, 0, d['parts'][0]['text'])
            delivery.add_line(store, p, c, item, title, kind, unit, qty, ev)
        return c
    c = setup('LT-4', 'Pozycja-LT-4.txt', 'PK-4', 'Pakiet dla czterech stanowisk', 'Usługa', 'pakiet', 1)
    g = setup('MAG-27', 'Zamowienie-MAG-27.txt', 'TU-8', 'Tuleja stalowa', 'Towar', 'szt.', 100)
    lid = delivery.lines(store, p, c)[0]['id']
    if not store.db.execute('SELECT 1 FROM dl_target WHERE line=?', (lid,)).fetchone():
        path = store.home / 'Przykłady' / 'Kosztorys LT-4.xlsx'
        path.parent.mkdir(exist_ok=True)
        if not path.exists():
            shutil.copyfile(ROOT / 'Dostawy-0.12' / 'Kosztorys.xlsx', path)
        binding = delivery_files.inspect_cell(path, 'Koszty', 'B2')
        delivery_files.add_target(store, p, c, lid, 'Excel', 'Kosztorys · Koszty!B2', binding['value'], dict(field='Cena', binding=binding))
        delivery_files.add_target(store, p, c, lid, 'Zadanie', 'Sprawdź budżet pakietu', 'Sprawdź budżet przy 140 PLN', dict(field='Cena', match='140'))
    return (p, c)
