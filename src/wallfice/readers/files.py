from datetime import timezone
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime, parseaddr
from .tables import table_rows
from .mail_html import readable_html
from hashlib import sha256
from io import BytesIO
from pathlib import Path


from .ocr import IMAGES, recognize_pages

LIMIT = 25 * 1024 * 1024
SUPPORTED = {".pptx", ".pdf", ".docx", ".eml", ".txt", ".xlsx", ".xlsm", ".csv"} | IMAGES


def file_bytes(path):
    path = Path(path)
    if path.stat().st_size > LIMIT:
        raise ValueError("Plik przekracza limit 25 MB.")
    return path.read_bytes()


def read_file(path, **options):
    return read_bytes(Path(path).name, file_bytes(path), **options)


def read_bytes(
    name, data, attachments=True, *, ocr=True, cached=(), progress=None, cancel=None
):
    ext = Path(name).suffix.lower()
    if ext not in SUPPORTED or len(data) > LIMIT:
        raise ValueError("Nieobsługiwany format lub zbyt duży plik.")
    parts, meta = [], {}

    def add(label, text):
        parts.append({"label": label, "text": text.replace("\r\n", "\n").strip()})

    def scan():
        for i, part in enumerate(parts):
            if (
                i < len(cached)
                and cached[i]["label"] == part["label"]
                and cached[i].get("ocr") == "ok"
            ):
                part.update(cached[i])
        if ocr:
            recognize_pages(data, ext, parts, progress, cancel)

    if ext == ".pdf":
        from pypdf import PdfReader
        pdf = PdfReader(BytesIO(data))
        if pdf.is_encrypted:
            raise ValueError("PDF jest chroniony hasłem.")
        if len(pdf.pages) > 300:
            raise ValueError("Limit wynosi 300 stron na plik.")
        for i, p in enumerate(pdf.pages, 1):
            add(f"Strona {i}", p.extract_text() or "")
        scan()
    elif ext in IMAGES:
        add("Obraz", "")
        scan()
    elif ext in {".xlsx", ".xlsm", ".csv"}:
        chars = 0
        for label, text in table_rows(ext, data):
            chars += len(text)
            if chars > 2_000_000:
                raise ValueError("Dokument przekracza limit 2 mln znaków.")
            add(label, text)
    elif ext == ".pptx":
        from wallfice.office.decks import load
        def content(shapes):
            for shape in shapes:
                if shape.has_text_frame and shape.text.strip():yield shape.text.strip()
                elif shape.has_table:
                    for row in shape.table.rows:yield " | ".join(c.text for c in row.cells)
                elif shape.has_chart:
                    for series in shape.chart.series:
                        yield str(series.name or "Seria")+" · "+", ".join(map(str,series.values))
                elif hasattr(shape,"shapes"):yield from content(shape.shapes)
        for i,slide in enumerate(load(data).slides,1):
            if slide._element.get("show")!="0":add(f"Slajd {i}","\n".join(content(slide.shapes)))
    elif ext == ".docx":
        from docx import Document
        d = Document(BytesIO(data))
        for i, p in enumerate(d.paragraphs, 1):
            if p.text.strip():
                add(f"Akapit {i}", p.text)
        for t, tab in enumerate(d.tables, 1):
            for i, row in enumerate(tab.rows, 1):
                add(f"Tabela {t}, wiersz {i}", " | ".join(c.text for c in row.cells))
    elif ext == ".eml":
        msg = BytesParser(policy=policy.default).parsebytes(data)
        meta = {
            "subject": str(msg.get("Subject", "")),
            "thread_root": next((str(msg.get(k, "")).split()[0] for k in ("References", "In-Reply-To", "Message-ID") if str(msg.get(k, "")).split()), ""),
            "from": str(msg.get("From", "")),
            "to": str(msg.get("To","")),
            "sender_address": parseaddr(str(msg.get("From", "")))[1],
            "automated": bool(
                msg.get("List-Unsubscribe")
                or str(msg.get("Auto-Submitted", "no")).lower() != "no"
                or str(msg.get("Precedence", "")).lower() in {"bulk", "list", "junk"}
            ),
        }
        try:
            when = parsedate_to_datetime(str(msg.get("Date", "")))
            if when and when.tzinfo:
                meta["date"] = when.astimezone(timezone.utc).isoformat()
        except (ValueError, TypeError, OverflowError):
            pass
        body = msg.get_body(preferencelist=("plain", "html"))
        if body:
            try:
                content = body.get_content()
            except (LookupError, UnicodeError):
                content = (body.get_payload(decode=True) or b"").decode(
                    "utf-8", errors="replace"
                )
            add(
                "Treść wiadomości",
                readable_html(content)
                if body.get_content_subtype() == "html"
                else content,
            )
        if attachments:
            for a in msg.iter_attachments():
                n = a.get_filename() or ""
                if (
                    Path(n).suffix.lower() in IMAGES
                    and a.get_content_disposition() != "attachment"
                ):
                    continue
                if Path(n).suffix.lower() not in (
                    {".pdf", ".docx", ".pptx", ".txt", ".xlsx", ".xlsm", ".csv"} | IMAGES
                ):
                    continue
                try:
                    payload = a.get_payload(decode=True) or b""
                    digest = sha256(payload).hexdigest()
                    prefix = n + " · "
                    saved = [
                        dict(p, label=p["label"][len(prefix) :])
                        for p in cached
                        if p.get("attachment_hash") == digest
                        and p["label"].startswith(prefix)
                    ]
                    nested = read_bytes(
                        n,
                        payload,
                        False,
                        ocr=ocr,
                        cached=saved,
                        progress=progress,
                        cancel=cancel,
                    )
                    for part in nested["parts"]:
                        parts.append(
                            dict(
                                part,
                                label=prefix + part["label"],
                                attachment_hash=digest,
                            )
                        )
                except InterruptedError:
                    raise
                except Exception:
                    add(n, "[Załącznik wymaga ręcznego odczytu]")
    else:
        add("Treść dokumentu", data.decode("utf-8-sig"))
    if sum(len(p["text"]) for p in parts) > 2_000_000:
        raise ValueError("Dokument przekracza limit 2 mln znaków.")
    return dict(
        name=name,
        ext=ext,
        data=data,
        hash=sha256(data).hexdigest(),
        parts=parts,
        meta=meta,
    )


