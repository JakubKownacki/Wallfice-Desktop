"""Recognise a small set of everyday problems. Never change document contents or brief text."""
from functools import lru_cache
import re
from .intent import clean

# These suggestions only open a tool. Never infer a delete, send, publish or overwrite request.
_HINTS=(
    ('rescue',r'zgubi|znikn|skasowa|przepad|usunal|odzysk|nie moge znalezc|oproznil',r'plik|zdjec|fotk|dokument|pendri|kosz|dysk|pulpit|kart[ay]|folder|prezentac'),
    ('ocr',r'odczyt|wyciagn|skopi|przepis|zamien|nie moge zaznaczyc',r'skan|ze zdjec|z obraz|fotk'),
    ('cut',r'przezroczyst|wytnij|usun|wymaz|zlikwiduj|bez tla',r'\bt[l][ao]\b|tlem|przezroczyste logo'),
    ('pdf',r'polacz|scal|zlep|w jeden|do jednego',r'pdf'),
    ('soundfix',r'szumi|trzeszcz|szum|halas|buczy|za cich|slabo slychac|cich[y ae]|nierowna glosnosc',r'nagran|mikrofon|audio|glos|dzwiek|mow|rozmow'),
    ('film_edit',r'napis|lektor|podpisy|transkrypc|spisz|czytal na glos',r'film|wideo|video|nagran|klip'),
    ('signature',r'podpisac|podpisz|moj podpis|podpis reczn|podpis odrecz|autograf',r'pdf|dokument|word|docx|umow|formularz|wniosek'),
    ('mend',r'wymaz|usun|znikn|pozbadz|wytnij',r'przechod|czlowiek|osob|przedmiot|kabel|obiekt|smiec|plam|turyst'),
    ('restore',r'star[ae]|wyblak|zniszcz|porysowan|rozmazan|odnow|podrapan',r'fotk|foto|zdjec'),
    ('translate_file',r'tlumacz|po angielsku|na angielski|na polski',r'word|docx|dokument|pdf|prezentac|arkusz|excel'),
    ('sheets',r'kartce|arkuszu|wydruk|broszur',r'zdjec|fotk|plakat|broszur|pdf|dwustron'),
    ('mp3',r'wyciagn|sam dzwiek|tylko dzwiek|samo audio',r'film|wideo|mp4'),
)
_WORDS='podpisz podpisac podpis dokument dokumentu dokumenty odzyskaj odzyskac zniknely zdjecia zdjecie zdjeciu plikow pliki pendrive usunalem przetlumacz nagranie nagrania napisy lektora wyczysc odszum odnow wymaz polacz fotki filmie mikrofon formularz wydrukuj broszure wytnij'.split()

def _one_edit(a, b):
    """One insertion, deletion, substitution or adjacent transposition."""
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = next((i for i in range(len(a)) if a[i] != b[i]), len(a))
    if len(a) < len(b):
        return a[i:] == b[i + 1:]
    return a[i + 1:] == b[i + 1:] or (
        i + 1 < len(a) and a[i:i+2] == b[i:i+2][::-1] and a[i+2:] == b[i+2:]
    )


@lru_cache(maxsize=256)
def _word(word):
    if not 5<=len(word)<=15 or word in _WORDS:return word
    options=[w for w in _WORDS if _one_edit(word,w)]
    return options[0] if len(options)==1 else word

def problem(text):
    if not text or len(text)>200 or '|' in text:return
    q=clean(text).strip()
    if q.startswith('ai:') or re.search(r'\b(anuluj|zatrzymaj|wylacz|wyslij|opublikuj|nie(?! moge (?:znalezc|zaznaczyc)))\b|kwalifik|certyfikat|elektroniczn|podpisywan.*cyfrow|odzysk.*tekst|shorts?|rolk|krotki\w* (?:klip|film)\w*|w pionie|napisz|stworz (?:stron|prezentac)',q):return
    tokens=re.findall('[a-z0-9]+',q)
    query=' '.join(map(_word,tokens))
    for key,verb,subject in _HINTS:
        if re.search(verb,query) and re.search(subject,query):
            if key=='mend' and not re.search('fot|zdjec|obraz',query):continue
            if key=='signature' and re.search('mail|poczt|lektor',query):continue
            return key
