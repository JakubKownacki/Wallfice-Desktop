"""Release checks on scoped local data. No platform or signature assertions."""

import hashlib
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from docx import Document
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt
from scripts.windows import offline_verify as usb
from wallfice.ai import engine, analysis
from wallfice.office import (
    briefs,
    guard,
    planner,
    life,
    versions,
    team,
    cases,
    guidance,
    hub,
)
from wallfice.__main__ import open_workspace, Window
from wallfice.ui import dom
from wallfice.ui.design import library, theme
from wallfice.ui.workflows import Board
from wallfice.ui.launchpad import ALL, tool_matches
from wallfice.ui.tool_catalog import metadata, groups_for
from wallfice.editors.files import DocumentDraft
from wallfice.editors.word import blank

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def profile(tmp_path, monkeypatch):
    monkeypatch.setenv("WALLFICE_HOME", str(tmp_path))
    app = QApplication.instance() or QApplication([])
    store = open_workspace(tmp_path / "profile")
    p = store.new_project("Pracownia")
    guard.network(store.home, True)
    w = Window(store, dashboard=True, tabbed=True, project=p)
    w.office.timer.stop()
    h = dom.install(w, True)
    w.resize(1366, 768)
    w.show()
    QTest.qWait(70)
    yield SimpleNamespace(store=store, p=p, w=w, h=h, app=app)
    w.hide()
    w.deleteLater()
    app.processEvents()
    store.db.close()


def test_offline_manifest_missing_extra_corruption(tmp_path):
    a = tmp_path / "work"
    a.mkdir()
    x = a / "a"
    x.write_bytes(b"AB")
    (a / usb.MANIFEST).write_text(json.dumps(usb.inspect(a)))
    usb.verify(a)
    for wrong in [b"AC", None]:
        if wrong:
            x.write_bytes(wrong)
        else:
            x.unlink()
        with pytest.raises(ValueError):
            usb.verify(a)
    x.write_bytes(b"AB")
    (a / "unknown").touch()
    with pytest.raises(ValueError):
        usb.verify(a)


def test_offline_parts(tmp_path, monkeypatch):
    assert usb.SHA == engine.SHA and usb.MODEL == engine.MODEL
    exe = tmp_path / "Wallfice-3.0.0-Full-Offline-x64.exe"
    stage = tmp_path / "target"
    stage.mkdir()
    assert not usb.install_model(stage, tmp_path / "Offline.exe")
    with pytest.raises(ValueError):
        usb.install_model(stage, exe)
    data = b"123456789"
    for k, v in [("SIZE", 9), ("BLOCK", 2), ("SHA", hashlib.sha256(data).hexdigest())]:
        monkeypatch.setattr(usb, k, v)
    for i, name in enumerate(usb.PARTS):
        (tmp_path / name).write_bytes(data[i * 2 : i * 2 + 2])
    (tmp_path / usb.PARTS[0]).write_bytes(b"13")
    with pytest.raises(ValueError):
        usb.install_model(stage, exe)
    assert not list(stage.rglob("*.part")) and not list(stage.rglob("*.gguf"))
    (tmp_path / usb.PARTS[0]).write_bytes(b"12")
    assert usb.install_model(tmp_path, exe)
    assert (tmp_path / "models" / usb.MODEL).read_bytes() == data


def test_native_identifier():
    raw = dict(
        field="key", value="Oferta PN-25", unit="", part="p", quote="Oferta PN-25"
    )
    page = dict(text="Oferta PN-25", label="Strona 1")
    pieces = {"p": dict(idx=0, offset=0, **page)}
    src = dict(id=14, parts=[page])
    assert analysis.ocr_identifier_quote(raw, pieces, src)["value"] == "PN-25"
    assert not analysis.ocr_identifier_quote(dict(raw, value="PN-26"), pieces, src)
    src["parts"].append(dict(text="Oferta PN-26", label="Strona 2"))
    assert not analysis.ocr_identifier_quote(raw, pieces, src)


