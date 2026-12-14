from PySide6.QtWidgets import QInputDialog,QMessageBox
from wallfice.office import events

def propose(w,text="",ident=None):
    store,p=w.store,w.project
    rows=store.reminders(p)
    sid=None
    if not list(events.excerpts(text)):
        choices={name+" · "+quote:(key,quote) for key,name,quote in events.corrections(store,p)}
        if not choices:raise ValueError("Brak jednoznacznej korekty. Wpisz datę w formacie DD.MM.RRRR.")
        pick,ok=QInputDialog.getItem(w,"Korekta","Sprawdź dokument i wybierz fragment",list(choices),0,False)
        if not ok:return
        sid,text=choices[pick]
    dates=events.dates(text)
    if ident or len(dates)>1 or not dates or any(t in text.casefold() for t in ("przenie","odpada","zamiast","korekt","odwoł")):
        options={f'#{r["id"]}  {r["day"]}  {r["title"]}':r for r in rows if not ident or r["id"]==ident}
        if not options:raise ValueError("Wybierz istniejący termin albo podaj nową datę z rokiem.")
        key,ok=QInputDialog.getItem(w,"Korekta","Który termin zmienić?",list(options),0,False)
        if not ok:return
        row=options[key]
        ident,previous,title=row["id"],row["day"],row["title"]
        if any(r["quote"].strip()==text.strip() and r["old"] for r in events.history(store,p,ident)):
            raise ValueError("Ta korekta została już zastosowana. Jeśli termin zmienił się ponownie, wpisz nową datę.")
        dates=events.proposed_dates(text,previous)
    else:
        previous=None
        title,ok=QInputDialog.getText(w,"Nowy termin","Nazwa wydarzenia",text="Termin dostawy" if "dostaw" in text.casefold() else "Spotkanie")
        if not ok:return
    if not dates:raise ValueError("Nie odczytano nowej daty.")
    choices=[d.isoformat() for d in dates]
    day,ok=QInputDialog.getItem(w,"Zatwierdź termin",text[:360]+"\n\n"+title+" · "+((previous+" → ") if previous else ""),choices,0,False)
    if not ok:return
    return events.apply(store,p,title,day,text,ident,previous,sid)

