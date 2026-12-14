"""Read and update the native XLSX style records without rewriting charts or VBA."""
import colorsys
from copy import deepcopy
from lxml import etree as xml
from openpyxl.styles.colors import COLOR_INDEX
from openpyxl.utils import get_column_letter
from openpyxl.styles.numbers import BUILTIN_FORMATS
from .book import parse, tag, valid_addr
from . import advanced

THEME = ('lt1', 'dk1', 'lt2', 'dk2', 'accent1', 'accent2', 'accent3', 'accent4',
         'accent5', 'accent6', 'hlink', 'folHlink')


def theme_colors(package):
    if 'xl/theme/theme1.xml' not in package.namelist():
        return {}
    root = parse(package.read('xl/theme/theme1.xml'))
    scheme = root.find('.//{*}clrScheme')
    if scheme is None:
        return {}
    colors = {}
    for i, name in enumerate(THEME):
        item = scheme.find('{*}' + name)
        if item is not None and len(item):
            colors[i] = item[0].get('lastClr') or item[0].get('val', '')
    return colors


def rgb(node, theme):
    if node is None:
        return None
    value = node.get('rgb', '')
    if 'theme' in node.attrib:
        value = theme.get(int(node.get('theme')), '')
    if 'indexed' in node.attrib:
        index = int(node.get('indexed'))
        value = COLOR_INDEX[index] if 0 <= index < len(COLOR_INDEX) else ''
    value = value[-6:]
    if len(value) != 6 or any(c not in 'abcdefABCDEF0123456789' for c in value):
        return None
    tint = max(-1, min(1, float(node.get('tint', '0'))))
    if tint:
        h, light, sat = colorsys.rgb_to_hls(*(int(value[i:i+2],16)/255 for i in (0,2,4)))
        light = light*(1+tint) if tint < 0 else light*(1-tint)+tint
        value = ''.join(f'{round(v*255):02X}' for v in colorsys.hls_to_rgb(h,light,sat))
    return '#' + value.upper()


def visuals(styles, theme):
    def item(group, index):
        node = styles.find(tag(group))
        return node[index] if node is not None and 0 <= index < len(node) else xml.Element('missing')
    result = []
    for xf in styles.findall(tag('cellXfs') + '/' + tag('xf')):
        font = item('fonts', int(xf.get('fontId', '0')))
        fill = item('fills', int(xf.get('fillId', '0'))).find(tag('patternFill'))
        align = xf.find(tag('alignment'))
        def val(key, default=None):
            n = font.find(tag(key))
            return default if n is None else n.get('val', '1')
        border = item('borders', int(xf.get('borderId','0')))
        edges = {}
        for edge in ('left','right','top','bottom'):
            side = border.find(tag(edge))
            if side is not None and side.get('style'):
                edges[edge] = (side.get('style'), rgb(side.find(tag('color')),theme) or '#303B35')
        result.append(dict(family=val('name'), size=float(val('sz',11)),
                           bold=val('b','0') not in ('0','false'), italic=val('i','0') not in ('0','false'),
                           strike=val('strike','0') not in ('0','false'), wrap=align is not None and align.get('wrapText') in ('1','true'),
                           vertical=align.get('vertical') if align is not None else None, underline=val('u','none') not in ('none','0','false'), ink=rgb(font.find(tag('color')),theme),
                           fill=rgb(fill.find(tag('fgColor')),theme) if fill is not None and fill.get('patternType')=='solid' else None,
                           align=align.get('horizontal') if align is not None else None, edges=edges))
    return result


