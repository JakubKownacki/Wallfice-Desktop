from unittest.mock import patch
from decimal import Decimal
from io import BytesIO
from wallfice.office import education, paper_tools
from wallfice.sheets import formula


def test_money_rounding():
    calc=formula.Calculator(None)
    for expr,amount in [("ROUND(2.675,2)","2.68"),("ROUND(-2.675,2)","-2.68"),("ROUND(1.005*3,2)","3.02")]:
        assert calc.evaluate("Arkusz1",formula.tree("="+expr))==Decimal(amount)


def test_card_boundaries():
    rows=education.make_cards("Autor: prof. Jan Nowak\nAutor: prof.  Jan Nowak\nAutor: prof. Jan Kowalski")
    assert [r.a for r in rows]==["prof. Jan Nowak","prof. Jan Kowalski"]


def test_docx_preserves_links_inside_text():
    from docx import Document
    d=Document()
    p=d.add_paragraph('Contact ')
    p.add_run('abc@').bold=True
    p.add_run('example.org')
    p.add_run(' or visit https://example.net/page?ref=451 today.')
    raw=BytesIO()
    d.save(raw)
    def translate(lines,*args):
        assert not any('@' in x or 'example' in x for x in lines)
        return {'pl':[s.upper() for s in lines]}
    with patch('wallfice.office.lingua.multi',translate):
        result=paper_tools.translate(raw.getvalue(),'.docx','en','pl')
    p=Document(BytesIO(result)).paragraphs[0]
    assert p.text=='CONTACT abc@example.org OR VISIT https://example.net/page?ref=451 TODAY.'
    assert p.runs[1].bold


def test_small_text_crop():
    from wallfice.readers.ocr_worker import for_recognition
    from PIL import Image
    im=Image.new("L",(227,18))
    assert for_recognition(im).size==(568,45)
    page=Image.new("L",(2400,3000))
    assert for_recognition(page) is page


def test_clickable_text_never_moves_to_neighbouring_run():
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    d=Document()
    p=d.add_paragraph('Read ')
    link=OxmlElement("w:hyperlink")
    link.set(qn('r:id'),p.part.relate_to("https://example.org/help",RT.HYPERLINK,is_external=True))
    for value in ("he","lp"):
        run=p.add_run(value)
        link.append(run._r)
    p._p.append(link)
    p.add_run(' now.')
    stream=BytesIO()
    d.save(stream)
    words={'Read':'Przed rozpoczęciem pracy przeczytaj','help':'instrukcję','now.':'teraz.'}
    def translate(lines,*args):
        return {'pl':[words[s] for s in lines]}
    with patch('wallfice.office.lingua.multi',translate):
        raw=paper_tools.translate(stream.getvalue(),'.docx','en','pl')
    out=Document(BytesIO(raw)).paragraphs[0]
    assert out.hyperlinks[0].text=='instrukcję'
    assert out.hyperlinks[0].url=='https://example.org/help'
    assert out.text=='Przed rozpoczęciem pracy przeczytaj instrukcję teraz.'
