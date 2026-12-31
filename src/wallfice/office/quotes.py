"""Produce a consistent, locally stored client package from a confirmed bid."""
from dataclasses import dataclass, replace
from decimal import Decimal, ROUND_HALF_UP
from email.message import EmailMessage
from email.policy import SMTP
from io import BytesIO
from pathlib import Path
import re
from wallfice.domain.language import fold
from wallfice.editors.files import LIMIT
from wallfice.sheets import estimate
from wallfice.sheets.book import Book
from . import desk_commands as desk, prices, project_facts

def bundle_requested(prompt):
    return bool(re.search(r"\b(?:oferte|oferta|marz\w*|narzut\w*|transport\w*|dostaw\w*|najtan\w*|mail\w*|pdf|pakiet|wiadomosc\w*)\b", fold(prompt)))

def inputs(prompt):
    text = fold(prompt)
    number = r"(\d+(?:[,.]\d+)?)"
    margin = re.search(number+r"\s*%\s*(?:marz\w*)",text) or re.search(r"marz\w*\s*(?:w wysokosci\s*)?"+number+r"\s*%",text)
    transport = re.search(r"transport\w*\s*(?:za|w wysokosci|:)?\s*(\d{1,3}(?: \d{3})+|\d+)([,.]\d{1,2})?\s*(?:pln|zl)\b",text)
    return (margin[1].replace(",",".") if margin else "",
            (transport[1].replace(" ","")+(transport[2] or "").replace(",",".")) if transport else "")

def candidates(store, project, task, stop=lambda:False):
    while project_facts.backfill(store,project,stop):
        pass
    topic = re.split(r"[,;.!?]|\b(?:i|oraz|wybierz|dolicz|dodaj|uwzglednij|z transportem|z marza|z dostawa|zrob|przygotuj|dla (?:klienta|firmy|spolki|odbiorcy)|najtan\w*)\b",task.topic)[0].strip()
    docs = desk.sources(store,project,stop,task.folder)
    rows = desk.estimate_rows(docs,replace(task,topic=topic))
    if len({(r["currency"],r["basis"]) for r in rows})>1:
        raise ValueError("Niejednolita waluta lub netto i brutto. Nie wybrano zwycięzcy. Sprawdź kurs, stawkę VAT oraz liczbę sztuk i wybierz zakres w jednej walucie.")
    rows = [r for r in rows if r["basis"]=="netto" and r["currency"] and r["price"]>0]
    if not rows:
        raise ValueError("Potrzebna jest cena jednostkowa netto z walutą. Otwórz porównanie i sprawdź źródła.")
    return sorted(rows,key=lambda r:(r["currency"],r["price"],r["file"]))

def money(amount):
    return f"{amount:,.2f}".replace(","," ").replace(".",",")

@dataclass(frozen=True)
class Calculation:
    material: Decimal
    delivery: Decimal
    margin: Decimal
    value: Decimal
    fixed: bool = False

def fixed_price(row,delivery,price):
    base=calculate(row,delivery,0)
    net=Decimal(str(price))
    if not net.is_finite() or not 0<net<10**13:raise ValueError("Cena musi być dodatnia.")
    margin=((net-base.material-base.delivery)*100/net).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
    return Calculation(base.material,base.delivery,margin,net,True)

def calculate(row, transport, margin):
    cost = prices.total(row["qty"],row["price"])
    delivery = Decimal(str(transport))
    percent = Decimal(str(margin))
    if not delivery.is_finite() or not percent.is_finite() or not 0 <= delivery <= 10**10 or not 0 <= percent < 100:
        raise ValueError("Wpisz nieujemny koszt transportu i marżę od 0 do 99,99%.")
    net = ((cost+delivery)/(1-percent/100)).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
    if net >= 10**13:
        raise ValueError("Wartość przekracza zakres dokładnego zapisu w arkuszu.")
    return Calculation(cost,delivery,percent,net)

def workbook(rows, selected, values):
    from openpyxl import load_workbook
    from openpyxl.styles import Font, PatternFill
    items = [dict(r,include="Tak" if i==selected else "Nie") for i,r in enumerate(rows)]
    book = load_workbook(BytesIO(estimate.make_estimate(items)))
    ws = book.create_sheet("Wycena",0)
    book.active = 0
    ws.column_dimensions["A"].width = 38
    ws.column_dimensions["B"].width = 24
    ws.column_dimensions["C"].width = 18
    code = rows[selected]["currency"]
    line = selected + 5
    ws.append(["Wycena dla klienta","Wartość","Jednostka"])
    ws.append(["Zakup netto",f"='Materiały'!E{line}",code])
    ws.append(["Transport netto",float(values.delivery),code])
    ws.append(["Marża",float(values.margin),"%"])
    ws.append(["Cena sprzedaży netto","=ROUND((B2+B3)/(1-B4/100),2)",code])
    if values.fixed:
        ws["B5"]=float(values.value)
        ws["B4"]="=ROUND((B5-B2-B3)*100/B5,2)"
    ws.append(["Zysk przed innymi kosztami","=B5-B2-B3",code])
    ws.append(["Wybrana pozycja",f"='Materiały'!A{line}"])
    ws.append(["Ilość",f"='Materiały'!B{line}"])
    ws.append(["Źródło",f"='Materiały'!J{line}"])
    ws.append(["Wycena dotyczy wskazanego wiersza w Materiałach."])
    for cell in ws[1]:
        cell.font=Font(bold=True,color="FFFFFF")
        cell.fill=PatternFill("solid",fgColor="165F59")
    for i in range(2,7):
        ws[f"B{i}"].number_format="#,##0.00"
    out=BytesIO()
    book.save(out)
    result=Book(out.getvalue())
    if Decimal(str(result.value("Wycena","B5"))) != values.value:
        raise ValueError("Niezgodność wyliczeń. Sprawdź wartości kosztorysu.")
    buf=BytesIO()
    result._write(buf)
    return buf.getvalue()

