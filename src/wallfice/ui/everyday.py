"""Route reviewed operations into native editors and applets."""
from pathlib import Path
import re,json,datetime
from PySide6.QtWidgets import QApplication,QFileDialog,QInputDialog,QMessageBox,QDialog,QVBoxLayout,QListWidget,QListWidgetItem
from PySide6.QtCore import Qt
from wallfice.office import hub,intent,personal,quick as q
from .dom_widgets import confirm,label,btn,save,row,guarded,notice
from .launchpad import actions,ALL,DISK_IMAGES,AUDIO_PLAYLISTS
from . import comparison,dom_tools

def folder(start,p):
    from .finder import Finder
    win=start.open_window('find',lambda:Finder(start))
    win.select_root(p)

def recent(s,k=None):
    raw=json.loads(hub.get(s.store,0,'local_actions','[]'))
    if k:
        keys=[k]+[v for v in raw if v!=k and v in ALL]
        hub.put(s.store,0,'local_actions',json.dumps(keys[:10]))
        return
    if raw:return s.pick(raw,'Ostatnio wybrane narzędzia')
    return s.pick(title='Wybierz pierwszą czynność')

def paths_for(s,many=True):
    if s.paths:return list(s.paths)
    if many:paths=QFileDialog.getOpenFileNames(s,'Wybierz pliki')[0]
    else:paths=[QFileDialog.getOpenFileName(s,'Wybierz plik')[0]]
    return [Path(p) for p in paths if p]

def setfiles(s,paths,k,text):
    h=s.h;f=h.files
    if not paths:return
    if k=='pdf' and any(p.suffix.lower()=='.docx' for p in paths):k='doc'
    if k=='jpg' and any(p.suffix.lower()=='.pdf' for p in paths):return run(s,'pages',text)
    if not h.receive(paths,True):return
    if not f.setmode(k):return
    if k in ('jpg','png','webp','pdf','doc'):
        try:fmt,lim,dims=q.requirements(text)
        except ValueError:
            if re.search(r'\d\s*(?:[kKmM][bB]|x|×)',text):raise
            fmt=lim=dims=None
        if lim:f.limit.setValue(int(lim))
        elif k in ('jpg','png','webp') and 'zmniejsz' not in intent.clean(text):f.limit.setValue(0)
        if dims and k not in ('pdf','doc'):
            f.widthval.setValue(dims[0]);f.heightval.setValue(dims[1]);f.fit.setCurrentIndex(2)
    if k in ('mp3','mp4'):
        m=re.search(r'od\s*(\d+)\s*(?:s|sekund)?\s*do\s*(\d+)',text.lower())
        if m:f.start.setValue(int(m[1]));f.end.setValue(int(m[2]))
    h.status.setText("Sprawdź kolejność i ustawienia. Wybierz Przygotuj kopię, aby zapisać wynik.")
    s.assign([]);s.input.clear()
    if k=='ocr':f.generate()

def read_for(s,paths,done):
    def job(c,p):
        chunks=[]
        for i,path in enumerate(paths,1):
            if c.is_set():raise InterruptedError("Anulowano odczyt.")
            p(f"Odczyt {i} z {len(paths)}")
            txt=personal.text_from(path,c.is_set)
            if not txt.strip():raise ValueError("Brak tekstu w pliku "+path.name)
            chunks.append(txt)
            if sum(map(len,chunks))>2000000:raise ValueError("Wybierz mniejszy zestaw materiałów.")
        return '\n\n'.join(chunks)
    comparison.run_job(s.h.w,s.h,'Czytanie materiałów',job,lambda result:guarded(s,lambda:done(result))())

