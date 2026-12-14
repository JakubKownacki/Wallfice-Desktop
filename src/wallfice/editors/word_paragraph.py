"""Native paragraph borders, shading and numbering definitions in WordprocessingML."""
from collections import defaultdict
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from .word_features import node

SIDES=("top","left","bottom","right","between")
BULLETS={"Kropka":"•","Kółko":"○","Kwadrat":"▪"}
FORMATS={"Liczby":"decimal","Małe litery":"lowerLetter","Wielkie litery":"upperLetter","Rzymskie":"upperRoman"}


def child(parent, name):
    return parent.find(qn("w:"+name)) if parent is not None else None


def val(el,key="val",fallback=""):
    return el.get(qn("w:"+key),fallback) if el is not None else fallback


def edges(p):
    props=p._p.pPr
    border=child(props,"pBdr")
    shade=val(child(props,"shd"),"fill")
    borders={}
    if border is not None:
        for side in SIDES:
            el=child(border,side)
            kind=val(el)
            if kind not in ("","nil","none"):
                color=val(el,"color","auto")
                borders[side]=(kind,"#334155" if color=="auto" else "#"+color,int(val(el,"sz","8"))/8)
    return borders,"#"+shade if len(shade)==6 else None


def border(p, mode, color, size, style):
    pr=p._p.get_or_add_pPr()
    el=child(pr,"pBdr")
    if el is None:
        el=node("pBdr")
        pr.insert_element_before(el,"w:shd","w:tabs","w:spacing","w:ind","w:jc","w:rPr","w:sectPr")
    if mode in SIDES:
        active={k for k in SIDES if val(child(el,k)) not in ("","nil","none")}
        active.add(mode)
        existing={k:child(el,k) for k in active if k!=mode}
    else:
        active={"all":set(SIDES),"outside":set(SIDES[:-1]),"inside":{"between"},"none":set()}[mode]
        existing={}
    for v in list(el):
        el.remove(v)
    for k in SIDES:
        if k in existing:
            el.append(existing[k])
        elif k in active:
            el.append(node(k,val=style,sz=round(size*8),space=2,color=color.lstrip("#").upper()))
        else:
            el.append(node(k,val="nil"))


def shading(p,color):
    pr=p._p.get_or_add_pPr()
    old=child(pr,"shd")
    if old is not None:
        pr.remove(old)
    pr.insert_element_before(node("shd",val="clear",fill=color.lstrip("#").upper() if color else "auto"),
                             "w:tabs","w:spacing","w:ind","w:jc","w:rPr","w:sectPr")


def set_num(p,num,level=0):
    np=p._p.get_or_add_pPr().get_or_add_numPr()
    np.get_or_add_ilvl().val=level
    np.get_or_add_numId().val=num


def definition(doc,kind):
    root=doc.part.numbering_part.element
    name="Wallfice "+kind
    found=next((a for a in root.findall(qn("w:abstractNum")) if val(child(a,"name"))==name),None)
    if found is None:
        aid=max([int(val(a,"abstractNumId")) for a in root.findall(qn("w:abstractNum"))]+[-1])+1
        found=node("abstractNum",abstractNumId=aid)
        found.extend([node("multiLevelType",val="multilevel"),node("name",val=name)])
        for ilvl in range(9):
            level=node("lvl",ilvl=ilvl)
            char=BULLETS.get(kind)
            pattern=char or ".".join("%"+str(n+1) for n in range(ilvl+1) if kind=="Wielopoziomowa" or n==ilvl)+"."
            level.extend([node("start",val=1),node("numFmt",val="bullet" if char else FORMATS.get(kind,"decimal")),
                          node("lvlText",val=pattern),node("lvlJc",val="left")])
            pp=node("pPr")
            pp.append(node("ind",left=720+ilvl*360,hanging=360))
            level.append(pp)
            if char:
                rp=node("rPr")
                rp.append(node("rFonts",ascii="Arial",hAnsi="Arial"))
                level.append(rp)
            found.append(level)
        root.insert_element_before(found,"w:num")
    else:
        aid=int(val(found,"abstractNumId"))
    return root,aid


def apply_list(doc,paras,indices,kind,restart=False):
    if kind=="Brak":
        for i in indices:
            set_num(paras[i],0)
        return
    root,aid=definition(doc,kind)
    ids={int(val(n,"numId")) for n in root.findall(qn("w:num")) if int(val(child(n,"abstractNumId")))==aid}
    current=None
    for i in (indices[0],indices[0]-1):
        if i>=0:
            num=int(val(child(child(paras[i]._p.pPr,"numPr"),"numId"),fallback="0"))
            if not restart and num in ids:
                current=num
                break
    if current is None:
        current=root.add_num(aid).numId
    for i in indices:
        np=child(paras[i]._p.pPr,"numPr")
        set_num(paras[i],current,int(val(child(np,"ilvl"),fallback="0")))


def number(n,fmt):
    if fmt in ("lowerLetter","upperLetter"):
        value=""
        while n>0:
            n,r=divmod(n-1,26)
            value=chr(65+r)+value
        return value.lower() if fmt=="lowerLetter" else value
    if fmt in ("lowerRoman","upperRoman") and 0<n<4000:
        value=""
        for step,letters in [(1000,"M"),(900,"CM"),(500,"D"),(400,"CD"),(100,"C"),(90,"XC"),(50,"L"),(40,"XL"),(10,"X"),(9,"IX"),(5,"V"),(4,"IV"),(1,"I")]:
            times,n=divmod(n,step)
            value+=letters*times
        return value.lower() if fmt=="lowerRoman" else value
    return str(n)


