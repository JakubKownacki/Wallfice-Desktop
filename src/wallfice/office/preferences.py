"""Preferences explicitly approved by a user, local to one project and contact."""
from datetime import date
from decimal import Decimal
import re
from . import hub

def find(store,p,name="",mail=""):
    rows=[r for r in hub.contacts(store,p) if (name and r["name"].strip().casefold()==name.strip().casefold())
        or (mail and r["mail"].casefold()==mail.strip().casefold())]
    if len(rows)!=1:return None
    return rows[0]

def get(store,p,code,include_old=False):
    row=store.db.execute("SELECT * FROM contact_preferences WHERE project=? AND code=?",(p,code)).fetchone()
    if row and (include_old or row["until_day"]>=date.today().isoformat()):return dict(row)
    return {}

def save(store,p,code,*,margin,delivery,currency,place,signoff,until_day):
    if not any(r["code"]==code for r in hub.contacts(store,p)):raise ValueError("Brak kontaktu w bieżącym projekcie.")
    if date.fromisoformat(until_day)<date.today():raise ValueError("Wybierz ważną datę.")
    def amount(field):
        val=str(field).replace(",",".").strip()
        if val and not re.fullmatch(r"\d{1,9}(?:\.\d{1,2})?",val):raise ValueError("Wpisz dodatnią kwotę lub 0.")
        return val
    margin,delivery=amount(margin),amount(delivery)
    if margin and Decimal(margin)>=100:raise ValueError("Marża musi być mniejsza niż 100%.")
    if len(place)>130 or len(signoff)>300 or not re.fullmatch("[A-Z]{3}",currency):
        raise ValueError("Sprawdź walutę, adres dostawy oraz podpis.")
    with store.db:
        store.db.execute("INSERT OR REPLACE INTO contact_preferences VALUES(?,?,?,?,?,?,?,?)",
            (p,code,margin,delivery,currency,place.strip(),signoff.strip(),until_day))

def forget(store,p,code):
    with store.db:store.db.execute("DELETE FROM contact_preferences WHERE project=? AND code=?",(p,code))

