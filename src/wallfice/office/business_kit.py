"""Portable business projects built from one approved plan and price list."""
import hashlib
from html import escape
from io import BytesIO
from pathlib import Path
import json
import zipfile
from . import project_pack as pack

NAMES = {"pptx":"Prezentacja.pptx","docx":"Biznesplan.docx","pdf":"Katalog.pdf",
         "xlsx":"Kosztorys.xlsx","html":"index.html","logo":"Logo.svg","png":"Logo.png",
         "dates":"Harmonogram.xlsx","forecast":"Prognoza.xlsx","marketing":"Materiały.docx",
         "audit":"Kontrola.json","zip":"Projekt.zip"}


def identity(title):
    """Layered local vector mark. No trademark search or third-party graphics."""
    from PIL import Image, ImageDraw
    from xml.etree import ElementTree
    digest = hashlib.sha256(title.casefold().encode()).digest()
    color = ("#00747B","#1463AF","#644097","#9B4723","#0A6653")[digest[0]%5]
    img = Image.new("RGBA",(512,512))
    draw = ImageDraw.Draw(img)
    elements = []
    for i, fill in enumerate(("#122D43",color,"#74E1CF")):
        x = 56+144*i
        y = 52+int(digest[i+1]*.83)
        coords = [(x,y+52),(x+112,y),(x+112,405),(x,457)]
        draw.polygon(coords,fill=fill)
        points = " ".join(f"{a},{b}" for a,b in coords)
        elements.append(f'<polygon fill="{fill}" points="{points}"/>')
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">'
           '<title>'+escape(title)+'</title>'+"".join(elements)+"</svg>").encode()
    ElementTree.fromstring(svg)
    data = BytesIO()
    img.save(data,"PNG")
    Image.open(BytesIO(data.getvalue())).verify()
    return svg, data.getvalue()


def schedule(lines, budget, basis):
    import xlsxwriter
    def sheet(forecast):
        data = BytesIO()
        with xlsxwriter.Workbook(data,{"in_memory":True,"strings_to_formulas":False,"strings_to_urls":False}) as book:
            tab = book.add_worksheet("Prognoza" if forecast else "Harmonogram")
            header = book.add_format({"bg_color":"#00636D","font_color":"white","bold":True,"valign":"vcenter"})
            amount = book.add_format({"num_format":'#,##0.00 "zł"'})
            wrap = book.add_format({"text_wrap":True,"valign":"vcenter"})
            tab.freeze_panes(1,1)
            tab.set_row(0,27)
            tab.set_column(0,4,22)
            if forecast:
                tab.write_row(0,0,["Miesiąc","Wpływy","Koszty bieżące","Koszt startowy","Saldo okresu"],header)
                tab.write_number(1,3,float(budget),amount)
                for n in range(1,13):
                    tab.write_number(n,0,n)
                    for col in (1,2):
                        tab.write_blank(n,col,None,amount)
                    j=n+1
                    tab.write_formula(n,4,f'=IF(COUNT(B{j}:C{j})=2,ROUND(B{j}-C{j}-D{j},2),"")',amount,"")
                tab.write_string(14,0,"PLN "+basis)
                tab.write_string(15,0,"Uzupełnij wpływy i koszty za każdy miesiąc. Dla braku kosztów wpisz 0.")
                tab.write_string(16,0,"W pierwszym miesiącu odliczamy jednorazowo koszt z zatwierdzonego zestawienia.")
            else:
                tab.set_column(0,0,64)
                tab.write_row(0,0,["Etap z planu","Odpowiada","Termin","Stan"],header)
                for n,line in enumerate(lines,1):
                    tab.set_row(n,64)
                    tab.write_string(n,0,line,wrap)
                    tab.write_string(n,3,"Do zrobienia")
                tab.data_validation(1,3,len(lines),3,{"validate":"list","source":["Do zrobienia","W toku","Gotowe"]})
                tab.autofilter(0,0,len(lines),3)
        return data.getvalue()
    return sheet(False),sheet(True)


def review(k, data):
    if not data:
        raise ValueError(f"Brak danych dla {NAMES[k]}.")
    if k in {"docx","marketing"}:
        from docx import Document
        if not Document(BytesIO(data)).paragraphs:
            raise ValueError("Pusty dokument.")
    if k in {"xlsx","forecast","dates"}:
        from openpyxl import load_workbook
        wb = load_workbook(BytesIO(data),read_only=True)
        try:
            if not wb.worksheets or (k!="dates" and not any(
                    c.data_type=="f" for sheet in wb.worksheets for row in sheet for c in row)):
                raise ValueError("Brak arkusza lub formuł.")
        finally:
            wb.close()
    if k=="html" and (b"<main" not in data or b"<script" in data.lower()):
        raise ValueError("Nie udało się potwierdzić strony statycznej.")
    if k=="pdf":
        from pypdf import PdfReader
        if not PdfReader(BytesIO(data)).pages:
            raise ValueError("Brak stron w PDF.")
    if k=="pptx":
        from pptx import Presentation
        if not len(Presentation(BytesIO(data)).slides):
            raise ValueError("Brak slajdów.")


def extend(files, title, details, rows, basis):
    title = pack.plain(title,90)
    lines = [pack.plain(v,240) for v in details.splitlines() if v.strip()]
    entries = pack.items(rows)
    if not lines or not entries or set(files)!=pack.FORMATS.keys():
        raise ValueError("Pełny projekt wymaga planu, cen i pięciu formatów.")
    result = dict(files)
    result["logo"],result["png"] = identity(title)
    result["dates"],result["forecast"] = schedule(lines,sum(x.cost for x in entries),basis)
    # Marketing has its own public copy and never receives the private budget.
    result["marketing"] = pack.document(title,["Opis",lines[0],"Główne punkty",*lines[1:]],[],"")
    result["html"] = result["html"].replace(b"default-src 'none';",b"default-src 'none'; img-src 'self';").replace(
        b"<h1>", b'<img width="72" height="72" src="Logo.svg" alt=""><h1>',1)
    records = {}
    for k,data in result.items():
        review(k,data)
        records[NAMES[k]] = hashlib.sha256(data).hexdigest()
    result["audit"] = json.dumps({
        "plan":title,"waluta":"PLN","ceny":basis,
        "sprawdzono":"Odczyt formatów, istnienie formuł i spójność sumy kosztorysu w chwili eksportu.",
        "do_uzupełnienia":["Wpływy i koszty w prognozie","Terminy i osoby w harmonogramie","Ocena treści i znaku"],
        "sha256":records},indent=2,ensure_ascii=False).encode()
    output = BytesIO()
    with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as z:
        for k,data in result.items():
            z.writestr(NAMES[k],data)
    with zipfile.ZipFile(BytesIO(output.getvalue())) as z:
        if z.testzip() or any(z.read(NAMES[k])!=b for k,b in result.items()):
            raise ValueError("Błąd kontroli kopii ZIP.")
    result["zip"] = output.getvalue()
    return result


def changed(directory):
    """Inspect only known relative output names and never follow a link."""
    directory = Path(directory)
    report = directory/"Kontrola.json"
    if report.is_symlink() or report.stat().st_size>20000:
        raise ValueError("Nieprawidłowy plik kontrolny.")
    data = json.loads(report.read_text("utf8"))["sha256"]
    if set(data)!=set(NAMES.values())-{"Kontrola.json","Projekt.zip"}:
        raise ValueError("Nieprawidłowa lista plików.")
    diff = []
    for name,value in data.items():
        file = directory/name
        if file.is_symlink() or not file.is_file():
            diff.append(name)
            continue
        with file.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=value:
                diff.append(name)
    return diff
