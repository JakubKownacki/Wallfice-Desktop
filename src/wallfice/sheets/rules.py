"""Data validation and conditional fills, preserved as native workbook parts."""
from decimal import Decimal
import re
from openpyxl.utils.cell import range_boundaries,coordinate_to_tuple
from lxml import etree
from .book import tag
from . import advanced as x
from .cell_layout import overlap
OPS={'greaterThan':lambda a,b:a>b,'lessThan':lambda a,b:a<b,'equal':lambda a,b:a==b,'notEqual':lambda a,b:a!=b,'greaterThanOrEqual':lambda a,b:a>=b,'lessThanOrEqual':lambda a,b:a<=b}

def decimal(v):
    try:
        n=Decimal(str(v).replace(',','.'))
        if n.is_finite() and abs(n.adjusted())<=308:return n
    except ArithmeticError:pass
    raise ValueError('Wpisz poprawną liczbę.')

def ranges(node):
    for ref in node.get('sqref','').split():
        try:
            a,b,c,d=range_boundaries(ref)
            yield b or 1,a or 1,d or 1048576,c or 16384
        except ValueError:continue

def load(sheet,root):
    sheet.limits=[];sheet.more_colors=[]
    for node in root.iter(tag('dataValidation')):
        t=node.get('type');a=node.findtext(tag('formula1'),'');b=node.findtext(tag('formula2'),'')
        if node.get('errorStyle','stop')!='stop' or node.get('showErrorMessage','0') not in ('1','true'):continue
        if t=='list' and a.startswith('"') and a.endswith('"'):arg=a[1:-1].split(',')
        elif t in ('whole','decimal') and node.get('operator','between')=='between':
            try:arg=[decimal(a),decimal(b)]
            except ValueError:continue
        else:continue
        for rect in ranges(node):sheet.limits.append((rect,t,arg,node.get('allowBlank') in ('true','1')))
    for group in root.findall(tag('conditionalFormatting')):
        for rule in group.findall(tag('cfRule')):
            op=rule.get('operator')
            if op not in OPS or op=='greaterThan' or rule.get('type')!='cellIs':continue
            try:n=decimal(rule.findtext(tag('formula')))
            except ValueError:continue
            for rect in ranges(group):sheet.more_colors.append((rect,op,n))

def rule(sheet,addr):
    if not sheet.limits:return
    r,c=coordinate_to_tuple(addr)
    for (a,b,y,z),t,arg,blank in sheet.limits:
        if a<=r<=y and b<=c<=z:return t,arg,blank

def enforce(sheet,addr,v):
    choice=rule(sheet,addr)
    if not choice:return
    t,arg,blank=choice
    if v[0]=='blank' and blank:return
    if t=='list':
        if str(v[1]).casefold() in (x.casefold() for x in arg) and v[0] in ('text','number'):return
        raise ValueError(f'{addr} · wybierz wartość z listy '+', '.join(arg))
    if v[0]=='number':
        n=decimal(v[1])
        if arg[0]<=n<=arg[1] and (t!='whole' or n==n.to_integral_value()):return
    raise ValueError(f'{addr} · wymagana liczba '+('całkowita ' if t=='whole' else '')+f'od {arg[0]} do {arg[1]}.')

def set_validation(book,name,bounds,kind,arg='',allow=True):
    parts,root=x.sheet_parts(book,name);group=root.find(tag('dataValidations'))
    if group is None:
        group=etree.Element(tag('dataValidations'))
        x.insert_ordered(root,group,x.LATE-{'dataValidations'})
    for node in list(group):
        areas=list(ranges(node))
        if areas==[bounds]:group.remove(node)
        elif any(overlap(bounds,area) for area in areas):raise ValueError('Inna reguła obejmuje część zaznaczenia. Wybierz jej cały zakres.')
    if kind:
        if kind not in ('list','whole','decimal'):raise ValueError('Nieznana reguła.')
        node=x.sub(group,'dataValidation',type=kind,sqref=x.ref(bounds),allowBlank=int(allow),showErrorMessage=1,errorStyle='stop',errorTitle='Sprawdź wartość',error='Nieprawidłowa wartość w komórce.')
        values=[p.strip() for p in arg.split(';')]
        if kind=='list':
            if any(not v or re.search(r'[,"\r\n]',v) or v[0] in '=+-@' for v in values) or len(arg)>253:raise ValueError('Wpisz krótkie wartości rozdzielone średnikiem, do 253 znaków.')
            x.sub(node,'formula1').text='"'+','.join(dict.fromkeys(values))+'"'
        else:
            if len(values)!=2:raise ValueError('Wprowadź minimum i maksimum, np. 0;100.')
            a,b=map(decimal,values)
            if a>b or (kind=='whole' and (a!=int(a) or b!=int(b))):raise ValueError('Sprawdź granice zakresu.')
            x.sub(node,'formula1').text=str(a);x.sub(node,'formula2').text=str(b)
    if len(group):group.set('count',str(len(group)))
    else:root.remove(group)
    return x.packed(parts)

