"""Local document transformations. Keep the original file and unmodified OOXML parts."""
from io import BytesIO
from pathlib import Path
import re,zipfile
from . import speech

def languages():
    from . import lingua
    extra=set()
    for name,(size,_,pairs) in lingua.PACKS.items():
        p=speech.ROOT/name
        if p.is_file() and p.stat().st_size==size:extra.update(pairs.split())
    return [k for k in lingua.SOURCES if k in ('pl','en') or k+'_en' in extra],[k for k in lingua.LANGS if k in ('pl','en') or 'en_'+k in extra]

def text_ok(value):
    return any(c.isalpha() for c in value) and not re.fullmatch(r'(?i)\s*(?:https?://\S+|\S+@\S+|[=+].*|[A-Z]{1,3}\d+)\s*',value)

def chunks(line):
    while len(line)>330:
        n=max(line.rfind(k,0,320) for k in ('. ','? ','! '))
        if n<85:n=line.rfind(' ',0,320)
        if n<1:n=319
        yield line[:n+1]
        line=line[n+1:]
    if line:yield line

# Tokenising addresses into words changes their meaning. Keep them out of the
# model entirely, including when a link crosses several formatted Word runs.
_LITERAL = re.compile(
    r"(?i)(\r?\n|(?:https?://|www\.)[^\s<>\"«»]+|"
    r"(?<![\w.+%-])[\w.+%-]+@[\w.-]+\.[a-z]{2,63}\b|\{\{[^{}\n]{1,120}\}\})"
)


def _translation_parts(value):
    for i,part in enumerate(_LITERAL.split(value)):
        if i%2 or not text_ok(part):
            yield part,False
        else:
            for fragment in chunks(part):
                yield fragment,text_ok(fragment)


def translate_strings(strings,src,dst,stop,progress):
    from .lingua import multi
    if src==dst:raise ValueError('Wybierz inny język tłumaczenia.')
    groups=[list(_translation_parts(v)) for v in strings]
    keys=list(dict.fromkeys(x.strip() for group in groups for x,translate in group if translate))
    if not keys:raise ValueError('Brak tekstu do tłumaczenia. Dla skanu użyj najpierw OCR.')
    if sum(map(len,keys))>1500000:raise ValueError('Podziel materiał na mniejsze części.')
    values=multi(keys,src,[dst],stop,progress)[dst]
    if len(keys)!=len(values) or any(not v.strip() for v in values):raise ValueError('Niepełny wynik tłumaczenia.')
    lookup=dict(zip(keys,values))
    def part(piece):
        x,translate=piece
        if not translate:return x
        return x[:len(x)-len(x.lstrip())]+lookup[x.strip()].strip()+x[len(x.rstrip()):]
    return [''.join(map(part,g)) for g in groups]

def replace_runs(nodes,translated):
    old=[n.text or '' for n in nodes];size=sum(map(len,old))
    boundaries=[0]+[m.end() for m in re.finditer(r'\s+',translated)]+[len(translated)]
    n=at=0
    from bisect import bisect_left
    for i,node in enumerate(nodes):
        n+=len(old[i])
        target=len(translated)*n/size
        pos=bisect_left(boundaries,target)
        b=min(boundaries[max(0,pos-1):pos+1],key=lambda j:abs(j-target)) if i<len(nodes)-1 else len(translated)
        node.text=translated[at:b]
        if node.text.strip()!=node.text:node.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
        at=b

