"""PDF output copies. Keep certificates and passwords outside the project."""
from io import BytesIO
from datetime import datetime,timezone
import re,secrets
from pypdf import PdfWriter
from pypdf.generic import (NameObject as N, TextStringObject as S, NumberObject as I,
        DictionaryObject as D, ArrayObject as A, RectangleObject, ByteStringObject)
from . import pdf

def compress(data,progress=lambda i,n:None):
    writer=PdfWriter(clone_from=pdf.reader(data))
    for i,page in enumerate(writer.pages):
        progress(i,len(writer.pages))
        page.compress_content_streams(level=9)
    writer.compress_identical_objects(remove_duplicates=True,remove_unreferenced=False)
    result=pdf.saved(writer)
    return result if len(result)<len(data) else data

def _dict(parent,name):
    if name not in parent:parent[N(name)]=D()
    return parent[name]

def _field(writer,idx,rect,name,signature=None):
    form=_dict(writer.root_object,"/AcroForm")
    page=writer.pages[idx]
    widget=D({N("/Type"):N("/Annot"),N("/Subtype"):N("/Widget"),N("/Rect"):RectangleObject(rect),
              N("/FT"):N("/Sig" if signature else "/Tx"),N("/T"):S(name),N("/F"):I(4),N("/P"):page.indirect_reference})
    if signature:
        widget[N("/V")]=writer._add_object(signature)
        form[N("/SigFlags")]=I(3)
    else:
        fonts=_dict(_dict(form,"/DR"),"/Font")
        fonts[N("/WFHelvetica")]=writer._add_object(D({N("/Type"):N("/Font"),N("/Subtype"):N("/Type1"),
            N("/BaseFont"):N("/Helvetica"),N("/Encoding"):N("/WinAnsiEncoding")}))
        widget[N("/DA")]=S("/WFHelvetica 11 Tf 0 g")
        widget[N("/MK")]=D({N("/BC"):A([I(0),I(0),I(0)])})
        widget[N("/BS")]=D({N("/W"):I(1),N("/S"):N("/S")})
        writer.set_need_appearances_writer(True)
    ref=writer._add_object(widget)
    for obj,key in [(form,"/Fields"),(page,"/Annots")]:
        if key not in obj:obj[N(key)]=A()
        obj[key].append(ref)

def text_field(data,index,rect,name):
    reader=pdf.reader(data)
    if not name.strip() or "." in name or name in (reader.get_fields() or {}):
        raise ValueError("Użyj unikatowej nazwy bez kropek.")
    l,b,r,t=rect
    if r-l<20 or t-b<12:raise ValueError("Zaznacz większy obszar pola.")
    writer=PdfWriter(clone_from=reader)
    _field(writer,index,rect,name)
    return pdf.saved(writer)

def image(data,index,rect,raw):
    from PIL import Image,ImageOps
    from pypdf import PdfReader,Transformation
    writer=PdfWriter(clone_from=pdf.reader(data))
    buf=BytesIO()
    with Image.open(BytesIO(raw),formats=("JPEG","PNG","WEBP")) as img:
        if img.width*img.height>25000000:raise ValueError("Za duże zdjęcie.")
        ImageOps.exif_transpose(img).convert("RGB").save(buf,"PDF",quality=94)
    layer=PdfReader(buf).pages[0]
    l,b,r,t=rect
    width,height=map(float,(layer.mediabox.width,layer.mediabox.height))
    scale=min((r-l)/width,(t-b)/height)
    op=Transformation().scale(scale).translate((l+r-width*scale)/2,(b+t-height*scale)/2)
    writer.pages[index].merge_transformed_page(layer,op)
    return pdf.saved(writer)

def sign(data,pfx,password):
    from cryptography.hazmat.primitives import serialization,hashes
    from cryptography.hazmat.primitives.serialization import pkcs12,pkcs7
    from cryptography import x509
    key,cert,chain=pkcs12.load_key_and_certificates(pfx,password.encode() or None)
    if key is None or cert is None:raise ValueError("Wymagany jest certyfikat z kluczem prywatnym.")
    now=datetime.now(timezone.utc)
    if not cert.not_valid_before_utc<=now<=cert.not_valid_after_utc:
        raise ValueError("Certyfikat jest poza okresem ważności.")
    try:
        usage=cert.extensions.get_extension_for_class(x509.KeyUsage).value
        if not (usage.digital_signature or usage.content_commitment):raise ValueError("Certyfikat nie służy do podpisu.")
    except x509.ExtensionNotFound:pass
    writer=PdfWriter(clone_from=pdf.reader(data))
    marker=secrets.token_bytes(32)*1024
    sig=D({N("/Type"):N("/Sig"),N("/Filter"):N("/Adobe.PPKLite"),N("/SubFilter"):N("/adbe.pkcs7.detached"),
           N("/M"):S(now.strftime("D:%Y%m%d%H%M%SZ")),N("/Contents"):ByteStringObject(marker),
           N("/ByteRange"):A([I(0),I(1000000000),I(1000000001),I(1000000002)])})
    _field(writer,0,(0,0,0,0),"Wallfice-"+secrets.token_hex(4),sig)
    doc=pdf.saved(writer)
    pos=doc.find(b"<"+marker.hex().encode()+b">")
    span=re.findall(rb"\[\s*0\s+1000000000\s+1000000001\s+1000000002\s*\]",doc)
    if pos<0 or len(span)!=1:raise ValueError("Nie można przygotować podpisu.")
    end=pos+2+2*len(marker)
    ranges=f"[0 {pos} {end} {len(doc)-end}]".encode()
    doc=doc.replace(span[0],ranges.ljust(len(span[0])),1)
    builder=pkcs7.PKCS7SignatureBuilder().set_data(doc[:pos]+doc[end:]).add_signer(cert,key,hashes.SHA256())
    for item in chain or []:builder=builder.add_certificate(item)
    cms=builder.sign(serialization.Encoding.DER,[pkcs7.PKCS7Options.Binary,pkcs7.PKCS7Options.DetachedSignature])
    if len(cms)>len(marker):raise ValueError("Zbyt długi łańcuch certyfikatów.")
    return doc[:pos+1]+cms.hex().encode().ljust(len(marker)*2,b"0")+doc[end-1:]