class StyleIndex:
    def __init__(self, styles):
        self.styles = styles
        self.indices = {}

    def add(self, group, node):
        collection = self.styles.find(tag(group))
        # Compare expanded element names and attributes independently of namespace prefixes.
        def key(n):
            return n.tag, tuple(sorted(n.attrib.items())), n.text or '', tuple(key(c) for c in n)
        if group not in self.indices:
            self.indices[group] = {key(v): i for i,v in enumerate(collection)}
        entries = self.indices[group]
        token = key(node)
        if token not in entries:
            entries[token] = len(collection)
            collection.append(node)
            collection.set('count', str(len(collection)))
        return str(entries[token])

    def change(self, previous, prop, value):
        xf = deepcopy(self.styles.find(tag('cellXfs'))[previous])
        if prop == 'number':
            fmt = next((k for k,v in BUILTIN_FORMATS.items() if v == value), None)
            if fmt is None:
                nums = self.styles.find(tag('numFmts'))
                if nums is None:
                    nums = xml.Element(tag('numFmts'))
                    self.styles.insert(0,nums)
                fmt = next((n.get('numFmtId') for n in nums if n.get('formatCode')==value),None)
                if fmt is None:
                    fmt = max([163]+[int(n.get('numFmtId')) for n in nums])+1
                    advanced.sub(nums,'numFmt',numFmtId=fmt,formatCode=value)
                    nums.set('count',str(len(nums)))
            xf.set('numFmtId',str(fmt))
            xf.set('applyNumberFormat','1')
        elif prop in ('align','vertical','wrap'):
            align = xf.find(tag('alignment'))
            if align is None:
                align = xml.Element(tag('alignment'))
                advanced.insert_ordered(xf,align,{'protection','extLst'})
            align.set({'align':'horizontal','vertical':'vertical','wrap':'wrapText'}[prop],('1' if value else '0') if prop=='wrap' else value)
            xf.set('applyAlignment','1')
        elif prop == 'fill':
            fill = xml.Element(tag('fill'))
            pattern = advanced.sub(fill,'patternFill',patternType='solid' if value else 'none')
            if value:
                advanced.sub(pattern,'fgColor',rgb='FF'+value.lstrip('#').upper())
                advanced.sub(pattern,'bgColor',indexed=64)
            xf.set('fillId',self.add('fills',fill))
            xf.set('applyFill','1')
        elif prop in ('edges','border'):
            border = deepcopy(self.styles.find(tag('borders'))[int(xf.get('borderId','0'))])
            sides,line,ink=value if prop=='border' else (('left','right','top','bottom'),'thin' if value else None,'#45564D')
            for edge in sides:
                side = border.find(tag(edge))
                if side is None:
                    side = xml.Element(tag(edge))
                    later = ['left','right','top','bottom','diagonal','vertical','horizontal','extLst']
                    advanced.insert_ordered(border,side,set(later[later.index(edge)+1:]))
                side.clear()
                if line:
                    side.set('style',line)
                    advanced.sub(side,'color',rgb='FF'+ink.lstrip('#').upper())
            xf.set('borderId',self.add('borders',border))
            xf.set('applyBorder','1')
        else:
            field = {'family':'name','size':'sz','bold':'b','italic':'i','underline':'u','strike':'strike','ink':'color'}[prop]
            font = deepcopy(self.styles.find(tag('fonts'))[int(xf.get('fontId','0'))])
            node = font.find(tag(field))
            if node is not None:
                font.remove(node)
            if prop == 'family' and font.find(tag('scheme')) is not None:
                font.remove(font.find(tag('scheme')))
            if prop == 'ink' and value:
                advanced.sub(font,field,rgb='FF'+value.lstrip('#').upper())
            elif prop != 'ink' and value:
                attr = 'single' if prop=='underline' else '1' if value is True else str(value)
                advanced.sub(font,field,val=attr)
            xf.set('fontId',self.add('fonts',font))
            xf.set('applyFont','1')
        return self.add('cellXfs',xf)


def format_range(book, sheet, bounds, prop, value):
    r,c,rr,cc = bounds
    if not (1<=r<=rr<=1048576 and 1<=c<=cc<=16384 and (rr-r+1)*(cc-c+1)<=50000):
        raise ValueError('Zaznacz zakres do 50 000 komórek.')
    parts,root = advanced.sheet_parts(book,sheet)
    if 'xl/styles.xml' not in parts:
        from .book import blank_bytes
        parts['xl/styles.xml'] = advanced.parts_of(blank_bytes())['xl/styles.xml']
        advanced.relationship(parts,'xl/workbook.xml','xl/styles.xml','styles')
        advanced.override(parts,'xl/styles.xml','application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml')
    style = parse(parts['xl/styles.xml'])
    parts['xl/styles.xml'] = style
    index = StyleIndex(style)
    converted = {}
    def transformed(addr,old):
        if prop=='clear_format':
            return 0
        setting=value
        if prop=='border':
            mode,line,ink=value
            i,j=valid_addr(addr)
            outer={'top':i==r,'bottom':i==rr,'left':j==c,'right':j==cc}
            sides=tuple(k for k,edge in outer.items() if mode in ('all','none') or mode==k or
                        (mode=='outside' and edge) or (mode=='inside' and not edge))
            if not sides:
                return old
            setting=(sides,None if mode=='none' else line,ink)
        key=(old,setting)
        if key not in converted:
            converted[key]=index.change(old,prop,setting)
        return converted[key]
    positions = ((i,range(c,cc+1)) for i in range(r,rr+1))
    write_indices(book,sheet,root,positions,transformed)
    return advanced.packed(parts)


