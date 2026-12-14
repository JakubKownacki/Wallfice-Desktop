"""WordprocessingML commands shared by the ribbon and document tests."""
import csv
from copy import deepcopy
from io import BytesIO, StringIO
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_STORED

from docx.enum.style import WD_STYLE_TYPE
from docx.opc.constants import RELATIONSHIP_TYPE as RT, CONTENT_TYPE as CT
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor, Cm
from docx.text.run import Run

from . import word
from .files import read_file, LIMIT


def node(name, **attributes):
    result = OxmlElement("w:" + name)
    for key, value in attributes.items():
        result.set(qn("w:" + key), str(value))
    return result


def field(instruction, cached):
    obj = node("fldSimple", instr=instruction, dirty="true")
    obj.append(word.styled_run(cached))
    return obj


def atom(element):
    """Structures presented as one inline object in the editor."""
    if element.tag in (qn("w:fldSimple"), qn("w:hyperlink"), qn("m:oMath")):
        return True
    content = [c.tag for c in element if c.tag != qn("w:rPr")]
    return element.tag == qn("w:r") and (content in ([qn("w:drawing")], [qn("w:footnoteReference")])
        or (content == [qn("w:br")] and element.find(qn("w:br")).get(qn("w:type")) in ("page", "column")))


def inline_parts(p):
    """Yield runs and indivisible objects as displayed on the document surface."""
    for child in p._p:
        if child.tag==qn("w:pPr"):
            continue
        if child.tag!=qn("w:r"):
            yield "object",child
            continue
        children=[v for v in child if v.tag!=qn("w:rPr")]
        simple={qn("w:t"),qn("w:tab"),qn("w:cr"),qn("w:br")}
        if all(v.tag in simple and not(v.tag==qn("w:br") and v.get(qn("w:type"))) for v in children):
            yield "text",child
        else:
            for v in children:
                piece=OxmlElement("w:r")
                if child.rPr is not None:
                    piece.append(deepcopy(child.rPr))
                piece.append(deepcopy(v))
                if v.tag==qn("w:br") and v.get(qn("w:type")) in ("page","column"):
                    typ="break"
                else:
                    typ="text" if v.tag in simple else "object"
                yield typ,piece


def insert_inline(paragraph, start, end, element):
    """Offsets use one character per object, independent of its displayed result."""
    pos = 0
    before, after = [], []
    for kind, child in inline_parts(paragraph):
        if kind != "text":
            size = 1
            if pos + size <= start:
                before.append(child)
            elif pos >= end:
                after.append(child)
        elif child.tag == qn("w:r"):
            value = Run(child, paragraph).text
            size = len(value)
            if pos + size <= start:
                before.append(child)
            elif pos >= end:
                after.append(child)
            else:
                if pos < start:
                    before.append(word.styled_run(value[:start-pos], child))
                if pos + size > end:
                    after.append(word.styled_run(value[end-pos:], child))
        else:
            raise ValueError("Wybierz edytowalny akapit.")
        pos += size
    if not 0 <= start <= end <= pos:
        raise ValueError("Zaznaczenie wykracza poza akapit.")
    for child in list(paragraph._p):
        if child.tag != qn("w:pPr"):
            paragraph._p.remove(child)
    paragraph._p.extend(before + [element] + after)


def hyperlink(doc, title, target):
    from urllib.parse import urlsplit
    if urlsplit(target).scheme.lower() not in ("https", "http", "mailto") or not title.strip():
        raise ValueError("Podaj tekst oraz adres https://, http:// albo mailto:.")
    item = node("hyperlink")
    item.set(qn("r:id"), doc.part.relate_to(target, RT.HYPERLINK, is_external=True))
    run = word.styled_run(title)
    run.get_or_add_rPr().extend([node("color", val="0563C1"), node("u", val="single")])
    item.append(run)
    return item


