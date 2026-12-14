"""Operations on the original WordprocessingML package."""
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
from io import BytesIO
from zipfile import ZipFile
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.section import WD_ORIENT
from docx.shared import Cm
from docx.text.paragraph import Paragraph
from .files import LIMIT


def load(data):
    with ZipFile(BytesIO(data)) as archive:
        if sum(x.file_size for x in archive.infolist()) > LIMIT * 3:
            raise ValueError("Dokument przekracza limit po rozpakowaniu.")
        if any(s.startswith("_xmlsignatures/") for s in archive.namelist()):
            raise ValueError("Do edycji wybierz niepodpisaną kopię dokumentu.")
    doc = Document(BytesIO(data))
    protection = doc.settings.element.find(qn("w:documentProtection"))
    if protection is not None and protection.get(qn("w:enforcement")) in ("1","true","on"):
        raise ValueError("Dokument ma włączoną ochronę edycji.")
    return doc


def saved(doc):
    output = BytesIO()
    doc.save(output)
    return output.getvalue()


def blank():
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = section.top_margin = section.bottom_margin = Cm(2.54)
    lang = next(doc.styles.element.iter(qn("w:lang")), None)
    if lang is not None:
        lang.set(qn("w:val"), "pl-PL")
    doc.add_paragraph()
    return saved(doc)


def paragraphs(doc):
    return [Paragraph(node,doc._body) for node in doc.element.body.iter(qn("w:p"))
            if not any(el.tag in (qn("w:drawing"),qn("w:del")) for el in node.iterancestors())]


def text(p):
    pieces = []
    for node in p._p.iter():
        if any(el.tag in (qn("w:del"),qn("w:drawing")) for el in node.iterancestors()):
            continue
        if node.tag == qn("w:t"):
            pieces.append(node.text or "")
        elif node.tag in (qn("w:tab"), qn("w:br")):
            pieces.append("\t" if node.tag == qn("w:tab") else "\n")
    return "".join(pieces)


def simple(p):
    allowed = {qn("w:pPr"),qn("w:r")}
    run_allowed = {qn("w:rPr"),qn("w:t"),qn("w:tab"),qn("w:br")}
    return all(el.tag in allowed for el in p._p) and all(
        el.tag in run_allowed and not (el.tag == qn("w:br") and el.attrib)
        for run in p.runs for el in run._r)


def styled_run(value, template=None):
    from docx.text.run import Run
    el = OxmlElement("w:r")
    if template is not None and template.rPr is not None:
        el.append(deepcopy(template.rPr))
    Run(el,None).text = value
    return el


def edit(doc, index, value, tracking=False):
    p = paragraphs(doc)[index]
    old = text(p)
    if old == value:
        return
    if not simple(p):
        raise ValueError("Ten akapit zawiera pole, obraz, odsyłacz lub nierozstrzygnięte zmiany. Wybierz zwykły akapit.")
    start = 0
    while start < min(len(old),len(value)) and old[start] == value[start]:
        start += 1
    end = 0
    while end < min(len(old),len(value))-start and old[-end-1] == value[-end-1]:
        end += 1
    stop = len(old)-end
    prefix,deleted,suffix = [],[],[]
    pos,template = 0,None
    for run in p.runs:
        s = run.text
        if pos <= start <= pos+len(s) and template is None:
            template = run._r
        for bucket,lo,hi in ((prefix,0,start),(deleted,start,stop),(suffix,stop,len(old))):
            a,b = max(pos,lo), min(pos+len(s),hi)
            if a < b:
                bucket.append(styled_run(s[a-pos:b-pos],run._r))
        pos += len(s)
        p._p.remove(run._r)
    insert = value[start:len(value)-end]
    inserted = [styled_run(insert,template)] if insert else []
    nodes = prefix[:]
    if tracking:
        ids = [int(n.get(qn("w:id"))) for n in doc.element.iter()
               if (n.get(qn("w:id")) or "").isdigit()]
        idx = max(ids,default=0)+1
        for kind,values in (("del",deleted),("ins",inserted)):
            if not values:
                continue
            change = OxmlElement("w:"+kind)
            for key,val in (("id",str(idx)),("author","Wallfice"),("date",datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))):
                change.set(qn("w:"+key),val)
            idx += 1
            for el in values:
                if kind == "del":
                    for t in el.iter(qn("w:t")):
                        t.tag = qn("w:delText")
                change.append(el)
            nodes.append(change)
    else:
        nodes.extend(inserted)
    for el in nodes+suffix:
        p._p.append(el)


def resolve(doc,index,accept):
    p = paragraphs(doc)[index]
    changes = [el for el in p._p if el.tag in (qn("w:ins"),qn("w:del"))]
    if not changes:
        raise ValueError("Ten akapit nie ma zmian do rozstrzygnięcia.")
    for el in changes:
        if any(child.tag != qn("w:r") for child in el):
            raise ValueError("Ta zmiana zawiera złożone elementy.")
        if (el.tag == qn("w:ins")) == accept:
            for run in list(el):
                for t in run.iter(qn("w:delText")):
                    t.tag = qn("w:t")
                el.addprevious(run)
        p._p.remove(el)


