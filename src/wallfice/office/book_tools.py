"""Editing aids. The reader-facing text never includes plans, annotations or cards."""
from collections import Counter
import re
from . import books

def rearrange(book,old):
    # Card columns refer to the positions of existing chapters. Track identity, not text.
    new={id(ch):str(i+1) for i,ch in enumerate(book['chapters'])}
    mapping={str(i+1):new.get(id(ch),'?') for i,ch in enumerate(old)}
    for tab,cols in [('Wiedza',(2,3)),('Chronologia',(3,)),('Tropy',(1,2))]:
        for row in book.get('cards',{}).get(tab,[]):
            for col in cols:
                if len(row)>col and row[col].isdecimal() and len(row[col])<4:
                    row[col]=mapping.get(str(int(row[col])),row[col])

def reading(book):
    words=sum(len(c['body'].split()) for c in book['chapters'])
    return words,(words+199)//200

def overview(book,query=''):
    q=query.strip()
    pattern=re.compile(re.escape(q),re.I) if q else None
    repeats={}
    for i,c in enumerate(book['chapters']):
        txt=c['body'];words=len(txt.split())
        if not pattern:
            remarks=[]
            if not words:remarks.append('Brak treści')
            if not c['name'].strip():remarks.append('Brak tytułu')
            if c.get('pending'):remarks.append('Przerwana operacja AI')
            if c['lock']:remarks.append('Blokada')
            yield i,0,0,f'{words} słów   ·   ok. {(words+199)//200} min', ' · '.join(remarks) or c['plan'][:110]
        for m in re.finditer(r'[^\n]+',txt):
            s=m[0].strip()
            if pattern:
                for hit in pattern.finditer(m[0]):
                    k=hit.start();part=m[0][max(0,k-55):hit.end()+65]
                    yield i,m.start()+k,len(hit[0]),'Fragment',part
                continue
            if len(s.split())>130:yield i,m.start(),len(m[0]),'Długi akapit • sprawdź rytm',s[:120]
            if len(s)>70:
                key=' '.join(s.casefold().split())
                if key in repeats:yield i,m.start(),len(m[0]),'Powtórzony akapit • zobacz też rozdział '+str(repeats[key]+1),s[:120]
                else:repeats[key]=i
            if re.search(r'\b(\w{3,})\s+\1\b',s,re.I):yield i,m.start(),len(m[0]),'Powtórzone słowo • sprawdź intencję',s[:120]
            if re.search(r'\b(?:todo|tbd)\b|\[\[.+?\]\]',s,re.I):
                yield i,m.start(),len(m[0]),'Możliwa uwaga robocza',s[:120]

def pdf(book):
    """Native A5 PDF. Only plain text and public front matter are typeset."""
    from PySide6.QtGui import QPdfWriter,QPageSize,QPageLayout,QTextDocument,QFont,QGuiApplication
    from PySide6.QtCore import QByteArray,QBuffer,QIODevice,QMarginsF
    from html import escape
    from pypdf import PdfReader
    from io import BytesIO
    if not QGuiApplication.instance():raise ValueError('Eksport PDF wymaga otwartego okna programu.')
    chapters=books.chapters(book)
    pieces=['<h1 style="margin-top:85px">'+escape(book['title'])+'</h1><p>'+escape(book['author'])+'</p>']
    if book.get('dedication'):pieces.append('<p><i>'+escape(book['dedication'])+'</i></p>')
    pieces.append('<h2 style="page-break-before:always">Spis treści</h2>')
    for i,c in enumerate(chapters,1):pieces.append(f'<p>{i:02}   '+escape(c['name'])+'</p>')
    for i,c in enumerate(chapters,1):
        pieces.append(f'<h2 style="page-break-before:always">{i:02}   '+escape(c['name'])+'</h2>')
        for p in c['body'].splitlines():
            if p.strip():pieces.append('<p>'+escape(p.strip())+'</p>')
    buf=QBuffer();buf.open(QIODevice.WriteOnly)
    writer=QPdfWriter(buf);writer.setTitle(book['title']);writer.setCreator('Wallfice')
    writer.setResolution(144)
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.A5),QPageLayout.Portrait,QMarginsF(18,19,17,20),QPageLayout.Millimeter))
    doc=QTextDocument();doc.setDefaultFont(QFont('Georgia',11))
    doc.setDefaultStyleSheet('h1,h2{color:#14394b;font-family:Georgia} h2{margin-bottom:20px} p{margin:0 0 6px 0;line-height:132%;color:#243445}')
    doc.setHtml(''.join(pieces));doc.print_(writer)
    del writer
    buf.close();raw=bytes(buf.data())
    if len(PdfReader(BytesIO(raw)).pages)<len(chapters)+2:raise ValueError('Nie potwierdzono liczby stron w PDF.')
    return raw