def footnote(doc, content):
    from lxml import etree
    try:
        part = doc.part.part_related_by(RT.FOOTNOTES)
        root = parse_xml(part.blob)
    except KeyError:
        root = node("footnotes")
        for ident, kind in ((-1, "separator"), (0, "continuationSeparator")):
            item = node("footnote", id=ident, type=kind)
            p, r = node("p"), node("r")
            r.append(node(kind))
            p.append(r)
            item.append(p)
            root.append(item)
        part = Part(PackURI("/word/footnotes.xml"), CT.WML_FOOTNOTES, b"", doc.part.package)
        doc.part.relate_to(part, RT.FOOTNOTES)
    ident = max([0] + [int(c.get(qn("w:id"))) for c in root if c.tag == qn("w:footnote")]) + 1
    item, p = node("footnote", id=ident), node("p")
    marker = node("r")
    marker.get_or_add_rPr().append(node("vertAlign", val="superscript"))
    marker.append(node("footnoteRef"))
    p.extend([marker, word.styled_run(" " + content)])
    item.append(p)
    root.append(item)
    if hasattr(part, "_element"):
        part._element = root
    else:
        part._blob = etree.tostring(root, encoding="UTF-8", xml_declaration=True, standalone=True)
    ref = node("r")
    ref.get_or_add_rPr().append(node("vertAlign", val="superscript"))
    ref.append(node("footnoteReference", id=ident))
    return ref


def heading_level(p):
    direct = p._p.find("./" + qn("w:pPr") + "/" + qn("w:outlineLvl"))
    if direct is not None:
        return int(direct.get(qn("w:val"), 9)) + 1
    style = p.style
    while style is not None:
        match = re.fullmatch(r"Heading ([1-9])", style.name or "")
        if match:
            return int(match[1])
        style = style.base_style
    return 10


def contents_table(doc, index, update=False):
    headings = [(heading_level(p), word.text(p)) for p in doc.paragraphs if word.text(p).strip()]
    headings = [(level, value) for level, value in headings if level <= 3]
    if not headings:
        raise ValueError("Nadaj przynajmniej jednemu akapitowi styl Nagłówek 1, 2 lub 3.")
    existing = [s for s in doc.element.body.findall(qn("w:sdt"))
                if s.find("./" + qn("w:sdtPr") + "/" + qn("w:tag") + "[@"+qn("w:val")+"='WallficeTOC']") is not None]
    if update and not existing:
        raise ValueError("Dokument nie zawiera spisu utworzonego w Wallfice.")
    container = node("sdt")
    props, content = node("sdtPr"), node("sdtContent")
    props.append(node("tag", val="WallficeTOC"))
    container.extend([props, content])
    for n, (level, value) in enumerate(headings):
        p = node("p")
        p.get_or_add_pPr().append(node("ind", left=(level-1)*240))
        if n == 0:
            begin, instruction, separate = node("r"), node("r"), node("r")
            begin.append(node("fldChar", fldCharType="begin", dirty="true"))
            code = node("instrText")
            code.text = ' TOC \\o "1-3" \\h \\z \\u '
            instruction.append(code)
            separate.append(node("fldChar", fldCharType="separate"))
            p.extend([begin, instruction, separate])
        p.append(word.styled_run(value))
        if n == len(headings)-1:
            end = node("r")
            end.append(node("fldChar", fldCharType="end"))
            p.append(end)
        content.append(p)
    if existing:
        for old in existing:
            old.getparent().replace(old, deepcopy(container))
    else:
        p = word.paragraphs(doc)[index]._p
        while p.getparent() is not doc.element.body:
            p = p.getparent()
        p.addprevious(container)


DESIGNS = {
    "Biurowy": ("Calibri", "Calibri", "244A73", 11, 6),
    "Klasyczny": ("Cambria", "Cambria", "493A32", 12, 8),
    "Nowoczesny": ("Arial", "Arial", "12665F", 11, 8),
}


def design(doc, name):
    body, head, accent, size, gap = DESIGNS[name]
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = body, Pt(size)
    normal.paragraph_format.space_after = Pt(gap)
    for style_name in ["Normal", "Title", "Subtitle"] + [f"Heading {i}" for i in range(1,10)]:
        style = doc.styles[style_name]
        style.font.name = body if style_name == "Normal" else head
        fonts = style.element.rPr.rFonts
        for key in ("asciiTheme", "hAnsiTheme"):
            fonts.attrib.pop(qn("w:"+key), None)
        if style_name != "Normal":
            style.font.color.rgb = RGBColor.from_string(accent)