def test_polish_aliases_and_icons():
    for text, expected in [
        ("skan", "ocr"),
        ("skan", "scan"),
        ("zmniejsz film", "mp4"),
        ("porównaj ceny", "project_compare"),
        ("zapisz kopię", "project_backup"),
    ]:
        assert tool_matches(expected, text)
    assert len(groups_for(ALL)) == 7
    for key in ALL:
        icon = metadata(key)[1]
        assert (
            icon != "ChevronRight"
            and (ROOT / "src/wallfice/resources/word-icons" / (icon + ".png")).is_file()
        ), key


def test_project_search_keyboard_and_themes(profile, tmp_path):
    w, h, store, p = profile.w, profile.h, profile.store, profile.p
    path = tmp_path / "Dokument lokalny.docx"
    path.write_bytes(blank())
    library.remember(store, p, path)
    assert not library.entries(
        SimpleNamespace(store=store, project=store.new_project("Drugi"))
    )
    h.routes[2][0].click()
    assert w.mode_stack.currentIndex() == 0
    h.routes[0][0].click()
    assert w.mode_stack.currentIndex() == 1
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QPushButton
    from wallfice.ui.easy_start import Guide
    opened=[]
    def dismiss():
        dlg=profile.app.activeModalWidget()
        opened.append(isinstance(dlg,Guide))
        if dlg:dlg.reject()
    assert not any(b.isVisible() and b.text()=="Asystent" for b in w.findChildren(QPushButton))
    assert profile.app.activeModalWidget() is None
    QTimer.singleShot(100,dismiss)
    QTest.keyClick(w, Qt.Key_K, Qt.ControlModifier)
    assert opened==[True]
    w.activateWindow()
    QTest.qWait(40)
    QTest.mouseClick(h.search,Qt.LeftButton)
    assert h.search.hasFocus()
    h.search.setText("Dokument lokalny")
    QTest.qWait(260)
    assert any(
        "Dokument lokalny.docx" in h.matches.item(i).text()
        for i in range(h.matches.count())
    )
    QTest.keyClick(h.search, Qt.Key_Escape)
    assert not h.matches.isVisible()
    path.write_bytes(b"changed")
    assert "Zmieniono" in library.entries(w)[0][-1]
    path.unlink()
    assert "Brak" in library.entries(w)[0][-1]
    for mode in theme.MODES:
        theme.apply(h, mode)
        assert h.colours == theme.colors(mode)
        assert h.start.dashboard.isVisible()


def test_service():
    values = dict(
        first="Pracownia Test",
        second="Studio Jezioro",
        subject="Skład katalogu",
        price="870,00 PLN netto",
        pay="14 dni",
        term="2031-02-20",
        accept="Protokół",
        stop="Na piśmie",
        data="Bez danych klientów",
    )
    assert briefs.legal_checks(1, values) == ([], [])
    doc = Document(BytesIO(briefs.contract(1, values)))
    content = doc.element.xml
    for value in values.values():
        assert value in content


def test_warranty(profile):
    store = profile.store
    item = dict(key="monitor-test", name="Monitor")
    for day in ["2031-02-10", "2031-02-11"]:
        life.event(store, item, "Gwarancja", day, "termin umowny", "", 7, 0)
    rows = planner.entries(store.db)
    assert len(rows) == 1 and "2031-02-11" in str(dict(rows[0]))
    assert "Monitor" in str(dict(rows[0]))


