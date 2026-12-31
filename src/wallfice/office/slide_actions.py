"""Editable OOXML operations. Clone image relationships, independently copy chart workbooks."""
from copy import deepcopy
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.parts.chart import ChartPart
from pptx.parts.embeddedpackage import EmbeddedXlsxPart
from pptx.util import Pt
from pptx.enum.shapes import MSO_SHAPE_TYPE
from . import decks

def sibling(prs,after):
    if len(prs.slides)>=500:raise ValueError("Maksymalnie 500 slajdów.")
    layout=min(prs.slide_layouts,key=lambda x:len(x.placeholders))
    slide=prs.slides.add_slide(layout)
    for shape in list(slide.shapes):slide.shapes._spTree.remove(shape._element)
    order=prs.slides._sldIdLst;node=order[-1];order.remove(node);order.insert(after+1,node)
    return slide

def chart_copy(part):
    package=part.package
    new=ChartPart.load(package.next_partname(ChartPart.partname_template),part.content_type,package,part.blob)
    repl={}
    for rel in part.rels.values():
        if rel.is_external:raise ValueError("Najpierw osadź dane zewnętrzne wykresu w prezentacji.")
        target=rel.target_part
        if rel.reltype==RT.PACKAGE:
            if not str(target.partname).lower().endswith('.xlsx'):raise ValueError("Nieobsługiwane źródło wykresu.")
            target=EmbeddedXlsxPart.new(target.blob,package)
        repl[rel.rId]=new.relate_to(target,rel.reltype)
    remap(new._element,repl)
    return new

def remap(element,repl):
    for el in element.iter():
        for key in ('r:id','r:embed','r:link'):
            val=el.get(qn(key))
            if val in repl:el.set(qn(key),repl[val])

def copy_slide(prs,index):
    source=prs.slides[index]
    if len(prs.slides)>=500:raise ValueError("Maksymalnie 500 slajdów.")
    dst=prs.slides.add_slide(source.slide_layout)
    ids=prs.slides._sldIdLst;node=ids[-1];ids.remove(node);ids.insert(index+1,node)
    target=dst._element;root=deepcopy(source._element)
    repl={}
    for r in source.part.rels.values():
        if r.reltype==RT.NOTES_SLIDE:continue
        if r.is_external:obj=r.target_ref
        else:
            obj=r.target_part
            if r.reltype==RT.CHART:obj=chart_copy(obj)
            if r.reltype.endswith(('/comments','/commentAuthors')):continue
        repl[r.rId]=dst.part.relate_to(obj,r.reltype,r.is_external)
    remap(root,repl)
    for child in list(target):target.remove(child)
    for k,v in root.attrib.items():target.set(k,v)
    for el in list(root):target.append(el)
    # add_slide caches the temporary layout shape tree while copying placeholders.
    for attr in ('shapes','placeholders','background'):
        vars(dst).pop(attr,None)
    if source.has_notes_slide:
        orig=source.notes_slide.notes_text_frame
        new=dst.notes_slide.notes_text_frame
        if orig is not None and new is not None:new.text=orig.text
    return dst

def clone_shape(slide,shape):
    if shape.is_placeholder or shape.shape_type==MSO_SHAPE_TYPE.GROUP:
        raise ValueError("Zduplikuj cały slajd z tym obiektem.")
    element=deepcopy(shape._element)
    ident=next(element.iter(qn("p:cNvPr")))
    ident.set('id',str(slide.shapes._next_shape_id))
    ident.set('name',shape.name+" • kopia")
    repl={}
    for node in element.iter():
        for key in ('r:id','r:embed','r:link'):
            old=node.get(qn(key))
            if not old or old in repl:continue
            rel=shape.part.rels[old]
            target=rel.target_ref if rel.is_external else rel.target_part
            if rel.reltype==RT.CHART:target=chart_copy(target)
            repl[old]=slide.part.relate_to(target,rel.reltype,rel.is_external)
    remap(element,repl)
    slide.shapes._spTree.insert_element_before(element,'p:extLst')
    item=slide.shapes[-1]
    item.left=shape.left+Pt(12);item.top=shape.top+Pt(12)
    return len(slide.shapes)-1

def align(items,mode,w,h):
    if not items:raise ValueError('Zaznacz obiekt. Ctrl + klik pozwala dodać następny.')
    if mode.startswith('dist'):
        if len(items)<3:raise ValueError("Do rozmieszczenia zaznacz co najmniej trzy elementy z Ctrl.")
        start,size=('left','width') if mode=='distx' else ('top','height')
        parts=sorted(items,key=lambda s:getattr(s,start))
        a=getattr(parts[0],start)
        b=getattr(parts[-1],start)+getattr(parts[-1],size)
        gap=(b-a-sum(getattr(s,size) for s in parts))/(len(parts)-1)
        for obj in parts:
            setattr(obj,start,round(a));a+=getattr(obj,size)+gap
        return
    l=t=0;r=Pt(w);b=Pt(h)
    if len(items)>1:
        l=min(s.left for s in items);t=min(s.top for s in items)
        r=max(s.left+s.width for s in items);b=max(s.top+s.height for s in items)
    for s in items:
        if mode in ('left','right','center'):
            s.left=int({'left':l,'right':r-s.width,'center':(l+r-s.width)/2}[mode])
        else:s.top=int({'top':t,'bottom':b-s.height,'middle':(t+b-s.height)/2}[mode])

def move_layer(slide,shape,front):
    tree=slide.shapes._spTree
    tree.remove(shape._element)
    if front:tree.insert_element_before(shape._element,'p:extLst')
    else:
        pos=next((tree.index(x._element) for x in slide.shapes if x.name!='Tło'),len(tree))
        tree.insert(pos,shape._element)
    return next(i for i,s in enumerate(slide.shapes) if s.shape_id==shape.shape_id)

def fit_layout(prs,slide):
    if (prs.slide_width,prs.slide_height)==(Pt(960),Pt(540)):return
    ratio=min(prs.slide_width/Pt(960),prs.slide_height/Pt(540))
    dx=(prs.slide_width-Pt(960)*ratio)/2;dy=(prs.slide_height-Pt(540)*ratio)/2
    for s in slide.shapes:
        s.left=int(s.left*ratio+dx);s.top=int(s.top*ratio+dy)
        s.width=int(s.width*ratio);s.height=int(s.height*ratio)
        if s.has_text_frame:
            for p in s.text_frame.paragraphs:
                for r in p.runs:
                    if r.font.size:r.font.size=Pt(max(3,r.font.size.pt*ratio))