def quantity_text(row):
    qty = f'{row["qty"]:,.4f}'.rstrip("0").rstrip(".").replace(","," ").replace(".",",")
    unit=row["unit"]
    if unit=="paleta":
        count=int(row["qty"])
        if count!=1:unit="palety" if count%10 in (2,3,4) and count%100 not in (12,13,14) else "palet"
    return f'{qty} {unit}'


def check_recipient(name):
    if len(name)>100 or re.search(r"[%\r\n]|\b(?:marz[ayęe]|narzut\w*|transportem|dolicz|pokazuj|uwzglednij)\b|\d\s*(?:pln|zl|usd|eur)\b",fold(name)):
        raise ValueError("Sprawdź odbiorcę. Podaj samą nazwę firmy, bez kwot i warunków wyceny.")

def description(row):
    name=" ".join(row["name"].split())
    variant=re.search(r"\b(EUR|EPAL)\b",name.upper()) if row["unit"]=="paleta" else None
    if row["unit"]=="paleta" and re.fullmatch(r"palet\w*(?:\s+(?:eur|epal))?",name,re.I):
        return quantity_text(row)+(" "+variant[1] if variant else "")
    if not name or len(name)>130 or re.search(r"%|\b(?:marża|zakup|dostawca|netto|brutto)\b|\d\s*(?:pln|zł|usd)\b",name,re.I):
        raise ValueError("Sprawdź nazwę handlową w cenniku. Usuń z opisu prywatne warunki i ceny.")
    return quantity_text(row)+" · "+name

def validate_mail(text,row,v):
    # Compare complete monetary tokens. Never accept a numerical suffix.
    normalized=" ".join(text.replace("\u202f"," ").split())
    token=re.compile(r"(?<![\d.,+\-])(\d+(?: \d{3})*(?:[.,]\d{1,2})?)\s*(zł|PLN|EUR|USD|GBP|CHF|€|\$)(?!\w)",re.I)
    amounts=[(Decimal(m[1].replace(" ","").replace(",",".")),{"ZŁ":"PLN","€":"EUR","$":"USD"}.get(m[2].upper(),m[2].upper())) for m in token.finditer(normalized)]
    if not amounts or any(item!=(v.value,row["currency"].upper()) for item in amounts) or re.search(r"\bbrutto\b",normalized,re.I):
        raise ValueError("Kwota lub waluta w szkicu nie odpowiada PDF. Potwierdź "+money(v.value)+" "+row["currency"]+" netto.")
    if re.search(r"\b(?:marż\w*|narzut\w*|koszt zakupu|cena zakupu)\b",text,re.I):
        raise ValueError("Usuń wewnętrzne warunki handlowe z wiadomości.")

def refresh_text(text,previous,current):
    if not previous or text==previous:return current
    # Change generated lines only when their original wording is still present.
    from difflib import SequenceMatcher
    before,after=previous.splitlines(),current.splitlines()
    for tag,a,b,c,d in reversed(SequenceMatcher(None,before,after,autojunk=False).get_opcodes()):
        if tag=="replace":
            old="\n".join(before[a:b])
            if text.count(old)==1:text=text.replace(old,"\n".join(after[c:d]),1)
    return text

def letter(row,values,client,logo=None,place=""):
    from docx import Document
    from docx.shared import Cm
    from wallfice.editors import word
    doc=Document()
    if logo:
        from PIL import Image
        if (len(logo) if isinstance(logo,bytes) else Path(logo).stat().st_size)>5*1024**2:
            raise ValueError("Wybierz logo PNG lub JPG do 5 MB.")
        with Image.open(BytesIO(logo) if isinstance(logo,bytes) else logo) as image:
            if image.width*image.height>16000000:
                raise ValueError("Wybierz mniejsze logo.")
            image.thumbnail((600,160))
            raw=BytesIO()
            image.convert("RGBA").save(raw,"PNG")
            raw.seek(0)
            doc.add_picture(raw,width=Cm(min(5,1.8*image.width/image.height)))
    doc.add_heading("Oferta handlowa",0)
    if client:
        doc.add_paragraph("Odbiorca · "+client)
    doc.add_paragraph(description(row))
    doc.add_paragraph("Łączna cena netto · "+money(values.value)+" "+row["currency"],"Heading 1")
    if values.delivery:
        doc.add_paragraph("Cena obejmuje transport.")
    doc.add_paragraph("Miejsce dostawy · "+(place or "Do uzgodnienia"))
    doc.add_paragraph("Prosimy o potwierdzenie zamówienia i ustalenie terminu realizacji.")
    word.page_number(doc,0)
    return word.saved(doc)

