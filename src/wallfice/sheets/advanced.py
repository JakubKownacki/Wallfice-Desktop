"""Range and report operations that touch only the affected OOXML package parts."""
from collections import defaultdict
from copy import deepcopy
from decimal import Decimal
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import ZipFile,ZIP_DEFLATED
import posixpath
from lxml import etree as xml
from openpyxl.formula.translate import Translator
from openpyxl.utils import get_column_letter, range_boundaries
from openpyxl.chart import BarChart,Reference
from openpyxl import Workbook
from .book import Book,NS,REL,PACKAGE,CONTENT,tag,parse,serialize,valid_addr

RID="{"+REL+"}id"


def packed(parts):
    out=BytesIO()
    with ZipFile(out,"w",ZIP_DEFLATED) as z:
        for path,data in parts.items():
            z.writestr(path,serialize(data) if isinstance(data,xml._Element) else data)
    return out.getvalue()


def parts_of(data):
    with ZipFile(BytesIO(data)) as z:
        return {name:z.read(name) for name in z.namelist()}


def baked(book):
    out=BytesIO()
    book._write(out)
    return out.getvalue()


def sub(node,local,**attrs):
    return xml.SubElement(node,tag(local),{k:str(v) for k,v in attrs.items()})


def insert_ordered(root,node,later):
    if node.getparent() is not None:
        node.getparent().remove(node)
    i=next((i for i,v in enumerate(root) if xml.QName(v).localname in later),len(root))
    root.insert(i,node)


def sheet_parts(book,sheet):
    if book.sheets[sheet].protected:
        raise ValueError("Arkusz jest chroniony.")
    data=baked(book)
    fresh=Book(data)
    parts=parts_of(data)
    path=fresh.sheets[sheet].path
    root=parse(parts[path])
    parts[path]=root
    return parts,root


def rows_for(root):
    return {int(r.get("r")):r for r in root.find(tag("sheetData"))}


def row_node(root,rows,index):
    if index not in rows:
        grid=root.find(tag("sheetData"))
        row=xml.Element(tag("row"),r=str(index))
        after=next((r for i,r in sorted(rows.items()) if i>index),None)
        if after is None: grid.append(row)
        else: after.addprevious(row)
        rows[index]=row
    return rows[index]


def format_cells(book,sheet,bounds,code):
    parts,root=sheet_parts(book,sheet)
    style=parse(parts["xl/styles.xml"])
    parts["xl/styles.xml"]=style
    nums=style.find(tag("numFmts"))
    if nums is None:
        nums=xml.Element(tag("numFmts"))
        style.insert(0,nums)
    number=next((n.get("numFmtId") for n in nums if n.get("formatCode")==code),None)
    if not number:
        number=str(max([163]+[int(n.get("numFmtId")) for n in nums])+1)
        sub(nums,"numFmt",numFmtId=number,formatCode=code)
        nums.set("count",str(len(nums)))
    xfs=style.find(tag("cellXfs"))
    rows=rows_for(root)
    styles={}
    r1,c1,r2,c2=bounds
    for r in range(r1,r2+1):
        row=row_node(root,rows,r)
        cells={valid_addr(n.get("r"))[1]:n for n in row.findall(tag("c"))}
        for c in range(c1,c2+1):
            addr=get_column_letter(c)+str(r)
            if not book.editable(sheet,addr): raise ValueError("Zakres zawiera chronione komórki.")
            cell=cells.get(c)
            if cell is None:
                cell=xml.Element(tag("c"),r=addr)
                after=next((n for k,n in sorted(cells.items()) if k>c),None)
                if after is None: row.append(cell)
                else: after.addprevious(cell)
                cells[c]=cell
            old=int(cell.get("s",0))
            if old not in styles:
                xf=deepcopy(xfs[old])
                xf.set("numFmtId",number)
                xf.set("applyNumberFormat","1")
                styles[old]=len(xfs)
                xfs.append(xf)
            cell.set("s",str(styles[old]))
    xfs.set("count",str(len(xfs)))
    return packed(parts)


LATE=set("dataValidations hyperlinks printOptions pageMargins pageSetup headerFooter rowBreaks colBreaks customProperties cellWatches ignoredErrors smartTags drawing legacyDrawing legacyDrawingHF picture oleObjects controls webPublishItems tableParts extLst".split())