def test_team_and_help(profile, tmp_path):
    s, p = profile.store, profile.p
    for path in sorted((ROOT / "examples/Sprawa-LT-4").iterdir()):
        s.import_path(p, path)
    c = cases.list_cases(s.db, p)[0]["id"]
    folder = tmp_path / "board"
    folder.mkdir()
    team.configure(s, folder)
    fact = cases.details(s, p, c)["fields"]["Termin dostawy"][0]
    key = team.publish(
        s, p, c, "Anna", [(fact["sid"], fact["idx"], fact["quote"], True)]
    )
    board = Board(profile.w.office)
    board.show()
    assert board.cases.count() == 1
    board.status.setCurrentText("W toku")
    board.owner.setText("Jan")
    board.save()
    board.refresh()
    assert (
        board.owner.text() == "Jan"
        and team.read(team.board(s), key)["status"] == "W toku"
    )
    assert board.history.count() >= 2
    board.hide()
    hits = guidance.find_material(s, p, "Termin dostawy")
    assert any(hit.sid == fact["sid"] for hit in hits)
    other = s.new_project("Bez dostępu")
    assert not guidance.find_material(s, other, "Termin dostawy")


def test_trace(profile):
    from wallfice.ui.life import Timeline

    store, p = profile.store, profile.p

    def content(text):
        doc = Document()
        doc.add_paragraph(text)
        b = BytesIO()
        doc.save(b)
        return b.getvalue()

    doc = DocumentDraft(store, p, "docx", "Pracownia", content("Wersja pierwsza"))
    doc.change(content("Wersja druga"))
    win = Timeline(profile.h.start)
    win.reload()
    idx = next(
        i
        for i in range(win.log.count())
        if "Wersja pierwsza" in (win.log.setCurrentRow(i) or win.view.toPlainText())
    )
    old = win.row()
    copy = versions.copy_version(store, p, "docx", doc.id, old["id"], "Pracownia")
    assert copy.id != doc.id
    assert "Wersja pierwsza" in Document(BytesIO(copy.data)).element.xml
    assert "Wersja druga" in Document(BytesIO(doc.data)).element.xml


def test_compact_require_identical_evidence():
    from types import SimpleNamespace

    src = {
        "name": "Stawka.pdf",
        "id": 123,
        "parts": [
            {
                "label": "Strona 1",
                "text": "Pracownia Rzeka | Oferta KN/529\nPakiet na 17 osób\nAbonament: 150,50 EUR brutto za rok",
            }
        ],
    }

    def read(answer):
        pieces = {p["part"]: p for p in next(analysis.batches(src, 5000))}
        return analysis.compact_offer(
            SimpleNamespace(ask=lambda *a: answer), src, pieces
        )

    expected = dict(typ="oferta", numer="KN/529", okres="rok")
    assert read(expected)["records"][0]["price"]["unit"] == "EUR"
    for override in [dict(typ="inne"), dict(numer="KN/520"), dict(okres="brak")]:
        with pytest.raises(ValueError):
            read(expected | override)
    text = src["parts"][0]["text"]
    for extra in [
        "\nKorekta: 29,00 EUR netto",
        "\nNie przyjmować oferty",
        "\nOferta P-11",
        "\nAnulowana",
    ]:
        src["parts"][0]["text"] = text + extra
        assert read(expected) is None


def test_update_missing_reference(profile):
    from PySide6.QtWidgets import QMessageBox
    from PySide6.QtCore import QTimer
    import sys

    if sys.platform == "win32" and (ROOT / "Wallfice-Setup.exe").exists():
        pytest.skip("Requires an isolated source tree without an installed reference")
    info = []

    def dismiss():
        dlg = profile.app.activeModalWidget()
        if isinstance(dlg, QMessageBox):
            info.append(dlg.text())
            dlg.accept()

    QTimer.singleShot(100, dismiss)
    profile.h.start.run("project_update")
    assert len(info) == 1 and "nowszego wydania" in info[0]


