"""Insert a row or column in a plain workbook, including cross-sheet A1 references."""
import re
from openpyxl.formula.tokenizer import Tokenizer, TokenizerError
from openpyxl.utils import column_index_from_string, get_column_letter
from . import advanced
from .book import Book, parse, tag

CELL = re.compile(r'(\$?)([A-Za-z]{1,3})(\$?)([1-9][0-9]{0,6})')
COLUMN = re.compile(r'(\$?)([A-Za-z]{1,3})')
ROW = re.compile(r'(\$?)([1-9][0-9]{0,6})')


def shift(ref, axis, at):
    def moved(index,limit):
        index += index>=at
        if index>limit:
            raise ValueError('Wstawienie przekracza zakres arkusza.')
        return index
    result = []
    for end in ref.split(':'):
        m = CELL.fullmatch(end)
        if m:
            ca,col,ra,row = m.groups()
            col = get_column_letter(moved(column_index_from_string(col),16384)) if axis=='col' else col
            row = str(moved(int(row),1048576)) if axis=='row' else row
            result.append(ca+col+ra+row)
        elif ':' in ref and (m:=COLUMN.fullmatch(end)):
            result.append(m[1]+get_column_letter(moved(column_index_from_string(m[2]),16384)) if axis=='col' else end)
        elif ':' in ref and (m:=ROW.fullmatch(end)):
            result.append(m[1]+str(moved(int(m[2]),1048576)) if axis=='row' else end)
        else:
            raise ValueError('Ten skoroszyt używa złożonych odwołań. Wstaw element w Microsoft Excel.')
    return ':'.join(result)


def update_formula(text, owner, sheet, axis, at):
    try:
        tokens = Tokenizer('='+text).items
    except TokenizerError as exc:
        raise ValueError('Formuła zawiera złożone odwołanie. Wstaw element w Microsoft Excel.') from exc
    changed = False
    for t in tokens:
        if (t.type,t.subtype)!=('OPERAND','RANGE'):
            continue
        qualifier,sep,area = t.value.rpartition('!')
        target = qualifier.strip("'").replace("''","'") if sep else owner
        if ':' in target or '[' in target:
            raise ValueError('Skoroszyt używa odwołania 3D lub zewnętrznego.')
        if target.casefold()!=sheet.casefold():
            continue
        updated = qualifier+sep+shift(area,axis,at)
        changed |= updated!=t.value
        t.value = updated
    return ''.join(t.value for t in tokens) if changed else text


def insert(book, sheet, axis, at):
    if axis not in ('row','col') or not 1<=at<=(1048576 if axis=='row' else 16384):
        raise ValueError('Nieprawidłowa pozycja.')
    if book.protected or book.sheets[sheet].protected:
        raise ValueError('Skoroszyt lub arkusz jest chroniony.')
    data = advanced.baked(book)
    fresh = Book(data)
    parts = advanced.parts_of(data)
    wb = parse(parts['xl/workbook.xml'])
    names = wb.find(tag('definedNames'))
    if book.extended or book.macro or (names is not None and len(names)) or any(
        p.startswith(('xl/tables/','xl/comments','xl/threadedComments/','xl/metadata','xl/calcChain','xl/controls/')) for p in parts):
        raise ValueError('Ten plik zawiera powiązane obiekty lub nazwy. Wstaw wiersz lub kolumnę w Microsoft Excel.')
    for item in fresh.sheets.values():
        root = parse(parts[item.path])
        target = item.name==sheet
        changed = target
        if any(root.find(tag(k)) is not None for k in ('conditionalFormatting','dataValidations','extLst','tableParts')):
            raise ValueError('Wstawienie wymaga również zmiany powiązanych reguł arkusza. Użyj Microsoft Excel.')
        if target and any(root.find(tag(k)) is not None for k in ('autoFilter','hyperlinks','rowBreaks','colBreaks','protectedRanges','customSheetViews','scenarios','sortState','ignoredErrors','drawing','legacyDrawing','cellWatches')):
            raise ValueError('Arkusz zawiera dodatkowe zakresy. Wstaw element w Microsoft Excel.')
        for row in root.iterfind(tag('sheetData')+'/'+tag('row')):
            if target:
                if axis=='row' and int(row.get('r'))>=at:
                    index = int(row.get('r'))+1
                    if index>1048576:
                        raise ValueError('Brak wolnego wiersza na końcu arkusza.')
                    row.set('r',str(index))
                row.attrib.pop('spans',None)
            for cell in row.findall(tag('c')):
                if target:
                    cell.set('r',shift(cell.get('r'),axis,at))
                formula = cell.find(tag('f'))
                if formula is not None:
                    if formula.get('t','normal')!='normal':
                        raise ValueError('Formuła tablicowa lub współdzielona wymaga wstawienia w Microsoft Excel.')
                    text = formula.text or ''
                    updated = update_formula(text,item.name,sheet,axis,at)
                    if updated!=text:
                        if item.protected:
                            raise ValueError('Odwołanie należy do chronionego arkusza.')
                        formula.text = updated
                        changed = True
        if target:
            for tagname,attr in [('dimension','ref'),('mergeCell','ref'),('selection','activeCell'),('selection','sqref'),
                                 ('pane','topLeftCell'),('sheetView','topLeftCell')]:
                for node in root.iter(tag(tagname)):
                    if node.get(attr):
                        node.set(attr,' '.join(shift(ref,axis,at) for ref in node.get(attr).split()))
            for pane in root.iter(tag('pane')):
                key = 'xSplit' if axis=='col' else 'ySplit'
                if pane.get('state','').startswith('frozen') and at<=float(pane.get(key,'0')):
                    pane.set(key,str(int(float(pane.get(key)))+1))
            if axis=='col':
                for col in root.iter(tag('col')):
                    for attr in ('min','max'):
                        val = int(col.get(attr))
                        if val>=at:
                            if val==16384 and attr=='min':
                                raise ValueError('Brak wolnej kolumny na końcu arkusza.')
                            col.set(attr,str(min(val+1,16384)))
        if changed:
            parts[item.path] = root
    calc = wb.find(tag('calcPr'))
    if calc is not None:
        calc.set('fullCalcOnLoad','1')
        parts['xl/workbook.xml'] = wb
    return advanced.packed(parts)
