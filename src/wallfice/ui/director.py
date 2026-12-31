"""Generate in the worker, save only after successful completion."""
from pathlib import Path
from PySide6.QtCore import QStandardPaths
from ..office import director
from . import comparison,dom_tools
from .dom_widgets import guarded,reveal,notice

def review(parent,root,title,files,paths):
    """Review a complete batch. Edits are provisional until the user accepts."""
    from PySide6.QtWidgets import (QDialog,QVBoxLayout,QLabel,QDialogButtonBox,
        QPlainTextEdit,QTabWidget,QWidget,QLineEdit,QComboBox,QFormLayout)
    from PySide6.QtCore import Qt
    dlg=QDialog(parent)
    dlg.setWindowTitle("Sprawdź pliki przed zapisem")
    dlg.resize(730,525)
    box=QVBoxLayout(dlg)
    def line(value):
        item=QLabel(value)
        item.setTextFormat(Qt.PlainText)
        item.setWordWrap(True)
        box.addWidget(item)
        return item
    heading=line(title)
    heading.setObjectName('paneTitle')
    line(f"Nowy folder w {root}. Pliki źródłowe pozostaną bez zmian.")
    detail=QPlainTextEdit()
    detail.setReadOnly(True)
    detail.setAccessibleName("Zakres i źródła")
    rows=["Pliki do utworzenia"]
    for fmt,data in files.items():
        rows.append(f"• {fmt.upper()}   ·   {len(data):,} B".replace(",", " "))
    rows+=["","Źródła"]+([str(p) for p in paths] or ["Treść polecenia. Brak plików źródłowych."])
    editable=isinstance(files,director.DraftSet)
    if editable:
        tabs=QTabWidget()
        tabs.addTab(detail,"Plan i źródła")
        form=QWidget()
        layout=QFormLayout(form)
        pick=QComboBox()
        pick.setAccessibleName("Część projektu")
        titles=QLineEdit()
        body=QPlainTextEdit()
        note=QPlainTextEdit()
        cards=[list(row) for row in files.cards]
        pick.addItems([str(i)+'. '+c[0] for i,c in enumerate(cards,1)])
        pick.setMinimumContentsLength(12)
        pick.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        layout.addRow("Część",pick)
        layout.addRow("Tytuł",titles)
        layout.addRow("Treść",body)
        layout.addRow("Źródło" if files.from_files else "Wyróżnienie",note)
        body.setReadOnly(files.from_files)
        note.setReadOnly(files.from_files)
        hint=QLabel("Możesz zmienić tytuł. Cytat i wskazanie miejsca pochodzą z pliku." if files.from_files else
                    "Poprawki trafią do wszystkich formatów. Limit tytułu to 78 znaków, każdego pola treści 225.")
        hint.setWordWrap(True)
        layout.addRow(hint)
        tabs.addTab(form,"Popraw treść")
        box.addWidget(tabs,1)
        def select(i):
            titles.setText(cards[i][0])
            body.setPlainText(cards[i][1])
            note.setPlainText(cards[i][2])
        def edit(col,value):
            i=pick.currentIndex()
            cards[i][col]=value
            if col==0:
                pick.setItemText(i,f"{i+1}. "+value)
                if i==0:heading.setText(value[:78])
        def summary():
            changed=tuple(map(tuple,cards))!=files.cards
            listing=["• "+k.upper() for k in files] if changed else None
            shown=(["Po poprawkach utworzę"]+listing+rows[len(files)+1:]) if changed else rows
            detail.setPlainText("\n".join(shown+["","Slajdy" if 'pptx' in files else "Treść projektu"]+
                [f"{i}. "+" · ".join(v for v in card if v) for i,card in enumerate(cards,1)]))
        pick.currentIndexChanged.connect(select)
        titles.textChanged.connect(lambda t:edit(0,t))
        body.textChanged.connect(lambda:edit(1,body.toPlainText()))
        note.textChanged.connect(lambda:edit(2,note.toPlainText()))
        tabs.currentChanged.connect(lambda i:summary() if i==0 else None)
        select(0)
        summary()
    else:
        if 'pptx' in files:
            from io import BytesIO
            from pptx import Presentation
            rows+=["","Slajdy"]
            for i,slide in enumerate(Presentation(BytesIO(files["pptx"])).slides,1):
                values=[sh.text for sh in slide.shapes if getattr(sh,"text","").strip()]
                rows.append(f"{i}. "+" · ".join(values))
        if 'wcv' in files:
            import json
            fields=json.loads(files['wcv']).get('fields',{})
            rows+=["","Dane CV"]+[str(v) for v in fields.values() if v]
        detail.setPlainText("\n".join(rows))
        box.addWidget(detail,1)
    status=line("Sprawdź kwoty, terminy, nazwiska i cytaty w źródłach. Tekst AI może zawierać błędy. Zapis jest lokalny.")
    actions=QDialogButtonBox()
    actions.addButton("Anuluj",QDialogButtonBox.RejectRole)
    submit=actions.addButton("Zapisz pliki",QDialogButtonBox.AcceptRole)
    def finish():
        if editable and tuple(map(tuple,cards))!=files.cards:
            submit.setEnabled(False)
            try:
                files.revise(cards)
            except Exception as exc:
                status.setText(str(exc) or "Nie udało się zastosować poprawek. Sprawdź treść.")
                return
            finally:submit.setEnabled(True)
        dlg.accept()
    actions.accepted.connect(finish)
    actions.rejected.connect(dlg.reject)
    box.addWidget(actions)
    ok=dlg.exec()==QDialog.Accepted
    dlg.deleteLater()
    return ok

