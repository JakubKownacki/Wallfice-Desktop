from threading import Event
from wallfice.office.source_cards import ATLAS, select

def test_local_source_selection():
    rows=select(None,'Prezentacja o kosmosie ze slajdem o Saturnie',ATLAS,3,Event(),lambda _:None)
    assert rows[0]==ATLAS[0] and rows[-1]==ATLAS[-1] and 'Saturna' in rows[1][0]
    cards=[(k,'Dane z dokumentu','Karta','') for k in ('Start','Dostawy','Obroty','Etaty','Koniec')]
    assert select(None,'Pokaż etaty',cards,3,Event(),lambda _:None)==[cards[0],cards[3],cards[-1]]
