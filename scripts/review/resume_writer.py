"""Continue a small, synthetic acceptance case after an interrupted local engine."""
from contextlib import closing
from pathlib import Path
import json
import sqlite3
import sys
import tempfile
import threading
import time
from PySide6.QtWidgets import QApplication
from wallfice.office import books
from wallfice.ai.engine import Server
from book_roundtrip import verify


def run(binary,model,root):
    out=root/'chapters'
    out.mkdir(exist_ok=True)
    if all((out/('Szkic.'+fmt)).exists() for fmt in ['docx','pdf','epub']):
        return verify(out)
    start=time.monotonic()
    def log(msg):
        if 'SHA-256' not in str(msg):
            print(round(time.monotonic()-start,1),msg,flush=True)
    story=json.loads((root/'manuscript.json').read_text())
    assert story['title']=='Ostatnia karta' and len(story['chapters'])==3
    count=sum(bool(c['body']) for c in story['chapters'])
    if count==2:(root/'zapis-2.json').write_text(json.dumps(story,ensure_ascii=False))
    log(('Wczytano rozdziały',count))
    saved=[c['body'] for c in story['chapters'] if c['body']]
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/'writer.sqlite'
        with closing(sqlite3.connect(path)) as db:
            books.init(db)
            books.save(db,story)
        if count<3:
            with Server(model,threading.Event(),log,binary=binary) as engine:
                for i in range(count,3):
                    with closing(sqlite3.connect(path)) as db:
                        story=books.load(db,story['id'])
                    assert not story['chapters'][i]['body']
                    books.generate(story,i,engine,log)
                    with closing(sqlite3.connect(path)) as db:
                        books.save(db,story)
                    (root/'manuscript.json').write_text(json.dumps(story,ensure_ascii=False))
        with closing(sqlite3.connect(path)) as db:
            story=books.load(db,story['id'])
    assert [c['body'] for c in story['chapters'][:count]]==saved
    log(('Wynik kontroli',books.check(story,generated=True)))
    for fmt in ('DOCX','PDF','EPUB'):
        (out/('Szkic.'+fmt.lower())).write_bytes(books.export(story,fmt))
    verify(out)


if __name__=='__main__':
    app=QApplication([])
    run(*(Path(x).resolve() for x in sys.argv[1:]))
