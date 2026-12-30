"""Editable sparse cell model and lossless passthrough of untouched XLSX package parts."""

from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
import json
import os
from pathlib import Path
import posixpath
import re
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree as xml
from .formula import Calculator, CalcError, Unsupported

NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PACKAGE = 'http://schemas.openxmlformats.org/package/2006/relationships'
CONTENT = 'http://schemas.openxmlformats.org/package/2006/content-types'
BLANK = ('blank', None)
LIMIT = 64 * 1024 * 1024


def tag(name):
    return '{' + NS + '}' + name


def parse(data):
    return xml.fromstring(data, parser=xml.XMLParser(resolve_entities=False, no_network=True))


def serialize(node):
    return xml.tostring(node, encoding='utf-8', xml_declaration=True, standalone=True)


def valid_addr(addr):
    if not isinstance(addr,str) or not re.fullmatch('[A-Z]{1,3}[1-9][0-9]{0,6}', addr):
        raise ValueError('Podaj adres komórki, np. C5.')
    if addr[1].isdigit():
        r,c=int(addr[1:]),ord(addr[0])-64
    else:
        from openpyxl.utils.cell import coordinate_to_tuple
        r,c=coordinate_to_tuple(addr)
    if r > 1048576 or c > 16384:
        raise ValueError('Adres poza zakresem XLSX.')
    return (r, c)


def number(raw):
    f = Decimal(raw)
    if not f.is_finite() or abs(f.adjusted()) > 308:
        raise ValueError('Liczba poza zakresem XLSX.')
    return int(f) if f == f.to_integral_value() else float(f)


DATE_INPUT=re.compile(r'(?:(\d{1,2})\.(\d{1,2})\.(\d{4})|(\d{4})-(\d{2})-(\d{2}))')


def entry(book,sheet,addr,text,styles):
    """Infer a native format only for direct entry into unformatted cells."""
    from openpyxl.styles.numbers import is_date_format
    from openpyxl.utils.datetime import to_excel
    text='' if text is None else str(text)
    fmt=book.formats.get(book.sheets[sheet].styles.get(addr,0),'General')
    if fmt=='@' and text and not text.startswith("'"):
        return user_value("'"+text)
    auto=fmt in ('','General')
    src=text.strip()
    m=DATE_INPUT.fullmatch(src)
    if m and (auto or is_date_format(fmt)):
        y,mo,d=(m[3],m[2],m[1]) if m[1] else (m[4],m[5],m[6])
        try:day=date(int(y),int(mo),int(d))
        except ValueError as exc:raise ValueError("Niepoprawna data. Podaj dzień, miesiąc i rok, np. 13.12.2026.") from exc
        if day<=book.epoch.date():return user_value("'"+text)
        if auto:styles[addr]="yyyy-mm-dd"
        return 'number',to_excel(day,epoch=book.epoch)
    raw=user_value(text)
    if auto and raw[0]=='number':
        if src.endswith('%'):
            dec=re.search(r'[.,](\d+)\s*%$',src)
            styles[addr]='0'+('.'+'0'*min(12,len(dec[1])) if dec else '')+'%'
        elif m:=re.search(r'(zł|PLN|EUR|€|USD|\$)$',src,re.I):
            code='zł' if m[1].lower()=='zł' else m[1].upper()
            styles[addr]=f'#,##0.00 "{code}"'
    return raw


def user_value(text):
    if text is None or text == '':
        return BLANK
    text = str(text)
    if len(text) > 32767 or re.search('[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f]', text):
        raise ValueError('Komórka zawiera zbyt długi tekst lub znak sterujący.')
    if text.startswith("'"):
        return ('text', text[1:])
    if text.upper() in ('TRUE', 'FALSE', 'PRAWDA', 'FAŁSZ'):
        return ('bool', text.upper() in ('TRUE', 'PRAWDA'))
    if text.startswith('='):
        from .locale_pl import translate
        formula = translate(text)
        if len(formula) > 8192:
            raise ValueError('Formuła przekracza 8192 znaki.')
        return ('formula', formula)
    # Typing a number in the Polish UI. Literal strings and identifiers keep their original form.
    src=text.strip()
    m=re.fullmatch(r'([+-]?(?:[1-9]\d{0,2}(?:[ \u00a0\u202f]\d{3})+|0|[1-9]\d*)(?:[.,]\d+)?)(?:\s*(%|zł|PLN|EUR|€|USD|\$))?',src,re.I)
    if m:
        normalized=re.sub(r'\s','',m[1]).replace(',','.')
        return ('number',number(Decimal(normalized)/100 if m[2]=='%' else normalized))
    if re.fullmatch('[-+]?(?:0|[1-9]\\d*)(?:[.,]\\d+)?', text.strip()):
        return ('number', number(text.strip().replace(',', '.')))
    return ('text', text)


