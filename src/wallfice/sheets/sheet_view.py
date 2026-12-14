"""Read and update the main Excel workbook view, preserving other workbook windows."""
from lxml import etree as xml
from openpyxl.utils.cell import coordinate_to_tuple
from .book import tag

def workbook_view(root):
    views=root.find(tag('bookViews'))
    return next(iter(views),None) if views is not None else None

def sheet_view(root):
    return next((v for v in root.findall(tag('sheetViews')+'/'+tag('sheetView'))
                 if v.get('workbookViewId','0')=='0'),None)

def selection(view):
    pane=view.find(tag('pane'))
    active=pane.get('activePane') if pane is not None else None
    return next((s for s in view.findall(tag('selection')) if s.get('pane')==active),None)

def read(root,sheet):
    view=sheet_view(root)
    if view is None:
        return
    sheet.gridlines=view.get('showGridLines','1') not in ('0','false')
    pane=view.find(tag('pane'))
    if pane is not None and pane.get('state') in ('frozen','frozenSplit'):
        sheet.frozen=(max(0,min(1048575,int(float(pane.get('ySplit','0'))))),max(0,min(16383,int(float(pane.get('xSplit','0'))))))
    selected=selection(view)
    if selected is not None:
        addr=selected.get('activeCell','A1').replace('$','').upper()
        try:
            r,c=coordinate_to_tuple(addr)
            if 1<=r<=1048576 and 1<=c<=16384:
                sheet.active_cell=addr
        except (ValueError,KeyError):
            pass

def save_sheet(root,active,addr,grid):
    from .advanced import insert_ordered
    view=sheet_view(root)
    if view is None:
        views=root.find(tag('sheetViews'))
        if views is None:
            views=xml.Element(tag('sheetViews'))
            insert_ordered(root,views,{xml.QName(v).localname for v in root if xml.QName(v).localname not in ('sheetPr','dimension')})
        view=xml.SubElement(views,tag('sheetView'),workbookViewId='0')
    view.set('tabSelected','1' if active else '0')
    view.set('showGridLines','1' if grid else '0')
    cur=selection(view)
    if cur is None:
        cur=xml.Element(tag('selection'))
        insert_ordered(view,cur,{'pivotSelection','extLst'})
        pane=view.find(tag('pane'))
        if pane is not None and pane.get('activePane'):
            cur.set('pane',pane.get('activePane'))
    cur.set('activeCell',addr)
    cur.set('sqref',addr)
    cur.attrib.pop('activeCellId',None)

def save_book(root,index):
    from .advanced import insert_ordered
    view=workbook_view(root)
    if view is None:
        views=root.find(tag('bookViews'))
        if views is None:
            views=xml.Element(tag('bookViews'))
            insert_ordered(root,views,{'sheets'})
        view=xml.SubElement(views,tag('workbookView'))
    view.set('activeTab',str(index))
