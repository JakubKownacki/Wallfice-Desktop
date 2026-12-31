"""Tools sharing the current local project."""
from PySide6.QtWidgets import QMessageBox
from . import comparison

def summarize(parent,office,text,instruction,output):
    from .editor_ai import answer
    w=office.w
    home=w.store.home
    if not comparison.model_path(home).is_file():
        QMessageBox.information(parent,"Lokalne AI","Wskaż model GGUF w ustawieniach lokalnego AI.")
        return
    if not text.strip():return
    def job(cancel,progress):
        with comparison.server(home,cancel,progress) as engine:
            from wallfice.office.events import sections,excerpts
            chunks=list(sections(text))
            parts=[]
            for n,chunk in enumerate(chunks,1):
                if cancel.is_set():raise InterruptedError("Anulowano.")
                progress(f"Fragment {n} z {len(chunks)}")
                parts.append(answer(engine,instruction+" Nie przypisuj osób bez podstawy w tekście.",chunk))
            dates=list(excerpts(text))
            if dates:parts.append("# Daty do weryfikacji · cytaty z notatki\n"+"\n".join(dates))
            return "\n\n".join(parts)
    def done(value):
        try:output.setPlainText(value)
        except RuntimeError:pass
    comparison.run_job(w,parent,"Analiza lokalna",job,done)


import json,time,tempfile,queue
from pathlib import Path
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QTabWidget,QListWidget,QLineEdit,
    QPlainTextEdit,QLabel,QFileDialog,QInputDialog,QWidget,QTreeWidget,QTreeWidgetItem)
from wallfice.office import hub,studio,delivery_mobile,delivery_voice,automation
from wallfice.editors.files import read_file,write_file
from .results import label,btn

