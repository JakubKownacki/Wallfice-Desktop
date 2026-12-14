"""Merge or split worksheet cells without reserializing other workbook objects."""
from lxml import etree as xml
from openpyxl.utils.cell import range_boundaries
from . import advanced as x
from .book import tag,BLANK
from .grid_actions import coord
from .appearance import format_range
from .book import Book

def overlap(a,b):
    r,c,rr,cc=a
    t,l,bt,rt=b
    return not (r>bt or rr<t or c>rt or cc<l)

def merge(book,name,rect,split=False):
    r,c,rr,cc=rect
    if book.sheets[name].protected:raise ValueError('Arkusz jest chroniony.')
    parts,root=x.sheet_parts(book,name)
    merged=root.find(tag('mergeCells'))
    matches=[]
    if merged is not None:
        for cell in merged:
            l,t,rt,bt=range_boundaries(cell.get('ref'))
            if overlap(rect,(t,l,bt,rt)):matches.append(cell)
    if split:
        if not matches:raise ValueError('Zaznacz scaloną komórkę.')
        for cell in matches:merged.remove(cell)
        if not len(merged):root.remove(merged)
        else:merged.set('count',str(len(merged)))
    else:
        if r==rr and c==cc:raise ValueError('Zaznacz przynajmniej dwie komórki.')
        if matches:raise ValueError('Rozdziel istniejące scalenie przed połączeniem zakresu.')
        if any(not book.editable(name,coord(i,j)) for i in range(r,rr+1) for j in range(c,cc+1)):
            raise ValueError('Zakres obejmuje chronione komórki.')
        if any(book.raw(name,coord(i,j))!=BLANK for i in range(r,rr+1) for j in range(c,cc+1) if (i,j)!=(r,c)):
            raise ValueError('Przenieś dane do lewej górnej komórki przed scaleniem zakresu.')
        if merged is None:
            merged=xml.Element(tag('mergeCells'))
            x.insert_ordered(root,merged,{'phoneticPr','conditionalFormatting','dataValidations','hyperlinks','printOptions','pageMargins','pageSetup','headerFooter','rowBreaks','colBreaks','customProperties','cellWatches','ignoredErrors','smartTags','drawing','legacyDrawing','legacyDrawingHF','picture','oleObjects','controls','webPublishItems','tableParts','extLst'})
        x.sub(merged,'mergeCell',ref=x.ref(rect))
        merged.set('count',str(len(merged)))
    data=x.packed(parts)
    return data if split else format_range(Book(data),name,(r,c,r,c),'align','center')