def pdf_attachment(mail_path, src, index):
    """Match the cited page, including multiple attachments with the same filename."""
    label = src["parts"][index]["label"]
    name, _, page = label.rpartition(" · Strona ")
    if not name or not page.isdigit():
        raise ValueError("Brak odwołania do strony załącznika.")
    previous = sum(p["label"] == label for p in src["parts"][:index])
    msg = BytesParser(policy=policy.default).parsebytes(mail_path.read_bytes())
    for item in msg.iter_attachments():
        if item.get_filename() != name:
            continue
        try:
            payload = item.get_payload(decode=True) or b""
            digest = sha256(payload).hexdigest()
            if (
                expected := src["parts"][index].get("attachment_hash")
            ) and digest != expected:
                continue
            prefix = name + " · "
            cached = [
                dict(p, label=p["label"][len(prefix) :])
                for p in src["parts"]
                if p.get("attachment_hash") == digest and p["label"].startswith(prefix)
            ]
            doc = read_bytes(name, payload, False, ocr=False, cached=cached)
        except (ValueError, OSError):
            continue
        n = int(page)
        if not 1 <= n <= len(doc["parts"]):
            continue
        if previous and not expected:
            previous -= 1
            continue
        if doc["parts"][n - 1]["text"] == src["parts"][index]["text"]:
            return doc, n
        break
    raise ValueError("Nie udało się potwierdzić strony w załączniku wiadomości.")
