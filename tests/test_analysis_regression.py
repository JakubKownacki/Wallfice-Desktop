"""Regression cases transcribed from the 30-prompt review and the financial examples."""
import csv
from pathlib import Path
import pytest
from PySide6.QtWidgets import QApplication
from scripts.review.dispatch_check import first_action
from wallfice.office import desk_commands as desk,lingua,continuity
from wallfice.sheets.book import Book
from wallfice.ui.design.media import Media

CASES=list(csv.reader((Path(__file__).parents[1]/'scripts/review/polecenia.csv').read_text(encoding='utf-8-sig').splitlines()))
EXPECTED="""rescue rescue rescue recover space last_document create-docx create-writer create-xlsx code brief brief
project_plan picture_table receipts captions shorts captions agenda fala compare brief screen_capture film_guide
create-pdf code captions captions code captions""".split()
assert len(CASES)==len(EXPECTED)==30


@pytest.mark.parametrize('n',range(30))
def test_first_selection(tmp_path,n):
    command,types=CASES[n]
    assert first_action(command,types.split(),tmp_path)==EXPECTED[n]


@pytest.mark.parametrize('text,total',[
    ('Kosztorys, malowanie 20 m² po 40 zł, farba 5 l po 30 zł',950),
    ('Kosztorys 20 m² malowania po 40 zł i 5 l farby po 30 zł',950),
    ('Kosztorys 2,5 h montażu po 80 zł, 3 sztuki stołu po 200 zł',800),
    ('Kosztorys 6 sztuk krzeseł po 250 zł',1500),
    ('Kosztorys: kafle 6 m² po 45 zł/m2 oraz farby 4 l po 15 zł/l',330)])
def test_money_in_rows(text,total):
    raw,note=desk.specified(text)
    assert float(Book(raw).value("Podsumowanie","F5"))==total
    assert 'zł' in note


@pytest.mark.parametrize('text',[
    'Kosztorys, montaż 6 h po 50 zł/kg',
    'Kosztorys 2 kg paneli po 12 zł i 4 litry',
    'Kosztorys, 3 l lakieru po 8 EUR',
    'Kosztorys, malowanie 20 m2 po 40 zł z rabatem 15%',
    'Kosztorys, farba 20 l po 23 zł netto i 4 l oleju po 6 zł brutto'])
def test_ambiguous_prices(text):
    assert not desk.positions(text)


@pytest.mark.parametrize('original,body,kind',[
    ('Jakub ma noże zamiast palców.', 'Jakub ma normalne palce.', 'cecha'),
    ('Jakub nigdy nie był w Gdańsku.', 'Jakub całe życie mieszkał w Gdańsku.', 'miejsce'),
    ('Jakub urodził się w 1990.', 'Jakub urodził się w 1999.', 'rok urodzenia')])
def test_consistency(original,body,kind):
    issues=list(continuity.warnings(dict(prompt=original,chapters=[dict(body=body)])))
    assert issues and original in issues[0] and body in issues[0] and kind in issues[0]


@pytest.mark.parametrize('command,source,out,formats,burn,soft',[
    ('tylko polskie napisy SRT bez angielskich',None,{'pl'},{'srt'},False,False),
    ('napisy z angielskiego na polski','en',{'pl'},{'srt','vtt'},False,False),
    ('dodaj napisy po polsku i wtop je w obraz',None,{'pl'},{'srt','vtt'},True,False),
    ('napisy po polsku i hiszpańsku, przełączalne MKV',None,{'pl','es'},{'srt','vtt'},False,True),
    ('angielskie napisy tylko VTT',None,{'en'},{'vtt'},False,False),
    ('z polskiego na hiszpański, napisy ASS','pl',{'es'},{'ass'},False,False),
    ('przetlumacz film na hiszpanski',None,{'es'},{'srt','vtt'},False,False),
    ('napisy po polsku i angielsku bez VTT',None,{'pl','en'},{'srt'},False,False)])
def test_subtitle_controls(command,source,out,formats,burn,soft):
    app=QApplication.instance() or QApplication([])
    dlg=Media(None,command=command)
    try:
        assert dlg.lang.currentIndex()==(0 if source is None else list(lingua.LANGS).index(source)+1)
        assert {k for k,v in dlg.choices.items() if v.isChecked()}==out
        assert {k for k,v in dlg.formats.items() if v.isChecked()}==formats
        assert dlg.burn.isChecked()==burn and dlg.soft.isChecked()==soft
    finally:
        dlg.deleteLater()
        app.processEvents()


@pytest.mark.parametrize("value", ["2 500 PLN", "2\u00a0500,00 zł", "2500 zł", "2\u202f500,00 PLN"])
def test_payment_evidence_preserves_exact_line(value):
    from types import SimpleNamespace
    from wallfice.office.memory import evidence
    title = "Umowa o płatności"
    line = f"Wynagrodzenie {value}."
    text = "\n".join([title, "Numer 2500", "Rata 2500,50 zł", "Wcześniej 12 500 PLN", line])
    store = SimpleNamespace(source=lambda sid: {"parts": [{"text": text, "label": "Strona 1"}]})
    hit = SimpleNamespace(sid=1, idx=0, name="Umowa.pdf")
    q = "Znajdź umowę, w której była mowa o płatności 2500 zł."
    entry = evidence(store, hit, q)
    assert entry.quote == line
    assert entry.name == hit.name and entry.idx == 0