def body(row,values):
    return ("Dzień dobry,\n\nprzesyłam ofertę w załączniku.\n"+description(row)+
            "\nŁączna cena netto wynosi "+money(values.value)+" "+row["currency"]+"."+
            (" Cena obejmuje transport." if values.delivery else "")+
            "\n\nProszę o informację, czy taki wariant Państwu odpowiada.\n\nPozdrawiam")

def save(store,p,rows,selected,values,client,logo,letter_text,render_pdf,folder="",*,previous=None,place="",target_margin=None):
    from wallfice.office.scope import members
    from .catalog import ACTIVE
    row=rows[selected]
    place=place.strip()
    check_recipient(client)
    validate_mail(letter_text,row,values)
    if len(place)>130 or "\n" in place:raise ValueError("Skróć miejsce dostawy do 130 znaków.")
    if (fixed_price(row,values.delivery,values.value) if values.fixed else calculate(row,values.delivery,values.margin))!=values:
        raise ValueError("Wycena zmieniła się. Przelicz kwotę ponownie.")
    excel=workbook(rows,selected,values)
    if logo and not isinstance(logo,bytes):
        if Path(logo).stat().st_size>5*1024**2:raise ValueError("Maksymalny rozmiar logo to 5 MB.")
        logo=Path(logo).read_bytes()
    from . import decks
    external=decks.offer(client,description(row),values.value,row["currency"],bool(values.delivery),place)
    internal=decks.internal(row,values,place)
    decks.load(external)
    decks.load(internal)
    doc=letter(row,values,client,logo,place)
    from wallfice.editors import word
    pdf=render_pdf(word.load(doc))
    message=EmailMessage(policy=SMTP)
    message["Subject"]="Oferta · "+description(row)
    message["X-Unsent"]="1"
    message.set_content(letter_text)
    message.add_attachment(pdf,maintype="application",subtype="pdf",filename="Oferta.pdf")
    mail=message.as_bytes()
    if max(map(len,[doc,pdf,excel,mail]))>LIMIT:
        raise ValueError("Plik przekracza limit 64 MB.")
    title="Oferta · "+(client or row["name"])[:90]
    db=store.db
    with db:
        db.execute("BEGIN IMMEDIATE")
        used=[]
        allowed=members(db,p,folder)
        for digest in {r["digest"] for r in rows}:
            source=db.execute(f"""SELECT s.id FROM sources s JOIN office_docs d ON d.sid=s.id
                WHERE s.project=? AND s.hash=? AND {ACTIVE}""",(p,digest)).fetchone()
            from .guard import allows
            if not source or not allows(store,p,source[0],"document") or (allowed is not None and source[0] not in allowed):
                raise ValueError("Cennik zmienił się w czasie pracy. Uruchom wycenę ponownie.")
            used.append(source[0])
        sheet=db.execute("INSERT INTO sheet_drafts(project,title,original) VALUES(?,?,?)",
                         (p,"Wycena · "+(client or row["name"])[:90],excel)).lastrowid
        prices.index(db,p,sheet,Book(excel))
        def insert(kind,data):
            return db.execute("INSERT INTO editor_files(project,kind,title,data) VALUES(?,?,?,?)",
                              (p,kind,title,data)).lastrowid
        doc_id=insert("docx",doc)
        pdf_id=insert("pdf",pdf)
        db.execute("INSERT INTO quote_exports VALUES(?,?,?,?,?)",(p,sheet,doc_id,pdf_id,mail))
        def insert_deck(caption,content):
            return db.execute("INSERT INTO editor_files(project,kind,title,data) VALUES(?,?,?,?)",
                (p,"pptx",caption+" · "+(client or description(row))[:80],content)).lastrowid
        public_id=insert_deck("Dla klienta",external)
        internal_id=insert_deck("Wewnętrzne · kalkulacja",internal)
        db.execute("INSERT INTO deck_links VALUES(?,?,?,?,?)",(p,sheet,public_id,internal_id,place))
        from .guard import link
        for kind,ident in [("docx",doc_id),("pdf",pdf_id),("xlsx",sheet),("pptx",public_id),("pptx",internal_id)]:
            link(db,p,kind,ident,used)
        from .hub import remember_deal
        from .customer import manifest
        remember_deal(db,p,sheet,previous,client,rows,selected,values,folder,logo or None,
                      letter_text.strip()!=body(row,values).strip(),target_margin,manifest(doc,pdf,external,mail))
    return sheet,doc_id,pdf_id
