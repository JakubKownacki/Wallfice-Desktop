"""Portable formatted view of common body, table and image content."""
import base64
from html import escape
import re
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph


def content(doc, nodes=None, owner=None, page_number=None, total_pages=None, margins=True):
    parts=['<html><body style="font-family:Calibri,Arial;color:#203243">']
    from .word_paragraph import edges,list_labels,cell_edges
    from .word import paragraphs
    paras=paragraphs(doc) if owner is None or owner is doc.part else []
    labels={paras[i]._p:info[3] for i,info in list_labels(doc,paras).items()}
    images={}
    counters={}
    def block(node,owner):
        kind=node.tag
        if kind==qn("w:p"):
            p=Paragraph(node,doc._body)
            style=p.style.name if p.style else "Normal"
            tag={"Title":"h1","Subtitle":"h3","Heading 1":"h2","Heading 2":"h3","Heading 3":"h4"}.get(style,"p")
            prefix=escape(labels[node])+"\u00a0 " if node in labels else ""
            align={"CENTER":"center","RIGHT":"right","JUSTIFY":"justify"}.get(str(p.alignment).split()[0] if p.alignment else "","left")
            css = []
            fmt = p.paragraph_format
            for key, prop in (("space_before","margin-top"),("space_after","margin-bottom"),("left_indent","margin-left"),
                              ("right_indent","margin-right"),("first_line_indent","text-indent")):
                v = getattr(fmt, key)
                if v is None and p.style:
                    v = getattr(p.style.paragraph_format,key)
                if v is not None:
                    css.append(f"{prop}:{v.pt}pt")
            if isinstance(fmt.line_spacing, float):
                css.append(f"line-height:{int(fmt.line_spacing*100)}%")
            if p.style:
                for key, prop in (("name","font-family"),("size","font-size")):
                    v = getattr(p.style.font, key)
                    if key == "size" and v is not None:
                        css.append(f"{prop}:{v.pt}pt")
                    elif key == "name" and v and re.fullmatch(r"[\w -]{1,60}", v):
                        css.append(f"{prop}:{v}")
                if p.style.font.color.rgb is not None:
                    css.append("color:#"+str(p.style.font.color.rgb))
            inline = escape(";".join(css), quote=True)
            result=f'<{tag} align="{align}" style="{inline}">'+prefix+("".join(block(n,owner) for n in node) or "&nbsp;")+f'</{tag}>'
            border,shade=edges(p)
            if border or shade:
                prev,nxt=node.getprevious(),node.getnext()
                before=prev is not None and prev.tag==qn("w:p") and edges(Paragraph(prev,doc._body))[0]==border
                after=nxt is not None and nxt.tag==qn("w:p") and edges(Paragraph(nxt,doc._body))[0]==border
                decorations=["background-color:"+shade] if shade else []
                for side in ("left","right","top","bottom"):
                    source=("between" if after else side) if side=="bottom" else side
                    item=border.get(source)
                    if item and not (before and side=="top"):
                        kind,color,size=item
                        line={"dotted":"dotted","dashed":"dashed"}.get(kind,"solid")
                        decorations.append(f"border-{side}:{size}pt {line} {color}")
                result='<table width="100%" cellspacing="0" cellpadding="3"><tr><td style="'+escape(";".join(decorations),quote=True)+'">'+result+'</td></tr></table>'
            return result
        if kind==qn("w:tbl"):
            from docx.table import Table
            table=Table(node,doc._body)
            cells={}
            rows=list(table.rows)
            for i,row in enumerate(rows):
                for j,cell in enumerate(row.cells,row.grid_cols_before):
                    cells.setdefault(cell._tc,[]).append((i,j))
            by_row=[[] for row in rows]
            for tc,positions in cells.items():
                top,left=positions[0]
                bottom,right=positions[-1]
                shade=tc.find("./"+qn("w:tcPr")+"/"+qn("w:shd"))
                fill=shade.get(qn("w:fill"),"") if shade is not None else ""
                color=' bgcolor="#'+fill+'"' if re.fullmatch(r"[a-fA-F0-9]{6}",fill) else ""
                edge_css=[]
                for side,(kind,tint,size) in cell_edges(tc).items():
                    line={"nil":"none","none":"none","dashed":"dashed","dotted":"dotted"}.get(kind,"solid")
                    edge_css.append(f"border-{side}:{size}pt {line} {tint}")
                if edge_css:
                    color+=' style="'+escape(";".join(edge_css),quote=True)+'"'
                cell_html="".join(block(child,owner) for child in tc)
                by_row[top].append((left,f'<td rowspan="{bottom-top+1}" colspan="{right-left+1}"{color}>'+cell_html+'</td>'))
            rendered=[]
            for i,row in enumerate(rows):
                before="<td></td>"*row.grid_cols_before
                after="<td></td>"*row.grid_cols_after
                line="<tr>"+before+"".join(v for _,v in sorted(by_row[i]))+after+"</tr>"
                if i==0 and row._tr.find("./"+qn("w:trPr")+"/"+qn("w:tblHeader")) is not None:
                    line="<thead>"+line+"</thead>"
                rendered.append(line)
            return '<table cellspacing="0" cellpadding="5" border="1" style="border-color:#a6bac4">'+"".join(rendered)+"</table>"
        if kind in (qn("w:tr"),qn("w:tc")):
            tag="tr" if kind==qn("w:tr") else "td"
            return "<"+tag+">"+"".join(block(n,owner) for n in node)+"</"+tag+">"
        if kind==qn("w:r"):
            inner="".join(block(n,owner) for n in node)
            props=node.find(qn("w:rPr"))
            if props is not None:
                for key,tag in (("b","b"),("i","i"),("u","u"),("strike","s")):
                    prop=props.find(qn("w:"+key))
                    if prop is not None and prop.get(qn("w:val")) not in ("0","false","none"):
                        inner=f"<{tag}>"+inner+f"</{tag}>"
                css=[]
                color=props.find(qn("w:color"))
                if color is not None and re.fullmatch(r"[a-fA-F0-9]{6}",color.get(qn("w:val"),"")):
                    css.append("color:#"+color.get(qn("w:val")))
                size=props.find(qn("w:sz"))
                if size is not None and size.get(qn("w:val"),"").isdigit():
                    css.append("font-size:"+str(int(size.get(qn("w:val")))/2)+"pt")
                fonts=props.find(qn("w:rFonts"))
                family=fonts.get(qn("w:ascii"),"") if fonts is not None else ""
                if re.fullmatch(r"[\w -]{1,60}",family):
                    css.append("font-family:"+family)
                hl=props.find(qn("w:highlight"))
                colors={"yellow":"yellow","green":"lime","cyan":"cyan","magenta":"magenta"}
                if hl is not None and hl.get(qn("w:val")) in colors:
                    css.append("background-color:"+colors[hl.get(qn("w:val"))])
                vertical=props.find(qn("w:vertAlign"))
                if vertical is not None and vertical.get(qn("w:val")) in ("superscript","subscript"):
                    vtag="sup" if vertical.get(qn("w:val"))=="superscript" else "sub"
                    inner=f"<{vtag}>{inner}</{vtag}>"
                if css: inner='<span style="'+escape(";".join(css),quote=True)+'">'+inner+'</span>'
            return inner
        if kind==qn("w:fldSimple") and page_number is not None:
            code=(node.get(qn("w:instr")) or "").strip().split()
            if code and code[0].upper() in ("PAGE","NUMPAGES"):
                return str(page_number if code[0].upper()=="PAGE" else total_pages)
        if kind==qn("m:oMath"):
            from .word_features import equation_text
            return "<i>"+escape(equation_text(node))+"</i>"
        if kind==qn("w:footnoteReference"):
            return "<sup>"+escape(node.get(qn("w:id"),""))+"</sup>"
        if kind in (qn("w:ins"),qn("w:del"),qn("w:hyperlink"),qn("w:fldSimple"),qn("w:sdt"),qn("w:sdtContent")):
            tag={qn("w:ins"):"u",qn("w:del"):"s"}.get(kind,"span")
            return f"<{tag}>"+"".join(block(n,owner) for n in node)+f"</{tag}>"
        if kind in (qn("w:t"),qn("w:delText")):return escape(node.text or "")
        if kind==qn("w:tab"):return "&emsp;"
        if kind==qn("w:br"):return '<p style="page-break-before:always"></p>' if node.get(qn("w:type")) in ("page","column") else "<br>"
        if kind==qn("w:drawing"):
            blip=next(node.iter(qn("a:blip")),None)
            relid=blip.get(qn("r:embed")) if blip is not None else None
            if relid and relid in owner.related_parts:
                pic=owner.related_parts[relid]
                if pic.content_type in ("image/png","image/jpeg","image/gif"):
                    key=str(pic.partname)
                    if key not in images:
                        from PIL import Image
                        from io import BytesIO
                        try:
                            with Image.open(BytesIO(pic.blob)) as im:
                                im.thumbnail((640,600))
                                buf=BytesIO()
                                im.convert("RGBA").save(buf,"PNG")
                            images[key]="data:image/png;base64,"+base64.b64encode(buf.getvalue()).decode("ascii")
                        except (OSError,ValueError,Image.DecompressionBombError):
                            return "[Obraz]"
                    extent=next(node.iter(qn("wp:extent")),None)
                    size=""
                    if extent is not None:
                        w,h=(max(1,round(int(extent.get(k))/9525)) for k in ("cx","cy"))
                        size=f' width="{w}" height="{h}"'
                    return '<img'+size+' src="'+images[key]+'">'
            return "[Obraz]"
        return ""
    def margin(section,side):
        get=getattr(section,side)
        if get.is_linked_to_previous:return ""
        return "".join(block(n,get.part) for n in get._element)
    if margins:
        parts.append(margin(doc.sections[0],"header"))
    parts.extend(block(n,owner or doc.part) for n in (doc.element.body if nodes is None else nodes))
    if margins:
        parts.append(margin(doc.sections[-1],"footer"))
    parts.append("</body></html>")
    return "".join(parts)