def blank_bytes():
    from openpyxl import Workbook
    buf = BytesIO()
    book = Workbook()
    book.active.title = 'Arkusz 1'
    book.save(buf)
    return buf.getvalue()


class GridSheet:
    def __init__(self, name, path, visible=True):
        self.name, self.path, self.visible = (name, path, visible)
        self.base = {}
        self.changes = {}
        self.cache = {}
        self.styles = {}
        self.hidden_cols = []
        self.hidden_rows = []
        self.filter_range = None
        self.thresholds = []
        self.limits = []
        self.more_colors = []
        self.has_chart = False
        self.widths = {}
        self.heights = {}
        self.active_cell = "A1"
        self.frozen=(0,0)
        self.tables=[]
        self.landscape=False
        self.paper="9"
        self.margins=(.5,.5,.75,.75)
        self.gridlines = True
        self.drawings = []
        self.merges = []
        self.locked = []
        self.protected = False
        self.last_row = self.last_col = 1


class Book:
    def __init__(self, data, *, pending_state=False):
        from openpyxl.utils.datetime import CALENDAR_WINDOWS_1900
        if len(data) > LIMIT:
            raise ValueError('Limit edytora wynosi 64 MB na plik XLSX.')
        self.data = data
        self.sheets = {}
        self.new_sheets = []
        self.formats = {}
        self.appearances = []
        self.style_token = None
        self.undo_stack = []
        self.redo_stack = []
        self.protected = False
        self.extended = False
        self.epoch = CALENDAR_WINDOWS_1900
        self._load()
        self.calc = Calculator(self)
        if not pending_state:
            self.sync_estimate()

    def _load(self):
        from openpyxl.formula.translate import Translator
        from openpyxl.styles.numbers import BUILTIN_FORMATS
        from openpyxl.utils.cell import range_boundaries
        from openpyxl.utils.datetime import CALENDAR_MAC_1904
        with ZipFile(BytesIO(self.data)) as z:
            if sum((x.file_size for x in z.infolist())) > 200 * 1024 * 1024:
                raise ValueError('Skoroszyt przekracza 200 MB po rozpakowaniu.')
            names = set(z.namelist())
            if len(names)!=len(z.infolist()) or len(names)>20000:
                raise ValueError("Skoroszyt ma powtórzone części lub zbyt wiele plików.")
            if any(name.startswith(('/', '\\')) or '..' in name.replace('\\','/').split('/') for name in names):
                raise ValueError("Niepoprawna ścieżka w skoroszycie.")
            if any(x.startswith('_xmlsignatures/') for x in names):
                raise ValueError('Wybierz niepodpisaną kopię skoroszytu.')
            self.macro = ('macroEnabled.main+xml' in z.read('[Content_Types].xml').decode('utf-8')
                          or any(x.endswith('vbaProject.bin') for x in names))
            self.extended = any((x.startswith(('xl/drawings/', 'xl/pivotTables/', 'xl/externalLinks/', 'xl/charts/')) for x in names))
            wb = parse(z.read('xl/workbook.xml'))
            self.defined_ranges={}
            for n in wb.findall(tag('definedNames')+'/'+tag('definedName')):
                key=(n.get('name') or '').casefold()
                self.defined_ranges[n.get('localSheetId'),key]=(n.text or '').strip()
            self.table_refs={}
            from . import sheet_view
            view=sheet_view.workbook_view(wb)
            ordinal=int(view.get('activeTab','0')) if view is not None else 0
            names_in_order=wb.findall(tag('sheets')+'/'+tag('sheet'))
            self.active_sheet=names_in_order[ordinal].get('name') if 0<=ordinal<len(names_in_order) else None
            protection = wb.find(tag('workbookProtection'))
            self.protected = protection is not None and protection.get('lockStructure') in ('1', 'true')
            props = wb.find(tag('workbookPr'))
            if props is not None and props.get('date1904') in ('true', '1'):
                self.epoch = CALENDAR_MAC_1904
            relations = parse(z.read('xl/_rels/workbook.xml.rels'))
            targets = {r.get('Id'): r for r in relations}
            strings = []
            if 'xl/sharedStrings.xml' in names:
                for si in parse(z.read('xl/sharedStrings.xml')).findall(tag('si')):
                    strings.append(self.richtext(si))
            if 'xl/styles.xml' in names:
                from hashlib import sha256
                style_data = z.read('xl/styles.xml')
                self.style_token = sha256(style_data).digest()
                styles = parse(style_data)
                from .appearance import visuals, theme_colors
                self.appearances = visuals(styles, theme_colors(z))
                fm = dict(BUILTIN_FORMATS)
                for f in styles.findall(tag('numFmts') + '/' + tag('numFmt')):
                    fm[int(f.get('numFmtId'))] = f.get('formatCode', '')
                self.formats = {i: fm.get(int(f.get('numFmtId', '0')), '') for i, f in enumerate(styles.findall(tag('cellXfs') + '/' + tag('xf')))}
            count = 0
            for item in wb.findall(tag('sheets') + '/' + tag('sheet')):
                rel = targets[item.get('{' + REL + '}id')]
                if not rel.get('Type', '').endswith('/worksheet'):
                    self.extended = True
                    continue
                target = rel.get('Target')
                path = posixpath.normpath(target[1:] if target.startswith('/') else posixpath.join('xl', target))
                sheet = GridSheet(item.get('name'), path, item.get('state', 'visible') == 'visible')
                self.sheets[sheet.name] = sheet
                root = parse(z.read(path))
                sheet_view.read(root,sheet)
                af=root.find(tag('autoFilter'))
                if af is not None and af.get('ref') and af.find(tag('filterColumn')) is not None:
                    sheet.filter_range=range_boundaries(af.get('ref'))
                setup=root.find(tag('pageSetup'))
                if setup is not None:
                    sheet.landscape=setup.get('orientation')=='landscape'
                    sheet.paper=setup.get('paperSize','9')
                margins=root.find(tag('pageMargins'))
                if margins is not None:
                    sheet.margins=tuple(max(0,float(margins.get(side,default))) for side,default in zip(('left','right','top','bottom'),sheet.margins))
                if root.find(tag('drawing')) is not None:
                    from . import drawing
                    sheet.drawings=drawing.read(z,names,path,root)
                sheet.hidden_rows = [int(n.get('r')) for n in root.iterfind(tag('sheetData')+'/'+tag('row')) if n.get('hidden') in ('1','true')]
                sheet.heights = {int(n.get('r')):float(n.get('ht')) for n in
                                 root.iterfind(tag('sheetData')+'/'+tag('row')) if n.get('ht')}
                sheet.has_chart = root.find(tag('drawing')) is not None
                from . import rules
                rules.load(sheet,root)
                for cf in root.findall(tag('conditionalFormatting')):
                    for rule in cf.findall(tag('cfRule')):
                        if rule.get('type')=='cellIs' and rule.get('operator')=='greaterThan':
                            try:
                                threshold = Decimal(rule.findtext(tag('formula')))
                                if threshold.is_finite():
                                    sheet.thresholds.extend((range_boundaries(area),threshold) for area in cf.get('sqref','').split())
                            except (ArithmeticError,ValueError,TypeError):
                                pass
                protection = root.find(tag('sheetProtection'))
                sheet.protected = protection is not None and protection.get('sheet', '0') in ('1', 'true')
                for c in root.findall(tag('cols') + '/' + tag('col')):
                    lo, hi = (int(c.get('min')), int(c.get('max')))
                    if c.get('hidden') in ('1', 'true'):
                        sheet.hidden_cols.append((lo, hi))
                    if c.get('width') and hi - lo < 256:
                        sheet.widths.update(((n, float(c.get('width'))) for n in range(lo, hi + 1)))
                for m in root.findall(tag('mergeCells') + '/' + tag('mergeCell')):
                    sheet.merges.append(range_boundaries(m.get('ref')))
                # Table header cells also have column definitions in a separate package part.
                if root.find(tag('tableParts')) is not None:
                    rel_path = posixpath.join(posixpath.dirname(path), '_rels', posixpath.basename(path) + '.rels')
                    if rel_path in names:
                        for link in parse(z.read(rel_path)):
                            if not link.get('Type', '').endswith('/table'):
                                continue
                            dest = link.get('Target')
                            dest = dest.lstrip('/') if dest.startswith('/') else posixpath.normpath(posixpath.join(posixpath.dirname(path), dest))
                            if dest in names:
                                table = parse(z.read(dest))
                                columns=[c.get('name','') for c in table.findall(tag('tableColumns')+'/'+tag('tableColumn'))]
                                info=(sheet.name,range_boundaries(table.get('ref')),columns,
                                      int(table.get('headerRowCount','1')),int(table.get('totalsRowCount','0')))
                                for key in ('name','displayName'):
                                    if table.get(key):self.table_refs[table.get(key).casefold()]=info
                                sheet.tables.append((range_boundaries(table.get('ref')),table.get('displayName','')))
                                if table.get('headerRowCount', '1') != '0':
                                    c1, r1, c2, _ = range_boundaries(table.get('ref'))
                                    sheet.locked.append((c1, r1, c2, r1))
                shared = {}
                for c in root.iterfind(tag('sheetData') + '/' + tag('row') + '/' + tag('c')):
                    count += 1
                    if count > 350000:
                        raise ValueError('Limit edytora wynosi 350 000 zapisanych komórek.')
                    addr = c.get('r')
                    row, col = valid_addr(addr)
                    sheet.last_row = max(sheet.last_row, row)
                    sheet.last_col = max(sheet.last_col, col)
                    if c.get('s'):
                        sheet.styles[addr] = int(c.get('s'))
                    v = c.findtext(tag('v'))
                    t = c.get('t', 'n')
                    value = BLANK
                    if t == 'inlineStr':
                        value = ('text', self.richtext(c.find(tag('is'))))
                    elif v is not None and v!="":
                        if t == 's':
                            value = ('text', strings[int(v)])
                        elif t=="b":
                            value = ('bool', v == '1')
                        elif t=="e":
                            value = ('error', v)
                        elif t in ("str","d"):
                            value = ('text', v)
                        else:
                            value = ('number', number(v))
                    f = c.find(tag('f'))
                    if f is not None:
                        expression = '=' + (f.text or '')
                        if f.get('t') == 'shared':
                            index = f.get('si')
                            if f.text:
                                shared[index] = (expression, addr)
                            elif index in shared:
                                formula, origin = shared[index]
                                expression = Translator(formula, origin=origin).translate_formula(addr)
                        if f.get('t') in ('shared', 'array', 'dataTable'):
                            sheet.locked.append(range_boundaries(f.get('ref', addr)))
                        sheet.cache[addr] = value
                        value = ('formula', expression)
                    if value != BLANK:
                        sheet.base[addr] = value
        if not any((s.visible for s in self.sheets.values())):
            raise ValueError('Brak widocznych arkuszy obsługiwanych przez edytor.')

    @staticmethod
    def richtext(node):
        if node is None:
            return ''
        if len(node)==1 and node[0].tag==tag('t'):
            return node[0].text or ''
        return ''.join((x.text or '' for x in node.xpath('./s:t | ./s:r/s:t', namespaces={'s': NS})))

    def sheet_named(self, name):
        return next((s for s in self.sheets if s.casefold() == name.casefold()), None)

    def raw(self, sheet, addr):
        tab = self.sheets[sheet]
        return tab.changes.get(addr, tab.base.get(addr, BLANK))

    def value(self, sheet, addr):
        return self.calc.value(sheet, addr)

    def appearance(self, sheet, addr):
        index = self.sheets[sheet].styles.get(addr, 0)
        return self.appearances[index] if 0 <= index < len(self.appearances) else {}

    def display(self, sheet, addr):
        from openpyxl.styles.numbers import is_date_format
        from openpyxl.utils.datetime import from_excel
        try:
            v = self.value(sheet, addr)
        except Unsupported:
            if any(s.changes for s in self.sheets.values()):return 'Brak przeliczenia · nieobsługiwana formuła'
            cached = self.sheets[sheet].cache.get(addr, BLANK)[1]
            return f'{cached} · zapisane' if cached is not None else 'Formuła spoza zakresu'
        except CalcError as exc:
            return str(exc)
        if v is None:
            return ''
        if isinstance(v, bool):
            return 'PRAWDA' if v else 'FAŁSZ'
        if isinstance(v, (Decimal, int, float)):
            fmt = self.formats.get(self.sheets[sheet].styles.get(addr, 0), '')
            if is_date_format(fmt):
                try:
                    return from_excel(float(v), epoch=self.epoch).isoformat().replace('T00:00:00', '')
                except (ValueError,OverflowError):
                    pass
            if '%' in fmt:
                digits = len(match[1]) if (match := re.search(r'\.(0+)%', fmt)) else 0
                return f'{v * 100:.{digits}f}%'.replace('.', ',')
            native=re.fullmatch(r'(#,##)?0(?:\.(0{1,15}))?(?: "([^"]+)")?',fmt)
            if native:
                precision=len(native[2] or '')
                value=format(v,(',' if native[1] else '')+'.'+str(precision)+'f')
                value=value.replace(',',' ').replace('.',',')
                return value+(' '+native[3] if native[3] else '')
            return format(Decimal(str(v)).normalize(), 'f').replace('.', ',')
        return str(v)

    def editable(self, sheet, addr):
        row, col = valid_addr(addr)
        tab = self.sheets[sheet]
        if tab.protected:
            return False
        if any((c <= col <= cc and r <= row <= rr for c, r, cc, rr in tab.locked)):
            return False
        return not any((c <= col <= cc and r <= row <= rr and ((c, r) != (col, row)) for c, r, cc, rr in tab.merges))

    def sync_estimate(self, *, editing=False):
        from .estimate import summary_updates
        updates = summary_updates(self)
        if not updates:
            return []
        if not all(self.editable(sheet, addr) for sheet, addr in updates):
            if editing:
                raise ValueError("Zmiana wymaga aktualizacji chronionego podsumowania kosztorysu.")
            return []
        delta = [(sheet, addr, self.raw(sheet, addr), value) for (sheet, addr), value in updates.items()]
        self.apply(delta, True)
        return delta

    def set_cells(self, changes):
        from openpyxl.styles.numbers import is_date_format
        from openpyxl.utils.datetime import to_excel
        delta = []
        for (sheet, addr), v in changes.items():
            fmt=self.formats.get(self.sheets[sheet].styles.get(addr,0),"")
            if v[0]=="text" and is_date_format(fmt) and re.fullmatch(r"\d{4}-\d{2}-\d{2}",v[1]):
                try:
                    v=("number",to_excel(date.fromisoformat(v[1]),epoch=self.epoch))
                except ValueError as exc:
                    raise ValueError("Wpisz poprawną datę w formacie RRRR-MM-DD.") from exc
            if not self.editable(sheet, addr):
                raise ValueError('Zakres obejmuje chronioną komórkę, nagłówek tabeli, grupę formuł lub część scalonego pola.')
            from .rules import enforce
            enforce(self.sheets[sheet],addr,v)
            old = self.raw(sheet, addr)
            if old != v:
                delta.append((sheet, addr, old, tuple(v)))
        if not delta:
            return False
        self.apply(delta, True)
        try:
            delta.extend(self.sync_estimate(editing=True))
        except Exception:
            self.apply(delta, False)
            raise
        self.undo_stack.append(delta)
        self.redo_stack.clear()
        return True

    def apply(self, delta, forward):
        for sheet, addr, before, after in (delta if forward else reversed(delta)):
            tab = self.sheets[sheet]
            v = after if forward else before
            if v == tab.base.get(addr, BLANK):
                tab.changes.pop(addr, None)
            else:
                tab.changes[addr] = v
            r, c = valid_addr(addr)
            tab.last_row = max(tab.last_row, r)
            tab.last_col = max(tab.last_col, c)
        self.calc.reset()

    def history(self, redo=False):
        src, dest = (self.redo_stack, self.undo_stack) if redo else (self.undo_stack, self.redo_stack)
        if not src:
            return False
        delta = src.pop()
        if isinstance(delta,tuple) and delta[0]=='package':
            data,state=delta[2 if redo else 1]
            undo,again=self.undo_stack,self.redo_stack
            self.__init__(data, pending_state=True)
            self.restore(state)
            self.undo_stack,self.redo_stack=undo,again
        elif isinstance(delta, tuple) and delta[0] == 'sheet':
            name = delta[1]
            if redo:
                self.add_sheet(name, remember=False)
            else:
                self.new_sheets.remove(name)
                del self.sheets[name]
            self.calc.reset()
        else:
            self.apply(delta, redo)
        dest.append(delta)
        return True

    def replace_package(self,data):
        before=(self.data,self.snapshot())
        newer=Book(data)
        after=(data,newer.snapshot())
        undo=self.undo_stack
        self.__dict__.update(newer.__dict__)
        self.calc=Calculator(self)
        self.undo_stack=undo
        self.undo_stack.append(('package',before,after))
        size=0
        for i in range(len(undo)-1,-1,-1):
            entry=undo[i]
            if isinstance(entry,tuple) and entry[0]=='package':
                size+=len(entry[1][0])+len(entry[2][0])
                if size>96*1024*1024 and i<len(undo)-1:
                    del undo[:i+1]
                    break

    def add_sheet(self, name, remember=True):
        if self.protected:
            raise ValueError('Struktura skoroszytu jest chroniona.')
        name = name.strip()
        if not name or len(name) > 31 or re.search('[\\\\/:?*\\[\\]\\x00-\\x1f]', name) or name.startswith("'") or name.endswith("'") or self.sheet_named(name):
            raise ValueError('Nazwa zakładki musi być unikalna i mieć od 1 do 31 znaków bez znaków specjalnych.')
        self.sheets[name] = GridSheet(name, None)
        self.new_sheets.append(name)
        self.calc.reset()
        if remember:
            self.undo_stack.append(('sheet', name))
            self.redo_stack.clear()
        return name

    def snapshot(self):
        return json.dumps({'tabs': self.new_sheets, 'edits': {k: s.changes for k, s in self.sheets.items() if s.changes}}, ensure_ascii=False)

    def restore(self, state):
        payload = json.loads(state)
        for name in payload.get('tabs', []):
            self.add_sheet(name, remember=False)
        self.apply([(s, k, BLANK, tuple(v)) for s, edits in payload.get('edits', {}).items() for k, v in edits.items()], True)
        self.sync_estimate()

    def export(self, path, *, view_state=None):
        path = Path(path)
        with NamedTemporaryFile(dir=path.parent, suffix='.xlsx', delete=False) as tmp:
            temp = Path(tmp.name)
        try:
            self._write(temp,view_state)
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)

    def _chart_cache(self,raw):
        """Refresh only complete local one-dimensional series. Preserve complex charts."""
        from openpyxl.utils.cell import get_column_letter, range_boundaries
        ns="{http://schemas.openxmlformats.org/drawingml/2006/chart}"
        root=parse(raw)
        updates=False
        for kind in ("num","str"):
            for ref in root.iter(ns+kind+"Ref"):
                formula=ref.findtext(ns+"f") or ""
                cache=ref.find(ns+kind+"Cache")
                match=re.fullmatch(r"(.+)!([$A-Za-z0-9]+(?::[$A-Za-z0-9]+)?)",formula)
                if not match or "[" in formula or cache is None:continue
                sheet=self.sheet_named(match[1].strip("'").replace("''","'"))
                if not sheet:continue
                try:
                    c1,r1,c2,r2=range_boundaries(match[2])
                    if not all((r1,c1,r2,c2)) or c2<c1 or r2<r1 or (c1!=c2 and r1!=r2):continue
                    if max(c2-c1,r2-r1)>20000:continue
                    values=[self.value(sheet,get_column_letter(c)+str(r)) for r in range(r1,r2+1) for c in range(c1,c2+1)]
                except (Unsupported,CalcError,ValueError,TypeError):continue
                if kind=="num" and any(v is not None and not isinstance(v,(int,float,Decimal)) for v in values):continue
                count=cache.find(ns+"ptCount")
                if count is None or any(k.tag==ns+"extLst" for k in cache):continue
                count.set("val",str(len(values)))
                for pt in cache.findall(ns+"pt"):cache.remove(pt)
                for i,v in enumerate(values):
                    if v is not None:
                        pt=xml.SubElement(cache,ns+"pt",idx=str(i))
                        xml.SubElement(pt,ns+"v").text=str(v)
                updates=True
        return serialize(root) if updates else raw

    def _write(self, temp, view_state=None):
        from openpyxl.utils.cell import get_column_letter, range_boundaries
        with ZipFile(BytesIO(self.data)) as src, ZipFile(temp, 'w', ZIP_DEFLATED) as out:
            wb = parse(src.read('xl/workbook.xml'))
            rels = parse(src.read('xl/_rels/workbook.xml.rels'))
            ct = parse(src.read('[Content_Types].xml'))
            modified = {}
            names = set(src.namelist())
            changes = any((s.changes for s in self.sheets.values())) or bool(self.new_sheets)
            sheets = wb.find(tag('sheets'))
            for name, tab in self.sheets.items():
                target = tab.path
                if target:
                    root = parse(src.read(target))
                else:
                    n = 1
                    while f'xl/worksheets/wallfice{n}.xml' in names:
                        n += 1
                    target = f'xl/worksheets/wallfice{n}.xml'
                    names.add(target)
                    ids = {r.get('Id') for r in rels}
                    rid = n
                    while f'rIdWallfice{rid}' in ids:
                        rid += 1
                    ident = f'rIdWallfice{rid}'
                    xml.SubElement(rels, '{' + PACKAGE + '}Relationship', Id=ident, Type=REL + '/worksheet', Target=target[3:])
                    xml.SubElement(ct, '{' + CONTENT + '}Override', PartName='/' + target, ContentType='application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml')
                    sid = max((int(s.get('sheetId')) for s in sheets), default=0) + 1
                    xml.SubElement(sheets, tag('sheet'), name=name, sheetId=str(sid), attrib={'{' + REL + '}id': ident})
                    root = xml.Element(tag('worksheet'), nsmap={None: NS})
                    xml.SubElement(root, tag('sheetData'))
                grid = root.find(tag('sheetData'))
                rows = {int(r.get('r')): r for r in grid.findall(tag('row'))}
                cells = {c.get('r'): c for row in rows.values() for c in row.findall(tag('c'))}
                touched = False
                if view_state and name in view_state[1]:
                    from . import sheet_view
                    addr,gridlines=view_state[1][name]
                    sheet_view.save_sheet(root,name==view_state[0],addr,gridlines)
                    touched=True
                for addr, (kind, value) in tab.changes.items():
                    r, c = valid_addr(addr)
                    if r not in rows:
                        row = xml.Element(tag('row'), r=str(r))
                        grid.append(row)
                        rows[r] = row
                    cell = cells.get(addr)
                    if cell is None:
                        cell = xml.SubElement(rows[r], tag('c'), r=addr)
                        cells[addr] = cell
                    for kid in list(cell):
                        if kid.tag in (tag('f'), tag('v'), tag('is')):
                            cell.remove(kid)
                    cell.attrib.pop('t', None)
                    if kind == 'formula':
                        cell.insert(0, xml.Element(tag('f')))
                        from .locale_pl import portable
                        cell[0].text = portable(value[1:])
                    else:
                        self.put_value(cell, kind, value)
                    touched = True
                for addr in tab.base.keys() | tab.changes.keys():
                    if self.raw(name, addr)[0] != 'formula':
                        continue
                    cell = cells[addr]
                    if not changes and tab.cache.get(addr, BLANK) != BLANK:
                        continue
                    try:
                        val = self.value(name, addr)
                        kind = 'bool' if isinstance(val, bool) else 'text' if isinstance(val, str) else 'number'
                    except Unsupported:
                        if not changes:
                            continue
                        kind, val = ('blank', None)
                    except CalcError as exc:
                        val = str(exc)
                        kind="error" if val in ("#DIV/0!","#VALUE!","#REF!","#NUM!","#NAME?","#N/A","#NULL!") else "blank"
                    for kid in cell.findall(tag('v')):
                        cell.remove(kid)
                    cell.attrib.pop('t', None)
                    self.put_value(cell, kind, val, formula=True)
                    touched = True
                if touched or tab.path is None:
                    # Keep cell and row ordering compatible with Excel's worksheet schema.
                    for r in {valid_addr(addr)[0] for addr in tab.changes}:
                        row = rows[r]
                        ordered = sorted(row.findall(tag('c')), key=lambda x: valid_addr(x.get('r'))[1])
                        for c in ordered:
                            row.remove(c)
                        for i, c in enumerate(ordered):
                            row.insert(i, c)
                    if tab.changes:
                        for i, (_, row) in enumerate(sorted(rows.items())):
                            grid.insert(i, row)
                        dimension = root.find(tag('dimension'))
                        if dimension is not None:
                            # Keep styled/merged ranges outside the last populated cell.
                            end_col, end_row = tab.last_col, tab.last_row
                            try:
                                _, _, right, bottom = range_boundaries(dimension.get('ref', ''))
                                end_col = max(end_col, right or 1)
                                end_row = max(end_row, bottom or 1)
                            except ValueError:
                                pass
                            dimension.set('ref', f'A1:{get_column_letter(end_col)}{end_row}')
                    modified[target] = serialize(root)
            if self.new_sheets:
                modified['xl/_rels/workbook.xml.rels'] = serialize(rels)
                modified['[Content_Types].xml'] = serialize(ct)
            if changes:
                calc = wb.find(tag('calcPr'))
                if calc is None:
                    # ECMA-376 puts calcPr before pivot caches and workbook extensions.
                    calc = xml.Element(tag('calcPr'))
                    after = {tag(t) for t in ('oleSize','customWorkbookViews','pivotCaches',
                             'smartTagPr','smartTagTypes','webPublishing','fileRecoveryPr',
                             'webPublishObjects','extLst')}
                    wb.insert(next((i for i, el in enumerate(wb) if el.tag in after),len(wb)),calc)
                calc.set('fullCalcOnLoad', '1')
                calc.set('forceFullCalc', '1')
                # Excel rebuilds the calculation chain when formulas are inserted or removed.
                for r in list(rels):
                    if r.get('Type', '').endswith('/calcChain'):
                        rels.remove(r)
                        modified['xl/_rels/workbook.xml.rels'] = serialize(rels)
                        path = r.get('Target')
                        path = path.lstrip('/') if path.startswith('/') else posixpath.normpath('xl/' + path)
                        modified[path] = None
                        for item in list(ct):
                            if item.get('PartName') == '/' + path:
                                ct.remove(item)
                        modified['[Content_Types].xml'] = serialize(ct)
                modified['xl/workbook.xml'] = serialize(wb)
            if view_state:
                from . import sheet_view
                index=next(i for i,s in enumerate(sheets) if s.get('name')==view_state[0])
                sheet_view.save_book(wb,index)
                modified['xl/workbook.xml']=serialize(wb)
            for item in src.infolist():
                if item.filename not in modified:
                    raw=src.read(item)
                    if changes and re.fullmatch(r"xl/charts/chart[0-9]+\.xml",item.filename):
                        raw=self._chart_cache(raw)
                    out.writestr(item,raw)
            for name, data in modified.items():
                if data is not None:
                    out.writestr(name, data)

    @staticmethod
    def put_value(cell, kind, value, formula=False):
        if kind == 'blank':
            return
        if kind == 'text' and (not formula):
            cell.set('t', 'inlineStr')
            el = xml.Element(tag('is'))
            txt = xml.SubElement(el, tag('t'))
            txt.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
            txt.text = value
        else:
            cell.set('t', {'bool': 'b', 'error': 'e', 'text': 'str'}.get(kind, 'n'))
            el = xml.Element(tag('v'))
            el.text = ('1' if value else '0') if kind == 'bool' else str(value if value is not None else 0)
        f = cell.find(tag('f'))
        cell.insert(1 if f is not None else 0, el)
