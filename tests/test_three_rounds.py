"""Regression cases for the RC2 shortcuts, project history and calendar."""
from datetime import date, datetime, timedelta
from types import SimpleNamespace
import json

import pytest
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from wallfice.__main__ import open_workspace, Window
from wallfice.office import guard, hub, planner
from wallfice.ui import dom
from wallfice.ui.design import library
from wallfice.ui.launchpad import tool_results


@pytest.fixture
def profile(tmp_path, monkeypatch):
    monkeypatch.setenv("WALLFICE_HOME", str(tmp_path))
    app = QApplication.instance() or QApplication([])
    store = open_workspace(tmp_path / "profile")
    pid = store.new_project("Pracownia")
    guard.network(store.home, True)
    w = Window(store, dashboard=True, tabbed=True, project=pid)
    w.office.timer.stop()
    h = dom.install(w, True)
    w.show()
    QTest.qWait(70)
    try:
        yield SimpleNamespace(w=w, s=h.start, db=store.db, store=store, p=pid)
    finally:
        w.hide()
        w.deleteLater()
        app.processEvents()
        store.db.close()


def test_typo_search():
    assert tool_results("arkuzs") == (["sheet"], True)
    assert not tool_results("arkusz")[1]
    assert tool_results("kalenadrz", ["docx"]) == ([], False)
    assert "agenda" in tool_results("kalenadrz")[0]


def test_catalog_favorite_shortcut(profile):
    s = profile.s
    s.show_catalog()
    s.catalog.buttons["agenda"].star.click()
    assert "agenda" in library.read_list(profile.store, 0, "favorite3")
    s.dashboard.set_shortcut("agenda", 1)
    s.dashboard.set_shortcut("agenda", 3)
    saved = library.read_list(profile.store, 0, "quick3")
    assert saved[3] == "agenda" and len(set(saved)) == 4


def test_relink_and_forget(profile, tmp_path):
    a = tmp_path / "Umowa.docx"
    a.write_bytes(b"v1")
    library.remember(profile.store, profile.p, a)
    hub.put(profile.store, profile.p, "pinned3", json.dumps([str(a)]))
    a.write_bytes(b"v2+")
    assert library.entries(profile.w)[0][-1] == library.CHANGED
    b = a.rename(tmp_path / "Umowa po zmianach.docx")
    assert library.entries(profile.w)[0][-1] == library.MISSING
    library.update_reference(profile.w, profile.p, str(a), b)
    assert library.read_list(profile.store, profile.p, "pinned3") == [str(b)]
    library.update_reference(profile.w, profile.p, str(b))
    assert b.read_bytes() == b"v2+"
    assert not library.read_list(profile.store, profile.p, "pinned3")


def test_relink_constraints(profile, tmp_path):
    a = tmp_path / "Wycena.docx"
    a.write_bytes(b"a")
    library.remember(profile.store, profile.p, a)
    b = a.rename(tmp_path / "Nowa.pdf")
    with pytest.raises(ValueError):
        library.update_reference(profile.w, profile.p, str(a), b)
    with pytest.raises(ValueError):
        library.update_reference(profile.w, profile.p + 1, str(a))
    assert library.entries(profile.w)[0][0] == str(a)


def test_next_start(profile):
    day = "2030-01-31"
    for name, time in [("Pomiar", "14:30"), ("Przegląd", "15:00"), ("Telefon", "23:45")]:
        planner.put(profile.db, name, "Spotkanie", day, time)
    assert planner.time_conflicts(profile.db, day, "14:30", "Termin") == (["Pomiar"], "15:30")
    assert planner.time_conflicts(profile.db, day, "23:45", "Termin") == (["Telefon"], None)


def test_snooze(profile):
    now = datetime(2030, 1, 31, 23, 55)
    planner.put(profile.db, "Wizyta", "Spotkanie", "2030-01-31", "14:00", cycle=1)
    item = planner.entries(profile.db)[0]
    for minutes in (15, 60, 180, None):
        planner.snooze(profile.db, item, now, minutes=minutes)
        due = now + timedelta(minutes=minutes) if minutes else datetime(2030, 2, 1, 9)
        assert not planner.pending(profile.db, due - timedelta(seconds=1))
        assert len(planner.pending(profile.db, due)) == 1
    planner.complete(profile.db, item)
    assert planner.entries(profile.db)[0]["day"] == "2030-02-28"


def test_filters(profile):
    from wallfice.ui.agenda import Agenda
    for offset, title in [(-1, "Wczoraj"), (0, "Dziś"), (1, "Jutro")]:
        planner.put(profile.db, title, "Spotkanie", (date.today() + timedelta(days=offset)).isoformat())
    window = Agenda(profile.s)
    window.show()
    try:
        window.today_filter.click()
        assert [x["title"] for x in window.shown] == ["Dziś"]
        window.overdue_filter.click()
        assert [x["title"] for x in window.shown] == ["Wczoraj"]
        window.overdue_filter.click()
        assert len(window.shown) == 3
    finally:
        window.close()
