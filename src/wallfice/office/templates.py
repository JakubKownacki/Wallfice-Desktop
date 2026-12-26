"""Generate editable, self-contained gallery projects from local data."""
from dataclasses import dataclass
from io import BytesIO

from . import template_data as copy

INKS = ("164E50", "193B63", "862C43", "493A72", "455934", "995032", "105678", "342E43")


@dataclass(frozen=True)
class Template:
    group: str
    title: str
    kind: str
    theme: str
    data: object


def items():
    from . import studio_samples, sites_local
    for group, kind, entries in [("CV", "cv", studio_samples.RESUMES), ("Prezentacje", "pptx", studio_samples.SLIDES)]:
        for title, (theme, fields) in entries.items():
            yield Template(group, title, kind, theme, fields)
    for i, theme, role, skills, school in [
        (0,"Przystań","Sprzedawca","Obsługa gości\nPraca zmianowa\nPrzyjmowanie zamówień","Technikum gastronomiczne"),
        (1,"Lawenda","Recepcjonistka","Rezerwacje\nKorespondencja\nObsługa gości","Technikum hotelarskie"),
        (2,"Orbita","Technik IT","Diagnostyka\nWindows\nWsparcie użytkowników","Technikum informatyczne"),
        (6,"Rajd","Magazynier","Kompletacja zamówień\nEwidencja\nInwentaryzacja","Szkoła branżowa"),
        (8,"Atrament","Analityk danych","Arkusze kalkulacyjne\nRaportowanie\nWizualizacja danych","Ekonomia"),
        (9,"Koral","Baristka","Organizacja stanowiska\nObsługa klienta\nEwidencja zapasów","Technikum usługowe"),
    ]:
        title, _, example, _ = copy.LETTERS[i]
        fields = dict(name="[Imię i nazwisko]", role=role, contact="[telefon]\n[adres e-mail]\n[miasto]",
                      bio=f"Interesuje mnie stanowisko w obszarze „{title}”. Chcę rozwijać swoje doświadczenie w pracy zespołowej.",
                      skills=skills, jobs=f"[okres] | [stanowisko] | [firma]\n{example}",
                      school=f"[okres] | {school} | [miejscowość]")
        yield Template("CV", title, "cv", theme, fields)
    for group, rows in [("Listy motywacyjne",copy.LETTERS), ("Podania",copy.REQUESTS),
                        ("Umowy",copy.CONTRACTS), ("Zaproszenia",copy.INVITES),
                        ("Faktury",copy.TRADES), ("Kosztorysy",copy.TRADES),
                        ("Plany lekcji",copy.SCHEDULES), ("Budżety domowe",copy.BUDGETS)]:
        for i, (title, *content) in enumerate(rows):
            yield Template(group, title, "docx" if rows in (copy.LETTERS,copy.REQUESTS,copy.CONTRACTS,copy.INVITES) else "xlsx",
                           INKS[i % len(INKS)], content)
    for i, style in enumerate(sites_local.STYLES):
        yield Template("Strony internetowe", style, "site", list(sites_local.PALETTES)[i % len(sites_local.PALETTES)],
                       sites_local.plan("",style))


def letter(item):
    from docx import Document
    from docx.shared import Pt, Mm, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.left_margin = section.right_margin = Mm(26)
    section.top_margin = section.bottom_margin = Mm(24)
    doc.core_properties.title = item.title
    invite = item.group == "Zaproszenia"

    def line(text, size=12, bold=False, ink=False, after=12, align=None):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(after)
        p.paragraph_format.line_spacing = 1.24
        p.alignment = align if align is not None else (Align.CENTER if invite else Align.LEFT)
        run = p.add_run(text)
        run.bold = bold
        run.font.name = "Georgia" if invite or size >= 23 else "Calibri"
        run.font.size = Pt(size)
        run.font.color.rgb = RGBColor.from_string(item.theme if ink else "203247")
    a,b,c = item.data
    if invite:
        line("Z A P R O S Z E N I E", 10, True, True, 44)
        line(a, 32, True, True, 16)
        line("◆", 15, False, True, 26)
        line("[Imiona gospodarzy]", 18, True, False, 24)
        line(b, 14, after=34)
        line("[dzień i godzina]   /   [miejsce]", 16, True, True)
        line("[adres]", 12, after=32)
        line(c, 11)
        line("Odpowiedź do [data]   ·   [telefon]", 10, True, True)
    elif item.group == "Umowy":
        line("SZKIC DO UZGODNIENIA     /     [miejscowość, data]", 10, True, True)
        line(item.title, 26, True, True)
        line("Strony umowy     /     [dane strony A]  oraz  [dane strony B]", 11, True)
        for i, (heading,value) in enumerate([("Zakres",a),("Realizacja i odbiór",b),("Warunki szczególne",c)],1):
            line(f"0{i}    {heading}",14,True,True,4)
            line(f"Strony uzgadniają {value}. Ustalenia szczegółowe [uzupełnij].",11)
        line("04    Rozliczenie i zakończenie",14,True,True,4)
        line("[kwota, sposób i termin płatności, odpowiedzialność, zasady zmian i rozwiązania umowy]",11,after=28)
        line("________________________                 ________________________",11)
        line("Strona A                                                        Strona B",10,True,True)
    else:
        job = item.group == "Listy motywacyjne"
        line("[Miejscowość, data]",10,align=Align.RIGHT)
        line("[Imię i nazwisko]",18,True,True,3)
        line("[adres]    /    [telefon]    /    [e-mail]",10,after=16)
        line("[Adresat]\n[Instytucja i adres]",11,align=Align.RIGHT)
        line("LIST MOTYWACYJNY" if job else "PODANIE",10,True,True,4)
        line(item.title,25,True,True,18)
        line("Szanowni Państwo,",12,True)
        line(("Ubiegam się o " if job else "Zwracam się z prośbą o ")+a+".")
        line(b)
        line(c if job else "Proszę o przekazanie odpowiedzi na podany adres e-mail.")
        line("Z poważaniem\n[Imię i nazwisko]",12,align=Align.RIGHT)
        line("Załącznik    /    "+("CV" if job else c),10,True,True)
    buf=BytesIO()
    doc.save(buf)
    return buf.getvalue()


