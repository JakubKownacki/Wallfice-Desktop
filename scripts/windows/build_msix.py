"""Build the unsigned x64 MSIX from the Wallfice portable ZIP. No external services."""
import argparse
from base64 import b64encode
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import re
from tempfile import NamedTemporaryFile
from urllib.parse import quote
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_STORED
from PIL import Image

ROOT=Path(__file__).resolve().parents[2]
VERSION="3.0.0.11"
BASE="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
UAP="http://schemas.microsoft.com/appx/manifest/uap/windows10"
UAP10=UAP+"/10"
RESCAP="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
BLOCKS="http://schemas.microsoft.com/appx/2010/blockmap"
OPC="http://schemas.openxmlformats.org/package/2006/content-types"
CLIENT="src/wallfice/resources/google-desktop.json"
MIME={"png":"image/png","ico":"image/x-icon","jpeg":"image/jpeg","jpg":"image/jpeg",
      "xml":"application/xml","json":"application/json","pdf":"application/pdf","txt":"text/plain"}

def xml(root):
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)

def manifest(identity,publisher,publisher_name):
    if not re.fullmatch(r"[A-Za-z0-9.-]{3,50}",identity) or not publisher.startswith("CN=") or not publisher_name.strip():
        raise ValueError("Sprawdź nazwę pakietu, Publisher (CN=…) i nazwę wyświetlaną wydawcy.")
    root=ET.Element("Package",{"xmlns":BASE,"xmlns:uap":UAP,"xmlns:uap10":UAP10,"xmlns:rescap":RESCAP,
                               "IgnorableNamespaces":"uap uap10 rescap"})
    ET.SubElement(root,"Identity",Name=identity,Publisher=publisher,Version=VERSION,ProcessorArchitecture="x64")
    props=ET.SubElement(root,"Properties")
    for tag,val in (("DisplayName","Wallfice"),("PublisherDisplayName",publisher_name),
                    ("Description","Dokumenty, poczta i kosztorysy"),("Logo",r"Assets\StoreLogo.png")):
        ET.SubElement(props,tag).text=val
    deps=ET.SubElement(root,"Dependencies")
    ET.SubElement(deps,"TargetDeviceFamily",Name="Windows.Desktop",MinVersion="10.0.19041.0",MaxVersionTested="10.0.26100.0")
    ET.SubElement(ET.SubElement(root,"Resources"),"Resource",Language="pl-PL")
    app=ET.SubElement(ET.SubElement(root,"Applications"),"Application",
                      {"Id":"Wallfice","Executable":r"runtime\pythonw.exe","EntryPoint":"Windows.FullTrustApplication",
                       "uap10:Parameters":"-B -m wallfice"})
    ET.SubElement(app,"uap:VisualElements",DisplayName="Wallfice",Description="Dokumenty, poczta i kosztorysy",
                  BackgroundColor="transparent",Square150x150Logo=r"Assets\Square150x150Logo.png",Square44x44Logo=r"Assets\Square44x44Logo.png")
    ET.SubElement(ET.SubElement(root,"Capabilities"),"rescap:Capability",Name="runFullTrust")
    return xml(root)

def assets():
    with Image.open(ROOT/"src/wallfice/resources/wallfice.ico") as im:
        for name,size in (("StoreLogo",50),("Square44x44Logo",44),("Square150x150Logo",150)):
            out=BytesIO()
            im.resize((size,size),Image.Resampling.LANCZOS).save(out,"PNG")
            yield "Assets/"+name+".png",out.getvalue()

def desktop_client(path):
    spec=json.loads(Path(path).read_text("utf-8-sig")).get("installed",{})
    cid=spec.get("client_id","")
    if not isinstance(cid,str) or not cid.endswith(".apps.googleusercontent.com"):
        raise ValueError("Potrzebny jest plik klienta Google typu Desktop.")
    return json.dumps({"installed":{"client_id":cid,"client_secret":spec.get("client_secret","")}}).encode()

def package(portable,output,identity,publisher,publisher_name,google_client=None):
    """Stored ZIP entries let every 64 KiB block be independently validated."""
    output=Path(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    ct=ET.Element("Types",xmlns=OPC)
    blockmap=ET.Element("BlockMap",xmlns=BLOCKS,HashMethod="http://www.w3.org/2001/04/xmlenc#sha256")
    extensions=set()
    seen=set()
    def write(out,name,data):
        if name.casefold() in seen or len(name)>260:
            raise ValueError("Nieprawidłowa lub powielona ścieżka w MSIX: "+name)
        seen.add(name.casefold())
        entry=quote(name,safe="/-._~")
        out.writestr(entry,data)
        info=out.getinfo(entry)
        f=ET.SubElement(blockmap,"File",Name=name.replace("/","\\"),Size=str(len(data)),
                        LfhSize=str(len(info.FileHeader())))
        for pos in range(0,len(data),65536):
            digest=sha256(data[pos:pos+65536]).digest()
            ET.SubElement(f,"Block",Hash=b64encode(digest).decode())
        ext=PurePosixPath(name).suffix[1:].lower()
        if not ext:
            ET.SubElement(ct,"Override",PartName="/"+entry,ContentType="application/octet-stream")
        elif ext not in extensions:
            ET.SubElement(ct,"Default",Extension=ext,ContentType=MIME.get(ext,"application/octet-stream"))
            extensions.add(ext)
    with NamedTemporaryFile(dir=output.parent,suffix=".msix",delete=False) as tmp:
        temp=Path(tmp.name)
    try:
        with ZipFile(portable) as src, ZipFile(temp,"w",compression=ZIP_STORED,allowZip64=False) as out:
            for info in src.infolist():
                name=info.filename.partition("/")[2]
                if info.is_dir(): continue
                if name.startswith(("src/","runtime/","engine/","speech/","Ksiazki/","examples/","docs/licencje/","rozszerzenie-gmail/")) or name in (
                    "Pierwsze-kroki.txt","Start-tutaj-3.0.txt","docs/Zaleznosci.md","README.md","Uruchomienie-i-Gmail.txt","Start-tutaj-0.23.txt","Start-tutaj-0.22.txt","Start-tutaj-0.21.txt","Start-tutaj-0.20.txt","Start-tutaj-0.19.txt","Start-tutaj-0.18.txt","Start-tutaj-0.17.txt","Start-tutaj-0.14.txt"):
                    if google_client and name==CLIENT: continue
                    write(out,name,src.read(info))
            if google_client:
                write(out,CLIENT,desktop_client(google_client))
            for name,data in assets():
                write(out,name,data)
            write(out,"AppxManifest.xml",manifest(identity,publisher,publisher_name))
            for name,type_ in (("AppxManifest.xml","manifest"),("AppxBlockMap.xml","blockmap")):
                ET.SubElement(ct,"Override",PartName="/"+name,ContentType="application/vnd.ms-appx."+type_+"+xml")
            out.writestr("AppxBlockMap.xml",xml(blockmap))
            out.writestr("[Content_Types].xml",xml(ct))
        with ZipFile(temp) as check:
            if check.testzip() is not None: raise ValueError("Błąd zapisu pakietu MSIX.")
        temp.replace(output)
    finally:
        temp.unlink(missing_ok=True)

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("portable",type=Path)
    cli.add_argument("output",type=Path)
    cli.add_argument("--identity",default="Wallfice.Desktop")
    cli.add_argument("--publisher",default="CN=Wallfice")
    cli.add_argument("--publisher-name",default="Wallfice")
    cli.add_argument("--google-client",type=Path)
    package(**vars(cli.parse_args()))
