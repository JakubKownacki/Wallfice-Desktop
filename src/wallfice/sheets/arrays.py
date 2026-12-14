"""Locally calculated dynamic arrays. A blocked range never overwrites cells."""
import re
from openpyxl.utils import get_column_letter,range_boundaries
from .formula import Area, CalcError, Unsupported, numeric

FUNCTIONS={"SEQUENCE","UNIQUE","SORT","FILTER"}
START=re.compile(r"^=\s*(?:_xlfn\.)?(?:_xlws\.)?(?:SEQUENCE|UNIQUE|SORT|FILTER)\(",re.I)


def calculate(calc,sheet,op,args):
    def get(i,default):
        return calc.evaluate(sheet,args[i]) if len(args)>i else default
    if not args:raise CalcError('#VALUE!')
    if op=='SEQUENCE' and len(args)<=4:
        rows,cols=int(numeric(get(0,1))),int(numeric(get(1,1)))
        start,step=numeric(get(2,1)),numeric(get(3,1))
        if min(rows,cols)<1 or rows*cols>50000:raise CalcError('#NUM!')
        return Area(tuple(start+i*step for i in range(rows*cols)),cols)
    area=get(0,None)
    if not isinstance(area,Area):raise CalcError('#VALUE!')
    n=area.cols
    rows=[area.cells[i:i+n] for i in range(0,len(area.cells),n)]
    def key(v):
        if v is None:return (3,0)
        if isinstance(v,str):return (1,v.casefold())
        if isinstance(v,bool):return (2,v)
        return (0,v)
    if op=='UNIQUE' and len(args)<=3:
        if get(1,False):raise Unsupported('#VALUE!')
        unique={}
        repeat=set()
        for row in rows:
            k=tuple(map(key,row))
            if k in unique:repeat.add(k)
            unique.setdefault(k,row)
        once=get(2,False)
        rows=[v for k,v in unique.items() if not once or k not in repeat]
    elif op=='SORT' and len(args)<=4:
        idx,order=int(numeric(get(1,1))),int(numeric(get(2,1)))
        if not 1<=idx<=n or order not in (1,-1):raise CalcError('#VALUE!')
        if get(3,False):raise Unsupported('#VALUE!')
        rows.sort(key=lambda row:key(row[idx-1]),reverse=order<0)
    elif op=='FILTER' and 2<=len(args)<=3:
        mask=get(1,None)
        if not isinstance(mask,Area) or mask.cols!=1 or len(mask.cells)!=len(rows):raise CalcError('#VALUE!')
        rows=[row for row,yes in zip(rows,mask.cells) if numeric(yes)]
        if not rows and len(args)==3:return Area((get(2,None),),1)
    else:raise Unsupported('#VALUE!')
    if not rows:raise CalcError('#CALC!')
    return Area(tuple(v for row in rows for v in row),n)


def prepare(calc):
    calc.prepared=True
    for name,tab in calc.book.sheets.items():
        for addr in sorted(tab.base.keys()|tab.changes.keys()):
            typ,f=calc.book.raw(name,addr)
            if typ=='formula' and START.match(f) and calc.book.editable(name,addr):
                try:calc.value(name,addr)
                except CalcError:pass


def spill(calc,sheet,addr,value):
    from .book import BLANK
    c,r,*_=range_boundaries(addr)
    tab=calc.book.sheets[sheet]
    staged={}
    if len(value.cells)>50000 or len(calc.spilled)+len(value.cells)>200000:raise CalcError('#LIMIT!')
    for i,cell in enumerate(value.cells):
        row,col=r+i//value.cols,c+i%value.cols
        if row>1048576 or col>16384:raise CalcError('#SPILL!')
        dst=f"{get_column_letter(col)}{row}"
        if i and (calc.book.raw(sheet,dst)!=BLANK or (sheet,dst) in calc.spilled
                  or not calc.book.editable(sheet,dst)):raise CalcError('#SPILL!')
        if any(a<=col<=b and y<=row<=z for a,y,b,z in tab.merges):raise CalcError('#SPILL!')
        if i:staged[sheet,dst]=cell if cell is not None else 0
    calc.spilled.update(staged)
    tab.last_row=max(tab.last_row,row)
    tab.last_col=max(tab.last_col,col)
    return value.cells[0] if value.cells[0] is not None else 0