def workbook(item):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    book = Workbook()
    sheet = book.active
    sheet.title = item.title[:31]
    sheet.sheet_view.showGridLines = False
    schedule = item.group == "Plany lekcji"
    budget = item.group == "Budżety domowe"
    invoice = item.group == "Faktury"
    widths = [13,21,21,21,21,21] if schedule else ([33,17,17,17] if budget else [34,10,16,12,16,16])
    money = '#,##0.00 "zł"'
    for i,width in enumerate(widths,1):
        sheet.column_dimensions[get_column_letter(i)].width=width

    def row(values, banner=False, full=False, cash=()):
        n = sheet.max_row+1 if sheet["A1"].value else 1
        sheet.row_dimensions[n].height = 36 if full or schedule else 27
        if full:
            sheet.merge_cells(start_row=n,start_column=1,end_row=n,end_column=len(widths))
        for col,value in enumerate(values,1):
            cell = sheet.cell(n,col,value)
            cell.fill = PatternFill("solid",fgColor=item.theme if banner else ("EAF2F4" if n%2==0 else "F6F9FC"))
            cell.font = Font(name="Calibri",size=15 if n==1 else 11,bold=banner,color="FFFFFF" if banner else "183449")
            cell.alignment = Alignment(vertical="center",wrap_text=True,horizontal="right" if col in cash else "left",indent=1)
            if col in cash:
                cell.number_format = money
        return n

    heading={"Faktury":"Faktura nr [numer]", "Kosztorysy":"Kosztorys", "Budżety domowe":"Budżet", "Plany lekcji":"Plan zajęć"}[item.group]
    row([heading+"    /    "+item.title], True, True)
    if schedule:
        start, step, content = item.data
        subjects = content.split("|")
        row(["[Imię i nazwisko]     ·     [klasa / grupa]     ·     [semestr]"],full=True)
        row(["Godzina","Poniedziałek","Wtorek","Środa","Czwartek","Piątek"], True)
        mins = int(start[:2])*60+int(start[3:])
        for i in range(7):
            t=mins+step*i
            row([f"{t//60:02d}:{t%60:02d}"]+[subjects[(i+3*j)%len(subjects)] if i<5 or j%3>i-5 else "" for j in range(5)])
        row(["W tym tygodniu    /    [sprawdziany, terminy i materiały]"],True,True)
        sheet.freeze_panes="B4"
    elif budget:
        income,content=item.data
        row(["Dostępne środki",income,"Okres","[miesiąc]"],cash=(2,))
        row(["Kategoria","Plan","Wydano","Zostało"],True)
        for i,part in enumerate(content.split("|"),4):
            label,value = part.rsplit(" ",1)
            row([label,int(value),0,f"=B{i}-C{i}"],cash=(2,3,4))
        end = row(["Razem"]+[f"=SUM({k}4:{k}{i})" for k in "BCD"],True,cash=(2,3,4))
        row(["Wolne środki po wydatkach",f"=B2-C{end}"],cash=(2,))
        sheet.freeze_panes="B4"
    else:
        row(["[Wystawca, adres, NIP]     /     [Nabywca, adres, NIP]" if invoice else "Wykonawca  [firma]     /     Klient  [dane]     /     Miejsce  [adres]"],full=True)
        row(["Wystawiono  [data]     /     Sprzedaż  [data]     /     Termin płatności  [data]" if invoice else "Data  [data]     /     Ważność oferty  [termin]     /     Realizacja  [okres]"],full=True)
        row(["Pozycja i jednostka","Ilość","Cena netto","VAT","Netto","Brutto"],True)
        for i,(name,qty,price) in enumerate(item.data[0],5):
            row([name,qty,price,0.23,f"=ROUND(B{i}*C{i},2)",f"=ROUND(E{i}*(1+D{i}),2)"],cash=(3,5,6))
            sheet[f"D{i}"].number_format="0%"
        end = row(["Do zapłaty" if invoice else "Wartość prac","","","",f"=SUM(E5:E{i})",f"=SUM(F5:F{i})"],True,cash=(5,6))
        row(["Kwota VAT","","","","",f"=F{end}-E{end}"],cash=(6,))
        row(["Przelew    /    [numer rachunku i tytuł płatności]" if invoice else "Poza wyceną    /    [wyłączenia i zasady akceptacji zmian]"],full=True)
        row(["Dane przykładowe. Sprawdź stawki VAT, pozycje i wymagane pola przed użyciem."],full=True)
        sheet.freeze_panes="B5"
    sheet.sheet_properties.pageSetUpPr.fitToPage=True
    sheet.page_setup.fitToWidth=sheet.page_setup.fitToHeight=1
    sheet.page_setup.orientation="landscape"
    return book


def sheet_bytes(item):
    buf=BytesIO()
    workbook(item).save(buf)
    return buf.getvalue()
