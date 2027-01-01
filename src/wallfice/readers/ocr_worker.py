"""One private worker per document keeps PDFium away from GUI rendering threads."""

import csv
import io
import json
import math
import re
import sys
from contextlib import ExitStack
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageOps
from tesserocr import OEM, PSM, PyTessBaseAPI

MODELS = Path(__file__).resolve().parents[1] / "resources" / "tessdata"
PIXELS = 10_000_000


def image_page(path):
    with Image.open(path) as original:
        if original.width * original.height > 55_000_000:
            raise ValueError("Obraz przekracza limit 55 megapikseli.")
        oriented = ImageOps.exif_transpose(original)
        scale = min(1, math.sqrt(PIXELS / (oriented.width * oriented.height)))
        oriented.thumbnail(
            (
                max(1, round(oriented.width * scale)),
                max(1, round(oriented.height * scale)),
            )
        )
        rgba = oriented.convert("RGBA")
        white = Image.new("RGB", rgba.size, "white")
        white.paste(rgba, mask=rgba.getchannel("A"))
        return white


def render(doc, number):
    page = doc[number - 1]
    try:
        w, h = page.get_size()
        scale = min(300 / 72, math.sqrt(PIXELS / (w * h)), 6000 / max(w, h))
        bitmap = page.render(scale=scale, rev_byteorder=True)
        try:
            return bitmap.to_pil().convert("RGB")
        finally:
            bitmap.close()
    finally:
        page.close()


def for_recognition(im):
    """Enlarge small text crops, preserving the original relative coordinates."""
    if max(im.size)<=1100 and min(im.size)<260:
        scale = min(2.5, 2200 / max(im.size), math.sqrt(PIXELS / (im.width * im.height)))
        dims=tuple(round(n*scale) for n in im.size)
        return im.resize(dims, Image.Resampling.LANCZOS)
    return im


def run(root):
    job = json.loads((root / "job.json").read_text())
    path = root / job["input"]
    with ExitStack() as stack:
        doc = None
        if path.suffix == ".pdf":
            doc = pdfium.PdfDocument(str(path))
            stack.callback(doc.close)
        api = stack.enter_context(
            PyTessBaseAPI(
                path=str(MODELS), lang="pol+eng", oem=OEM.LSTM_ONLY, psm=PSM.AUTO
            )
        )
        for number in job["pages"]:
            try:
                with render(doc, number) if doc is not None else image_page(path) as im:
                    im = for_recognition(im)
                    api.SetPageSegMode(PSM.SINGLE_LINE if im.width>6*im.height and im.height<160 else PSM.AUTO)
                    api.SetImage(im)
                    api.SetSourceResolution(300)
                    text = api.GetUTF8Text().strip()
                    if not text and min(im.size)>=20:
                        # Sparse pages with large blank areas can fool auto layout.
                        api.SetPageSegMode(PSM.SPARSE_TEXT)
                        api.SetImage(im)
                        api.SetSourceResolution(300)
                        text = api.GetUTF8Text().strip()
                    result = dict(
                        text=text,
                        ocr="ok" if text else "empty",
                        confidence=api.MeanTextConf(),
                    )
                    if hasattr(api, "GetTSVText"):
                        groups = {}
                        tsv = api.GetTSVText(0)
                        if not tsv.startswith("level\t"):
                            tsv = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n" + tsv
                        for row in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
                            word = (row.get("text") or "").strip()
                            if not word: continue
                            key = tuple(row.get(k) for k in ("block_num", "par_num", "line_num"))
                            x,y,w,h = (int(row[k]) for k in ("left","top","width","height"))
                            groups.setdefault(key, []).append((word,x,y,x+w,y+h))
                        lines = []
                        for words_in_line in groups.values():
                            x,y = min(v[1] for v in words_in_line), min(v[2] for v in words_in_line)
                            w,h = max(v[3] for v in words_in_line)-x, max(v[4] for v in words_in_line)-y
                            lines.append([" ".join(v[0] for v in words_in_line),[x/im.width,y/im.height,w/im.width,h/im.height]])
                        result["lines"] = lines
                    words=text.split()
                    confidences=api.AllWordConfidences()
                    if len(words)==len(confidences):
                        result["uncertain_numbers"]=[word for word,score in zip(words,confidences) if score<70 and re.search(r"\d",word)][:80]
                    api.Clear()
            except Exception as exc:
                result = dict(text="", ocr="error", detail=str(exc)[:240])
            temp = root / "part.tmp"
            temp.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
            temp.replace(root / f"{number}.json")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