def run(s,k,text=''):
    h=s.h;paths=list(s.paths)
    if k in ('pdf_highlight', 'pdf_note', 'detach_estimate'):
        from .context_actions import annotate, detach_estimate
        return detach_estimate(s) if k == 'detach_estimate' else annotate(s, k)
    if k == 'unzip' and text:
        from .context_actions import one_file
        archive = one_file(s, '.zip')
        if archive:
            return setfiles(s, [archive], k, text)
        return
    if k == 'project_backup' and paths:
        raise ValueError('Kopia obejmuje projekty. Usuń załączniki, aby kontynuować, lub wybierz „Spakuj pliki do ZIP”.')
    if k=='smart_forms':
        from .smart_forms import open_form
        return open_form(s,paths)
    if k=='last_document':
        recent_files=s.dashboard.recents
        recent_files.refresh()
        s.input.clear()
        if recent_files.topLevelItemCount():
            return recent_files.open(recent_files.topLevelItem(0))
        return notice(s,'W tym projekcie nie ma jeszcze ostatnich dokumentów. Użyj „Otwórz plik”.')
    if k=='screen_capture':
        from .media_lab import record
        s.input.clear()
        return record(s,2)
    if k=='shorts':
        from .shorts import dialog
        return dialog(s,paths,text)
    if k=='film_guide':
        from .walkthrough import from_film
        return from_film(s,paths)
    # These applets can be opened without replacing or consuming other attachments.
    from .tool_catalog import PROJECT_TOOLS
    if k in PROJECT_TOOLS:
        from .project_tools import run as project_run
        recent(s,k);return project_run(s,k,text)
    if k=='mail':
        recent(s,k);return h.w.office.open_inbox()
    if k=='local_ai':
        recent(s,k);comparison.settings(h.w);s.side.refresh();return
    if k=='rescue':
        from .rescue import Rescue
        recent(s,k);win=s.open_window(k,lambda:Rescue(h.w))
        if len(paths)==1 and paths[0].suffix.lower() in DISK_IMAGES and paths[0].is_file() and not win.job:
            win.scan(paths[0],bool(re.search(r'\b(?:usuniet|skasowan)',intent.clean(text))));s.assign([])
        elif not win.job and not paths:
            query=intent.clean(text)
            if re.search(r'\bkosz(?:a|u)?\b',query):
                win.why.setCurrentIndex(0)
                win.bin_dialog()
            elif re.search(r'\b(?:pendri\w*|usb|karty pamieci)\b',query):
                win.why.setCurrentIndex(0)
                (win.usb if win.usb.isVisible() else win.select_media).setFocus()
                win.state.setText('Wybierz „Odzyskaj z pendrive’a”. Jeśli masz już kopię całego nośnika, wybierz „Otwórz obraz”.')
            elif 'napraw' in query or 'odbuduj' in query:win.why.setCurrentIndex(1)
        s.input.clear();return win
    if k in ('brief','service','licence','law'):
        from .briefs import launch
        return launch(s,paths,text,('brief','service','licence','law').index(k))
    if len(paths)==1 and paths[0].is_dir() and k not in ('find','all','actions','memories','fala'):
        raise ValueError('Dodałeś folder. Wybierz „Z folderu do prezentacji” lub usuń folder z listy przed inną czynnością.')
    if k=='memories' and len(paths)==1 and paths[0].is_dir():
        paths=sorted(p for p in paths[0].iterdir() if p.suffix.lower() in q.PHOTOS and not p.is_symlink() and p.is_file())
    if k=="actions":
        from .file_choices import choose
        return choose(s,paths)
    if k=="all":return s.pick()
    if k=='history':return recent(s)
    if k not in ALL:raise ValueError('Wybierz narzędzie z listy.')
    recent(s,k)
    from . import assist_home
    if k in assist_home.ah.NAMES:return assist_home.run(s,k,text)
    from ..office.fala import AUDIO
    if k=='open' and paths and all(Path(f).suffix.lower() in AUDIO|{'.m3u8','.m3u'} for f in paths):k='fala'
    if k=='fala':
        from .fala import Player
        win=s.open_window(k,lambda:Player(s))
        if paths:
            supported=all(p.suffix.lower() in AUDIO|AUDIO_PLAYLISTS for p in paths) or (len(paths)==1 and paths[0].is_dir())
            if supported:win.add(paths,True);s.assign([])
            else:win.status.setText('Dodane materiały pozostają na pulpicie. Wybierz lokalne pliki muzyczne w Fali.')
        s.input.clear();return win
    if k=='record' and 'fala' in s.windows:
        pl=s.windows['fala'];pl.engine.halt();pl.buttons()
    if k=='portrait':
        from .portrait import Portrait
        win=s.open_window(k,lambda:Portrait(s.h.w))
        if len(paths)>1:raise ValueError('Wybierz jedno zdjęcie do dokumentu.')
        if text:win.kind.setCurrentIndex(int('legitymac' in intent.clean(text)))
        if paths:win.load_path(paths[0]);s.assign([])
        if text:win.command(text)
        s.input.clear();return win
    if k in ('casepack','devices','subs','memories','trace','outbox'):
        from .life import open_tool
        return open_tool(s,k,text,paths)
    if k=='cut':
        from .retouch import open_photo
        return open_photo(s,'photo_cut',text,paths)
    if k=='retouch':
        from .retouch import Retouch
        win=s.open_window(k,lambda:Retouch(s.h.w))
        if paths:win.add(paths)
        return win
    if k=="captions" and len(paths)<=1:
        from .design.media import Media
        dlg=Media(h,paths[0] if paths else None,text)
        try:
            if not paths:
                dlg.pick()
                if not dlg.path:return
            return dlg.exec()
        finally:
            dlg.deleteLater()
    if k in ('timeline','captions') or (k=='video' and intent.video_action(text)=='words'):
        from .timeline import timeline
        if not paths and (k!='timeline' or text):
            paths=paths_for(s)
            if not paths:return
        if len(paths)==1 and paths[0].suffix.lower() in AUDIO|{'.aac'}:
            from .caption_studio import open_audio
            return open_audio(s,paths[0])
        return timeline(s,paths,text or ('Napisy PL i EN' if k=='captions' else ''))
    if k=='storage':
        from .private_data import dashboard
        return dashboard(s)
    if k in ('receipts','letters','versions_doc'):
        from . import paperwork
        if k=='receipts':return paperwork.bills(s,paths,text)
        if k=='letters':return paperwork.mailing(s,paths)
        return paperwork.compare(s,paths)
    if k=='writer':
        from .writer import Writer
        w=s.open_window(k,lambda:Writer(s))
        if paths:
            if not confirm(s,'Wczytać tekst z wybranych plików do notatek nowej książki? Pozostanie w lokalnym rękopisie.'):return w
            def got(raw):
                if s.windows.get('writer') is not w:return
                if len(raw)>6000 and not confirm(w,'Zachować w notatkach pierwsze 6000 znaków? Model używa krótszych fragmentów.'):return
                w.new_book(text or 'Nowa opowieść na podstawie notatek');w.bible.setPlainText(raw[:6000]);w.flush();w.tabs.setCurrentIndex(1)
            read_for(s,paths,got);s.assign([])
        elif text:w.new_book(text)
        s.input.clear()
        return w
    if k=='agenda':
        from .agenda import Agenda
        w=s.open_window(k,lambda:Agenda(s))
        w.query(text,paths);s.input.clear()
        if paths:s.assign([])
        return w
    if k=='tools':return h.select(0)
    if k in ('reader','code'):
        if k=='reader':
            from .library_view import Reader
            win=s.open_window(k,lambda:Reader(s))
            if paths:win.open(paths[0])
        else:
            from .site_studio import Studio
            win=s.open_window(k,lambda:Studio(s))
            if paths and all(Path(p).suffix.lower() in ('.docx','.pdf','.txt','.pptx','.odt') for p in paths):
                if not confirm(s,'Wczytać fragmenty wybranych dokumentów do edytowalnego szkicu strony? Zostaną na tym komputerze. Sprawdź treść przed eksportem.'):return win
                def use_source(raw):
                    if s.windows.get('code') is not win:return
                    from ..office import sites_local
                    parts=[' '.join(x.split()) for x in raw.splitlines() if x.strip()]
                    if not parts:raise ValueError('Brak czytelnej treści do umieszczenia na stronie.')
                    data=sites_local.plan(text or 'Strona internetowa',win.kind.currentText())
                    data.update(line=parts[0][:92],intro=' '.join(parts[1:])[:400] or parts[0][:400],
                                about=' '.join(parts[1:])[400:1050],_order=['story'] if len(' '.join(parts[1:]))>400 else [])
                    if data['_style']=='Książka':
                        data.update(heading='Fragment',first='Początek',desc1=' '.join(parts)[:580],second='',third='',desc2='',desc3='',_order=['offer','story'])
                    win.prompt.setText(text)
                    win.apply(data,'')
                    win.info.setText('Wczytano fragmenty źródeł. Sprawdź skróty, dane kontaktowe i nazwę przed eksportem.')
                read_for(s,paths,use_source)
            elif paths and all(Path(p).suffix.lower() in ('.jpg','.jpeg','.png','.webp') for p in paths):
                from ..office import webcraft
                if len(paths)>12:raise ValueError('Wybierz do 12 zdjęć do projektu.')
                photos=[webcraft.photo(Path(p),'Zdjęcie '+str(i)) for i,p in enumerate(paths,1)]
                win.prompt.setText(text or 'Portfolio fotograficzne')
                win.ai(photos=photos)
            elif paths:win.import_source(paths[0])
            elif text:win.prompt.setText(text);win.ai()
        s.assign([]);s.input.clear()
        return win
    if k=='open':
        if not paths:return h.openfile()
        if len(paths)!=1:raise ValueError("Wybierz jeden dokument do edycji.")
        path=paths[0];ext=path.suffix.lower()
        if ext in q.DOCUMENTS:return h.editor(path)
        if ext in ('.txt','.epub','.md'):return run(s,'reader')
        if ext in ('.py','.html','.htm','.css','.js','.json'):return run(s,'code')
        return h.receive(paths,True)
    if k in ('docx','slides','sheet','blank_pdf'):
        kind={'slides':'pptx','sheet':'xlsx','blank_pdf':'pdf'}.get(k,k)
        if paths:
            if k=='slides' and (paths[0].suffix.lower()!='.pptx' or 'z ' in text):return run(s,'gift',text)
            if k=='sheet' and paths[0].suffix.lower() in q.PHOTOS|{'.pdf','.txt','.csv'}:return run(s,'picture_table',text)
            if k=='docx' and paths[0].suffix.lower()!='.docx':return setfiles(s,paths,'merge',text)
            return run(s,'open')
        if k=='slides' and text.strip().lower() not in ('','prezentacja','nowa prezentacja','utwórz prezentację','zrób prezentację','prezentacje'):
            from .atelier import launch
            return launch(s,False,text)
        return h.new_doc(kind)
    if k=='cleanup':return h.select(4)
    if k=='find':
        from .finder import Finder
        w=s.open_window('find',lambda:Finder(s))
        if text:w.lookup(text)
        return w
    if k=='phone':
        from .relay import phone
        return phone(h)
    if k in ('mp3','mp4','zip','unzip','jpg','png','webp','pdf','doc','merge','ocr'):
        return setfiles(s,paths_for(s),k,text)
    if k=='mask':
        files=paths_for(s,False)
        if files and h.receive(files,True):return h.redact()
        return
    if k=='letter':
        h.select(2)
        if 'reklam' in intent.clean(text):h.choose_form('Reklamacja')
        return
    if k=='archive':
        if paths:return run(s,'bill',text)
        h.select(3);h.archive_query.setText(intent.terms(text) if 'znajdz' in intent.clean(text) else '')
        return
    if k=='expense':return save(h,'Wydatki','.xlsx',personal.ledger(personal.search(h.db)))
    if k=='quiz':
        from .edu import open_edu
        if paths:
            edu=open_edu(s)
            edu.import_files(paths,prompt=text)
            return edu
        if not text or intent.clean(text) in ("nauka","wallfice edu","quiz"):
            return open_edu(s)
        return open_edu(s,h.source.toPlainText().strip(),prompt=text)
    if k in ('learn','translate','gift','text_pdf','meeting'):
        def receive(t):
            from .school import deck
            if k=='gift':return deck(s,t)
            if k=='text_pdf':
                from .word_paper import pdf_bytes
                from wallfice.editors.word import load
                return save(h,'Tekst','.pdf',pdf_bytes(load(personal.document('Notatki',t))))
            if not h.put_text(t):return
            if k=='translate':h.translate_text(text)
            elif k=='meeting' or 'notatk' in intent.clean(text):h.output.setPlainText(personal.study(t,'Notatki'))
        if paths:return read_for(s,paths,receive)
        if k in ('learn','translate') and not h.source.toPlainText().strip():
            h.select(1);h.source.setFocus()
            h.status.setText("Wklej tekst po lewej lub wybierz Wczytaj / OCR. Tłumaczenie wymaga lokalnego modelu.")
            return
        from .school import material
        return material(s,receive)
    if k in ('video','record'):
        from .media_lab import media
        return media(s,intent.video_action(text) if k=='video' else k,paths)
    from .utility import apply
    return apply(s,k,paths,text)

