"""Yearly invoice review. Keep currencies, source links and disputed items apart."""
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from . import actions,automation,catalog
from wallfice.domain.language import fold


def request(prompt):
    text=fold(prompt)
    if not re.search(r"\b(?:ile (?:wydal\w*|kosztowal\w*)|koszty roczne|roczny raport kosztow|wydatki roczne)\b",text):
        return None
    if re.search(r"\b(?:folder\w*|katalog\w*|miesiac\w*|tygod\w*|wczoraj|kwartal\w*|nie)\b",text):return None
    year=re.search(r"\b(20\d\d)\b",text)
    if not year and not re.search(r"\b(?:rok\w*|roczn\w*)\b",text):return None
    if len(re.findall(r"\b20\d\d\b",text))>1:return None
    y=int(year[1]) if year else date.today().year-int(bool(re.search(r"\b(?:zeszl|poprzedni|ubiegl)\w* rok",text)))
    match=re.search(r"\b(?:na|dla|od)\s+(.+?)(?= (?:w |za |z |przez |20\d\d)|[?.!]|$)",prompt,re.I)
    return y,match[1].strip() if match else ""


def duplicates(store,p):
    return [r[0] for r in store.db.execute(f"""SELECT json_extract(sg.value,'$.key') AS ref
          FROM office_docs d JOIN json_each(d.signals) sg WHERE d.project=? AND {catalog.ACTIVE}
          AND json_extract(sg.value,'$.kind')='invoice'
          GROUP BY lower(ref) HAVING count(DISTINCT json_extract(sg.value,'$.origin'))>1""",(p,))]


def summary(store,p,year,topic):
    items=actions.actions(store,p)
    invoices=next((x for x in items if x.kind=="invoice"),None)
    rows=[]
    issues=[]
    totals=defaultdict(Decimal)
    if not invoices:return rows,issues,totals
    possible={x.casefold() for x in duplicates(store,p)}
    # Apply the topic after collecting duplicate references across the whole project.
    selected=actions.invoice_query(store,p,"",invoices,date.today(),filters=("",topic)) if topic else invoices
    for item in selected.rows:
        ref,amount,unit,day,due=item.values
        if not day:
            issues.append([item.name,item.label,"Brak daty wystawienia · "+ref])
        elif not day.startswith(str(year)+"-"):continue
        elif ref.casefold() in possible:
            issues.append([item.name,item.label,"Powtórzony numer · "+ref])
        else:
            rows.append(dict(ref=ref,amount=str(amount),unit=unit,basis="brutto / do zapłaty",day=day,
                period=day[:7],sid=item.sid,file=item.name,idx=item.idx,label=item.label,quote=item.quote))
            totals[unit]+=Decimal(str(amount))
    for group in items:
        if group.kind=="check":
            for item in group.rows:
                if not topic or fold(topic) in fold(item.name+" "+item.quote):
                    issues.append([item.name,item.label,item.quote])
    return rows,issues,dict(totals)


def workbook(year,topic,rows,issues):
    from wallfice.editors.files import read_file
    with TemporaryDirectory() as temp:
        path=Path(temp)/"Faktury.xlsx"
        automation.write_report(path,dict(title="Faktury · "+str(year)+" · "+(topic or "cały projekt"),
            period="Według dat wystawienia. Kwoty brutto lub do zapłaty. Sprawdź potwierdzenia płatności osobno.",
            rows=rows,issues=issues,kind="cost"))
        return read_file(path)