def ref(bounds):
    r,c,rr,cc=bounds
    return f"{get_column_letter(c)}{r}:{get_column_letter(cc)}{rr}"


def conditional(book,sheet,bounds,threshold,operator='greaterThan'):
    from .rules import OPS,decimal
    threshold=decimal(threshold)
    if operator not in OPS:raise ValueError('Nieznany operator.')
    parts,root=sheet_parts(book,sheet)
    style=parse(parts["xl/styles.xml"])
    parts["xl/styles.xml"]=style
    dxfs=style.find(tag("dxfs"))
    if dxfs is None:
        dxfs=xml.Element(tag("dxfs"))
        insert_ordered(style,dxfs,{"tableStyles","colors","extLst"})
    idx=len(dxfs)
    fill=sub(sub(dxfs,"dxf"),"fill")
    sub(sub(fill,"patternFill",patternType="solid"),"bgColor",rgb="FFFFDB82")
    dxfs.set("count",str(len(dxfs)))
    rule=xml.Element(tag("conditionalFormatting"),sqref=ref(bounds))
    priority=max((int(n.get("priority",0)) for n in root.iter(tag("cfRule"))),default=0)+1
    sub(sub(rule,"cfRule",type="cellIs",dxfId=idx,priority=priority,operator=operator),"formula").text=str(threshold)
    insert_ordered(root,rule,LATE)
    return packed(parts)


# Excel exposes only one hidden bit. Hidden sheet-local names preserve the rows
# that Wallfice actually hid, including across another spreadsheet editor's save.
FILTER_OWNER = "Wallfice · filter visibility v1"


def filter_storage(parts, sheet):
    workbook = parse(parts["xl/workbook.xml"])
    parts["xl/workbook.xml"] = workbook
    sheets = workbook.find(tag("sheets"))
    scope = str(next(i for i, item in enumerate(sheets) if item.get("name") == sheet))
    names = workbook.find(tag("definedNames"))
    if names is None:
        names = xml.Element(tag("definedNames"))
        # definedNames follows externalReferences and precedes calcPr in CT_Workbook.
        later = {"calcPr","oleSize","customWorkbookViews","pivotCaches","smartTagPr",
                 "smartTagTypes","webPublishing","fileRecoveryPr","webPublishObjects","extLst"}
        insert_ordered(workbook, names, later)
    return names, scope


def take_filter_rows(names, scope):
    nodes = [n for n in names if n.get("localSheetId")==scope and n.get("comment")==FILTER_OWNER]
    if not nodes:
        return None
    rows = []
    for node in nodes:
        for token in (node.text or "").strip('"').split():
            first, _, last = token.partition(":")
            if first.isdigit() and (not last or last.isdigit()):
                lo, hi = int(first), int(last or first)
                if 1 <= lo <= hi <= 1048576:
                    rows.extend(range(lo,hi+1))
        names.remove(node)
    return rows


def remember_filter_rows(names, scope, hidden):
    # Split long lists so every text constant is comfortably below Excel's 255 characters.
    runs = []
    for row in hidden:
        if runs and row == runs[-1][1] + 1:
            runs[-1][1] = row
        else:
            runs.append([row,row])
    chunks = [""]
    for first,last in runs:
        token = str(first) if first==last else f"{first}:{last}"
        if len(chunks[-1])+len(token)>230:
            chunks.append("")
        chunks[-1] = (chunks[-1]+" "+token).strip()
    used = {n.get("name","").casefold() for n in names}
    index = 0
    for chunk in chunks:
        while True:
            index += 1
            name = f"_Wallfice_FilterRows_{index}"
            if name.casefold() not in used:
                break
        item = sub(names, "definedName", name=name, localSheetId=scope, hidden=1, comment=FILTER_OWNER)
        item.text = '"'+chunk+'"'


