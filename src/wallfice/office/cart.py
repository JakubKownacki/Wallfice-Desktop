"""Comparable whole-order totals. All amounts are net in a single currency."""
import re
from io import BytesIO
from datetime import date
from decimal import Decimal as D, ROUND_CEILING, ROUND_HALF_UP
from . import project_facts,desk_commands as desk,guard

def offers(store,p):
    while project_facts.backfill(store,p,lambda:False):pass
    for doc in desk.sources(store,p,lambda:False):
        for f in doc["facts"]:
            if f["kind"]=="price" and f["basis"]=="netto" and f["currency"] and not f["period"] and f["price"]>0:
                yield {"sid":doc["id"],"digest":doc["hash"],"file":doc["name"],"quote":f["quote"],
                       "name":f["name"],"unit":f["unit"],"price":str(f["price"]),"code":f["currency"]}

def verify(store,p,items):
    for line in items:
        source=line.get("source")
        if not source:continue
        if not guard.allows(store,p,source["sid"],"document") or not store.db.execute(
               "SELECT 1 FROM sources WHERE project=? AND id=? AND hash=?",(p,source["sid"],source["digest"])).fetchone():
            raise ValueError("Pozycja z "+source["file"]+" wygasła lub zmieniła się. Sprawdź cennik.")

def numeric(value,positive=False):
    s=str(value).strip().replace(",",".")
    if not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,4})?",s) or (positive and D(s)==0):
        raise ValueError("Wpisz poprawną liczbę. Liczba jednostek, cena i opakowanie muszą być dodatnie.")
    return D(s)

def calculate(items,today=None):
    if not items:raise ValueError("Dodaj co najmniej jedną pozycję.")
    by_vendor={}
    codes=set()
    for i,r in enumerate(items,1):
        try:
            vendor,name,unit,code=[r[k].strip() for k in ("vendor","name","unit","code")]
            if not vendor or not name or not unit or not re.fullmatch("[A-Z]{3}",code):raise ValueError("Podaj dostawcę, produkt, jednostkę i walutę.")
            codes.add(code)
            if len(codes)>1:raise ValueError("Różne waluty. Podaj równoważne ceny w jednej walucie.")
            if r.get("until") and date.fromisoformat(r["until"])<(today or date.today()):raise ValueError("Oferta jest po terminie.")
            if r.get("source") and r["source"]["code"]!=code:raise ValueError("Nie zmieniaj waluty cennika bez przeliczenia.")
            qty,pack,price=[numeric(r[k],True) for k in ("qty","pack","price")]
            minimum,shipping,threshold,rebate=[numeric(r[k]) for k in ("minimum","shipping","threshold","rebate")]
            if rebate>=100 or (rebate and not threshold):raise ValueError("Rabat poniżej 100% wymaga dodatniego progu.")
            if any(x!=x.quantize(D(".01")) for x in (shipping,rebate)):raise ValueError("Wpisz maksymalnie dwa miejsca po przecinku dla dostawy i rabatu.")
            if unit.casefold() in ("szt.","szt","paleta","sztuka") and any(x!=int(x) for x in [qty,pack,minimum,threshold]):
                raise ValueError("Wpisz całkowite liczby sztuk lub palet.")
            actual=(max(qty,minimum)/pack).to_integral_value(rounding=ROUND_CEILING)*pack
            total=(actual*price*(1-rebate/100 if actual>=threshold else 1)).quantize(D(".01"),rounding=ROUND_HALF_UP)
            group=by_vendor.setdefault(vendor.casefold(),dict(vendor=vendor,shipping=shipping,code=code,lines=[],needs={},total=shipping))
            if group["shipping"]!=shipping:raise ValueError("Jeden dostawca powinien mieć jedną kwotę wspólnej dostawy.")
            if name.casefold() in group["needs"]:raise ValueError("Połącz powtórzone pozycje tego dostawcy.")
            group["needs"][name.casefold()]=(unit.casefold(),qty)
            group["lines"].append(dict(r,actual=actual,total=total))
            group["total"]+=total
            if group["total"]>=D("1000000000000"):raise ValueError("Przekroczono dopuszczalną wartość.")
        except ValueError as exc:raise ValueError(f"Wiersz {i} · {exc}") from exc
    groups=list(by_vendor.values())
    if any(g["needs"]!=groups[0]["needs"] for g in groups[1:]):
        raise ValueError("Wpisz te same produkty, wymagane ilości i jednostki dla każdego dostawcy. Nie porównano niepełnych koszyków.")
    return sorted(groups,key=lambda g:g["total"])

def workbook(groups):
    output=BytesIO()
    import xlsxwriter
    with xlsxwriter.Workbook(output,{"in_memory":True,"strings_to_formulas":False,"strings_to_urls":False}) as book:
        summary=book.add_worksheet("Porównanie")
        lines=book.add_worksheet("Pozycje")
        head=book.add_format({"bg_color":"#13374A","font_color":"white","bold":True})
        price=book.add_format({"num_format":"#,##0.00","bold":True,"font_color":"#006E57"})
        for tab,names in ((summary,["Dostawca","Transport","Towary netto","Razem netto","Waluta"]),
            (lines,["Dostawca","Produkt","Potrzeba","Opakowanie","Minimum","Cena za jedn.","Próg ilości","Rabat %","Zakup","Netto","Jednostka","Ważna do","Źródło","Cytat"])):
            tab.write_row(0,0,names,head)
            tab.freeze_panes(1,1)
            tab.set_column(0,len(names)-1,17)
            tab.set_column(0,0,26)
            tab.set_row(0,25)
        lines.set_column(1,1,30)
        lines.set_column(12,13,44)
        idx=1
        for row,g in enumerate(groups,1):
            start=idx+1
            for line in g["lines"]:
                ref=idx+1
                lines.write_row(idx,0,[g["vendor"],line["name"]]+[float(numeric(line[k])) for k in ("qty","pack","minimum","price","threshold","rebate")])
                lines.write_formula(idx,8,f"=ROUNDUP(MAX(C{ref},E{ref})/D{ref},0)*D{ref}",None,float(line["actual"]))
                lines.write_formula(idx,9,f"=ROUND(I{ref}*F{ref}*IF(I{ref}>=G{ref},1-H{ref}/100,1),2)",price,float(line["total"]))
                src=line.get("source") or {}
                lines.write_row(idx,10,[line["unit"],line.get("until",""),src.get("file","Ręcznie"),src.get("quote","")[:500]])
                idx+=1
            summary.write_row(row,0,[g["vendor"],float(g["shipping"])])
            summary.write_formula(row,2,f"=SUM('Pozycje'!J{start}:J{idx})",price,float(g["total"]-g["shipping"]))
            summary.write_formula(row,3,f"=B{row+1}+C{row+1}",price,float(g["total"]))
            summary.write(row,4,g["code"])
        summary.write(len(groups)+2,0,"Zestawienie wewnętrzne. Po zmianie warunków sprawdź ponownie porównywalność ofert.")
    return output.getvalue()

