"""Insert an Excel table with column headers, filters and a built-in table style."""
from lxml import etree as xml
from openpyxl.utils.cell import range_boundaries
from . import advanced as x
from .book import tag,parse,NS
from .grid_actions import coord
from .cell_layout import overlap

def insert(book,name,bounds):
    r,c,rr,cc=bounds
    if rr<=r:raise ValueError('Zaznacz nagłówki i przynajmniej jeden wiersz danych.')
    if any(overlap(bounds,(top,left,bottom,right)) for left,top,right,bottom in book.sheets[name].merges):
        raise ValueError('Rozdziel scalone komórki przed utworzeniem tabeli.')
    headers=[]
    for j in range(c,cc+1):
        kind,v=book.raw(name,coord(r,j))
        if kind!='text' or not v.strip() or len(v)>255 or v.casefold() in {h.casefold() for h in headers}:
            raise ValueError('Każda kolumna musi mieć inny nagłówek tekstowy od 1 do 255 znaków.')
        headers.append(v)
    parts,root=x.sheet_parts(book,name)
    sheetpath=next(k for k,v in parts.items() if v is root)
    from .drawing import links
    rels=links(parts,sheetpath)
    tables=root.find(tag('tableParts'))
    if tables is not None:
        for obj in tables:
            old=parse(parts[rels[obj.get(x.RID)]])
            l,t,rt,b=range_boundaries(old.get('ref'))
            if overlap(bounds,(t,l,b,rt)):raise ValueError('W zaznaczeniu jest już tabela.')
    existing=[parse(v) for k,v in parts.items() if k.startswith('xl/tables/') and k.endswith('.xml') and '/_rels/' not in k]
    ident=max([0]+[int(t.get('id')) for t in existing])+1
    used={t.get('displayName','').casefold() for t in existing}
    used.update(n.get('name','').casefold() for n in parse(parts['xl/workbook.xml']).iter(tag('definedName')))
    tabname='Tabela'+str(ident)
    while tabname.casefold() in used:ident+=1;tabname='Tabela'+str(ident)
    ref=x.ref(bounds)
    table=xml.Element(tag('table'),nsmap={None:NS},id=str(ident),name=tabname,displayName=tabname,ref=ref)
    x.sub(table,'autoFilter',ref=ref)
    cols=x.sub(table,'tableColumns',count=len(headers))
    for n,h in enumerate(headers,1):x.sub(cols,'tableColumn',id=n,name=h)
    x.sub(table,'tableStyleInfo',name='TableStyleMedium4',showRowStripes='1',showColumnStripes='0',showFirstColumn='0',showLastColumn='0')
    path=x.slot(parts,'tables','table')
    parts[path]=table
    if tables is None:
        tables=xml.Element(tag('tableParts'));x.insert_ordered(root,tables,{'extLst'})
    x.sub(tables,'tablePart').set(x.RID,x.relationship(parts,sheetpath,path,'table'))
    tables.set('count',str(len(tables)))
    x.override(parts,path,'application/vnd.openxmlformats-officedocument.spreadsheetml.table+xml')
    return x.packed(parts)
