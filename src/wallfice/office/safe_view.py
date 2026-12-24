"""Static preview worker with a hard memory cap. Images are reencoded as thumbnails."""
import sys,io,os,json,base64,zipfile,ctypes
from pathlib import Path
def limit():
    if os.name=='nt':
        k=ctypes.WinDLL('kernel32',use_last_error=True)
        k.CreateJobObjectW.restype=ctypes.c_void_p
        job=ctypes.c_void_p(k.CreateJobObjectW(None,None))
        # JOBOBJECT_EXTENDED_LIMIT_INFORMATION x64
        import struct
        buf=ctypes.create_string_buffer(144)
        struct.pack_into('<I',buf,16,0x100);struct.pack_into('<Q',buf,112,384<<20)
        if not job or not k.SetInformationJobObject(job,9,buf,len(buf)) or not k.AssignProcessToJobObject(job,ctypes.c_void_p(-1)):
            raise ValueError('Brak limitu pamięci')
    else:
        import resource
        resource.setrlimit(resource.RLIMIT_AS,(448<<20,448<<20))
def preview(data,ext):
    data=io.BytesIO(data)
    if ext in ('jpg','png','gif','webp','jpeg','bmp','avif','tif','tiff'):
        from PIL import Image
        im=Image.open(data,formats=['JPEG','PNG','GIF','WEBP','BMP','AVIF','TIFF'])
        if im.width*im.height>24000000:raise ValueError()
        im.thumbnail((560,440));out=io.BytesIO();im.convert('RGBA').save(out,'PNG')
        return {'img':base64.b64encode(out.getvalue()).decode()}
    if ext in ('txt','csv','md','json','xml','html'):return {'text':data.read(5000).decode('utf8','replace')}
    if ext=='pdf':
        from pypdf import PdfReader
        pdf=PdfReader(data)
        return {'text':f'{len(pdf.pages)} str.  ·  tekst pierwszej strony\n\n'+(pdf.pages[0].extract_text() or 'Strona bez tekstu')[:5000]}
    if ext in ('docx','xlsx','pptx','zip','epub','odt','ods','odp'):
        import xml.etree.ElementTree as ET
        with zipfile.ZipFile(data) as z:
            p={'docx':'word/document.xml','odt':'content.xml','ods':'content.xml','odp':'content.xml','xlsx':'xl/sharedStrings.xml','pptx':'ppt/slides/slide1.xml'}.get(ext)
            if p and p in z.namelist() and z.getinfo(p).file_size<4<<20:
                raw=z.read(p)
                if b'<!DOCTYPE' in raw or b'<!ENTITY' in raw:raise ValueError()
                return {'text':' '.join(ET.fromstring(raw).itertext())[:5000]}
            return {'text':'Zawartość pakietu\n\n'+'\n'.join(z.namelist()[:60])[:4500]}
    return {'text':'Dla tego formatu dostępne są tylko parametry pliku.'}
if __name__=='__main__':
    limit()
    path,start,length,ext=sys.argv[1:]
    with Path(path).open('rb') as f:
        f.seek(int(start));data=f.read(min(32<<20,int(length)))
    print(json.dumps(preview(data,ext)))