def write_indices(book,sheet,root,positions,style_at):
    rows = advanced.rows_for(root)
    grid = root.find(tag('sheetData'))
    for i,columns in positions:
        row = rows.get(i)
        if row is None:
            row = advanced.sub(grid,'row',r=i)
            rows[i] = row
        cells = {v.get('r'):v for v in row.findall(tag('c'))}
        added = False
        for j in columns:
            addr = get_column_letter(j)+str(i)
            if not book.editable(sheet,addr):
                raise ValueError('Zaznaczenie obejmuje komórki chronione lub scalone.')
            cell = cells.get(addr)
            if cell is None:
                cell = advanced.sub(row,'c',r=addr)
                added = True
            cell.set('s',str(style_at(addr,int(cell.get('s','0')))))
        if added:
            for n,cell in enumerate(sorted(row.findall(tag('c')),key=lambda v:valid_addr(v.get('r'))[1])):
                row.insert(n,cell)
    for n,(_,row) in enumerate(sorted(rows.items())):
        grid.insert(n,row)
    dim = root.find(tag('dimension'))
    if dim is not None:
        from openpyxl.utils.cell import range_boundaries
        lo,top,hi,bottom = range_boundaries(dim.get('ref'))
        for i,row in rows.items():
            first,last = row.find(tag('c')),row.find(tag('c')+'[last()]')
            if first is not None:
                lo,hi = min(lo,valid_addr(first.get('r'))[1]),max(hi,valid_addr(last.get('r'))[1])
                top,bottom = min(top,i),max(bottom,i)
        dim.set('ref', f'{get_column_letter(lo)}{top}:{get_column_letter(hi)}{bottom}')


def paste_with_styles(book,sheet,changes,styles):
    """Build the whole paste before committing it as a single undoable operation."""
    from collections import defaultdict
    from .book import Book
    temporary = Book(advanced.baked(book))
    temporary.set_cells(changes)
    parts,root = advanced.sheet_parts(temporary,sheet)
    if any(isinstance(v,str) for v in styles.values()):
        if 'xl/styles.xml' not in parts:
            from .book import blank_bytes
            parts['xl/styles.xml']=advanced.parts_of(blank_bytes())['xl/styles.xml']
            advanced.relationship(parts,'xl/workbook.xml','xl/styles.xml','styles')
            advanced.override(parts,'xl/styles.xml','application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml')
        style=parse(parts['xl/styles.xml'])
        parts['xl/styles.xml']=style
        index=StyleIndex(style)
        formats={}
        styles=styles.copy()
        for addr,code in styles.items():
            if isinstance(code,str):
                key=book.sheets[sheet].styles.get(addr,0),code
                if key not in formats:formats[key]=index.change(key[0],'number',code)
                styles[addr]=formats[key]
    rows = defaultdict(list)
    for addr in styles:
        i,j = valid_addr(addr)
        rows[i].append(j)
    write_indices(temporary,sheet,root,rows.items(),lambda addr,old:styles[addr])
    return advanced.packed(parts)


def resize_section(book,sheet,axis,index,size):
    from copy import deepcopy
    parts,root = advanced.sheet_parts(book,sheet)
    if axis=='row':
        if not (1<=index<=1048576 and 0<size<=409):
            raise ValueError('Wysokość wiersza musi mieścić się w granicach arkusza.')
        row = advanced.row_node(root,advanced.rows_for(root),index)
        row.set('ht',str(size))
        row.set('customHeight','1')
    elif axis=='col':
        if not (1<=index<=16384 and 0<size<=255):
            raise ValueError('Szerokość kolumny musi mieścić się w granicach arkusza.')
        cols = root.find(tag('cols'))
        if cols is None:
            cols = xml.Element(tag('cols'))
            root.find(tag('sheetData')).addprevious(cols)
        group = next((v for v in cols if int(v.get('min'))<=index<=int(v.get('max'))),None)
        if group is None:
            group = advanced.sub(cols,'col',min=index,max=index)
        else:
            lo,hi = int(group.get('min')),int(group.get('max'))
            if lo<index:
                left = deepcopy(group)
                left.set('max',str(index-1))
                group.addprevious(left)
            if hi>index:
                right = deepcopy(group)
                right.set('min',str(index+1))
                group.addnext(right)
            group.set('min',str(index))
            group.set('max',str(index))
        group.set('width',str(size))
        group.set('customWidth','1')
        group.attrib.pop('bestFit',None)
        for i,col in enumerate(sorted(cols,key=lambda v:int(v.get('min')))):
            cols.insert(i,col)
    else:
        raise ValueError('Nieznany wymiar arkusza.')
    return advanced.packed(parts)