def tools(office):
    from .operator import planner
    w=office.w
    store,p=w.store,w.project
    dlg=QDialog(w)
    dlg.setWindowTitle("Wallfice · Studio")
    dlg.resize(1000,690)
    box=QVBoxLayout(dlg)
    tabs=QTabWidget()
    box.addWidget(tabs)
    def tab(text):
        page=QWidget()
        tabs.addTab(page,text)
        return QVBoxLayout(page)
    def guarded(fn):
        try:fn()
        except Exception as e:QMessageBox.warning(dlg,"Studio",str(e))
    def bar(layout,*items):
        row=QHBoxLayout()
        layout.addLayout(row)
        for text,fn in items:row.addWidget(btn(text,lambda fn=fn:guarded(fn)))
    def opened(kind,ident):
        if mic:
            raise ValueError("Dokument zapisano w Moich plikach. Zatrzymaj nagrywanie przed przejściem do edytora.")
        if body.toPlainText().strip() and (body.document().isModified() or name.isModified()):save()
        if result.toPlainText().strip():hub.note(store,p,title()+" · szkic AI",result.toPlainText(),kind="studio")
        if kind!="pdf" and images.count():
            status.setText("Dokument zapisano w Moich plikach. Skan czeka na zapis.")
            return
        dlg.accept()
        QTimer.singleShot(0,lambda:office.simple.open_saved(kind,ident))
    page=tab("Notatki i spotkania")
    main=QHBoxLayout()
    page.addLayout(main)
    left,right=QVBoxLayout(),QVBoxLayout()
    main.addLayout(left,1)
    main.addLayout(right,3)
    query=QLineEdit()
    query.setPlaceholderText("Szukaj w historii")
    left.addWidget(query)
    listing=QListWidget()
    left.addWidget(listing)
    name=QLineEdit()
    name.setPlaceholderText("Tytuł notatki lub prezentacji")
    right.addWidget(name)
    body=QPlainTextEdit()
    body.setPlaceholderText("Wpisz treść lub wczytaj nagranie WAV. Wiersz zaczynający się od # tworzy nagłówek i nowy slajd.")
    right.addWidget(body,2)
    result=QPlainTextEdit()
    result.setPlaceholderText("Tu pojawi się szkic podsumowania lokalnego AI. Sprawdź go przed zapisaniem.")
    right.addWidget(result,1)
    status=label("Zapis tworzy nową wersję w tym projekcie. Nagrywaj za zgodą uczestników.","sub")
    page.addWidget(status)
    def title():return name.text().strip()[:150] or "Notatka ze spotkania"
    def content():
        text=body.toPlainText().strip()
        if not text:raise ValueError("Wpisz treść.")
        return text
    def refresh():
        listing.clear()
        for row in studio.notes(store,p,query.text()):
            listing.addItem(row["title"]+"\n"+row["stamp"])
            listing.item(listing.count()-1).setData(Qt.UserRole,row)
    def save():
        hub.note(store,p,title(),content(),kind="studio")
        query.clear()
        refresh()
        body.document().setModified(False)
        name.setModified(False)
        status.setText("Zapisano nową wersję w projekcie.")
    def discard():
        if not (body.document().isModified() or name.isModified() or result.toPlainText()):return True
        return QMessageBox.question(dlg,"Studio","Pominąć niezapisane zmiany i szkic AI?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes
    def load(item=None):
        if not discard():return
        data=item.data(Qt.UserRole) if item else {}
        name.setText(data.get("title",""))
        body.setPlainText(data.get("body",""))
        result.clear()
    listing.itemDoubleClicked.connect(load)
    query.textChanged.connect(refresh)
    refresh()
    def meeting_event():
        from .events import propose
        from wallfice.office.events import excerpts
        choices=list(excerpts(content()))
        if not choices:raise ValueError("Brak dat w notatce.")
        s,ok=QInputDialog.getItem(dlg,"Terminy w notatce","Wybierz cytat",choices,0,False)
        if ok:propose(w,s)
    def scenario():
        from wallfice.office.decks import outline
        material=content()
        home=store.home
        if not comparison.model_path(home).is_file():
            result.setPlainText(outline(material))
            status.setText("Ułożono szkic regułami lokalnymi. Popraw tekst i wybierz „Slajdy ze szkicu”.")
            return
        def job(cancel,progress):
            with comparison.server(home,cancel,progress) as engine:
                return outline(material,engine,cancel,progress)
        comparison.run_job(w,dlg,"Układanie treści slajdów",job,result.setPlainText)
    def make_slides(use_draft=False):
        from wallfice.editors.files import DocumentDraft
        from wallfice.office.decks import STYLES
        style,ok=QInputDialog.getItem(dlg,"Prezentacja","Wybierz motyw",list(STYLES),0,False)
        if ok:
            text=result.toPlainText() if use_draft else content()
            opened("pptx",DocumentDraft(store,p,"pptx",title(),studio.slides(title(),text,style)).id)
    def export():
        data=studio.slides(title(),content())
        f=QFileDialog.getSaveFileName(dlg,"Prezentacja","Prezentacja.pptx","PowerPoint (*.pptx)")[0]
        if f:
            write_file(f,data)
            status.setText("Zapisano edytowalne slajdy w "+f)
    def ask():
        text,ok=QInputDialog.getText(dlg,"Plan","Wpisz własne polecenie. Treść notatki nie uruchamia działań.")
        if ok and text.strip():planner(office,text)
    def transcribe(f,cleanup=None):
        config=store.db.execute("SELECT value FROM office_prefs WHERE name='local_speech'").fetchone()
        args=json.loads(config[0]) if config else []
        def job(cancel,progress):
            try:return delivery_voice.transcribe(f,*args)
            finally:
                if cleanup:cleanup.cleanup()
        comparison.run_job(w,dlg,"Transkrypcja lokalna",job,body.appendPlainText)
    def audio():
        f=QFileDialog.getOpenFileName(dlg,"Nagranie","","WAV (*.wav)")[0]
        if f:transcribe(f)
    mic=None
    def record():
        nonlocal mic
        if not mic:
            dev=delivery_voice.Microphone()
            dev.start()
            mic=dev
            button.setText("Zatrzymaj i przepisz")
            status.setText("Nagrywanie z mikrofonu…")
        else:
            tmp=tempfile.TemporaryDirectory()
            path=Path(tmp.name)/"spotkanie.wav"
            device,mic=mic,None
            button.setText("Nagraj spotkanie")
            status.setText("Nagrywanie zatrzymane.")
            device.stop(path)
            transcribe(path,tmp)
    def speech():
        exe=QFileDialog.getOpenFileName(dlg,"Zaufany lokalny whisper-cli","","Program (*.exe)")[0]
        if not exe:return
        model=QFileDialog.getOpenFileName(dlg,"Model wielojęzyczny","","Model (*.bin)")[0]
        if model:
            with store.db:store.db.execute("INSERT OR REPLACE INTO office_prefs VALUES('local_speech',?)",(json.dumps([exe,model]),))
    button=btn("Nagraj spotkanie",lambda:guarded(record))
    left.addWidget(button)
    bar(left,("WAV",audio),("Whisper…",speech))
    bar(right,("Nowa",load),("Zapisz wersję",save),("Terminy",meeting_event),("Zleć zadanie",ask),
        ("Podsumuj",lambda:summarize(dlg,office,content(),"Po polsku wypisz decyzje, osoby, terminy i otwarte pytania, tylko z notatek. Użyj nagłówków #.",result)))
    def briefing():
        from wallfice.office import decks
        from wallfice.editors.files import DocumentDraft
        text=content()
        modes={"Decyzje zarządu":0,"Ryzyka projektu":1,"Zadania zespołu":2,"Harmonogram":3}
        mode,ok=QInputDialog.getItem(dlg,"Prezentacja robocza","Wybierz cel. Materiał zawiera cytaty wewnętrzne.",list(modes),0,False)
        if not ok:return
        theme,ok=QInputDialog.getItem(dlg,"Wygląd","Motyw prezentacji",list(decks.STYLES),0,False)
        if not ok:return
        assets=decks.assets(store,p)
        image=None
        if assets:
            options=["Bez zdjęcia"]+[f"{a['code']} · {a['w']} × {a['h']} · {a['token'][:7]}" for a in assets]
            selected,ok=QInputDialog.getItem(dlg,"Zdjęcie zatwierdzone w tym projekcie","Wybierz materiał",options,0,False)
            if not ok:return
            if selected!=options[0]:
                asset=assets[options.index(selected)-1]
                image=(asset["code"],decks.asset(store,p,asset["code"],asset["token"]))
        src=dict(name=title(),parts=[dict(text=text,label="Notatka ze spotkania")])
        data=decks.from_sources(title(),[src],theme,modes[mode],image)
        opened("pptx",DocumentDraft(store,p,"pptx","Robocze · "+title(),data).id)
    bar(right,("Ułóż scenariusz",scenario),("Slajdy ze szkicu",lambda:make_slides(True)),("Prezentacja zespołu",briefing))
    bar(right,("Dodaj szkic do notatki",lambda:(body.appendPlainText(result.toPlainText()),result.clear())),
        ("Protokół DOCX",lambda:opened("docx",studio.minutes(store,p,title(),content()))),("Edytuj slajdy",make_slides),("PPTX",export))
    scan=tab("Skaner PDF")
    scan.addWidget(label("Wybierz zdjęcia lub prześlij je z telefonu. Każde zdjęcie to strona. OCR jest w narzędziach otwartego PDF."))
    row=QHBoxLayout()
    scan.addLayout(row,1)
    images=QListWidget()
    row.addWidget(images,1)
    preview,qr=QLabel(),QLabel()
    for part in (preview,qr):
        part.setAlignment(Qt.AlignCenter)
        row.addWidget(part,2)
    notice=label("Odbiór z telefonu wyłączony.")
    scan.addWidget(notice)
    fingerprint=label("")
    scan.addWidget(fingerprint)
    fingerprint.hide()
    def display():
        item=images.currentItem()
        preview.clear()
        if item:
            pix=QPixmap()
            pix.loadFromData(item.data(Qt.UserRole))
            preview.setPixmap(pix.scaled(345,390,Qt.KeepAspectRatio,Qt.SmoothTransformation))
    images.currentRowChanged.connect(display)
    def add(data,name):
        if images.count()>=40:raise ValueError("Zapisz pierwsze 40 stron.")
        images.addItem(name)
        images.item(images.count()-1).setData(Qt.UserRole,data)
        images.setCurrentRow(images.count()-1)
    def browse():
        for f in QFileDialog.getOpenFileNames(dlg,"Zdjęcia","","Zdjęcia (*.png *.jpg *.jpeg *.webp)")[0]:
            add(studio.photo(read_file(f)),Path(f).name)
    def move(n):
        i=images.currentRow()
        if i>=0 and 0<=i+n<images.count():
            images.insertItem(i+n,images.takeItem(i))
            images.setCurrentRow(i+n)
    def turn():
        item=images.currentItem()
        if item:item.setData(Qt.UserRole,studio.photo(item.data(Qt.UserRole),-90))
        display()
    server=None
    def stop():
        nonlocal server
        if server:server.close()
        server=None
        qr.clear()
        fingerprint.clear()
        fingerprint.hide()
        notice.setText("Odbiór z telefonu wyłączony.")
    def phone():
        stop()
        if QMessageBox.question(dlg,"Skaner","Włączyć odbiór przez HTTPS na 5 minut? Używaj zaufanej sieci Wi-Fi. Przed wysłaniem zdjęć porównaj odcisk certyfikatu na obu urządzeniach.",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        ips=delivery_mobile.local_ips()
        if not ips:raise ValueError("Brak lokalnego adresu sieci.")
        addr,ok=QInputDialog.getItem(dlg,"Wi-Fi","Wybierz adres komputera",ips,0,False)
        if not ok:return
        nonlocal server
        server=studio.Scanner(addr)
        try:
            buf=studio.BytesIO()
            delivery_mobile.qr_image(server.url).save(buf,"PNG")
            pix=QPixmap()
            pix.loadFromData(buf.getvalue())
            qr.setPixmap(pix)
            mark=server.server.fingerprint
            fingerprint.setText("HTTPS · Porównaj odcisk SHA-256 na telefonie. Jeśli nie możesz go potwierdzić, przerwij.\n"+mark[:48]+"\n"+mark[48:])
            fingerprint.show()
        except Exception:
            stop()
            raise
    def tick():
        if not server:return
        if time.monotonic()>=server.until:return stop()
        notice.setText("Zeskanuj kod telefonem  ·  "+str(int(server.until-time.monotonic()))+" s")
        try:data=server.pages.get_nowait()
        except queue.Empty:return
        if images.count()>=40:
            stop()
            notice.setText("Limit 40 stron. Odbiór zakończony. Ostatniego zdjęcia nie dodano.")
        else:add(data,"Telefon · "+str(images.count()+1))
    timer=QTimer(dlg)
    timer.timeout.connect(tick)
    timer.start(400)
    bar(scan,("Zdjęcia…",browse),("Telefon · QR",phone),("Wyłącz odbiór",stop),("Obróć",turn),("Wyżej",lambda:move(-1)),("Niżej",lambda:move(1)),("Usuń",lambda:images.takeItem(images.currentRow())))
    bar(scan,("Utwórz i otwórz PDF",lambda:opened("pdf",studio.scanned(store,p,"Skan",[images.item(i).data(Qt.UserRole) for i in range(images.count())]))))
    trends=tab("Finanse miesięczne")
    trends.addWidget(label("Sprzedaż i faktury według miesiąca, waluty i podstawy kwoty. Zmiana dotyczy poprzedniego miesiąca."))
    table=QTreeWidget()
    table.setHeaderLabels(["Zestawienie","Okres","Waluta","Podstawa","Razem","Zmiana","Pozycje"])
    trends.addWidget(table)
    info=label("")
    trends.addWidget(info)
    def totals():
        from collections import defaultdict
        from decimal import Decimal
        from datetime import date,timedelta
        table.clear()
        errors=0
        for group,fetch in (("Sprzedaż",automation.sales_data),("Faktury",automation.costs)):
            rows,issues=fetch(store,p)
            errors+=len(issues)
            buckets=defaultdict(list)
            for x in rows:
                if not x["period"]:
                    errors+=1
                    continue
                buckets[x["period"],x["unit"],x["basis"]].append(x)
            def amount(items):return sum(Decimal(i["amount"]) for i in items)
            for (period,unit,basis),items in sorted(buckets.items(),reverse=True):
                prev=(date.fromisoformat(period+"-01")-timedelta(days=1)).strftime("%Y-%m")
                prior=buckets.get((prev,unit,basis))
                diff=f"{amount(items)-amount(prior):+.2f}" if prior else "—"
                parent=QTreeWidgetItem(table,[group,period,unit,basis,f"{amount(items):.2f}",diff,str(len(items))])
                for i in items:QTreeWidgetItem(parent,[i["file"],i["day"],unit,i["label"],i["amount"]])
        info.setText(f"Pozycje do sprawdzenia lub bez miesiąca · {errors}. Rozwiń wiersz, by zobaczyć źródła.")
        for n in range(7):table.resizeColumnToContents(n)
    tabs.currentChanged.connect(lambda i:guarded(totals) if i==2 else None)
    def close_check():
        if (mic or images.count()) and QMessageBox.question(dlg,"Studio","Zakończyć bez zapisu skanu lub nagrania?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        if discard():dlg.done(0)
    dlg.reject=close_check
    try:dlg.exec()
    finally:
        timer.stop()
        stop()
        if mic:mic.close()
        dlg.deleteLater()
