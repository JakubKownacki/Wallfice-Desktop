"""One editable Qt document backed by the paragraph and table parts of a DOCX."""
from collections import defaultdict
from copy import deepcopy

from docx.oxml.ns import qn
from docx.text.run import Run
from docx.text.paragraph import Paragraph
from docx.table import Table
from PySide6.QtCore import Qt, QSizeF
from PySide6.QtGui import (QColor, QFont, QTextBlockFormat, QTextCharFormat, QTextCursor,
    QTextFormat, QTextLength, QTextListFormat, QTextTableFormat, QTextTable)

from wallfice.editors import word
from . import word_objects


def prop(n):
    return QTextFormat.UserProperty.value + n


REGION, JOIN, GAP = prop(22), prop(23), prop(24)
TABLE_ID, MARKER, EDGE_DATA = prop(25), prop(26), prop(27)
RESIZE = prop(28)
PLACEMENT = prop(29)


class Flow:
    def __init__(self,canvas,doc,paras,data,tracking):
        self.canvas,self.doc,self.paras,self.base,self.tracking = canvas,doc,paras,data,tracking
        self.ids={p._p:i for i,p in enumerate(paras)}
        self.regions=[]
        self.originals={}
        self.templates={}
        self.objects={}
        self.signatures=defaultdict(list)
        self.index_map={}
        self.defaults={}
        self.table_ids={v:i for i,v in enumerate(doc.element.body.iter(qn("w:tbl")))}
        self.tables={}
        self.lists={}
        self.styles={}
        self.section_break=False
        self.margin_cache={}
        self.section_starts=[0]
        from .word_paper import section_indices
        self.section_groups=section_indices(doc)
        self.has_margins=any(v.tag in (qn("w:headerReference"),qn("w:footerReference"))
                             for section in doc.sections for v in section._sectPr)
        from wallfice.editors.word_paragraph import list_labels
        self.labels=list_labels(doc,paras)
        qdoc=canvas.document()
        canvas.clear()
        qdoc.setUndoRedoEnabled(False)
        try:
            self.container(doc.element.body,QTextCursor(qdoc))
            from .word_paper import align_sections
            align_sections(self,doc)
        finally:
            qdoc.setUndoRedoEnabled(True)
        qdoc.setModified(False)

    def container(self,parent,c):
        from .word_canvas import ORIGIN
        need_block=False
        previous=None
        region=None
        def walk(container):
            nonlocal need_block,previous,region
            for node in container:
                if node.tag==qn("w:p") and node in self.ids:
                    i=self.ids[node]
                    if previous is None or previous is not node.getprevious() or node.getparent() is not previous.getparent():
                        region=len(self.regions)
                        self.regions.append([])
                    self.regions[region].append(i)
                    if need_block:
                        c.insertBlock(QTextBlockFormat(),QTextCharFormat())
                    self.paragraph(c,self.paras[i],i,region)
                    previous=node
                    need_block=True
                elif node.tag==qn("w:tbl"):
                    table_id=self.table_ids[node]
                    if not need_block:
                        fmt=c.blockFormat()
                        fmt.setProperty(GAP,2*table_id+1)
                        c.setBlockFormat(fmt)
                    self.table(node,c,table_id)
                    fmt=QTextBlockFormat()
                    fmt.setProperty(GAP,2*table_id+2)
                    c.setBlockFormat(fmt)
                    previous=None
                    need_block=False
                elif node.tag in (qn("w:sdt"),qn("w:sdtContent"),qn("w:customXml"),qn("w:ins"),qn("w:moveTo")):
                    walk(node)
                    previous=None
        walk(parent)

    def table(self,node,c,tid):
        tab=Table(node,self.doc._body)
        rr,cc=len(tab.rows),len(tab.columns)
        if not rr or not cc:
            return
        fmt=QTextTableFormat()
        fmt.setProperty(TABLE_ID,tid)
        fmt.setCellPadding(4)
        fmt.setCellSpacing(0)
        fmt.setBorder(0.7)
        fmt.setBorderBrush(QColor("#8292a3"))
        fmt.setBorderCollapse(True)
        widths=[col.width or 1 for col in tab.columns]
        fmt.setWidth(QTextLength(QTextLength.PercentageLength,100))
        fmt.setColumnWidthConstraints([QTextLength(QTextLength.PercentageLength,100*w/sum(widths)) for w in widths])
        table=c.insertTable(rr,cc,fmt)
        self.tables[tid]=table
        positions=defaultdict(list)
        for ri,row in enumerate(tab.rows):
            for ci,cell in enumerate(row.cells,row.grid_cols_before):
                positions[cell._tc].append((ri,ci))
        for tc,points in positions.items():
            r,k=points[0]
            rr2,cc2=points[-1]
            if rr2>r or cc2>k:
                table.mergeCells(r,k,rr2-r+1,cc2-k+1)
        from wallfice.editors.word_paragraph import table_edges,applied_edges,child,val
        defaults=table_edges(tab)
        from PySide6.QtGui import QTextFrameFormat
        for tc,points in positions.items():
            cell=table.cellAt(*points[0])
            cell_fmt=cell.format().toTableCellFormat()
            color=val(child(child(tc,"tcPr"),"shd"),"fill")
            if len(color)==6 and QColor("#"+color).isValid():cell_fmt.setBackground(QColor("#"+color))
            for side,(kind,color,size) in applied_edges(defaults,tc,points[0],points[-1],rr,cc).items():
                name=side.title()
                getattr(cell_fmt,"set"+name+"Border")(0 if kind in ("nil","none") else size*96/72)
                getattr(cell_fmt,"set"+name+"BorderStyle")({"dashed":QTextFrameFormat.BorderStyle_Dashed,"double":QTextFrameFormat.BorderStyle_Double,
                    "dotted":QTextFrameFormat.BorderStyle_Dotted,"nil":QTextFrameFormat.BorderStyle_None,
                    "none":QTextFrameFormat.BorderStyle_None}.get(kind,QTextFrameFormat.BorderStyle_Solid))
                getattr(cell_fmt,"set"+name+"BorderBrush")(QColor(color))
            cell.setFormat(cell_fmt)
            fill=tc.find("./"+qn("w:tcPr")+"/"+qn("w:shd"))
            if fill is not None:
                color=QColor("#"+fill.get(qn("w:fill"),""))
                if color.isValid():
                    style=cell.format()
                    style.setBackground(color)
                    cell.setFormat(style)
            self.container(tc,cell.firstCursorPosition())
        end=table.lastCursorPosition()
        end.movePosition(QTextCursor.NextCharacter)
        c.setPosition(end.position())

    def paragraph(self,c,p,i,region):
        from .word_canvas import ORIGIN,STYLE,ALIGNS,RUN,OBJECT,char_format,properties,signature
        from wallfice.editors.word_paragraph import edges
        from .word_lists import apply_list_display
        fmt=QTextBlockFormat()
        fmt.setProperty(ORIGIN,i+1)
        fmt.setProperty(REGION,region+1)
        key=p._p.style
        if key not in self.styles:
            self.styles[key]=p.style
        style=self.styles[key]
        fmt.setProperty(STYLE,style.name if style else "Normal")
        fmt.setAlignment(ALIGNS.get(p.alignment,Qt.AlignLeft))
        pf=p.paragraph_format
        sp=style.paragraph_format if style else None
        def inherited(name):
            value=getattr(pf,name)
            return getattr(sp,name) if value is None and sp is not None else value
        for key,setter in (("left_indent",fmt.setLeftMargin),("right_indent",fmt.setRightMargin),
                ("first_line_indent",fmt.setTextIndent),("space_before",fmt.setTopMargin),("space_after",fmt.setBottomMargin)):
            v=inherited(key)
            setter(v.pt*96/72 if v is not None else (6 if key=="space_after" else 0))
        spacing=inherited("line_spacing")
        if isinstance(spacing,float):
            fmt.setLineHeight(spacing*100,QTextBlockFormat.ProportionalHeight.value)
        elif hasattr(spacing,"pt"):
            fmt.setLineHeight(spacing.pt*96/72,QTextBlockFormat.FixedHeight.value)
        borders,shade=edges(p)
        if shade:
            fmt.setBackground(QColor(shade))
        if borders:
            import json
            fmt.setProperty(EDGE_DATA,json.dumps(borders))
            fmt.setBottomMargin(max(4,fmt.bottomMargin()))
        if self.section_break or inherited("page_break_before"):
            fmt.setPageBreakPolicy(QTextFormat.PageBreak_AlwaysBefore)
        self.section_break=False
        c.setBlockFormat(fmt)
        if i in self.labels:
            apply_list_display(c,self.labels[i],self.lists)
        self.index_map[c.blockNumber()]=i
        from wallfice.editors.word_features import inline_parts
        for typ,el in inline_parts(p):
            if typ=="text":
                run=Run(el,p)
                token=len(self.originals)+1
                cf=char_format(run,p,self.defaults)
                self.originals[token]=properties(cf)
                self.templates[token]=el
                cf.setProperty(RUN,token)
                c.insertText(run.text.replace("\n","\u2028"),cf)
                continue
            token=len(self.objects)+1
            self.objects[token]=el
            invisible=typ=="break" or el.tag in (qn("w:bookmarkStart"),qn("w:bookmarkEnd"),qn("w:proofErr"),
                qn("w:commentRangeStart"),qn("w:commentRangeEnd")) or any(v.tag in (
                qn("w:fldChar"),qn("w:instrText"),qn("w:lastRenderedPageBreak"),qn("w:commentReference")) for v in el)
            word_objects.insert(c,el,self.doc,token,OBJECT,invisible=invisible)
            c.setCharFormat(QTextCharFormat())
            if typ=="break":
                self.signatures[i].append(signature(c.block()))
                cont=QTextBlockFormat(fmt)
                cont.setProperty(JOIN,True)
                cont.setPageBreakPolicy(QTextFormat.PageBreak_AlwaysBefore)
                c.insertBlock(cont,QTextCharFormat())
                self.index_map[c.blockNumber()]=i
        self.signatures[i].append(signature(c.block()))
        sect=p._p.find("./"+qn("w:pPr")+"/"+qn("w:sectPr"))
        if sect is not None:
            self.section_starts.append(i+1)
            idx=len(self.section_starts)-1
            self.section_break=idx>=len(self.section_groups) or self.section_groups[idx]!=self.section_groups[idx-1]

    def index(self,block):
        from .word_canvas import ORIGIN
        return self.index_map.get(block.blockNumber(),max(0,int(block.blockFormat().property(ORIGIN) or 1)-1))

    def block(self,index):
        qdoc=self.canvas.document()
        for number,i in self.index_map.items():
            if i==index:
                return qdoc.findBlockByNumber(number)
        return qdoc.begin()

    def serialize(self):
        from .word_canvas import ORIGIN, signature
        result=word.load(self.base)
        paras=word.paragraphs(result)
        tables=list(result.element.body.iter(qn("w:tbl")))
        blocks=defaultdict(list)
        gaps=defaultdict(list)
        seen_tables=set()
        block=self.canvas.document().begin()
        while block.isValid():
            bf=block.blockFormat()
            t=QTextCursor(block).currentTable()
            if t:
                seen_tables.add(t.format().property(TABLE_ID))
            r=bf.property(REGION)
            gap=bf.property(GAP)
            if r:
                blocks[int(r)-1].append(block)
            elif gap:
                if block.text():
                    gaps[int(gap)].append(block)
            elif self.regions:
                blocks[0].append(block)
            block=block.next()
        block_nodes={}
        for rid,indices in enumerate(self.regions):
            anchor=paras[indices[0]]._p
            origs=[paras[x]._p for x in indices]
            used=set()
            groups=[]
            for b in blocks[rid]:
                origin=int(b.blockFormat().property(ORIGIN) or (indices[0]+1))-1
                if origin not in self.signatures:
                    origin=indices[0]
                if b.blockFormat().property(JOIN) and groups and groups[-1][0]==origin and self.ends_in_break(groups[-1][1][-1]):
                    groups[-1][1].append(b)
                else:
                    groups.append((origin,[b]))
            for origin,pieces in groups:
                if origin not in used and [signature(b) for b in pieces]==self.signatures[origin]:
                    out=deepcopy(paras[origin]._p)
                elif self.tracking and origin not in used and word.simple(paras[origin]):
                    value="\n".join(b.text().replace("\u2028","\n") for b in pieces)
                    word.edit(result,next(j for j,p in enumerate(word.paragraphs(result)) if p._p is paras[origin]._p),value,True)
                    out=deepcopy(paras[origin]._p)
                else:
                    out=self.paragraph_xml(paras[origin],pieces,origin in used)
                used.add(origin)
                anchor.addprevious(out)
                for b in pieces:
                    block_nodes[b.blockNumber()]=out
            for el in origs:
                el.getparent().remove(el)
        for gap,pieces in gaps.items():
            tid=(gap-1)//2
            anchor=tables[tid]
            for b in pieces:
                out=self.paragraph_xml(None,[b],False)
                if gap%2:
                    anchor.addprevious(out)
                else:
                    anchor.addnext(out)
                    anchor=out
                block_nodes[b.blockNumber()]=out
        for tid,table in reversed(list(enumerate(tables))):
            if tid in self.tables and tid not in seen_tables and table.getparent() is not None:
                table.getparent().remove(table)
        for tc in result.element.body.iter(qn("w:tc")):
            if not len(tc) or tc[-1].tag not in (qn("w:p"),qn("w:sdt")):
                tc.append(word.OxmlElement("w:p"))
        if not word.paragraphs(result):
            result.add_paragraph()
        index_by_node={p._p:i for i,p in enumerate(word.paragraphs(result))}
        self.index_map={n:index_by_node[el] for n,el in block_nodes.items() if el in index_by_node}
        return result

    def paint_margins(self,painter,offset):
        if not self.has_margins:
            return
        from bisect import bisect_right
        from .word_paper import lengths,margin_document
        surface=self.canvas
        h=surface.paper_size.height()
        total=surface.document().pageCount()
        first_page=max(0,int(offset/h))
        last_page=min(total-1,int((offset+surface.viewport().height())/h))
        starts=[0]
        from .word_canvas import ORIGIN
        block=surface.document().begin()
        wanted=set(self.section_starts[1:])
        if wanted:
            while block.isValid():
                origin=int(block.blockFormat().property(ORIGIN) or 0)-1
                if origin in wanted:
                    y=surface.cursorRect(QTextCursor(block)).top()+offset
                    starts.append(int(y/h))
                    wanted.remove(origin)
                block=block.next()
                if not wanted:
                    break
        for n in range(first_page,last_page+1):
            sec=max(0,min(len(self.doc.sections)-1,bisect_right(starts,n)-1))
            section=self.doc.sections[sec]
            width,_,left,right,*_=lengths(section)
            first=n==starts[sec] and section.different_first_page_header_footer
            even=(n+1)%2==0 and self.doc.settings.odd_and_even_pages_header_footer
            variant="first_page_" if first else "even_page_" if even else ""
            for kind in ("header","footer"):
                key=sec,variant,kind,n,total
                if key not in self.margin_cache:
                    if len(self.margin_cache)>32:
                        self.margin_cache.clear()
                    self.margin_cache[key]=margin_document(self.doc,getattr(section,variant+kind),
                                                           n+1,total,width-left-right)
                text=self.margin_cache[key]
                if text is None:
                    continue
                distance=getattr(section,kind+"_distance")
                distance=distance.inches*96 if distance is not None else 42
                y=n*h-offset+(distance if kind=="header" else h-distance-text.size().height())
                painter.save()
                painter.translate((surface.paper_size.width()-width)/2+left-surface.horizontalScrollBar().value(),y)
                text.drawContents(painter)
                painter.restore()

    def ends_in_break(self,b):
        from .word_canvas import OBJECT
        it=b.begin()
        obj=None
        while not it.atEnd():
            obj=self.objects.get(it.fragment().charFormat().property(OBJECT))
            it+=1
        return obj is not None and any(br.get(qn("w:type")) in ("page","column") for br in obj.iter(qn("w:br")))

    def paragraph_xml(self,template,blocks,duplicate):
        from .word_canvas import RUN,OBJECT,STYLE,ALIGNS,properties,set_differences,enum_value
        out=word.OxmlElement("w:p") if template is None else deepcopy(template._p)
        for child in list(out):
            if child.tag!=qn("w:pPr"):
                out.remove(child)
        if duplicate:
            out.attrib.clear()
            for section in list(out.iter(qn("w:sectPr"))):
                section.getparent().remove(section)
        p=Paragraph(out,self.doc._body)
        bf=blocks[0].blockFormat()
        sty=bf.property(STYLE) or "Normal"
        if not template or template.style.name!=sty:
            p.style=sty
        if not template or enum_value(bf.alignment())!=enum_value(ALIGNS.get(template.alignment,Qt.AlignLeft)):
            p.alignment=next((v for v,a in ALIGNS.items() if enum_value(bf.alignment())&enum_value(a)),None)
        for b in blocks:
            it=b.begin()
            while not it.atEnd():
                frag=it.fragment()
                it+=1
                fmt=frag.charFormat()
                obj=self.objects.get(fmt.property(OBJECT))
                if fmt.isImageFormat() and obj is not None:
                    for _ in frag.text():
                        copy=deepcopy(obj)
                        size=fmt.property(RESIZE)
                        if size:
                            word_objects.set_dimensions(copy,*size)
                        place=fmt.property(PLACEMENT)
                        if place:word_objects.place(copy,*place)
                        out.append(copy)
                else:
                    token=int(fmt.property(RUN) or 0)
                    el=word.styled_run(frag.text().replace("\u2028","\n"),self.templates.get(token))
                    out.append(el)
                    original=self.originals.get(token) or properties(QTextCharFormat())
                    set_differences(Run(el,p),fmt,original)
        return out
