from pathlib import Path
from collections import Counter
import json
from PySide6.QtWidgets import QDialog,QVBoxLayout,QListWidget,QListWidgetItem,QFileDialog,QPlainTextEdit
from PySide6.QtCore import Qt
from wallfice.office import hub,personal,organizer
from .dom_widgets import row,label,btn,confirm,notice
from . import comparison
def volume(root,cancel,progress):
    folders=Counter();big=[];groups={};sizes=Counter()
    for i,p in enumerate(personal.files(root,True)):
        if cancel():raise InterruptedError('Anulowano odczyt.')
        if i>=30000:raise ValueError('Wybierz folder do 30 tys. plików.')
        try:size=p.stat().st_size
        except OSError:continue
        sizes[size]+=1;big.append((size,p))
        folders[p.relative_to(root).parts[0] if p.parent!=root else 'Pliki w katalogu głównym']+=size
    for size,p in big:
        if size>=1000000 and sizes[size]>1:
            progress('Porównuję zawartość · '+p.name)
            try:groups.setdefault((size,personal.digest(p,cancel)),[]).append(str(p))
            except OSError:pass
    lines=['Rozmiar folderów','']+[f'{n/1000000:.2f} MB   ·   {k}' for k,n in folders.most_common(50)]
    lines+=['','Największe pliki','']+[f'{n/1000000:.2f} MB   ·   {p}' for n,p in sorted(big,reverse=True)[:30]]
    lines+=['','Identyczna zawartość od 1 MB · SHA-256','']
    for (size,digest),paths in groups.items():
        if len(paths)>1:lines.extend([f'{len(paths)} × {size/1e6:.2f} MB',*paths,''])
    return '\n'.join(lines)