def layout(doc,idx,landscape,margin,columns):
    section=doc.sections[idx]
    if bool(section.orientation == WD_ORIENT.LANDSCAPE) != landscape:
        w,h=section.page_width,section.page_height
        section.page_width,section.page_height=h,w
    section.orientation = WD_ORIENT.LANDSCAPE if landscape else WD_ORIENT.PORTRAIT
    section.left_margin=section.right_margin=section.top_margin=section.bottom_margin=Cm(margin)
    cols=section._sectPr.find(qn("w:cols"))
    if cols is None:
        cols=OxmlElement("w:cols")
        section._sectPr.append(cols)
    for col in list(cols):
        cols.remove(col)
    cols.set(qn("w:equalWidth"),"1")
    cols.set(qn("w:num"),str(columns))


def section_margin(doc, index, kind):
    """Give this section its own copy, including media and hyperlink relationships."""
    area = getattr(doc.sections[index], kind)
    if not area.is_linked_to_previous:
        return area
    previous = None
    for section in reversed(list(doc.sections)[:index]):
        candidate = getattr(section, kind)
        if not candidate.is_linked_to_previous:
            previous = candidate.part
            break
    area.is_linked_to_previous = False
    if previous is not None:
        part = area.part
        part._element = deepcopy(previous.element)
        for rel in previous.rels.values():
            target = rel.target_ref if rel.is_external else rel.target_part
            part.rels.add_relationship(rel.reltype, target, rel.rId, rel.is_external)
    return area


def page_number(doc,index):
    footer=section_margin(doc,index,"footer")
    p=footer.add_paragraph("Strona ")
    field=OxmlElement("w:fldSimple")
    field.set(qn("w:instr"),"PAGE")
    field.append(styled_run("1"))
    p._p.append(field)


def estimate_lines(book):
    from wallfice.sheets.estimate import CATEGORIES
    if not all(name in book.sheets and book.raw(name,"A4")[1]=="Pozycja" for name in CATEGORIES):
        raise ValueError("Otwórz kosztorys utworzony w Wallfice.")
    lines=[]
    missing=[]
    for category in CATEGORIES:
        for i in range(5,book.sheets[category].last_row+1):
            get=lambda col: book.value(category,col+str(i))
            name=get("A")
            if not name or str(get("H")).lower()!="tak":
                continue
            amount=get("E")
            if not isinstance(amount,(int,float,Decimal)) or not get("F"):
                missing.append(str(name))
                continue
            lines.append((str(name),get("B"),get("C") or "",get("D"),amount,str(get("F")).upper(),str(get("G") or "nieokreślona").casefold()))
    return lines,missing


def offer(book,client):
    lines,missing=estimate_lines(book)
    if not lines:
        raise ValueError("Kosztorys nie ma kompletnych pozycji oznaczonych „Tak”.")
    doc=Document()
    doc.add_heading("Oferta dla klienta",0)
    if client.strip():
        doc.add_paragraph("Odbiorca: "+client.strip())
    doc.add_paragraph("Zakres i ceny według bieżącej wersji kosztorysu.")
    table=doc.add_table(rows=0,cols=6)
    table.style="Table Grid"
    def row(values):
        for cell,val in zip(table.add_row().cells,values):
            cell.text=str(val)
    money=lambda x: f"{x:.2f}".replace(".",",")
    row(["Pozycja","Ilość","J.m.","Cena jedn.","Wartość","Rozliczenie"])
    totals={}
    for name,qty,unit,price,amount,currency,basis in lines:
        key=currency+" "+basis
        row([name,qty,unit,money(price),money(amount),key])
        totals[key]=totals.get(key,Decimal(0))+Decimal(str(amount))
    for key,amount in totals.items():
        doc.add_paragraph("Razem: "+money(amount)+" "+key,style="Heading 2")
    if missing:
        doc.add_paragraph("Do osobnej wyceny: "+", ".join(missing)+".")
    page_number(doc,0)
    return saved(doc)


def comment_range(doc,index,start,end,note):
    """Anchor a Word comment to precisely the selected characters."""
    from docx.text.run import Run
    p=paragraphs(doc)[index]
    if not simple(p) or not 0<=start<end<=len(text(p)):
        raise ValueError('Zaznacz tekst w jednym zwykłym akapicie.')
    selected=[]
    offset=0
    for run in list(p.runs):
        value=run.text
        stop=offset+len(value)
        if offset<end and start<stop:
            points=sorted({offset,stop,max(offset,start),min(stop,end)})
            for a,b in zip(points,points[1:]):
                node=styled_run(value[a-offset:b-offset],run._r)
                run._r.addprevious(node)
                if a>=start and b<=end:selected.append(Run(node,p))
            p._p.remove(run._r)
        offset=stop
    doc.add_comment(runs=selected,text=note,author='Wallfice',initials='WF')


def enclosing_table(doc,index):
    from docx.table import Table
    p=paragraphs(doc)[index]
    el=next((v for v in p._p.iterancestors() if v.tag==qn('w:tbl')),None)
    if el is None:raise ValueError('Wybierz komórkę tabeli.')
    return Table(el,doc._body)