def legacy_filtered_rows(book, sheet, node, rows):
    """Infer simple legacy filters when the file has no record of row ownership."""
    left, first, _, last = range_boundaries(node.get("ref"))
    criteria = []
    for col in node.findall(tag("filterColumn")):
        filters = col.find(tag("filters"))
        if filters is None or any(f.tag != tag("filter") for f in filters):
            continue
        allowed = {f.get("val", "").casefold() for f in filters}
        if filters.get("blank") in ("1", "true"):
            allowed.add("")
        criteria.append((get_column_letter(left+int(col.get("colId"))), allowed))
    hidden = []
    for i, row in rows.items():
        if first < i <= last and row.get("hidden") in ("1", "true"):
            for col, allowed in criteria:
                value = book.value(sheet, col+str(i))
                if ("" if value is None else str(value)).casefold() not in allowed:
                    hidden.append(i)
                    break
    return hidden


def filter_rows(book,sheet,bounds,key,match):
    parts,root=sheet_parts(book,sheet)
    r,c,rr,cc=bounds
    if r==rr: raise ValueError("Zaznacz nagłówek i wiersze danych.")
    node=root.find(tag("autoFilter"))
    rows=rows_for(root)
    names, scope = filter_storage(parts, sheet)
    hidden = take_filter_rows(names, scope)
    if hidden is None:
        hidden = legacy_filtered_rows(book,sheet,node,rows) if node is not None else []
    for i in hidden:
        if i in rows:
            rows[i].attrib.pop("hidden",None)
    if node is not None:
        root.remove(node)
    if match is not None:
        node=xml.Element(tag("autoFilter"),ref=ref(bounds))
        insert_ordered(root,node,LATE|{"conditionalFormatting","mergeCells","phoneticPr","sortState","dataConsolidate","customSheetViews"})
        filters=sub(sub(node,"filterColumn",colId=key-c),"filters")
        if match=="": filters.set("blank","1")
        else: sub(filters,"filter",val=match)
        hidden=[]
        for i in range(r+1,rr+1):
            value=book.value(sheet,get_column_letter(key)+str(i))
            if ("" if value is None else str(value)).casefold()!=match.casefold():
                row=row_node(root,rows,i)
                if row.get("hidden") not in ("1","true"):
                    row.set("hidden","1")
                    hidden.append(i)
        remember_filter_rows(names, scope, hidden)
    if not len(names):
        names.getparent().remove(names)
    return packed(parts)


def relocated_links(reference, bounds, moved):
    """Map a rectangular hyperlink, keeping any cells outside the sort untouched."""
    c1,r1,c2,r2=range_boundaries(reference)
    header,left,last,right=bounds
    lo,hi=max(r1,header+1),min(r2,last)
    a,b=max(c1,left),min(c2,right)
    if lo>hi or a>b or all(moved[i]==i for i in range(lo,hi+1)):
        return [reference]
    rects=[]
    def add(l,t,r,bottom):
        if l<=r and t<=bottom:
            start=get_column_letter(l)+str(t)
            end=get_column_letter(r)+str(bottom)
            rects.append(start if start==end else start+":"+end)
    add(c1,r1,c2,lo-1)
    add(c1,hi+1,c2,r2)
    add(c1,lo,a-1,hi)
    add(b+1,lo,c2,hi)
    order=sorted(moved[i] for i in range(lo,hi+1))
    first=prev=order[0]
    for i in order[1:]:
        if i!=prev+1:
            add(a,first,b,prev)
            first=i
        prev=i
    add(a,first,b,prev)
    return rects