def dashboard(s):
    d=QDialog(s);d.setWindowTitle('Dane lokalne');d.resize(790,600);v=QVBoxLayout(d)
    v.addWidget(label('Co zajmuje miejsce?','heading'));db=s.store.db
    v.addWidget(label('Rozmiary dotyczą zawartości wpisów. Wyczyszczenie listy nie usuwa dokumentów źródłowych. Operacje na rękopisach i projektach są trwałe.','mini',True))
    ls=QListWidget();v.addWidget(ls);text=QPlainTextEdit();text.setReadOnly(True);v.addWidget(text)
    defs=[('Wyszukiwarka','local_find','fragments','find'),('Rękopisy z historią','manuscripts','payload','writer'),('Zapisane wersje stron','web_versions','content','code'),('Notatki i pozycje czytania','reading','notes','reader')]
    from ..office import web_projects
    project=getattr(s.h.w,'project',0)
    with db:web_projects.schema(db)
    fields=[('Szkic tego projektu','current_site','code'),('Profil firmy w projekcie','brand_local','code'),('Szkic WWW','site_scratch','code'),('Ostatnie pliki','recent_v9',''),('Ostatnie narzędzia','local_actions','')]
    if project:
        fields.extend([('Podpis graficzny w projekcie','signature_png',''),('Historia plików projektu i przypięcia','files3',''),('Pracownia i zlecenia w tym projekcie','atelier13','')])
        fields.append(('Szkice filmów i robocze nagrania w projekcie','film_131',''))
        fields.append(('Wersje sprzed podziału projektów','old_versions','code'))
    def refresh():
        ls.clear()
        for name,table,col,tool in defs:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name=?",(table,)).fetchone():continue
            filt=' WHERE project=?' if table=='web_versions' else ''
            n,size=db.execute(f'SELECT count(*),sum(length(cast({col} as blob))) FROM {table}'+filt,(project,) if filt else ()).fetchone()
            item=QListWidgetItem(f'{name}   ·   {n} wpisów   ·   {(size or 0)/1000:.1f} kB');item.setData(Qt.UserRole,(name,table,tool));ls.addItem(item)
        for name,k,tool in fields:
            if k=='film_131':
                n,size=db.execute("SELECT COUNT(*),SUM(length(value)) FROM hub_setting WHERE project=? AND key GLOB 'film_131_*'",(project,)).fetchone()
                item=QListWidgetItem(f'{name}   ·   {n} szkiców i pliki robocze')
                item.setData(Qt.UserRole,(name,k,tool));ls.addItem(item)
                continue
            if k=='old_versions':
                n,size=db.execute('SELECT count(*),sum(length(cast(content as blob))) FROM web_versions WHERE project=0').fetchone()
                if n:
                    item=QListWidgetItem(f'{name}   ·   {n} wpisów   ·   {size/1000:.1f} kB')
                    item.setData(Qt.UserRole,(name,k,tool));ls.addItem(item)
                continue
            item=QListWidgetItem(f'{name}   ·   {len(hub.get(s.store,project if k in ("current_site","brand_local","files3","atelier13","signature_png") else 0,"site_scratch" if k=="current_site" else k).encode())/1000:.1f} kB');item.setData(Qt.UserRole,(name,k,tool));ls.addItem(item)
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='find_prefs'").fetchone():
            text.setPlainText('\n'.join(f'{stamp}  ·  {root}\nPominięte  ·  {", ".join(json.loads(skip)) or "brak"}' for root,skip,stamp in db.execute("SELECT * FROM find_prefs WHERE stamp<>''")))
        else:text.setPlainText('Nie ma zindeksowanych folderów. Wybierz Znajdź plik, aby dodać pierwszy folder.')
    def clear():
        if not ls.currentItem():return
        name,table,tool=ls.currentItem().data(Qt.UserRole)
        if tool and (tool in s.windows or getattr(s.h.w,'ai_worker',None)):raise ValueError('Zamknij narzędzie i zakończ zadania przed czyszczeniem.')
        if not confirm(d,'Trwale usunąć wszystkie wpisy z kategorii „'+name+'”? Nie można tego cofnąć.'):return
        if table in [t[1] for t in defs]:
            with db:
                if table=='web_versions':db.execute('DELETE FROM web_versions WHERE project=?',(project,))
                else:db.execute(f'DELETE FROM {table}')
                if table=='local_find' and db.execute("SELECT 1 FROM sqlite_master WHERE name='find_prefs'").fetchone():db.execute("UPDATE find_prefs SET stamp=''")
        elif table in ('current_site','site_scratch'):
            for key in ('site_scratch','site_last_brand','site_last_preview'):
                hub.put(s.store,project if table=='current_site' else 0,key,'')
        elif table=='old_versions':
            with db:db.execute('DELETE FROM web_versions WHERE project=0')
        elif table=='film_131':
            from .design.media import Media
            from .timeline import Movie
            from PySide6.QtWidgets import QApplication
            if any(isinstance(w,(Movie,Media)) and w.isVisible() for w in QApplication.topLevelWidgets()):
                raise ValueError('Zamknij najpierw montaż i napisy.')
            import shutil
            cache=s.store.home/'film-projects'/str(int(project))
            if cache.is_dir():shutil.rmtree(cache)
            with db:db.execute("DELETE FROM hub_setting WHERE project=? AND key GLOB 'film_131_*'",(project,))
        elif table=='signature_png':hub.put(s.store,project,table,'')
        elif table=='files3':
            for key in ('files3','filemeta3','pinned3'):hub.put(s.store,project,key,'{}' if key=='filemeta3' else '[]')
            s.dashboard.refresh_files()
        elif table=='atelier13':hub.put(s.store,project,table,'{}')
        elif table=='brand_local':hub.put(s.store,project,table,'')
        else:hub.put(s.store,0,table,'' if table=='site_scratch' else '[]')
        s.side.refresh();refresh()
    def scan():
        root=QFileDialog.getExistingDirectory(d,'Analiza rozmiarów i duplikatów. Bez zmian na dysku.')
        if not root:return
        folder=organizer.check_root(s.store,Path(root))
        comparison.run_job(s.h.w,d,'Miejsce na dysku',lambda c,p:volume(folder,c.is_set,p),lambda r:text.setPlainText(r) if d.isVisible() else None)
    from .side_desk import report
    v.addLayout(row(btn('Wyczyść wybraną kategorię',clear),btn('Sprawdź program',lambda:report(s)),btn('Analizuj folder',scan,'Search','go'),None,btn('Zamknij',d.accept)))
    refresh();d.exec()
    if not getattr(s.h.w,'ai_worker',None):d.deleteLater()