def test_catalog_filters_and_setting_target(profile):
    h = profile.h
    start = h.start
    catalog = start.catalog
    start.show_catalog()
    app = QApplication.instance()
    for keyword, category in [
        ("OCR", 0),
        ("", 2),
        ("BrakTakiegoNarzędzia", 0),
        ("", 0),
        ("OCR", 2),
        ("", 0),
    ]:
        catalog.category.setCurrentIndex(category)
        catalog.search.setText(keyword)
        catalog.refresh()
        app.processEvents()
        expected = [
            key
            for i, (_, keys) in enumerate(groups_for(ALL), 1)
            for key in keys
            if category in (0, i) and tool_matches(key, keyword)
        ]
        assert catalog.visible_keys == expected
        assert {
            key for key, b in catalog.buttons.items() if b.isVisibleTo(catalog)
        } == set(expected)
    h.search.setText("ustawienia dostępność")
    QTest.qWait(240)
    row = next(
        i for i in range(h.matches.count()) if "Dostępność" in h.matches.item(i).text()
    )
    h.matches.setCurrentRow(row)
    QTest.keyClick(h.search, Qt.Key_Return)
    QTest.qWait(80)
    assert start.pages.currentWidget() == start.prefs
    assert start.preference_targets["Dostępność"].hasFocus()


def test_library_sizes_and_sorting(profile, tmp_path):
    for size in [0, 40000, 2150000, 1400]:
        path = tmp_path / f"{size}.docx"
        path.write_bytes(b"x" * size)
        library.remember(profile.store, profile.p, path)
    table = library.Recent(profile.h.start, True)
    table.refresh(mode=1)
    table.sortItems(2, Qt.AscendingOrder)
    assert [table.topLevelItem(i).data(0, Qt.UserRole)[4] for i in range(4)] == [
        0,
        1400,
        40000,
        2150000,
    ]
    assert table.topLevelItem(0).text(2) == "0 B"


def test_real_file_jobs(profile, tmp_path):
    """Run the actual threaded file actions from the visible panel."""
    from pypdf import PdfReader
    from PIL import Image
    from wallfice.editors import pdf
    from zipfile import ZipFile
    from time import monotonic

    h, w = profile.h, profile.w
    h.select(0)
    f = h.files
    f.destination = tmp_path / "kopie"

    def prepare(key, paths):
        f.clear()
        f.setmode(key)
        f.add(paths)
        assert f.setmode(key)
        assert f.key == key

    def output():
        assert f.go.isEnabled()
        f.go.click()
        until = monotonic() + 20
        while w.ai_worker is not None and monotonic() < until:
            QTest.qWait(30)
        assert w.ai_worker is None and len(f.outputs) == 1
        return f.outputs[0]

    sources = [tmp_path / f"strona-{i}.pdf" for i in range(2)]
    for i, path in enumerate(sources):
        path.write_bytes(pdf.insert_text(pdf.blank(), 0, f"WP-{i}", 25, 30, 13))
    original = [p.read_bytes() for p in sources]
    prepare("pdf", sources)
    assert f.items.count() == 2 and not f.items.item(0).icon().isNull()
    f.items.setCurrentRow(1)
    f.controls[0].click()
    result = PdfReader(output())
    assert [p.extract_text().strip() for p in result.pages] == ["WP-1", "WP-0"]
    assert original == [p.read_bytes() for p in sources]
    lines = ["Żółć i źródła", "Kwota 123,45 zł"]
    files = [tmp_path / f"część{i}.txt" for i in range(2)]
    for path, line in zip(files, lines):
        path.write_text(line, encoding="utf-8")
    prepare("merge", files)
    doc = Document(output())
    text = "\n".join(p.text for p in doc.paragraphs)
    assert text.index(lines[0]) < text.index(lines[1])
    prepare("zip", files)
    packed = output()
    with ZipFile(packed) as z:
        assert z.testzip() is None
        assert all(z.read(p.name) == p.read_bytes() for p in files)
    prepare("unzip", [packed])
    f.sorted.setChecked(False)
    folder = output()
    assert all((folder / p.name).read_bytes() == p.read_bytes() for p in files)
    photo = tmp_path / "barwa.png"
    Image.new("RGB", (100, 60), "#007f87").save(photo)
    before = photo.read_bytes()
    for kind, fmt in [("jpg", "JPEG"), ("webp", "WEBP"), ("png", "PNG")]:
        prepare(kind, [photo])
        with Image.open(output()) as image:
            image.load()
            assert image.format == fmt and image.size == (100, 60)
    assert photo.read_bytes() == before