def relocate_cell_metadata(parts,root,bounds,moved):
    header,left,last,right=bounds
    links=root.find(tag("hyperlinks"))
    if links is not None:
        for link in list(links.findall(tag("hyperlink"))):
            refs=relocated_links(link.get("ref"),bounds,moved)
            link.set("ref",refs[0])
            for reference in refs[1:]:
                copy=deepcopy(link)
                copy.set("ref",reference)
                link.addnext(copy)

    path=next(path for path,data in parts.items() if data is root)
    relpath=str(PurePosixPath(path).parent/"_rels"/(PurePosixPath(path).name+".rels"))
    if relpath not in parts:
        return
    excel="{urn:schemas-microsoft-com:office:excel}"
    for rel in parse(parts[relpath]):
        kind=rel.get("Type","").rsplit("/",1)[-1]
        if rel.get("TargetMode")=="External" or kind not in ("comments","threadedComment","threadedComments","vmlDrawing"):
            continue
        target=rel.get("Target")
        target=target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(posixpath.dirname(path),target))
        node=parse(parts[target])
        dirty=False
        if kind=="vmlDrawing":
            for client in node.iter(excel+"ClientData"):
                if client.get("ObjectType")!="Note":
                    continue
                row,col=client.find(excel+"Row"),client.find(excel+"Column")
                if row is None or col is None: continue
                old=int(row.text)+1
                if old not in moved or not left<=int(col.text)+1<=right or moved[old]==old: continue
                shift=moved[old]-old
                row.text=str(moved[old]-1)
                anchor=client.find(excel+"Anchor")
                if anchor is not None and anchor.text:
                    values=anchor.text.split(",")
                    if len(values)==8:
                        top,bottom=int(values[2]),int(values[6])
                        new_top=max(0,top+shift)
                        values[2],values[6]=str(new_top),str(new_top+bottom-top)
                        anchor.text=", ".join(v.strip() for v in values)
                dirty=True
        else:
            for comment in node.xpath(".//*[local-name()='comment' or local-name()='threadedComment'][@ref]"):
                old,col=valid_addr(comment.get("ref").replace("$","").upper())
                if old in moved and left<=col<=right and moved[old]!=old:
                    comment.set("ref",get_column_letter(col)+str(moved[old]))
                    dirty=True
        if dirty:
            parts[target]=node


def sort_rows(book,sheet,bounds,key,descending):
    parts,root=sheet_parts(book,sheet)
    r,c,rr,cc=bounds
    if r==rr: raise ValueError("Zaznacz nagłówek i dane.")
    def value(i):
        val=book.value(sheet,get_column_letter(key)+str(i))
        return (0,val) if isinstance(val,(Decimal,int,float)) else (1,str(val).casefold())
    indices=list(range(r+1,rr+1))
    nonempty=[i for i in indices if book.value(sheet,get_column_letter(key)+str(i)) not in (None,"")]
    available=set(nonempty)
    order=sorted(nonempty,key=value,reverse=descending)+[i for i in indices if i not in available]
    rows=rows_for(root)
    copied={}
    tab=book.sheets[sheet]
    if any(c<=maxc and minc<=cc and r<maxr and minr<=rr for minc,minr,maxc,maxr in tab.merges+tab.locked):
        raise ValueError("Zakres sortowania obejmuje scalone lub zablokowane komórki.")
    for i in indices:
        row=rows.get(i)
        copied[i]=[]
        if row is None: continue
        if row.get("hidden") in ("true","1"): raise ValueError("Przed sortowaniem usuń filtr lub pokaż ukryte wiersze.")
        for cell in list(row.findall(tag("c"))):
            addr=cell.get("r")
            col=valid_addr(addr)[1]
            if c<=col<=cc:
                if not book.editable(sheet,addr): raise ValueError("Zakres zawiera zablokowane komórki.")
                copied[i].append(cell)
                row.remove(cell)
    for i,j in zip(indices,order):
        row=row_node(root,rows,i)
        for cell in copied[j]:
            old=cell.get("r")
            addr=get_column_letter(valid_addr(old)[1])+str(i)
            f=cell.find(tag("f"))
            if f is not None and f.text:
                f.text=Translator("="+f.text,origin=old).translate_formula(addr)[1:]
            cell.set("r",addr)
            row.append(cell)
        for k,cell in enumerate(sorted(row.findall(tag("c")),key=lambda n:valid_addr(n.get("r"))[1])):
            row.insert(k,cell)
    relocate_cell_metadata(parts,root,bounds,dict(zip(order,indices)))
    # Force recalculation of supported formulas after changing row references.
    new=Book(packed(parts))
    for tab in new.sheets.values():
        tab.cache.clear()
    return baked(new)


def relationship(parts,path,dest,kind):
    relpath=str(PurePosixPath(path).parent/"_rels"/(PurePosixPath(path).name+".rels"))
    raw=parts.get(relpath)
    node=(xml.Element("{"+PACKAGE+"}Relationships",nsmap={None:PACKAGE}) if raw is None else
          parse(raw) if isinstance(raw,bytes) else raw)
    used={r.get("Id") for r in node}
    n=1
    while "wf"+str(n) in used: n+=1
    ident="wf"+str(n)
    xml.SubElement(node,"{"+PACKAGE+"}Relationship",Id=ident,Type=REL+"/"+kind,Target=posixpath.relpath(dest,posixpath.dirname(path)))
    parts[relpath]=node
    return ident


