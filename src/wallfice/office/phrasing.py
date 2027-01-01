"""Shared conservative boundary rules for study notes and spoken text."""
import re

ABBREVIATION = re.compile(
    r'(?<!\w)(?:(?i:np|m\.in|ok|godz|tel|ul|nr|mgr|dr|prof|inż|im|al|św|tj|tzn|itp|ang|pl|angl|Mr|Mrs|Ms|e\.g|i\.e|z\.B|Sr|Sra)|[A-ZĄĘŁŃÓĆŹŻŚ])\.$'
)


def sentences(text, narration=False):
    start=0
    for hit in re.finditer(r'(?<=[.!?…])[^\S\n]+|\n+',text):
        line=text[start:hit.start()].strip()
        if '\n' not in hit[0]:
            if ABBREVIATION.search(line):
                continue
            next_letter=text[hit.end():hit.end()+1]
            if not narration and not (next_letter.isupper() or next_letter.isdigit()):
                continue
        if line:
            yield line
        start=hit.end()
    if text[start:].strip():
        yield text[start:].strip()
