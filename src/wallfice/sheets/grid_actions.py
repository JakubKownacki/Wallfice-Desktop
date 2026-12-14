"""Range operations shared by the fill handle, ribbon and keyboard shortcuts."""
from decimal import Decimal
from openpyxl.formula.translate import Translator, TranslatorError
from openpyxl.utils import get_column_letter
from .book import BLANK, valid_addr


def coord(row, col):
    return get_column_letter(col) + str(row)


def fill(book, sheet, source, target, series=False, styles=None):
    """Repeat the source rectangle along one axis, also supporting a backwards drag."""
    r,c,rr,cc = source
    top,left,bottom,right = target
    vertical = (c,cc)==(left,right)
    if not ((vertical or (r,rr)==(top,bottom)) and top<=r<=rr<=bottom and left<=c<=cc<=right
            and 1<=top<=bottom<=1048576 and 1<=left<=right<=16384):
        raise ValueError('Przeciągnij zaznaczenie w jednym kierunku.')
    if (bottom-top+1)*(right-left+1)>50000:
        raise ValueError('Wypełnianie obsługuje do 50 000 komórek.')
    edits = {}
    progressions = {}
    for i in range(top,bottom+1):
        for j in range(left,right+1):
            if r<=i<=rr and c<=j<=cc:
                continue
            origin = coord(r+(i-r)%(rr-r+1),c+(j-c)%(cc-c+1))
            dest = coord(i,j)
            if styles is not None:
                styles[dest] = book.sheets[sheet].styles.get(origin,0)
            kind,value = book.raw(sheet,origin)
            if series and kind=='number':
                lane = j if vertical else i
                if lane not in progressions:
                    cells = ([coord(k,j) for k in range(r,rr+1)] if vertical
                             else [coord(i,k) for k in range(c,cc+1)])
                    raw = [book.raw(sheet,a) for a in cells]
                    sequence = None
                    if len(raw)>1 and all(v[0]=='number' for v in raw):
                        nums = [Decimal(str(v[1])) for v in raw]
                        step = nums[1]-nums[0]
                        if all(b-a==step for a,b in zip(nums,nums[1:])):
                            sequence = (nums[0],step)
                    progressions[lane] = sequence
                if progressions[lane] is not None:
                    start,step = progressions[lane]
                    from .book import number
                    value = number(str(start+step*((i-r) if vertical else (j-c))))
            if kind=='formula':
                try:
                    value = Translator(value,origin=origin).translate_formula(dest)
                except TranslatorError:
                    value = '=#REF!'
            edits[sheet,dest] = (kind,value)
    return edits


def autosum(book, sheet, bounds):
    r,c,rr,cc = bounds
    if r!=rr or c!=cc:
        dest = coord(rr+1,c) if rr<1048576 else None
        if not dest:
            raise ValueError('Brak wolnego wiersza pod zaznaczeniem.')
        area = coord(r,c)+':'+coord(rr,cc)
    else:
        dest = coord(r,c)
        def usable(i,j):
            return book.raw(sheet,coord(i,j))[0] in ('number','formula')
        start = r
        while start>1 and usable(start-1,c):
            start -= 1
        if start<r:
            area = coord(start,c)+':'+coord(r-1,c)
        else:
            start = c
            while start>1 and usable(r,start-1):
                start -= 1
            if start==c:
                raise ValueError('Zaznacz liczby do zsumowania albo pustą komórkę pod nimi.')
            area = coord(r,start)+':'+coord(r,c-1)
    if book.raw(sheet,dest)!=BLANK:
        raise ValueError('Komórka '+dest+' jest zajęta. Wybierz puste miejsce pod danymi.')
    return dest,{(sheet,dest):('formula','=SUM('+area+')')}


def next_match(book,sheet,current,query):
    query = query.strip().casefold()
    if not query:
        raise ValueError('Podaj szukany tekst.')
    tab = book.sheets[sheet]
    positions = sorted((valid_addr(a),a) for a in tab.base.keys()|tab.changes.keys())
    here = valid_addr(current)
    from bisect import bisect_right
    pos = bisect_right(positions,(here,current))
    for _,addr in positions[pos:]+positions[:pos]:
        raw = book.raw(sheet,addr)
        if raw!=BLANK and (query in str(raw[1]).casefold() or query in book.display(sheet,addr).casefold()):
            return addr
    raise ValueError('Brak wyniku w tym arkuszu.')