def override(parts,path,ctype):
    key="[Content_Types].xml"
    root=parts[key]
    if isinstance(root,bytes): root=parse(root)
    xml.SubElement(root,"{"+CONTENT+"}Override",PartName="/"+path,ContentType=ctype)
    parts[key]=root


def slot(parts,folder,prefix):
    i=1
    while f"xl/{folder}/{prefix}{i}.xml" in parts:
        i+=1
    return f"xl/{folder}/{prefix}{i}.xml"


def new_tab(book,title,rows):
    temp=Book(baked(book))
    name=title
    n=2
    while temp.sheet_named(name):
        name=title[:27]+" "+str(n)
        n+=1
    temp.add_sheet(name)
    edits={}
    for r,line in enumerate(rows,1):
        for c,value in enumerate(line,1):
            if value is not None:
                typ="number" if isinstance(value,(Decimal,int,float)) else "text"
                edits[name,get_column_letter(c)+str(r)]=(typ,float(value) if isinstance(value,Decimal) else value)
    temp.set_cells(edits)
    data=baked(temp)
    return parts_of(data),Book(data).sheets[name].path,name


def chart_report(book,title,head,pairs,style="bar"):
    if not pairs: raise ValueError("Brak wartości liczbowych do wykresu.")
    parts,path,name=new_tab(book,title,[head,*pairs])
    # Generate a native chart and anchor, then attach both to the new report sheet.
    tmp=Workbook()
    ws=tmp.active
    ws.title=name
    ws.append(head)
    for k,v in pairs: ws.append([k,float(v)])
    from openpyxl.chart import LineChart,PieChart,AreaChart,DoughnutChart
    chart={"bar":BarChart,"column":BarChart,"line":LineChart,"pie":PieChart,"area":AreaChart,"ring":DoughnutChart}[style]()
    if style in ("bar","column"):chart.type="bar" if style=="bar" else "col"
    chart.title=title
    chart.legend=None
    chart.add_data(Reference(ws,min_col=2,min_row=1,max_row=len(pairs)+1),titles_from_data=True)
    chart.set_categories(Reference(ws,min_col=1,min_row=2,max_row=len(pairs)+1))
    ws.add_chart(chart,"D2")
    out=BytesIO()
    tmp.save(out)
    source=parts_of(out.getvalue())
    drawing=slot(parts,"drawings","drawing")
    chartpath=slot(parts,"charts","chart")
    parts[chartpath]=source["xl/charts/chart1.xml"]
    anchor=parse(source["xl/drawings/drawing1.xml"])
    node=next(el for el in anchor.iter() if el.tag.endswith("}chart"))
    node.set(RID,relationship(parts,drawing,chartpath,"chart"))
    parts[drawing]=anchor
    sheet=parse(parts[path])
    sub(sheet,"drawing").set(RID,relationship(parts,path,drawing,"drawing"))
    parts[path]=sheet
    override(parts,drawing,"application/vnd.openxmlformats-officedocument.drawing+xml")
    override(parts,chartpath,"application/vnd.openxmlformats-officedocument.drawingml.chart+xml")
    return packed(parts),name


PIVOT_AGGREGATES={"sum":"Suma","average":"Średnia","count":"Liczba","min":"Minimum","max":"Maksimum"}


