from pathlib import Path
import sys
import av
import json
from PySide6.QtWidgets import QApplication
from wallfice.ui import shorts
from wallfice.office import speech
app=QApplication([])
video=speech.ROOT.parent/'examples/Napisy/polski.mp4'
out=Path(sys.argv[1])
settings=shorts.plan('Usuń długie przerwy, popraw dźwięk, dodaj angielskie napisy i zrób trzy krótkie filmy w pionie')
assert settings==(3,True,True,'en')
clips=shorts.process(video,out,settings,lambda:False,lambda msg:None)
entries=json.loads((clips/'Wyniki.json').read_text())
assert len(entries)==3
for item in entries:
    path=clips/item['plik']
    assert item['napisy'] and item['jezyk']=='en'
    sub=path.with_suffix('.en.srt').read_text()
    assert '-->' in sub
    with av.open(str(path)) as src:
        frames=list(f.pts for f in src.decode(video=0) if f.width*16==f.height*9)
        assert frames
        print(path.name,len(frames),'frames 9:16',sub[:72])
