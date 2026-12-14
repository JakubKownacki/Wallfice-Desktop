"""Paint indivisible DOCX objects in the editing surface."""
from docx.oxml.ns import qn
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QTextDocument, QTextImageFormat


def image_for(element, doc):
    drawing = next(element.iter(qn("a:blip")), None)
    if drawing is not None:
        part = doc.part.related_parts.get(drawing.get(qn("r:embed")))
        if part is not None:
            img = QImage.fromData(part.blob)
            if not img.isNull():
                return img.scaled(1600,1600,Qt.KeepAspectRatio,Qt.SmoothTransformation) if max(img.width(),img.height())>1600 else img
    label = "".join(t.text or "" for t in element.iter(qn("w:t")))
    if element.tag==qn("m:oMath"):
        from wallfice.editors.word_features import equation_text
        label=equation_text(element)
    if not label:
        ref = element.find(qn("w:footnoteReference"))
        br = element.find(qn("w:br"))
        if ref is not None:
            label = "[" + ref.get(qn("w:id"), "") + "]"
        elif br is not None:
            label = "Podział kolumny" if br.get(qn("w:type")) == "column" else "Podział strony"
        else:
            label = "Obraz" if drawing is not None else "Pole"
    font = QFont("Calibri", 11)
    link = element.tag == qn("w:hyperlink")
    font.setUnderline(link)
    measure = QFontMetrics(font)
    label = measure.elidedText(label, Qt.ElideRight, 500)
    image = QImage(measure.horizontalAdvance(label)+6, measure.height()+2, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent if link else QColor("#eaf1f8"))
    painter = QPainter(image)
    painter.setFont(font)
    painter.setPen(QColor("#175790"))
    painter.drawText(image.rect(), Qt.AlignCenter, label)
    painter.end()
    return image


def dimensions(element):
    if next(element.iter(qn("pic:pic")),None) is None:
        return None
    ext=next(element.iter(qn("wp:extent")),None)
    if ext is None:
        return None
    w,h=int(ext.get("cx",0)),int(ext.get("cy",0))
    return (w,h) if w>0 and h>0 else None


def set_dimensions(element,width,height):
    pic=next(element.iter(qn("pic:pic")),None)
    ext=next(element.iter(qn("wp:extent")),None)
    if pic is None or ext is None:
        raise ValueError("Zaznacz zdjęcie w tekście.")
    inner=pic.find("./"+qn("pic:spPr")+"/"+qn("a:xfrm")+"/"+qn("a:ext"))
    for v in (ext,inner):
        if v is not None:
            v.set("cx",str(int(width)))
            v.set("cy",str(int(height)))


def insert(cursor, element, doc, token, prop, invisible=False):
    url = QUrl("wallfice-object:" + str(token))
    if invisible:
        img=QImage(1,1,QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
    else:
        img=image_for(element,doc)
    cursor.document().addResource(QTextDocument.ImageResource, url, img)
    fmt=QTextImageFormat()
    fmt.setName(url.toString())
    size=dimensions(element) if not invisible else None
    fmt.setWidth(size[0]/9525 if size else img.width())
    fmt.setHeight(size[1]/9525 if size else img.height())
    fmt.setProperty(prop,token)
    cursor.insertImage(fmt)

def place(element,mode,x,y,description):
    """Update just the WordprocessingDrawing container, preserving the original image relationship."""
    from docx.oxml import OxmlElement
    old=next((v for v in element.iter() if v.tag in (qn("wp:inline"),qn("wp:anchor"))),None)
    if old is None or old.find(qn("wp:extent")) is None:raise ValueError("Ten obraz nie ma obsługiwanej ramki.")
    floating=mode!="inline"
    new=OxmlElement("wp:anchor" if floating else "wp:inline")
    def add(tag,**attrs):
        el=OxmlElement("wp:"+tag)
        for k,v in attrs.items():el.set(k,str(v))
        new.append(el)
        return el
    for edge in "TBLR":new.set("dist"+edge,"72000" if floating else "0")
    if floating:
        new.attrib.update(dict(simplePos="0",relativeHeight=old.get("relativeHeight","251658240"),
            behindDoc="1" if mode=="behind" else "0",locked="0",layoutInCell="1",allowOverlap="1"))
        add("simplePos",x=0,y=0)
        for axis,value,ref in (("H",x,"column"),("V",y,"paragraph")):
            pos=add("position"+axis,relativeFrom=ref)
            offset=OxmlElement("wp:posOffset")
            offset.text=str(round(float(value)*360000))
            pos.append(offset)
    for k in ("extent","effectExtent"):
        node=old.find(qn("wp:"+k))
        if node is not None:new.append(node)
    if mode=="square":add("wrapSquare",wrapText="bothSides")
    elif mode=="above":add("wrapTopAndBottom")
    elif floating:add("wrapNone")
    for tag in ("wp:docPr","wp:cNvGraphicFramePr","a:graphic"):
        node=old.find(qn(tag))
        if node is not None:
            if tag=="wp:docPr":node.set("descr",description)
            new.append(node)
    old.getparent().replace(old,new)