def pivot(book,sheet,bounds,group_col,value_col,operation="sum"):
    if operation not in PIVOT_AGGREGATES:raise ValueError("Nieznany sposób podsumowania.")
    aggregate={"sum":sum,"average":lambda vals:sum(vals)/len(vals),"count":len,"min":min,"max":max}[operation]
    r,c,rr,cc=bounds
    if group_col==value_col or rr<=r: raise ValueError("Wybierz osobne kolumny kategorii i wartości.")
    val=lambda i,j:book.value(sheet,get_column_letter(j)+str(i))
    headers=[str(val(r,j) or "").strip() for j in range(c,cc+1)]
    if not all(headers) or len(set(h.casefold() for h in headers))!=len(headers):
        raise ValueError("Wszystkie kolumny zakresu muszą mieć unikalne, niepuste nagłówki.")
    data=[[val(i,j) for j in range(c,cc+1)] for i in range(r+1,rr+1)]
    gc,vc=group_col-c,value_col-c
    grouped=defaultdict(list)
    items=[{} for _ in headers]
    records=[]
    for rec in data:
        category=rec[gc]
        value=rec[vc]
        if category in (None,"") or not isinstance(value,(int,float,Decimal)) or isinstance(value,bool):
            raise ValueError("Podaj zakres z pełną kategorią i wartością liczbową w każdym wierszu.")
        grouped[category].append(Decimal(str(value)))
        indices=[]
        for field,x in zip(items,rec):
            typ="m" if x is None else "b" if isinstance(x,bool) else "n" if isinstance(x,(int,float,Decimal)) else "s"
            k=(typ,str(int(x)) if typ=="b" else str(x))
            if k not in field: field[k]=len(field)
            indices.append(field[k])
        records.append(indices)
    measure=PIVOT_AGGREGATES[operation]+" · "+headers[vc]
    sums={key:aggregate(values) for key,values in grouped.items()}
    caption="Suma końcowa" if operation=="sum" else "Ogółem"
    report=[[headers[gc],measure],*sums.items(),[caption,aggregate([x for values in grouped.values() for x in values])]]
    parts,path,name=new_tab(book,"Tabela przestawna",report)
    ns=lambda local,**a: xml.Element(tag(local),{k:str(v) for k,v in a.items()},nsmap={None:NS,"r":REL})
    cached=slot(parts,"pivotCache","pivotCacheDefinition")
    recpath=slot(parts,"pivotCache","pivotCacheRecords")
    tbl=slot(parts,"pivotTables","pivotTable")
    wb=parse(parts["xl/workbook.xml"])
    caches=wb.find(tag("pivotCaches"))
    if caches is None:
        caches=ns("pivotCaches")
        insert_ordered(wb,caches,{"smartTagPr","smartTagTypes","webPublishing","fileRecoveryPr","webPublishObjects","extLst"})
    cid=max((int(n.get("cacheId")) for n in caches),default=0)+1
    sub(caches,"pivotCache",cacheId=cid).set(RID,relationship(parts,"xl/workbook.xml",cached,"pivotCacheDefinition"))
    parts["xl/workbook.xml"]=wb
    cache=ns("pivotCacheDefinition",refreshOnLoad=1,recordCount=len(data),createdVersion=6,refreshedVersion=6,minRefreshableVersion=3)
    cache.set(RID,relationship(parts,cached,recpath,"pivotCacheRecords"))
    sub(sub(cache,"cacheSource",type="worksheet"),"worksheetSource",ref=ref(bounds),sheet=sheet)
    fields=sub(cache,"cacheFields",count=len(headers))
    for label,field in zip(headers,items):
        fieldnode=sub(fields,"cacheField",name=label)
        types={k[0] for k in field}
        shared=sub(fieldnode,"sharedItems",count=len(field),containsString=int("s" in types),containsNumber=int("n" in types),
                   containsBlank=int("m" in types),containsMixedTypes=int(len(types)>1),containsSemiMixedTypes=int(types!={"n"}),
                   containsNonDate=1)
        for (typ,v) in field:
            sub(shared,typ,**({} if typ=="m" else {"v":v}))
    parts[cached]=cache
    recs=ns("pivotCacheRecords",count=len(records))
    for indices in records:
        x=sub(recs,"r")
        for idx in indices: sub(x,"x",v=idx)
    parts[recpath]=recs
    pt=ns("pivotTableDefinition",name="WallficePivot"+str(cid),cacheId=cid,dataCaption="Wartości",updatedVersion=6,
          createdVersion=6,minRefreshableVersion=3,grandTotalCaption=caption,compact=0,compactData=0)
    sub(pt,"location",ref=f"A1:B{len(report)}",firstHeaderRow=1,firstDataRow=1,firstDataCol=1)
    pfs=sub(pt,"pivotFields",count=len(headers))
    for j in range(len(headers)):
        pf=sub(pfs,"pivotField",showAll=0,**({"axis":"axisRow"} if j==gc else {"dataField":1} if j==vc else {}))
        if j==gc:
            it=sub(pf,"items",count=len(items[j])+1)
            for k in items[j].values(): sub(it,"item",x=k)
            sub(it,"item",t="default")
    sub(sub(pt,"rowFields",count=1),"field",x=gc)
    ris=sub(pt,"rowItems",count=len(sums)+1)
    for idx in range(len(sums)): sub(sub(ris,"i"),"x",v=idx)
    sub(sub(ris,"i",t="grand"),"x")
    sub(sub(sub(pt,"colItems",count=1),"i",t="data"),"x")
    sub(sub(pt,"dataFields",count=1),"dataField",name=measure,fld=vc,subtotal=operation)
    sub(pt,"pivotTableStyleInfo",name="PivotStyleLight16",showRowHeaders=1,showColHeaders=1)
    parts[tbl]=pt
    relationship(parts,path,tbl,"pivotTable")
    relationship(parts,tbl,cached,"pivotCacheDefinition")
    for p,suffix in ((tbl,"pivotTable"),(cached,"pivotCacheDefinition"),(recpath,"pivotCacheRecords")):
        override(parts,p,"application/vnd.openxmlformats-officedocument.spreadsheetml."+suffix+"+xml")
    return packed(parts),name


