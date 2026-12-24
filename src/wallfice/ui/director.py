"""Generate in the worker, save only after successful completion."""
from pathlib import Path
from PySide6.QtCore import QStandardPaths
from ..office import director,project_pack
from . import comparison,dom_tools
from .dom_widgets import guarded,reveal,notice

def run(start,text,keys):
    h=start.h
    project=h.w.project
    paths=tuple(start.paths)
    def job(engine,cancel,msg):
        return director.make(engine,text,paths,cancel,msg)
    def save(result):
        if project!=h.w.project or paths!=tuple(start.paths):
            return notice(start,'Zmieniono projekt lub pliki. Ponów polecenie.')
        title,files=result
        folder=QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
        if not folder:raise ValueError('Nie znaleziono folderu Dokumenty.')
        root=Path(folder)/'Wallfice'
        root.mkdir(exist_ok=True,parents=True)
        if keys=={'photos'}:
            import tempfile
            from ..office.quick import write_new
            target=Path(tempfile.mkdtemp(prefix='Zdjęcia-',dir=root))
            for name,data in files.items():write_new(target/name,data)
        else:
            saved=project_pack.save(root,title,files)
            target=next(iter(saved.values())).parent
        h.w.notify(f'Gotowe · {len(files)} plików · {target}. Sprawdź treści przed użyciem.')
        reveal(target)
    done=lambda result:guarded(start,lambda:save(result))()
    if keys & {'photos','merge','xlsx'}:
        return comparison.run_job(h.w,h,'Wallfice',lambda c,p:job(None,c,p),done)
    return dom_tools.ai(h,'Jedno polecenie · lokalne AI',job,done)
