"""Worksheet names, visibility and references in native workbook parts."""
import re
from openpyxl.formula import Tokenizer
from openpyxl.formula.tokenizer import TokenizerError
from openpyxl.utils.cell import quote_sheetname
from . import advanced as x
from .book import parse,tag

def update_ref(ref,old,new):
    if '!' not in ref:return ref
    sheet,area=ref.rsplit('!',1)
    original=sheet.strip("'").replace("''","'")
    if '[' in original:return ref
    if original.casefold()==old.casefold():return quote_sheetname(new)+'!'+area
    if ':' in original:
        ends=original.split(':')
        if any(s.casefold()==old.casefold() for s in ends):
            return quote_sheetname(':'.join(new if s.casefold()==old.casefold() else s for s in ends))+'!'+area
    return ref

def update_formula(value,old,new):
    if not value or '!' not in value:return value
    starts=value.startswith('=')
    try:tokens=Tokenizer(value if starts else '='+value).items
    except TokenizerError:
        if old.casefold() in value.casefold():
            raise ValueError('Formuła zawiera odwołanie, którego nie można bezpiecznie przemianować.')
        return value
    changed=False
    out=[]
    for token in tokens:
        v=token.value
        if token.type=='OPERAND' and token.subtype=='RANGE':
            v=update_ref(v,old,new)
            changed|=v!=token.value
        out.append(v)
    return ('=' if starts else '')+''.join(out) if changed else value

def operation(book,name,action,value=None):
    if book.protected:raise ValueError('Struktura skoroszytu jest chroniona.')
    parts=x.parts_of(x.baked(book))
    wb=parse(parts['xl/workbook.xml'])
    sheets=wb.find(tag('sheets'))
    sheet=next(s for s in sheets if s.get('name')==name)
    if action=='rename':
        value=value.strip()
        if not value or len(value)>31 or re.search(r'[\\/:?*\[\]\x00-\x1f]',value) or value[0]=="'" or value[-1]=="'":
            raise ValueError('Podaj nazwę od 1 do 31 znaków bez znaków specjalnych.')
        if any(s is not sheet and s.get('name').casefold()==value.casefold() for s in sheets):
            raise ValueError('Ta nazwa jest już używana.')
        sheet.set('name',value)
        parts['xl/workbook.xml']=wb
        formula_tags={tag(k) for k in ('f','formula','formula1','formula2','definedName','calculatedColumnFormula','totalsRowFormula')}
        formula_tags.add('{http://schemas.openxmlformats.org/drawingml/2006/chart}f')
        for path,raw in list(parts.items()):
            if path!='xl/workbook.xml' and not (path.startswith(('xl/worksheets/','xl/charts/','xl/tables/','xl/pivotCache/')) and path.endswith('.xml') and '/_rels/' not in path):continue
            root=wb if path=='xl/workbook.xml' else parse(raw)
            changed=False
            for node in root.iter():
                if node.tag in formula_tags and node.text:
                    updated=update_formula(node.text,name,value)
                    if updated!=node.text:node.text=updated;changed=True
                elif node.tag==tag('hyperlink') and node.get('location'):
                    loc=node.get('location');updated=update_ref(loc,name,value)
                    if updated!=loc:node.set('location',updated);changed=True
                elif node.tag==tag('worksheetSource') and node.get('sheet','').casefold()==name.casefold():
                    node.set('sheet',value);changed=True
            if changed:parts[path]=root
    elif action=='hide':
        if sum(t.visible for t in book.sheets.values())<=1:raise ValueError('Skoroszyt musi mieć co najmniej jeden widoczny arkusz.')
        sheet.set('state','hidden')
        from .sheet_view import workbook_view,save_book
        view=workbook_view(wb)
        if sheets.index(sheet)==int(view.get('activeTab','0') if view is not None else 0):
            save_book(wb,next(i for i,s in enumerate(sheets) if s.get('state','visible')=='visible'))
    elif action=='show':
        if sheet.get('state')=='veryHidden':raise ValueError('Ten arkusz ma ustawienie veryHidden.')
        sheet.set('state','visible')
    else:raise ValueError('Nieznane polecenie arkusza.')
    parts['xl/workbook.xml']=wb
    return x.packed(parts)