def import_rows(path):
    from pathlib import Path
    from io import StringIO
    import csv
    from .book import user_value,LIMIT
    p=Path(path)
    if p.stat().st_size>LIMIT: raise ValueError("Limit źródła wynosi 64 MB.")
    if p.suffix.lower() in (".xlsx",".xlsm"):
        book=Book(p.read_bytes())
        sheet=next(s for s in book.sheets.values() if s.visible)
        if sheet.last_row*sheet.last_col>50000: raise ValueError("Limit importu wynosi 50 000 komórek.")
        return [[book.value(sheet.name,get_column_letter(c)+str(r)) for c in range(1,sheet.last_col+1)] for r in range(1,sheet.last_row+1)]
    raw=p.read_bytes()
    try: content=raw.decode("utf-8-sig")
    except UnicodeDecodeError: content=raw.decode("cp1250")
    try: dialect=csv.Sniffer().sniff(content[:5000],delimiters=";,\t")
    except csv.Error: dialect=csv.excel_tab if p.suffix.lower()==".tsv" else csv.excel
    rows=[]
    count=0
    for line in csv.reader(StringIO(content),dialect):
        count+=len(line)
        if count>50000: raise ValueError("Limit importu wynosi 50 000 komórek.")
        row=[]
        for value in line:
            parsed=user_value(value)
            row.append(parsed[1] if parsed[0]=="number" else value)
        rows.append(row)
    if not rows: raise ValueError("Źródło jest puste.")
    return rows


def linked_part(parts,path,kind):
    relpath=str(PurePosixPath(path).parent/"_rels"/(PurePosixPath(path).name+".rels"))
    if relpath not in parts: return None
    raw=parts[relpath]
    rels=parse(raw) if isinstance(raw,bytes) else raw
    for rel in rels:
        if rel.get("Type")==REL+"/"+kind and rel.get("TargetMode")!="External":
            target=rel.get("Target")
            return target[1:] if target.startswith("/") else posixpath.normpath(posixpath.join(posixpath.dirname(path),target))
    return None


