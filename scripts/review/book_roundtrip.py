"""Cross-check chapter text in the DOCX and EPUB created by writer_check.py."""
from docx import Document
from pypdf import PdfReader
from pathlib import Path
import sys
import json
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from wallfice.office import books

def verify(folder):
    document=Document(folder/'Szkic.docx')
    sections={}
    current=None
    for p in document.paragraphs:
        if p.style.name=='Heading 1':
            current=p.text
            assert current not in sections
            sections[current]=[]
        elif current and p.text.strip():
            sections[current].append(p.text.strip())
    assert len(sections)==3
    with ZipFile(folder/'Szkic.epub') as z:
        assert z.testzip() is None
        toc=ET.fromstring(z.read('OPS/nav.xhtml'))
        for i,(name,paragraphs) in enumerate(sections.items(),1):
            assert paragraphs
            filename=f'c{i}.xhtml'
            assert any(a.get('href')==filename and a.text==name for a in toc.findall('.//{*}a'))
            xml=ET.fromstring(z.read('OPS/'+filename))
            assert xml.find('.//{*}h1').text==name
            assert [''.join(p.itertext()).strip() for p in xml.findall('.//{*}p')]==paragraphs
            print(name,len(' '.join(paragraphs).split()),'words · DOCX = EPUB')
    pdf=PdfReader(folder/'Szkic.pdf')
    text=' '.join(' '.join(page.extract_text() for page in pdf.pages).split())
    assert all(name in text for name in sections)
    print('PDF headings OK',len(pdf.pages),'pages')
    checkpoint=folder.parent/'zapis-2.json'
    if checkpoint.exists() and folder.name=='chapters':
        data=json.loads(checkpoint.read_text())
        for chapter in data['chapters']:
            body='\n\n'.join(sections[chapter['name']])
            if chapter['body']:assert chapter['body'].split()==body.split()
            chapter['body']=body
        print('Saved text of first two chapters matches final export')
        print('Content warnings except final note which was not checkpointed')
        print([w for w in books.check(data,generated=True) if 'Brakuje notatki' not in w])

if __name__=='__main__':verify(Path(sys.argv[1]))