def translate(raw,suffix,src,dst,stop=lambda:False,progress=lambda t:None):
    from lxml import etree as xml
    if suffix=='.pdf':return pdf_translate(raw,src,dst,stop,progress)
    if suffix not in ('.docx','.pptx','.xlsx'):raise ValueError('Wybierz DOCX, PPTX, XLSX lub PDF.')
    buf=BytesIO();parts={};groups=[];texts=[]
    with zipfile.ZipFile(BytesIO(raw)) as z:
        if len(z.infolist())>10000 or sum(m.file_size for m in z.infolist())>320000000:
            raise ValueError('Zbyt duży dokument do tłumaczenia.')
        names=set()
        for info in z.infolist():
            name=info.filename
            if (name.casefold() in names or name.startswith('/') or '..' in name.split('/') or
                    chr(92) in name or ':' in name or info.flag_bits & 1):
                raise ValueError('Niejednoznaczna lub zaszyfrowana zawartość dokumentu. Zapisz czystą kopię.')
            names.add(name.casefold())
        if any(m.lower().startswith('_xmlsignatures/') for m in z.namelist()):
            raise ValueError('Do tłumaczenia użyj wersji sprzed podpisu cyfrowego.')
        for name in z.namelist():
            speech.check(stop)
            if not re.fullmatch(r'(?:word/(?:document|header\d*|footer\d*|footnotes|endnotes)|ppt/(?:slides/slide\d+|notesSlides/notesSlide\d+)|xl/(?:sharedStrings|worksheets/sheet\d+))\.xml',name):continue
            if z.getinfo(name).file_size>45000000:raise ValueError('Część dokumentu jest za duża.')
            tree=xml.fromstring(z.read(name),xml.XMLParser(resolve_entities=False,no_network=True,load_dtd=False))
            if tree.getroottree().docinfo.doctype:raise ValueError('Nieobsługiwany dokument.')
            seen=set()
            for n_group,group in enumerate(tree.iter('{*}p','{*}si','{*}is')):
                if n_group%512==0:speech.check(stop)
                nodes=[]
                def emit():
                    line=''.join(n.text or '' for n in nodes)
                    if text_ok(line):
                        texts.append(line);groups.append(list(nodes));parts[name]=tree
                    nodes.clear()
                link = None
                for n in group.iter():
                    if not isinstance(n.tag,str):continue
                    local=xml.QName(n).localname
                    if local in ('tab','br','fldChar','instrText','cr'):emit()
                    if local=='t' and n.text and n not in seen:
                        if next((a for a in n.iterancestors() if isinstance(a.tag,str) and xml.QName(a).localname in ('p','si','is')),None) is not group:continue
                        if any(xml.QName(a).localname in ('rPh','del','fld') for a in n.iterancestors()):continue
                        # Never move a word into or out of a clickable run when the
                        # translated sentence changes length. Keep one link intact
                        # even if Word split it into several runs for formatting.
                        parent_link=next((a for a in n.iterancestors() if
                            xml.QName(a).localname=='hyperlink'),None)
                        if parent_link is not link:
                            emit()
                            link=parent_link
                        nodes.append(n);seen.add(n)
                emit()
        translated=translate_strings(texts,src,dst,stop,progress)
        for nodes,value in zip(groups,translated,strict=True):
            speech.check(stop)
            replace_runs(nodes,value)
        progress('Zachowuję układ, tabele, ilustracje i formuły')
        with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as out:
            for info in z.infolist():
                speech.check(stop);name=info.filename
                if name in parts:
                    out.writestr(name,xml.tostring(parts[name],encoding='UTF-8',xml_declaration=True))
                else:
                    with z.open(info) as inp,out.open(name,'w') as dst_part:
                        while block:=inp.read(1024**2):
                            speech.check(stop)
                            dst_part.write(block)
    with zipfile.ZipFile(BytesIO(buf.getvalue())) as out:
        if out.testzip():raise ValueError('Nie udało się potwierdzić zapisu dokumentu.')
    return buf.getvalue()