def refresh_pivot(book,sheet):
    from openpyxl.utils.cell import range_boundaries
    parts,root=sheet_parts(book,sheet)
    path=Book(baked(book)).sheets[sheet].path
    table_path=linked_part(parts,path,"pivotTable")
    if not table_path: raise ValueError("Wybierz zakładkę tabeli przestawnej.")
    table=parse(parts[table_path])
    if not table.get("name","").startswith("WallficePivot"):
        raise ValueError("Odświeżanie obsługuje tabele utworzone w Wallfice.")
    cache_path=linked_part(parts,table_path,"pivotCacheDefinition")
    cache=parse(parts[cache_path])
    record_path=linked_part(parts,cache_path,"pivotCacheRecords")
    source=cache.find(tag("cacheSource")+"/"+tag("worksheetSource"))
    c,r,cc,rr=range_boundaries(source.get("ref"))
    group=int(table.find(tag("rowFields")+"/"+tag("field")).get("x"))
    metric=int(table.find(tag("dataFields")+"/"+tag("dataField")).get("fld"))
    operation=table.find(tag("dataFields")+"/"+tag("dataField")).get("subtotal","sum")
    updated,added=pivot(book,source.get("sheet"),(r,c,rr,cc),c+group,c+metric,operation)
    regenerated=parts_of(updated)
    new_sheet=Book(updated).sheets[added].path
    new_table=linked_part(regenerated,new_sheet,"pivotTable")
    new_cache=linked_part(regenerated,new_table,"pivotCacheDefinition")
    new_records=linked_part(regenerated,new_cache,"pivotCacheRecords")
    pt=parse(regenerated[new_table])
    pt.set("cacheId",table.get("cacheId"))
    pt.set("name",table.get("name"))
    parts[table_path]=pt
    definition=parse(regenerated[new_cache])
    definition.set(RID,cache.get(RID))
    parts[cache_path]=definition
    parts[record_path]=regenerated[new_records]
    _,first,_,last=range_boundaries(table.find(tag("location")).get("ref"))
    grid=root.find(tag("sheetData"))
    existing=rows_for(root)
    fresh=parse(regenerated[new_sheet]).find(tag("sheetData"))
    # Update only the previous pivot area. Preserve notes elsewhere on the sheet.
    for i,row in existing.items():
        if first<=i<=last:
            for cell in list(row.findall(tag("c"))):
                if valid_addr(cell.get("r"))[1] in (1,2): row.remove(cell)
    for row in fresh:
        i=int(row.get("r"))
        dest=row_node(root,existing,i)
        if i>last and any(valid_addr(cell.get("r"))[1] in (1,2) for cell in dest.findall(tag("c"))):
            raise ValueError("Rozszerzona tabela naruszyłaby wpisane dane.")
        for cell in reversed(list(row.findall(tag("c")))): dest.insert(0,deepcopy(cell))
    return packed(parts)

def scale(book,sheet,bounds,kind):
    if kind not in ("colorScale","dataBar"):raise ValueError("Nieznany rodzaj formatowania.")
    parts,root=sheet_parts(book,sheet)
    rule=xml.Element(tag("conditionalFormatting"),sqref=ref(bounds))
    priority=max((int(n.get("priority",0)) for n in root.iter(tag("cfRule"))),default=0)+1
    container=sub(sub(rule,"cfRule",type=kind,priority=priority),kind)
    sub(container,"cfvo",type="min")
    if kind=="colorScale":sub(container,"cfvo",type="percentile",val="50")
    sub(container,"cfvo",type="max")
    for color in (["FFEA766E","FFFFECA3","FF59BB98"] if kind=="colorScale" else ["FF3B80CB"]):
        sub(container,"color",rgb=color)
    insert_ordered(root,rule,LATE)
    return packed(parts)

def transform(rows,options):
    """Refresh by header name, independently of column order."""
    if not rows or not rows[0]:raise ValueError("Brak nagłówków.")
    headers=[str(v or "").strip() for v in rows[0]]
    if not all(headers) or len(set(headers))!=len(headers):
        raise ValueError("Pierwszy wiersz musi zawierać różne niepuste nazwy kolumn.")
    cols=options["columns"]
    if not cols or not set(cols)<=set(headers):raise ValueError("Zmieniono nagłówki. Sprawdź wybrane kolumny.")
    order=[headers.index(name) for name in cols]
    if len(order)*len(rows)>50000:raise ValueError("Maksymalnie 50 000 komórek po przekształceniu.")
    out,seen=[cols],set()
    needle=options.get("match","").casefold()
    for row in rows[1:]:
        def cell(i):
            val=row[i] if i<len(row) else None
            if options.get("trim") and isinstance(val,str):return val.strip()
            return val
        values=[cell(i) for i in order]
        if all(v in ("",None) for v in values):continue
        if needle and not any(needle in str(v).casefold() for v in values if v is not None):continue
        if options.get("distinct") and tuple(values) in seen:continue
        seen.add(tuple(values))
        out.append(values)
    return out
