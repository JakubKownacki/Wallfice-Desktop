"""Verbatim presentation mode. Separate source material from command parsing."""
import re
import unicodedata
from .intent import clean


def split(text):
    parts=re.split(r'(?i)\bmateria[łl]\s*:',text,maxsplit=1)
    if len(parts)==2 and re.search(r'\b(?:pptx|slajd\w*|prezentacj\w*|powerpoint\w*)\b',clean(parts[0])):
        return parts[0].strip(),parts[1].strip()
    return text,None


def literal(text):
    brief,material=split(text)
    return material is not None or bool(re.search(r'\b(?:z notatek doslownie|z notatek 1:1|doslownie z notatek)\b',clean(brief)))


def cards(source):
    """Keep title and sentences together. Never complete missing text with model output."""
    if len(source)>24000:
        raise ValueError('Wybierz notatki do 24 000 znaków.')
    result=[]
    for raw in re.split(r'[;\n]+',source):
        note=' '.join(raw.split())
        if not note:continue
        title,sep,body=note.partition(': ')
        if not sep or not title or len(title)>76:
            title,body='Notatka '+str(len(result)+1),note
        # The last sentence is an editable callout. Never truncate a long note.
        parts=re.split(r'(?<=[.!?])\s+(?=[A-ZĄĆĘŁŃÓŚŹŻ„«])',body)
        first,last=(' '.join(parts[:-1]),parts[-1]) if len(parts)>1 else (body,'')
        if not first or max(len(first),len(last))>225:
            raise ValueError('Skróć notatkę nr '+str(len(result)+1)+' albo podziel ją średnikiem. Limit to 225 znaków na pole.')
        result.append((title,first,last,''))
    if not 1<=len(result)<=30:
        raise ValueError('Podaj od 1 do 30 notatek. Każdy wiersz lub fragment po średniku tworzy slajd.')
    return result


def alphabets(text):
    return {unicodedata.name(ch,'').split(' ')[0] for ch in text if ch.isalpha()}


def language_ok(value,brief,source):
    allowed={'LATIN'}|alphabets(brief)|alphabets(source)
    if re.search('japonsk|chinsk|koreansk|greck|arabsk|cyrylic|rosyjsk|ukrainsk|hebrajsk|wielojezycz',clean(brief)):
        return True
    if not alphabets(value)<=allowed:return False
    # In Polish copy preserve names from the user's material. Retry unexpected
    # mixed orthography in common words instead of globally stripping accents.
    if re.search(r'francusk|niemieck|hiszpansk|portugalsk|czesk|slowack|obcojezycz|angielsk',clean(brief)):
        return True
    source_words=set(re.findall(r"[^\W\d_]+",(brief+" "+source).casefold()))
    for token in re.findall(r"[^\W\d_]+",unicodedata.normalize("NFC",value)):
        if token[:1].isupper() or token.casefold() in source_words:continue
        if any('LATIN' in unicodedata.name(ch,'') and not ch.isascii()
               and ch.casefold() not in 'ąćęłńóśźż' for ch in token):return False
    return True
