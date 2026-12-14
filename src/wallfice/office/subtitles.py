"""Portable, editable captions. Source times on clips, output times on the joined track."""
from io import BytesIO
from pathlib import Path
import re
from .intent import clean

LANGS = ("pl", "en", "both", "off")
GRADES = ("original", "cinema", "warm", "mono", "vivid")
CANVASES = ("original", "portrait", "square", "wide")


def clock(ms, sep=","):
    seconds, ms = divmod(ms, 1000)
    minutes, s = divmod(seconds, 60)
    h, m = divmod(minutes, 60)
    return f"{h:02}:{m:02}:{s:02}{sep}{ms:03}"


def millis(value):
    parts = value.strip().replace(",", ".").split(":")
    if len(parts) > 3 or not re.fullmatch(r"(?:\d+:){0,2}\d+(?:\.\d{1,3})?", ":".join(parts)):
        raise ValueError("Podaj czas w sekundach lub jako 00:01:23,400.")
    if any(float(x) >= 60 for x in parts[1:]):
        raise ValueError("Minuty i sekundy w zapisie czasu muszą być mniejsze od 60.")
    return round(sum(float(v)*60**i for i,v in enumerate(reversed(parts)))*1000)


def validate(rows, limit=14400000):
    previous = 0
    if not isinstance(rows,list) or len(rows) > 30000:
        raise ValueError("Nieprawidłowa liczba napisów.")
    for i,r in enumerate(rows,1):
        if not (isinstance(r,dict) and all(type(r.get(k)) is int for k in ("a","b"))
                and previous <= r["a"] < r["b"] <= limit):
            raise ValueError(f"Wiersz {i} · sprawdź kolejność, zakres i nakładanie się czasów.")
        if not all(isinstance(r.get(k),str) and len(r[k]) <= 350 and
                   not re.search(r"[\x00-\x1f]",r[k]) for k in ("pl","en")) or not (r["pl"]+r["en"]).strip():
            raise ValueError(f"Wiersz {i} · wpisz treść, do 350 znaków na język.")
        previous = r["b"]


def track(rows, mode, vtt=False):
    if mode == "off":
        return ""
    if mode not in LANGS:
        raise ValueError("Nieznany język napisów.")
    validate(rows, 16*14400000)
    lines = ["WEBVTT\n"] if vtt else []
    for i,r in enumerate(rows,1):
        keys = ("pl","en") if mode=="both" else (mode,)
        if any(not r[k].strip() for k in keys):
            raise ValueError(f"Uzupełnij wybrany język w wierszu {i} lub zmień język eksportu.")
        text = "\n".join(r[k].strip() for k in keys)
        if vtt:
            import html
            text = html.escape(text,quote=False)
        sep = "." if vtt else ","
        lines.append(f"{i}\n{clock(r['a'],sep)} --> {clock(r['b'],sep)}\n{text}\n")
    return "\n".join(lines)


def joined(items):
    output = []
    offset = 0
    for clip in items:
        a,b = (round(clip[k]*1000) for k in ("start","end"))
        for row in clip.get("cues",[]):
            start,end = max(row["a"], a),min(row["b"], b)
            if start < end:
                output.append(dict(row,a=start-a+offset,b=end-a+offset))
        offset += b-a
    if not output:
        raise ValueError("W zaznaczonym zakresie nie ma napisów AI. Wybierz „Napisy PL / EN”.")
    validate(output,16*14400000)
    return output


def plan(text):
    q = clean(text)
    pl = bool(re.search(r"polsk|po polsku|\bpl\b",q))
    en = bool(re.search(r"angiel|english|\ben\b",q))
    subs = bool(re.search(r"\bnapis(?:y|ow|ami|ach)|transkry|rozpoznaj mow|subtitl|\bsrt\b|\bvtt\b",q))
    if any(v in q for v in ("zrob napis","stworz napis","wygeneruj napis")):subs=True
    if "bez napis" in q:
        subs = False
    mode = "both" if (pl and en) or re.search(r"dwuj[eę]zy|oba jezyki",q) else "en" if en else "pl"
    grade = "mono" if re.search("czarno[ -]?bial|monochrom",q) else "warm" if "ciepl" in q else (
            "vivid" if re.search("zyw[sze]|nasycon",q) else "cinema" if re.search("kinow|efekt|filmow",q) else "original")
    canvas = ("portrait" if re.search("pion|9:16|rolk|tiktok|shorts",q) else "square" if re.search("kwadrat|1:1",q)
              else "wide" if re.search("poziom|16:9",q) else "original")
    if "bez efekt" in q:grade="original"
    times = re.search(r"\bod\s*([\d:]+(?:[.,]\d+)?)\s*(?:s|sek\w*)?\s*do\s*([\d:]+(?:[.,]\d+)?)",q)
    gain = re.search(r"(?:glosnosc\w*|dzwiek\w*)\s*(?:na|do)?\s*(\d{1,3})\s*%",q)
    return dict(subs=subs, mode=mode, grade=grade, canvas=canvas,
                fade=bool(re.search("przenik|wygasz|zanik|fade|efekt|zmontuj",q)) and "bez efekt" not in q,
                cut=bool(re.search("usun cisz|skroc cisz|wytnij cisz|usun przerw|bez ciszy|zmontuj",q)) and not re.search("zostaw cisz|bez cie|nie wycinaj|nie usuwaj",q),
                gain=0 if re.search("wycisz|bez dzwieku|usun dzwiek",q) else int(gain[1]) if gain else 100,
                bounds=[millis(t)/1000 for t in times.groups()] if times else None)