def test_offer_text_survives_pdf_export(profile):
    """The PDF must be searchable, including letters that may form ligatures."""
    from pypdf import PdfReader
    import pypdfium2
    from wallfice.ui.word_paper import pdf_bytes

    doc = Document()
    sentence = "Łączna cena netto · 687,50 PLN"
    doc.add_heading(sentence, level=1)
    doc.add_paragraph("Cena obejmuje transport.")
    data = pdf_bytes(doc)
    plain = PdfReader(BytesIO(data)).pages[0].extract_text()
    with pypdfium2.PdfDocument(data) as check:
        page = check[0]
        text = page.get_textpage().get_text_range()
    for extraction in (plain, text):
        assert sentence in " ".join(extraction.split())
        assert "Cena obejmuje transport." in " ".join(extraction.split())


def test_setup_from_catalog(profile, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    from wallfice.office.folder_index import folders
    from wallfice.ui.sheet_editor import SheetEditor
    from openpyxl import load_workbook
    import shutil

    w = profile.w
    h = profile.h
    office = w.office
    panel = office.first_run
    panel.dismiss()
    w.views.setCurrentIndex(1)
    h.start.show_catalog()
    h.start.catalog.buttons["project_setup"].click()
    QTest.qWait(50)
    assert panel.isVisible() and panel.folder_button.isVisible()
    root = tmp_path / "Materiały"
    root.mkdir()
    source = ROOT / "examples/Kosztorys-0.14/Oferta-remontu-biura.csv"
    shutil.copyfile(source, root / source.name)
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: str(root))
    panel.folder_button.click()
    office.timer.stop()
    row = profile.store.db.execute(
        "SELECT * FROM office_inputs WHERE project=?", (profile.p,)
    ).fetchone()
    assert row["address"] == str(root)
    folders(profile.store, row, lambda: False, lambda *_: None)
    office.refresh()
    assert panel.estimate_button.isEnabled()
    panel.estimate_button.click()
    QTest.qWait(80)
    editor = w.findChild(SheetEditor)
    assert editor and editor.isVisible()
    output = tmp_path / "Kosztorys.xlsx"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(output), ""))
    editor.download()
    book = load_workbook(output, data_only=True)
    assert book["Podsumowanie"]["F5"].value == 1645
    book.close()


def test_reopen_comparison_from_catalog(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QTextBrowser
    from PySide6.QtCore import QTimer
    from wallfice.readers.files import read_file
    from wallfice.domain.offers import ranking

    monkeypatch.setenv("WALLFICE_HOME", str(tmp_path))
    app = QApplication.instance() or QApplication([])
    root = tmp_path / "profile"
    store = open_workspace(root)
    project = store.new_project("Trzy oferty")
    for path in sorted((ROOT / "examples/offers").glob("Oferta_*.pdf")):
        store.ingest(project, read_file(path))
    expected = ranking(store.rows(project))
    assert "brak okresu" in expected
    store.db.close()
    store = open_workspace(root)
    w = Window(store, dashboard=True, tabbed=True, project=project)
    w.office.timer.stop()
    h = dom.install(w, True)
    w.show()
    h.start.show_catalog()
    captured = []

    def read_report():
        dialog = app.activeModalWidget()
        if dialog:
            try:
                captured.append(dialog.findChild(QTextBrowser).toPlainText())
            finally:
                dialog.reject()

    try:
        QTimer.singleShot(60, read_report)
        h.start.catalog.buttons["project_result"].click()
        assert captured and expected in captured[0]
    finally:
        w.hide()
        w.deleteLater()
        app.processEvents()
        store.db.close()