def snapshot(paths):
    result=[]
    for p in paths:
        st=Path(p).stat()
        result.append((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns))
    return tuple(result)

def run(start,text,keys):
    h=start.h
    project=h.w.project
    paths=tuple(start.paths)
    before=snapshot(paths)
    def job(engine,cancel,msg):
        return director.make(engine,text,paths,cancel,msg)
    def save(result):
        if project!=h.w.project or paths!=tuple(start.paths):
            return notice(start,'Zmieniono projekt lub pliki. Ponów polecenie.')
        title,files=result
        if set(files)=={'pptx'}:
            if snapshot(paths)!=before:raise ValueError("Pliki zmieniły się podczas przetwarzania.")
            from wallfice.editors.files import DocumentDraft
            from wallfice.office import decks
            from .slides import Editor
            from .desktop import present
            raw=files['pptx']
            prepared=decks.load(raw)
            draft=DocumentDraft(h.w.store,project,'pptx',getattr(files,'title',title) or 'Prezentacja',raw)
            h.change(False,False)
            present(h.w.office,Editor(h.w.office,draft,prepared))
            if start.input.text().strip()==text:start.input.clear()
            h.w.notify('Prezentacja gotowa · zapisano w Wallfice. Sprawdź treść przed udostępnieniem.')
            return
        folder=QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
        if not folder:raise ValueError('Nie znaleziono folderu Dokumenty.')
        root=Path(folder)/'Wallfice'
        if snapshot(paths)!=before:raise ValueError("Pliki zmieniły się podczas przetwarzania. Wczytaj je ponownie.")
        if isinstance(files,director.DraftSet) or len(files)>1 or 'pptx' in files or 'xlsx' in files:
            if not review(start,root,title,files,paths):
                return h.w.notify("Anulowano. Nie zapisano żadnych plików.")
        if project!=h.w.project or paths!=tuple(start.paths) or snapshot(paths)!=before:
            raise ValueError("Projekt lub źródła uległy zmianie. Sprawdź je i ponów polecenie.")
        root.mkdir(exist_ok=True,parents=True)
        target=director.save(root,getattr(files,"title",title),files)
        if start.input.text().strip()==text:start.input.clear()
        h.w.notify(f'Gotowe · {len(files)} plików · {target}. Sprawdź treści przed użyciem.')
        reveal(target)
    done=lambda result:guarded(start,lambda:save(result))()
    if not paths and keys & {'photos','merge'}:return notice(start,'Dodaj pliki z menu obok wyszukiwarki.')
    from ..office import source_cards
    if paths and keys=={'pptx'} and ' z kart ' in ' '+source_cards.clean(text)+' ':
        return comparison.run_job(h.w,h,'Dobieram slajdy z Twoich kart',lambda c,p:job(None,c,p),done)
    if not paths and keys=={'pptx'} and source_cards.overview(text) and director.count(text)<=len(source_cards.ATLAS):
        return comparison.run_job(h.w,h,'Dobieram slajdy z lokalnej biblioteki',lambda c,p:job(None,c,p),done)
    if ('pptx' in keys and (director.slide_notes.literal(text) or director.excerpts(text))) or keys & {'photos','merge'} or ('xlsx' in keys and 'pptx' not in keys and director.is_estimate(text)):
        return comparison.run_job(h.w,h,'Wallfice',lambda c,p:job(None,c,p),done)
    return dom_tools.ai(h,'Jedno polecenie · lokalne AI',job,done)
