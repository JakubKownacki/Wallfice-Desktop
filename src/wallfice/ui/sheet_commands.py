"""Selection commands used by the Excel ribbon."""
import re
from PySide6.QtWidgets import QColorDialog,QInputDialog
from PySide6.QtGui import QColor
from wallfice.sheets import cell_layout,grid_actions
from wallfice.sheets.book import BLANK
from . import sheet_ribbon

def merge(e,split=False):
    e.flush()
    view,name,addr=e.current()
    data=cell_layout.merge(e.book,name,sheet_ribbon.bounds(e),split)
    e.book.replace_package(data)
    e.rebuild(e.draft)
    e.focus_cell(name,addr)
    e.changed()

def border_color(r):
    value=QColorDialog.getColor(QColor(r.border_ink),r.e,'Kolor obramowania')
    if value.isValid():r.border_ink=value.name()

def decimals(r,delta):
    e=r.e
    _,name,addr=e.current()
    fmt=e.book.formats.get(e.book.sheets[name].styles.get(addr,0),'General')
    pattern=re.fullmatch(r'(#,##)?0(?:\.(0+))?(%| "[^"]+")?',fmt)
    old=len(pattern[2] or '') if pattern else 0
    prec=max(0,min(15,old+delta))
    r.format('number',((pattern[1] or '') if pattern else '')+'0'+('.'+'0'*prec if prec else '')+((pattern[3] or '') if pattern else ''))

def aggregate(r,key):
    e=r.e;e.commit_bar()
    _,name,_=e.current()
    dest,edits=grid_actions.autosum(e.book,name,sheet_ribbon.bounds(e))
    for k,(kind,formula) in edits.items():edits[k]=(kind,formula.replace('=SUM(','='+key+'(',1))
    e.edit(edits)
    e.focus_cell(name,dest)

def replace_text(e):
    _,name,_=e.current()
    query,ok=QInputDialog.getText(e,'Zamień w arkuszu','Znajdź tekst')
    if not ok or not query:return
    new,ok=QInputDialog.getText(e,'Zamień w arkuszu','Zamień na')
    if not ok:return
    tab=e.book.sheets[name]
    edits={}
    for addr in tab.base.keys()|tab.changes.keys():
        kind,value=e.book.raw(name,addr)
        if kind=='text' and query in value:edits[name,addr]=(kind,value.replace(query,new))
    if edits:e.edit(edits)
    e.status.setText(f'Zmienione komórki w arkuszu {name} · {len(edits)}')

def paste_values(e):
    from .sheet_plus import paste
    return paste(e,'values')

def sheet_tab(e,action):
    from wallfice.sheets import tabs
    e.flush()
    view,name,addr=e.current()
    chosen=name
    value=None
    if action=='rename':
        from wallfice.sheets.estimate import CATEGORIES
        if e.is_estimate and (name in CATEGORIES or name=='Podsumowanie'):
            raise ValueError('Nazwa tej karty łączy pozycje z podsumowaniem kosztorysu.')
        linked=e.store.db.execute('SELECT 1 FROM sheet_connections WHERE draft=? AND sheet=?',(e.draft.id,name)).fetchone()
        if linked:
            raise ValueError('Nazwa tej karty jest używana do odświeżania powiązanego źródła danych.')
        value,ok=QInputDialog.getText(e,'Zmień nazwę arkusza','Nazwa',text=name)
        if not ok or value==name:return
        chosen=value.strip()
    elif action=='show':
        from wallfice.sheets.book import tag,parse
        from io import BytesIO
        from zipfile import ZipFile
        with ZipFile(BytesIO(e.book.data)) as z:
            wb=parse(z.read('xl/workbook.xml'))
        hidden=[s.get('name') for s in wb.findall(tag('sheets')+'/'+tag('sheet')) if s.get('state')=='hidden' and s.get('name') in e.book.sheets]
        if not hidden:raise ValueError('Brak ukrytych arkuszy do odkrycia.')
        name,ok=QInputDialog.getItem(e,'Odkryj arkusz','Arkusz',hidden,0,False)
        if not ok:return
        chosen=name
    e.book.replace_package(tabs.operation(e.book,name,action,value))
    e.rebuild(e.draft)
    if chosen in e.book.sheets and e.book.sheets[chosen].visible:e.focus_cell(chosen,addr if action=='rename' else e.book.sheets[chosen].active_cell)
    e.changed()