def document(rows, kind, title):
    """Produce native editable files. Never treat transcript text as formulas or links."""
    validate(rows, 16*14400000)
    if not rows:
        raise ValueError("Brak napisów.")
    title = title[:85]
    out = BytesIO()
    if kind == "xlsx":
        import xlsxwriter
        wb = xlsxwriter.Workbook(out, {"in_memory":True,"strings_to_formulas":False,"strings_to_urls":False})
        sheet = wb.add_worksheet("Napisy")
        sheet.freeze_panes(1,2)
        sheet.set_column("A:B",16)
        sheet.set_column("C:D",54)
        sheet.set_column("E:E",14)
        head = wb.add_format({"bold":True,"font_color":"white","bg_color":"#10475B","valign":"vcenter"})
        sheet.set_row(0,26)
        sheet.write_row(0,0,["Od","Do","Polski","English","Długość (s)"],head)
        styles = [wb.add_format({"text_wrap":True,"valign":"vcenter","bg_color":c}) for c in ("#FFFFFF","#E8F6F4")]
        for n,r in enumerate(rows,1):
            sheet.set_row(n, max(36, 16*(1+max(len(r["pl"]),len(r["en"]))//43)))
            sheet.write_row(n,0,[clock(r["a"]),clock(r["b"]),r["pl"],r["en"],(r["b"]-r["a"])/1000],styles[n%2])
        sheet.autofilter(0,0,len(rows),4)
        wb.close()
    elif kind == "pptx":
        from . import decks
        if len(rows)>500:
            raise ValueError("Prezentacja może zawierać do 500 slajdów. Skróć zakres lub wybierz arkusz.")
        prs = decks.new()
        for i,r in enumerate(rows,1):
            slide = prs.slides.add_slide(prs.slide_layouts[6])
            decks.paint(slide.background.fill,"102F40")
            decks.box(slide,0,0,10,540,"27C3A8")
            decks.label(slide,54,30,710,38,title,19,"B0DAD8",True,"Tytuł")
            decks.label(slide,820,30,120,38,f"{i:02} / {len(rows):02}",16,"B0DAD8")
            for key, y, color in (("pl",94,"FFFFFF"),("en",277,"B9F5EC")):
                decks.label(slide,54,y,80,30,key.upper(),15,"5CD2C2",True)
                decks.label(slide,54,y+33,840,127,r[key] or "—",31,color,True)
            decks.label(slide,54,477,850,33,clock(r["a"])+"   –   "+clock(r["b"]),17,"AEC8D4")
        return decks.dump(prs)
    elif kind in ("docx","pdf"):
        from docx import Document
        from docx.shared import RGBColor, Pt
        doc = Document()
        doc.add_heading(title,0)
        doc.add_paragraph("TRANSKRYPCJA    /    PL + EN")
        for r in rows:
            para = doc.add_paragraph()
            para.paragraph_format.keep_together=True
            a = para.add_run(clock(r["a"])+"   –   "+clock(r["b"])+"\n")
            a.font.color.rgb=RGBColor.from_string("057B6B")
            a.bold=True
            a.font.size=Pt(10)
            para.add_run(r["pl"]+"\n").bold=True
            para.add_run(r["en"])
        if kind=="pdf":
            from wallfice.ui.word_paper import pdf_bytes
            return pdf_bytes(doc)
        doc.save(out)
    else:
        raise ValueError("Nieznany format dokumentu.")
    return out.getvalue()
