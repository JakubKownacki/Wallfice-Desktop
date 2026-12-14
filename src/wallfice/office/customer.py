"""Local readback of approved public quote files. No directory enumeration."""
from dataclasses import dataclass
from decimal import Decimal
from types import SimpleNamespace
from email.parser import BytesParser
from email import policy
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import json,re
from docx import Document
from pypdf import PdfReader
from . import quotes,guard,decks

def manifest(doc,pdf,slides,mail):
    return [sha256(blob).hexdigest() for blob in (doc,pdf,slides,mail)]

@dataclass
class Review:
    parts:dict
    issues:list
    views:dict
    fingerprint:list

    def export(self,eml=False):
        if self.issues:raise ValueError("\n".join(self.issues))
        if eml:return self.parts["Oferta.eml"]
        out=BytesIO()
        with ZipFile(out,"w",compression=ZIP_DEFLATED) as z:
            for name in ("Oferta.pdf","Oferta.docx","Prezentacja.pptx"):
                z.writestr(name,self.parts[name])
        return out.getvalue()

def visible(text):
    return " ".join(text.replace("\u00ad","").split())

def scan(store,p,sheet):
    from ..sheets.workspace import Draft
    from . import prices
    db=store.db
    row=db.execute("""SELECT h.recipe,h.active,q.mail,d.data doc,b.data pdf,c.data deck,
        d.revision dr,b.revision br,c.revision cr,s.revision sr
        FROM hub_deal h JOIN quote_exports q ON q.project=h.project AND q.sheet=h.sheet
        JOIN deck_links l ON l.project=q.project AND l.sheet=q.sheet
        JOIN sheet_drafts s ON s.id=q.sheet AND s.project=q.project
        JOIN editor_files d ON d.id=q.document AND d.project=q.project
        JOIN editor_files b ON b.id=q.pdf AND b.project=q.project
        JOIN editor_files c ON c.id=l.client AND c.project=q.project
        WHERE h.project=? AND h.sheet=?""",(p,sheet)).fetchone()
    if not row:raise ValueError("Brak pełnego zestawu dokumentów. Utwórz nową ofertę.")
    spec=json.loads(row["recipe"])
    doc,pdf,slides,mail=(row[k] for k in ("doc","pdf","deck","mail"))
    files=dict(zip(("Oferta.docx","Oferta.pdf","Prezentacja.pptx","Oferta.eml"),(doc,pdf,slides,mail)))
    fingerprint=manifest(doc,pdf,slides,mail)
    issues=[]
    if not row["active"]:issues.append("Pakiet archiwalny. Otwórz aktualną wersję.")
    if not spec.get("public_files"):issues.append("Starsza oferta bez kontroli plików. Przygotuj nową wersję.")
    elif spec["public_files"]!=fingerprint:issues.append("Pliki zmieniły się po utworzeniu oferty.")
    for name,key in [("DOCX","dr"),("PDF","br"),("PPTX","cr"),("Arkusz","sr")]:
        if row[key]:issues.append(name+" został zmieniony. Zatwierdź nowy komplet.")
    sids=[v[0] for v in db.execute("SELECT sid FROM artifact_evidence WHERE project=? AND kind='xlsx' AND draft=?",(p,sheet))]
    if not sids or not all(guard.allows(store,p,sid,"document") for sid in sids):
        issues.append("Źródło jest wyłączone albo nieaktualne.")
    book=Draft.open(store,p,sheet).book
    if prices.review(store,p,book,included_only=True):issues.append("Zaktualizuj stawki z cennika.")
    value=Decimal(spec["value"])
    client=spec["recipient"]
    if not client:issues.append("Brak potwierdzonego odbiorcy. Uzupełnij nazwę firmy w nowej ofercie.")
    try:quotes.check_recipient(client)
    except ValueError as exc:issues.append(str(exc))
    item=spec["rows"][spec["selected"]]
    description=quotes.description(item)
    if Decimal(str(book.value("Wycena","B5")))!=value:issues.append("Arkusz ma inną kwotę.")
    msg=BytesParser(policy=policy.default).parsebytes(mail)
    text=msg.get_body(preferencelist=("plain",)).get_content()
    attachments=list(msg.iter_attachments())
    if len(attachments)!=1 or attachments[0].get_payload(decode=True)!=pdf:
        issues.append("Załącznik szkicu różni się od PDF.")
    if msg.get("To") or msg.get("Cc") or msg.get("Bcc") or msg.get("X-Unsent")!="1":
        issues.append("Sprawdź adresy i status szkicu.")
    try:quotes.validate_mail(text,item,SimpleNamespace(value=value))
    except ValueError as exc:issues.append(str(exc))
    for content,kind in ((doc,"DOCX"),(slides,"PPTX")):
        with ZipFile(BytesIO(content)) as z:
            if any(re.search(r"/(?:comments|people|notesSlides|embeddings|externalLinks|vbaProject|activeX|customXml)",name,re.I) for name in z.namelist()):
                issues.append(kind+" zawiera notatki, komentarze lub dodatkowe dane.")
            if any(b'TargetMode="External"' in z.read(n) for n in z.namelist() if n.endswith(".rels")):
                issues.append(kind+" zawiera zewnętrzne powiązania.")
    reader=PdfReader(BytesIO(pdf))
    if reader.attachments:issues.append("PDF zawiera dodatkowe załączniki.")
    views={"E-mail":text,"PDF":"\n\n".join(x.extract_text() for x in reader.pages),
           "DOCX":"\n".join(x.text for x in Document(BytesIO(doc)).paragraphs),
           "PPTX":"\n\n".join("\n".join(x.text for x in s.shapes if x.has_text_frame and x.text) for s in decks.load(slides).slides)}
    for kind,body in views.items():
        plain=visible(body)
        if quotes.money(value)+" "+spec["currency"] not in plain:
            issues.append(kind+" · nie potwierdzono sumy i waluty.")
        if visible(description) not in plain:issues.append(kind+" · inny opis pozycji.")
        if kind!="E-mail" and visible(client) not in plain:issues.append(kind+" · nie potwierdzono odbiorcy.")
        if re.search(r"\b(?:marż\w*|narzut\w*|koszt zakupu|cena zakupu|dostawca)\b",plain,re.I):
            issues.append(kind+" · możliwe warunki wewnętrzne.")
    return Review(files,issues,views,fingerprint)