def recipients(path):
    if Path(path).suffix.lower() == ".xlsx":
        from openpyxl import load_workbook
        book = load_workbook(BytesIO(read_file(path)), read_only=True, data_only=True)
        try:
            return parse_rows(book.active.values)
        finally:
            book.close()
    raw = read_file(path)
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1250")
    sample = text[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    return parse_rows(csv.reader(StringIO(text, newline=""), dialect))


def parse_rows(rows):
    rows = iter(rows)
    columns = [str(x or "").strip() for x in next(rows, [])]
    if not columns or len(set(columns)) != len(columns) or any(not x or '"' in x or '\n' in x for x in columns):
        raise ValueError("Pierwszy wiersz musi zawierać unikatowe, niepuste nazwy kolumn bez cudzysłowów.")
    result = []
    for i, row in enumerate(rows, 2):
        if not any(x is not None and x != "" for x in row):
            continue
        if len(row) != len(columns):
            raise ValueError(f"Wiersz {i} ma inną liczbę kolumn niż nagłówek.")
        result.append(dict(zip(columns, ["" if x is None else str(x) for x in row])))
        if len(result) > 500:
            raise ValueError("Jedna seria może zawierać do 500 listów.")
    if not result:
        raise ValueError("Brak adresatów pod nagłówkiem.")
    return result


def merged(template, row):
    doc = word.load(template)
    changed = 0
    parts = [doc.part] + [r.target_part for r in doc.part.rels.values() if r.reltype in (RT.HEADER, RT.FOOTER)]
    for part in parts:
        for obj in list(part.element.iter(qn("w:fldSimple"))):
            match = re.fullmatch(r'\s*MERGEFIELD\s+(?:"([^"]+)"|(\S+))\s*', obj.get(qn("w:instr"), ""), re.I)
            if match:
                key = match[1] or match[2]
                if key not in row:
                    raise ValueError(f"Brak kolumny „{key}” na liście adresatów.")
                run = word.styled_run(row[key], obj.find(qn("w:r")))
                obj.getparent().replace(obj, run)
                changed += 1
    if not changed:
        raise ValueError("Wstaw do dokumentu co najmniej jedno pole korespondencji seryjnej.")
    return word.saved(doc)


def merge_archive(template, rows, path):
    from tempfile import NamedTemporaryFile
    import os
    target = Path(path)
    with NamedTemporaryFile(dir=target.parent, suffix=".zip", delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        with ZipFile(temp, "w", ZIP_STORED) as out:
            for n, row in enumerate(rows, 1):
                out.writestr(f"List-{n:03}.docx", merged(template, row))
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)


def equation(kind, first, second=""):
    """Build inline Office Math with native, independently editable arguments."""
    def math(name):
        return OxmlElement("m:"+name)
    def argument(text):
        r,t=math("r"),math("t")
        t.text=text
        r.append(t)
        return r
    obj=math("oMath")
    if kind=="Wiersz":
        obj.append(argument(first))
        return obj
    structure=math({"Ułamek":"f","Potęga":"sSup","Indeks dolny":"sSub","Pierwiastek":"rad"}[kind])
    obj.append(structure)
    if kind=="Pierwiastek":
        if not second:
            props,hide=math("radPr"),math("degHide")
            hide.set(qn("m:val"),"1")
            props.append(hide)
            structure.append(props)
        arguments=(("deg",second),("e",first))
    else:
        names={"Ułamek":("num","den"),"Potęga":("e","sup"),"Indeks dolny":("e","sub")}[kind]
        arguments=zip(names,(first,second))
    for name,value in arguments:
        item=math(name)
        if value:
            item.append(argument(value))
        structure.append(item)
    return obj


def equation_text(obj):
    def value(el,name):
        arg=el.find(qn("m:"+name))
        return "".join(n.text or "" for n in arg.iter(qn("m:t"))) if arg is not None else ""
    if len(obj)==1:
        el=obj[0]
        if el.tag==qn("m:f"):
            return "("+value(el,"num")+") / ("+value(el,"den")+")"
        if el.tag==qn("m:rad"):
            return value(el,"deg")+"√("+value(el,"e")+")"
        if el.tag in (qn("m:sSup"),qn("m:sSub")):
            exp=el.tag==qn("m:sSup")
            return value(el,"e")+("^" if exp else "_")+"("+value(el,"sup" if exp else "sub")+")"
    return "".join(n.text or "" for n in obj.iter(qn("m:t"))) or "Równanie"