def list_labels(doc,paras):
    try:
        root=doc.part.numbering_part.element
    except (KeyError,NotImplementedError):
        return {}
    abstracts={val(a,"abstractNumId"):a for a in root.findall(qn("w:abstractNum"))}
    nums={val(n,"numId"):n for n in root.findall(qn("w:num"))}
    counters=defaultdict(dict)
    result={}
    styles={}
    for i,p in enumerate(paras):
        np=child(p._p.pPr,"numPr")
        if np is None and p._p.style:
            if p._p.style not in styles:
                styles[p._p.style]=child(p.style.element.pPr,"numPr") if p.style else None
            np=styles[p._p.style]
        num=val(child(np,"numId"))
        if num not in nums or num=="0":
            continue
        abstract=abstracts.get(val(child(nums[num],"abstractNumId")))
        if abstract is None:
            continue
        ilvl=int(val(child(np,"ilvl"),fallback="0"))
        lvls={int(val(l,"ilvl")):l for l in abstract.findall(qn("w:lvl"))}
        overrides={int(val(o,"ilvl")):o for o in nums[num].findall(qn("w:lvlOverride"))}
        for level,override in overrides.items():
            custom=child(override,"lvl")
            if custom is not None:
                lvls[level]=custom
        lvl=lvls.get(ilvl)
        if lvl is None:
            continue
        fmt=val(child(lvl,"numFmt"),fallback="decimal")
        pattern=val(child(lvl,"lvlText"),fallback="%1.")
        start=int(val(child(overrides.get(ilvl),"startOverride"),fallback=val(child(lvl,"start"),fallback="1")))
        counts=counters[num]
        for k in list(counts):
            if k>ilvl:
                del counts[k]
        counts[ilvl]=counts.get(ilvl,start-1)+1
        label=pattern
        for k in range(9):
            label=label.replace("%"+str(k+1),number(counts.get(k,1),val(child(lvls.get(k),"numFmt"))))
        if fmt=="bullet":
            label={"\uf0b7":"•","\uf0a7":"▪","o":"○"}.get(label,label)
        result[i]=(num,ilvl,fmt,label,counts[ilvl])
    return result


def table_edges(table):
    """Style inheritance, then direct table formatting. Cell formatting wins last."""
    layers=[];seen=set()
    style=table.style
    while style is not None and style.style_id not in seen:
        seen.add(style.style_id)
        layers.insert(0,child(style.element,"tblPr"))
        style=style.base_style
    layers.append(child(table._tbl,"tblPr"))
    result={}
    for layer in layers:
        borders=child(layer,"tblBorders")
        for side in ("top","left","bottom","right","insideH","insideV"):
            el=child(borders,side)
            if el is not None:
                color=val(el,"color","auto")
                result[side]=(val(el),"#8496a7" if color=="auto" else "#"+color,
                              int(val(el,"sz","6"))/8)
    return result


def applied_edges(defaults,tc,first,last,rows,cols):
    top,left=first
    bottom,right=last
    names={"top":"top" if top==0 else "insideH","bottom":"bottom" if bottom==rows-1 else "insideH",
           "left":"left" if left==0 else "insideV","right":"right" if right==cols-1 else "insideV"}
    result={side:defaults[name] for side,name in names.items() if name in defaults}
    result.update(cell_edges(tc))
    return result


def cell_edges(tc):
    explicit=child(child(tc,"tcPr"),"tcBorders")
    result={}
    if explicit is not None:
        for side in ("top","left","bottom","right"):
            el=child(explicit,side)
            if el is not None:
                c=val(el,"color",fallback="auto")
                result[side]=(val(el), "#8292a3" if c=="auto" else "#"+c,int(val(el,"sz",fallback="6"))/8)
    return result


def cell_border(table,region,mode,color,size,style):
    r0,c0,r1,c1=region
    cells=defaultdict(list)
    for r in range(r0,r1+1):
        for c in range(c0,c1+1):
            cells[table.cell(r,c)._tc].append((r,c))
    for tc,points in cells.items():
        pr=tc.get_or_add_tcPr()
        el=child(pr,"tcBorders")
        if el is None:
            el=node("tcBorders")
            pr.insert_element_before(el,"w:shd","w:noWrap","w:tcMar","w:vAlign")
        top,left=points[0]
        bottom,right=points[-1]
        on_edge={"top":top==r0,"left":left==c0,"bottom":bottom==r1,"right":right==c1}
        for side,outer in on_edge.items():
            if mode in SIDES and side!=mode and mode!="between":
                continue
            show=mode in ("all",side) or (mode=="outside" and outer) or (mode=="inside" and not outer) or (mode=="between" and not outer and side in ("top","bottom"))
            old=child(el,side)
            if old is not None:
                el.remove(old)
            el.append(node(side,val=style,sz=round(size*8),color=color.lstrip("#").upper()) if show else node(side,val="nil"))
        el[:]=sorted(el,key=lambda v:("top","left","bottom","right").index(v.tag.split("}")[-1]) if v.tag.split("}")[-1] in ("top","left","bottom","right") else 10)