def pdf_translate(raw,src,dst,stop,progress):
    """Keep the page image and add only translated or unchanged visible text."""
    import pdfplumber,pypdfium2 as pdfium
    from PIL import Image,ImageDraw,ImageFont
    from pypdf import PdfWriter,PdfReader,Transformation
    pages=[];texts=[];layers=[]
    with pdfplumber.open(BytesIO(raw)) as doc:
        for i,page in enumerate(doc.pages):
            speech.check(stop);progress('Odczyt strony '+str(i+1))
            rows=[];last=None
            for w in page.extract_words():
                x,y,r,b=[float(w[k]) for k in ('x0','top','x1','bottom')]
                if last and abs(last[1]-y)<2 and -1<=x-last[2]<max(5,(b-y)*.83):
                    last[2]=r;last[3]=max(b,last[3]);last[4]+=' '+w['text']
                else:
                    last=[x,y,r,b,w['text']];rows.append(last)
            if len(rows)>15000:raise ValueError("Za dużo wierszy na stronie PDF.")
            pages.append(rows);texts.extend(r[4] for r in rows)
            page.close()
    values=iter(translate_strings(texts,src,dst,stop,progress))
    writer=PdfWriter()
    with pdfium.PdfDocument(raw) as doc:
        for i,rows in enumerate(pages):
            speech.check(stop);progress(f'Układ strony {i+1} z {len(pages)}')
            page=doc[i];w,h=page.get_size()
            scale=min(2.5,3200/max(h,w))
            im=page.render(scale=scale).to_pil().convert('RGB');draw=ImageDraw.Draw(im)
            layer=[];layers.append((i,layer))
            for x,y,r,b,original in rows:
                t=next(values)
                if t==original:
                    layer.append((t,(x/w,y/h,(r-x)/w,(b-y)/h)))
                    continue
                l,u,right,down=map(round,(x*scale,y*scale,r*scale,b*scale))
                if not (0<=l<right<=im.width and 0<=u<down<=im.height):raise ValueError('Nietypowa strona PDF. Zapisz najpierw kopię z poprawnym kadrem.')
                bg=im.getpixel((l,max(0,u-1)))
                fg='white' if sum(bg)<310 else '#182733'
                font=ImageFont.truetype(str(Path(__file__).parents[1]/'resources'/'DMSans_400Regular.ttf'),max(12,down-u))
                bb=font.getbbox(t)
                if bb[2]>50000:raise ValueError('Za długa linia w PDF.')
                strip=Image.new('RGB',(max(1,bb[2]-bb[0]+2),max(1,bb[3]-bb[1]+2)),bg)
                ImageDraw.Draw(strip).text((1-bb[0],1-bb[1]),t,font=font,fill=fg)
                strip.thumbnail((right-l,down-u),Image.Resampling.LANCZOS)
                draw.rectangle((l,u,right-1,down-1),fill=bg)
                yt=(u+down-strip.height)//2
                im.paste(strip,(l,yt))
                layer.append((t,(l/im.width,yt/im.height,strip.width/im.width,strip.height/im.height)))
            buf=BytesIO();im.save(buf,'PDF',resolution=72*scale,quality=95)
            writer.add_page(PdfReader(buf).pages[0])
            page.close()
    buf=BytesIO();writer.write(buf)
    from ..editors.pdf import searchable_pages
    progress('Dodaję tekst do wyszukiwania i kopiowania')
    return searchable_pages(buf.getvalue(),layers,lambda:speech.check(stop))

def signature(im):
    from PIL import Image,ImageOps,ImageChops,ImageFilter
    im=ImageOps.exif_transpose(im).convert('RGBA')
    im.thumbnail((1800,1000),Image.Resampling.LANCZOS)
    gray=ImageOps.grayscale(im)
    back=gray.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(6))
    diff=ImageChops.subtract(back,gray)
    alpha=ImageChops.lighter(diff.point(lambda x:max(0,min(255,(x-14)*4))),gray.point(lambda x:max(0,min(255,(120-x)*4))))
    alpha=ImageChops.multiply(alpha,im.getchannel('A'))
    if not alpha.getbbox():raise ValueError('Nie widać podpisu. Wybierz ciemny podpis na jasnym papierze.')
    im.putalpha(alpha)
    return im.crop(alpha.getbbox())

