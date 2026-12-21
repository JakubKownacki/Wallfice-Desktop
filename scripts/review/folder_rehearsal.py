"""Use the installed package on synthetic scans only. Model a reviewed calendar entry."""

from datetime import datetime
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from openpyxl import load_workbook
from PIL import Image, ImageFont, ImageDraw
from pypdf import PdfReader
from wallfice.office import (
    automation,
    catalog,
    memory,
    organizer,
    personal,
    planner,
    sync,
)
from wallfice.storage.workspace import Workspace


def scan(path, lines):
    page = Image.new("RGB", (1654, 1200), "white")
    draw = ImageDraw.Draw(page)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 53)
    except OSError:
        font = ImageFont.truetype("arial.ttf", 53)
    for i, line in enumerate(lines):
        draw.text((100, 100 + i * 110), line, fill="black", font=font)
    page.save(path, resolution=200)
    assert not PdfReader(path).pages[0].extract_text().strip()


def run(base, out):
    store = Workspace(base / "Profil")
    out.mkdir()
    try:
        personal.init(store.db)
        planner.init(store.db)
        p = store.new_project("Faktury")
        other = store.new_project("Osobny")
        folder = base / "Dokumenty"
        folder.mkdir()
        sub = catalog.subscribe(store.db, p, "folder", str(folder))
        source = store.db.execute(
            "SELECT * FROM office_inputs WHERE id=?", (sub,)
        ).fetchone()
        automation.enable_cost(store, p)
        when = datetime(2026, 12, 7, 10)

        def refresh():
            for _ in range(10):
                if not sync.folders(store, source, lambda: False, print):
                    break
            else:
                raise AssertionError("Nie ukończono indeksacji")
            automation.run(store, p, when)

        refresh()
        doc = folder / "Skan.pdf"
        scan(
            doc,
            [
                "Faktura VAT nr FV/88/2026",
                "Data wystawienia: 18.11.2026",
                "Do zapłaty: 1230,50 PLN",
                "Termin płatności: 22.12.2026",
            ],
        )
        scan(
            folder / "Projekt.pdf",
            ["Kontrakt", "Wynagrodzenie 2 500 PLN.", "Termin do końca miesiąca."],
        )
        (folder / "Inny.txt").write_text("Umowa. Kwota 2 501 PLN.", encoding="utf8")
        copies = {p.name: p.read_bytes() for p in folder.iterdir()}
        refresh()
        for item in store.sources(p):
            source_data = store.source(item["id"])
            text = source_data["parts"][0]["text"]
            print("Odczyt", text[:205])
            if "1230,50" in text:
                bill = text
        q = "Znajdź umowę, w której była mowa o płatności 2500 zł."
        hits = memory.search(store.db, p, q)
        print("Znaleziono", [(hit.name, hit.idx, hit.label) for hit in hits])
        assert [hit.name for hit in hits] == ["Projekt.pdf"] and not memory.search(
            store.db, other, q
        )
        print(memory.evidence(store, hits[0], q))
        assert "2 500 PLN" in memory.evidence(store, hits[0], q).quote
        print(
            "OK Właściwa umowa, strona 1, kwota z obrazu, osobny projekt bez trafienia."
        )
        row = store.db.execute(
            "SELECT * FROM auto_output WHERE project=? AND kind='cost' AND slot='live'",
            (p,),
        ).fetchone()
        costs = automation.output_dir(store, p) / row["file"]
        book = load_workbook(costs, data_only=True)
        try:
            print("Arkusze", book.sheetnames)
            print("D5", book["2026-11"]["D5"].value, "G5", book["2026-11"]["G5"].value)
            assert (
                book["2026-11"]["D5"].value == 1230.50
                and book["2026-11"]["G5"].value == doc.name
            )
        finally:
            book.close()
        stamp = costs.stat().st_mtime_ns
        refresh()
        assert costs.stat().st_mtime_ns == stamp
        shutil.copyfile(costs, out / "Raport.xlsx")
        print("OK Powtórna synchronizacja bez powtórzenia faktury.")
        organizer.configure(store, p, folder)
        selected = [
            item for item in organizer.preview(store, p) if item.name == doc.name
        ]
        print("Propozycja folderu", [item.group for item in selected])
        assert len(selected) == 1 and selected[0].group == "Faktury"
        day, kind, quote, clock = next(
            r for r in planner.candidates(bill) if r[0] == "2026-12-22"
        )
        print("Propozycja dla kalendarza", day, kind, quote)
        planner.put(store.db, "Próba · FV/88", kind, day, clock, body=quote, path=doc)
        entries = planner.entries(store.db)
        assert len(entries) == 1 and entries[0]["day"] == day
        print("OK Zapis terminu po odrębnym zatwierdzeniu w teście.")
        assert copies == {
            p.name: p.read_bytes() for p in folder.iterdir() if p.is_file()
        }
        for name, data in copies.items():
            (out / name).write_bytes(data)
        print(
            "OK Pierwotne pliki bez zmian. Próba nie obejmuje automatycznej zmiany nazwy."
        )
    finally:
        store.db.close()


if __name__ == "__main__":
    with TemporaryDirectory() as root:
        run(Path(root), Path(sys.argv[1]).resolve())
