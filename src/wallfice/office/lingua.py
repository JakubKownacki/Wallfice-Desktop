"""One local translation path for speech, editors and selected text. No network."""
from functools import lru_cache
import hashlib
from pathlib import Path
import re
from zipfile import ZipFile, Path as Entry

from . import speech
from .media_lock import PACKS

LANGS = dict(pl="Polski", en="Angielski", es="Hiszpański", de="Niemiecki",
             fr="Francuski", it="Włoski", pt="Portugalski", uk="Ukraiński",
             ru="Rosyjski", cs="Czeski", ja="Japoński", ko="Koreański",
             zh="Chiński", ar="Arabski")
SOURCES = ("pl", "en", "es")
STEMS = ("polsk", "angielsk", "hiszpańsk", "niemieck", "francusk", "włosk", "portugalsk",
         "ukraińsk", "rosyjsk", "czesk", "japońsk", "koreańsk", "chińsk", "arabsk")
MEDIA = frozenset(".mp4 .mkv .mov .avi .webm .mp3 .wav .flac .m4a .ogg .opus .m4v .aac".split())


def norm(text):
    from unicodedata import normalize, combining
    return "".join(x for x in normalize("NFD", text.lower().replace("ł", "l")) if not combining(x))


def preferences(command):
    """Keep source language, negative clauses and output formats independent."""
    text=norm(command)
    source=None
    wanted,excluded,formats,omit=set(),set(),set(),set()
    lexicon=[(k,norm(s)) for k,s in zip(LANGS,STEMS)]
    negative=False
    last=''
    for w in re.findall(r'[\w]+|[;.!]',text):
        if w in ('bez','pomin','zamiast','oprocz','nie'):
            negative=True
        elif w in ('na','tylko','dodaj','daj','przetlumacz','lecz','ale','jednak','chce','oraz_dodaj','.',';','!'):
            negative=False
        if w in ('srt','vtt','txt','ass','ssa'):
            (omit if negative else formats).add(w)
        for k,stem in lexicon:
            if w.startswith(stem) or w==k:
                if last in ('z','ze') and re.search(r'\bna\b',text) and not negative:
                    source=k
                else:
                    (excluded if negative else wanted).add(k)
                break
        last=w
    choices=[k for k in LANGS if k in wanted-excluded]
    return source,choices,excluded,(formats or {'srt','vtt'})-omit


def targets(command):
    return preferences(command)[1]


def intent(text):
    q=norm(text)
    if re.search(r'\b(?:nie (?:rob|dodawaj|tworz|chce|generuj|tlumacz)|(?:bez|pomin|nie|usun|wylacz) (?:\w+ )?(?:napis\w+|transkrypc\w+|dubbingu|lektora))\b',q):
        return False
    return bool(re.search(r"\b(?:napis(?:y|ow|ami|ach|om)|transkrypc\w+|lektor\w*|dubbing\w*|przepisz nagranie|przetlumacz (?:mi )?(?:ten |to )?(?:film\w*|nagranie|wideo))\b",q))


@lru_cache(maxsize=12)
def _verified(path, fingerprint, expected):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == expected


def archive(key):
    for name, (size, checksum, pairs) in PACKS.items():
        if key in pairs.split():
            path = speech.ROOT / name
            if path.is_file() and not path.is_symlink():
                stat = path.stat()
                if stat.st_size == size and _verified(path, (stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino), checksum):
                    return ZipFile(path)
            raise ValueError(f"Brak lub uszkodzenie pakietu {name}. Użyj kompletnego instalatora na pendrivie.")
    raise ValueError("Brak lokalnego modelu dla tej pary języków.")


def direct(texts, src, dst, stop, progress):
    if {src, dst} == {"pl", "en"}:
        return speech.translate(texts, src, stop, progress)
    speech.check(stop)
    pair = f"{src}_{dst}"
    with archive(pair) as z:
        return speech.translate_pair(texts, pair, Entry(z, pair + "/"), stop, progress)


def multi(texts, src, selected, stop=lambda: False, progress=lambda s: None):
    selected = list(dict.fromkeys(selected))
    if not selected or src not in LANGS or set(selected) - LANGS.keys():
        raise ValueError("Wybierz język wynikowy.")
    variants = {src: list(texts)}
    if set(selected) - {src}:
        if src not in SOURCES:
            raise ValueError("Dla tego nagrania wybierz sam zapis oryginału. Tłumaczymy z polskiego, angielskiego i hiszpańskiego.")
        if src != "en":
            variants["en"] = direct(texts, src, "en", stop, progress)
        for dst in selected:
            if dst not in variants:
                variants[dst] = direct(variants["en"], "en", dst, stop, progress)
    return {k:variants[k] for k in selected}


def transcribe(path, seconds, src, selected, stop, progress):
    if Path(path).suffix.lower() not in MEDIA:
        raise ValueError("Wybierz film albo plik audio.")
    flags = {"english_for_de": True} if src in ("de","auto") and set(selected)-{"de"} else {}
    language, cues = speech.recognize(path, 0, seconds, src, stop, progress, languages=LANGS, **flags)
    keys = list(dict.fromkeys([language, *selected]))
    if language=="de" and len(keys)>1:
        translations=multi([r["en"] for r in cues], "en", keys[1:], stop, progress)
        translations["de"]=[r["de"] for r in cues]
    else:
        translations = multi([r[language] for r in cues], language, keys, stop, progress)
    combined = [dict(a=r['a'], b=r['b'], **{k:v[i] for k,v in translations.items()})
                for i,r in enumerate(cues)]
    return language, speech.short_cues(combined, keys)