def pdf_signature(data,index,box,png):
    from PIL import Image
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject,NameObject as N,NumberObject as I,DecodedStreamObject,ArrayObject
    from ..editors import pdf
    w=PdfWriter(clone_from=pdf.reader(data));page=w.pages[index]
    pic=Image.open(BytesIO(png),formats=('PNG',))
    if pic.width*pic.height>5000000:raise ValueError('Zmniejsz obraz podpisu.')
    pic=pic.convert('RGBA')
    def layer(im,space,mask=None):
        stream=DecodedStreamObject();stream.set_data(im.tobytes())
        stream.update({N('/Type'):N('/XObject'),N('/Subtype'):N('/Image'),N('/Width'):I(im.width),N('/Height'):I(im.height),N('/BitsPerComponent'):I(8),N('/ColorSpace'):N('/Device'+space)})
        if mask:stream[N('/SMask')]=mask
        return w._add_object(stream.flate_encode())
    mask=layer(pic.getchannel('A'),'Gray')
    resources=DictionaryObject(page.get('/Resources',DictionaryObject()).get_object())
    objects=DictionaryObject(resources.get('/XObject',DictionaryObject()).get_object())
    name='/WFSignature'+str(len(objects))
    while name in objects:name+='X'
    objects[N(name)]=layer(pic.convert('RGB'),'RGB',mask)
    resources[N('/XObject')]=objects;page[N('/Resources')]=resources
    l,b,r,t=map(float,box)
    scale=min((r-l)/pic.width,(t-b)/pic.height)
    if scale<=0:raise ValueError('Zaznacz obszar na stronie.')
    a,h=pic.width*scale,pic.height*scale
    stream=DecodedStreamObject()
    stream.set_data(f'q {a:.4f} 0 0 {h:.4f} {(l+r-a)/2:.4f} {(b+t-h)/2:.4f} cm {name} Do Q'.encode())
    prev=page.get_contents()
    if prev is not None:stream.set_data(b'q\n'+prev.get_data()+b'\nQ\n'+stream.get_data())
    page[N("/Contents")]=w._add_object(stream)
    return pdf.saved(w)

def sheets(paths,layout,margin,economy,stop,progress):
    """Readable A4 contact sheets, tiled posters and saddle-stitched booklets."""
    from . import quick
    from PIL import Image,ImageOps,ImageEnhance
    from pypdf import PdfReader,PdfWriter
    pages=quick.pages(paths)
    if not pages or len(pages)>120:raise ValueError('Wybierz od 1 do 120 stron lub zdjęć.')
    side=layout=='book'
    grid={'single':(1,1),'two':(1,2),'four':(2,2),'six':(2,3),'nine':(3,3),'book':(2,1),'poster':(1,1)}[layout]
    cols,rows=grid;count=cols*rows
    if layout=='poster':
        if len(pages)!=1:raise ValueError('Na plakat wybierz jedno zdjęcie lub jednostronicowy PDF.')
        sets=[[0]]*4
    elif side:
        m=((len(pages)+3)//4)*4
        sets=[pair for i in range(0,m//2,2) for pair in ([m-i-1,i],[i+1,m-i-2])]
    else:sets=[range(i,min(len(pages),i+count)) for i in range(0,len(pages),count)]
    w,h=(2339,1654) if side else (1654,2339)
    pad=round(200*margin/25.4);gap=22 if not side else 2*pad
    cw,ch=(w-2*pad-(cols-1)*gap)//cols,(h-2*pad-(rows-1)*gap)//rows
    writer=PdfWriter()
    for i,group in enumerate(sets):
        speech.check(stop);progress(f'Przygotowuję arkusz {i+1} z {len(sets)}')
        page=Image.new('RGB',(w,h),'white')
        for j,k in enumerate(group):
            if k>=len(pages):continue
            pic=quick.page_image(pages[k],4800 if layout=='poster' else max(cw,ch)+1).convert('RGBA')
            im=Image.new('RGB',pic.size,'white');im.paste(pic,mask=pic.getchannel('A'))
            if layout=='poster':
                im=ImageOps.pad(im,(cw*2,ch*2),color='white')
                x,y=cw*(i%2),ch*(i//2);im=im.crop((x,y,x+cw,y+ch))
            else:im=ImageOps.contain(im,(cw,ch),Image.Resampling.LANCZOS)
            page.paste(im,(pad+j%cols*(cw+gap)+(cw-im.width)//2,pad+j//cols*(ch+gap)+(ch-im.height)//2))
        if economy:page=page.convert('L').point(lambda n:round(50+205*n/255))
        b=BytesIO();page.save(b,'PDF',quality=92,resolution=200)
        writer.add_page(PdfReader(b).pages[0])
    out=BytesIO();writer.write(out)
    return out.getvalue(),len(sets)
