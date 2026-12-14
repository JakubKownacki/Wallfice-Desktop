"""Embedded pictures and chart anchors in the original SpreadsheetDrawing part."""
from dataclasses import dataclass
from io import BytesIO
import posixpath
from pathlib import PurePosixPath,Path
from lxml import etree as xml
from openpyxl import Workbook
from openpyxl.chart import BarChart,LineChart,PieChart,Reference
from openpyxl.drawing.image import Image
from openpyxl.utils import get_column_letter
from .book import parse,tag,REL
from . import advanced as x

XDR='http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing'
A='http://schemas.openxmlformats.org/drawingml/2006/main'
C='http://schemas.openxmlformats.org/drawingml/2006/chart'
EMU=9525

def xdr(local):
    return '{'+XDR+'}'+local

def links(package,path):
    key=str(PurePosixPath(path).parent/'_rels'/(PurePosixPath(path).name+'.rels'))
    if key not in package:
        return {}
    root=parse(package[key])
    return {r.get('Id'):(target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join(posixpath.dirname(path),target)))
            for r in root if r.get('TargetMode')!='External' and (target:=r.get('Target'))}

def marker(node):
    if node is None:
        return None
    return tuple(int(node.findtext(xdr(k),'0')) for k in ('col','row','colOff','rowOff'))

@dataclass
class Drawing:
    ordinal:int
    kind:str
    mode:str
    start:tuple|None
    end:tuple|None
    position:tuple
    size:tuple
    data:bytes

def read(archive,members,path,root):
    attachment=root.find(tag('drawing'))
    if attachment is None:
        return []
    def read_links(path):
        member=str(PurePosixPath(path).parent/'_rels'/(PurePosixPath(path).name+'.rels'))
        return links({member:archive.read(member)} if member in members else {},path)
    part=read_links(path).get(attachment.get(x.RID))
    if not part or part not in members:
        return []
    targets=read_links(part)
    result=[]
    contents={}
    for i,anchor in enumerate(parse(archive.read(part))):
        mode=xml.QName(anchor).localname
        if mode not in ('absoluteAnchor','oneCellAnchor','twoCellAnchor'):
            continue
        pic=anchor.find(xdr('pic'))
        if pic is not None:
            ref=pic.find('.//{'+A+'}blip')
            dest=targets.get(ref.get('{'+REL+'}embed')) if ref is not None else None
            kind='image'
        else:
            ref=anchor.find('.//{'+C+'}chart')
            dest=targets.get(ref.get(x.RID)) if ref is not None else None
            kind='chart'
        if not dest or dest not in members:
            continue
        if dest not in contents:
            contents[dest]=archive.read(dest)
        pos=anchor.find(xdr('pos'))
        ext=anchor.find(xdr('ext'))
        size=(int(ext.get('cx')),int(ext.get('cy'))) if ext is not None else (0,0)
        origin=(int(pos.get('x')),int(pos.get('y'))) if pos is not None else (0,0)
        result.append(Drawing(i,kind,mode,marker(anchor.find(xdr('from'))),marker(anchor.find(xdr('to'))),
                              origin,size,contents[dest]))
    return result

def add(book,name,addr,*,image=None,chart_kind=None,bounds=None):
    """Attach the new object alongside any existing drawings and charts."""
    wb=Workbook()
    ws=wb.active
    ws.title=name
    if image is not None:
        data=Path(image).read_bytes()
        shape=Image(BytesIO(data))
        if shape.format not in ('png','jpeg'):
            raise ValueError('Wybierz obraz PNG lub JPEG.')
        ratio=min(1,600/shape.width,400/shape.height)
        shape.width,shape.height=shape.width*ratio,shape.height*ratio
        ws.add_image(shape,addr)
    else:
        r,c,rr,cc=bounds
        if rr<=r or cc<=c:
            raise ValueError('Zaznacz nagłówki, kolumnę kategorii i co najmniej jedną kolumnę liczb.')
        shape={'column':BarChart,'line':LineChart,'pie':PieChart}[chart_kind]()
        shape.title=str(book.raw(name,get_column_letter(c+1)+str(r))[1] or 'Wykres')
        shape.add_data(Reference(ws,min_col=c+1,min_row=r,max_col=c+1 if chart_kind=='pie' else cc,max_row=rr),titles_from_data=True)
        shape.set_categories(Reference(ws,min_col=c,min_row=r+1,max_row=rr))
        ws.add_chart(shape,addr)
    src=BytesIO()
    wb.save(src)
    template=x.parts_of(src.getvalue())
    anchor=parse(template['xl/drawings/drawing1.xml'])[0]
    parts,root=x.sheet_parts(book,name)
    sheetpath=next(k for k,v in parts.items() if v is root)
    part=x.linked_part(parts,sheetpath,'drawing')
    if part is None:
        part=x.slot(parts,'drawings','drawing')
        drawing=xml.Element(xdr('wsDr'),nsmap={'xdr':XDR,'a':A})
        link=xml.Element(tag('drawing'),attrib={x.RID:x.relationship(parts,sheetpath,part,'drawing')})
        x.insert_ordered(root,link,{'legacyDrawing','legacyDrawingHF','drawingHF','picture','oleObjects','controls','webPublishItems','tableParts','extLst'})
        x.override(parts,part,'application/vnd.openxmlformats-officedocument.drawing+xml')
    else:
        drawing=parse(parts[part])
    identifiers={int(n.get('id','0')) for n in drawing.iter(xdr('cNvPr'))}
    nonvisual=next(anchor.iter(xdr('cNvPr')))
    nonvisual.set('id',str(max(identifiers|{0})+1))
    if image is not None:
        original=next(k for k in template if k.startswith('xl/media/'))
        suffix=PurePosixPath(original).suffix
        i=1
        while (dest:='xl/media/wallfice'+str(i)+suffix) in parts:
            i+=1
        parts[dest]=template[original]
        ref=next(anchor.iter('{'+A+'}blip'))
        ref.set('{'+REL+'}embed',x.relationship(parts,part,dest,'image'))
        x.override(parts,dest,'image/png' if shape.format=='png' else 'image/jpeg')
    else:
        dest=x.slot(parts,'charts','chart')
        parts[dest]=template['xl/charts/chart1.xml']
        next(anchor.iter('{'+C+'}chart')).set(x.RID,x.relationship(parts,part,dest,'chart'))
        x.override(parts,dest,'application/vnd.openxmlformats-officedocument.drawingml.chart+xml')
    index=len(drawing)
    drawing.append(anchor)
    parts[part]=drawing
    return x.packed(parts),index

def update(book,name,item,start,end,position,size):
    parts,root=x.sheet_parts(book,name)
    path=next(k for k,v in parts.items() if v is root)
    part=x.linked_part(parts,path,'drawing')
    drawing=parse(parts[part])
    anchor=drawing[item.ordinal]
    for key,point in [('from',start),('to',end)]:
        node=anchor.find(xdr(key))
        if node is not None:
            for tagname,v in zip(('col','row','colOff','rowOff'),point):
                node.find(xdr(tagname)).text=str(v)
    for key,attrs,values in [('ext',('cx','cy'),size),('pos',('x','y'),position)]:
        node=anchor.find(xdr(key))
        if node is not None:
            for k,v in zip(attrs,values):
                node.set(k,str(v))
    for ext in anchor.findall('./'+xdr('pic')+'/'+xdr('spPr')+'/{'+A+'}xfrm/{'+A+'}ext'):
        ext.set('cx',str(size[0]))
        ext.set('cy',str(size[1]))
    parts[part]=drawing
    return x.packed(parts)
