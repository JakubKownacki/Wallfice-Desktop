"""Combine the original catalogue with current isolated tests, without reusing old pass flags."""
import csv
from collections import Counter
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from wallfice.ui.tool_catalog import metadata,requirements
from wallfice.ui.launchpad import ALL

ROOT=Path(__file__).resolve().parents[2]
PASS='DZIAŁA I PRZETESTOWANA'
FIX='NAPRAWIONA I PRZETESTOWANA'
PART='CZĘŚCIOWO DZIAŁA'
NONE='NIEZWERYFIKOWANA'
FAIL='NIE DZIAŁA'
FIELDS=['Identyfikator','Nazwa','Obszar','Status w podanym zakresie','Zakres próby lub brak wdrożenia',
        'Wymagania','Uruchomienie','Źródła','Sprawdzenie interfejsu','Offline','Błąd lub granica dowodu',
        'Zmiana','Dowody w archiwum testowym','Przed zmianą (historyczne)','Poprzednie ograniczenie']
extra={
'project_compare':('Qwen i reguły odczytały 3 PDF. Ceny 1200, 110 i 920 PLN zgodne z dokumentami. Brak okresu zablokował ranking. Ponownie otwarto XLSX i DOCX.','offers.log | gallery/compare.png'),
'project_result':('Odczyt po zapisie oraz osobna regresja ponownego otwarcia bazy. Wyjaśnienie braku rankingu w oknie wyniku.','offers.log | gallery/comparison-result.png'),
'project_connect_mail':('Lokalna strona testowa, parowanie i odłączenie rozszerzenia, utworzenie celu z dowodem. Bez prawdziwej sesji Gmail.','run/mail-local.log'),
'docx':('Ponowne otwarcie szkicu po awarii po automatycznym zapisie, tekst i integralność SQLite.','run/crash-check.log'),
'sheet':('Kosztorys 4891,00 → 6241,50 i ponowne otwarcie arkusza.','run/amount.log'),
'blank_pdf':('Pusta strona oraz wstawienie kolejnej.','run/embedded.log'),
'captions':('Korekta, PL EN ES, pięć formatów napisów, trzy MP4 i trzy ścieżki MKV.','film.log | run/blocked-media.log'),
'local_ai':('Prawdziwy Qwen rozpoznał kosztorys i pakiet oferty. Sprawdzono rzeczywiste pliki.','model.log'),
'record':('Whisper rozpoznał mowę z MP4. Nie testowano fizycznego mikrofonu.','film.log'),
'translate':('Próba tłumaczenia dwóch fraz przez angielski. Korekta językowa nadal konieczna.','film.log'),
'project_quote':('Po podaniu warunków zapisano DOCX, PDF oraz szkic EML bez wysyłania.','model.log'),
'project_estimate':('Zmiana ilości, odczyt netto po eksporcie, wykrycie zmiany poza pakietem.','run/amount.log'),
'project_memory':('Umowa na 2500 zł, odróżnienie 2501 zł i izolacja drugiego projektu.','final/test_connected.xml'),
'code':('Strona projektu i witryna pięciostronicowa w Chromium.','website-final.log | run/browser.log'),
'offline_kit':('Integralność EXE, montaż Qwen i kopia 4 pakietów mowy bez pobierania.','install-phase.log | kit-check.log'),
'project_backup':('Utworzenie i rozpakowanie kopii w odrębnym katalogu.','run/blocked-ip.log'),
'project_restore':('Odczyt bazy odtworzonej z kopii.','run/blocked-ip.log'),
'tools':('119 identyfikatorów, przypisania ikon i wyszukiwanie w katalogu.','run/assets.log | run/embedded.log'),
'writer':('Kontrola powtórzeń i progu długości szkicu AI. Krótki rozdział autora nie wywołuje uwagi o objętości.','final/test_connected.xml | writer.log'),
'rescue':('Obraz testowy, eksport na osobny system plików, porównanie czterech plików i skrótów.','final/test_connected_projects.xml'),
'project_delivery':('Rozbieżność w dostawie i przejście do oryginału faktury.','run/delivery.log'),
}
updates={
'captions':'Wielojęzyczne napisy i lektor w jednym oknie.',
'translate':'Wspólne modele tłumaczeń.',
'writer':'Oddzielna kontrola szkiców i scen. Wykrywanie powtórzeń.',
'project_memory':'Polskie zapytania kwotowe w zakresie projektu.',
'project_estimate':'Powiązanie kosztorysu z pakietem firmy.',
'offline_kit':'Wymuszony komplet i SHA-256 podczas instalacji zestawu USB.',
'local_ai':'Ustawienia generowania prozy oddzielone od zadań liczbowych.',
'tools':'Profile skrótów korzystają z kluczy katalogu.',
}
# A scope line represents a bounded local behaviour. Larger modules stay partial.
bounded=set('blank_pdf letter cv versions_doc merge text_pdf pages ocr scan jpg png webp portrait cut mp4 mp3 code project_folder project_cases project_delivery archive bill receipts expense returns project_estimate project_reports rescue find names zip unzip send_pack casepack visit migrate project_backup project_restore project_text_size actions history'.split())
# Req id | status | area | narrow test or unimplemented requirement | evidence | limit
new=[
('03',PART,'Agent i polecenia','Rozpoznanie intencji, kontrola planu, zapis kosztorysu oraz oferty','model.log','Brak pełnej trwałej kolejki wszystkich narzędzi z wycofywaniem.'),
('04',PASS,'Pakiet firmy przy podanych danych','11 plików i ZIP, wykrycie zmian, otwarcie strony','run/amount.log | website-final.log','Plan, ceny i terminy ustala użytkownik. Brak automatycznej publikacji.'),
('05.1',PART,'Transkrypcja','Whisper, polski MP4 i odczyt napisów z czasami','film.log','Krótka próbka bez rozpoznawania osób i pełnego zestawu kodeków.'),
('05.2',PASS,'Napisy PL EN ES z polskiego MP4','SRT VTT TXT ASS SSA, przełączalne MKV i kopie MP4','film.log','Dwa zdania, bez certyfikacji jakości językowej.'),
('05.3',PART,'Korekta napisów','Dzielenie, łączenie, kontrola czasów, wznowienie JSON','gallery.log | final/test_connected.xml','Nie przetestowano wszystkich układów, szablonów i kombinacji pisma.'),
('05.4',PART,'Lektor angielski','WAV i MP4 z niezerowym dźwiękiem, kontrola długości','film.log','eSpeak NG na Linuksie. Brak separacji muzyki i klonowania, DLL Windows nieuruchomiona.'),
('05.5',PART,'Montaż i skróty','Przycinanie i eksport z audio','final/test_wallfice12.xml','Brak kompletnego montażu według polecenia, automatycznej anonimizacji i stabilizacji.'),
('05.6',PART,'Nauka z nagrania','Słowa z czasami, dokument, slajdy, fiszki i test','film.log','Bez długiego wykładu i OCR ekranu nagrania.'),
('06',PART,'Pracownia książek','Qwen, trzy rozdziały, 315 słów łącznie. Zapis SQLite i eksport do DOCX, PDF oraz EPUB','writer.log | final/test_connected.xml','Brak potwierdzenia spójności i kompletności całej powieści.'),
('06a',FIX,'Kontrola długości tekstu','Rozróżnienie prozy autora i szkicu AI','final/test_connected.xml | final/test_wallfice11.xml','Próg nie ocenia jakości literackiej.'),
('07',PART,'Projektowanie stron','5 podstron, linki, widoki i działanie w przeglądarce','run/browser.log','Nie potwierdzono swobodnego tworzenia aplikacji, gier i zmian dowolnego kodu.'),
('08',PART,'Grafika','Logo SVG i PNG powstaje razem z projektem','run/amount.log','Brak pełnego graficznego edytora warstw i lokalnej generacji obrazów.'),
('09',PART,'Reguły bez kodu','Regresja harmonogramu i działania lokalnego','final/test_automation13.xml','Nie potwierdzono całego procesu PDF do kalendarza i ciągłej usługi w tle.'),
('10',PART,'Powiązane dane','Wspólny eksport i wykrycie nowszego arkusza','run/amount.log','Brak synchronizacji wykresów między plikami w czasie rzeczywistym.'),
('11',PART,'Odzyskiwanie','Odtworzono bieżący szkic i pliki z obrazu testowego','run/crash-check.log | final/test_connected_projects.xml','Bez gwarancji odtworzenia ostatnich znaków lub danych fizycznie utraconych. Brak uniwersalnego kosza.'),
('12',PART,'Pamięć projektowa','Wykrycie kwoty i synonimów z odseparowaniem projektów','final/test_connected.xml','Indeks tekstowy. Brak niezależnego modelu wyszukiwania wektorowego.'),
('13',PART,'Pliki i porządki','Duplikaty, nazwy, archiwa i ograniczanie zmienianego zakresu','final/test_dom_rc4.xml | final/test_rc10.xml','Nie potwierdzono grupowania każdego dokumentu według treści.'),
('14',PART,'Nauka','Materiały z transkrypcji i quiz','film.log','Brak pełnej adaptacji poziomu, map myśli i walidacji merytorycznej.'),
('15',PART,'Finanse','Podsumowanie PLN i prognoza po uzupełnieniu komórek','run/amount.log | model.log','Brak pełnego audytu podatkowego i wszystkich formatów importu.'),
('16',PART,'Spotkania','Przetwarzanie już zapisanego nagrania','film.log','Bez rzeczywistego spotkania, mikrofonu i zatwierdzenia terminów.'),
('17',PART,'Tłumacz','Wspólne tłumaczenie tekstu i napisów, 14 wyborów wyniku','film.log','Źródła PL EN ES. Pomyłki językowe. Brak pełnego zachowania układu dokumentów.'),
('18',NONE,'Sterowanie głosowe','Nie testowano sprzętu mikrofonowego','—','Brak pełnego sterowania głosem w systemie Windows.'),
('19',PASS,'Sejf pojedynczych kopii','Szyfrowanie i odczyt, błędne hasło, wykrycie zmiany, ochrona oryginału','final/test_connected.xml','64 MiB. Bez odzyskania hasła. Oryginał pozostaje jawny.'),
('20',PART,'Współpraca lokalna','Eksport i ponowne otwarcie zestawu z ZIP','run/amount.log','Brak pełnej synchronizacji i rozstrzygania konfliktów pomiędzy komputerami.'),
('21',PASS,'Dziewięć profili skrótów','Sprawdzenie identyfikatorów i czterech różnych skrótów na profil','final/test_connected.xml','Zmienia szybkie działania. Bez zmiany tożsamości i danych.'),
('22',PART,'Odczyt skanów','Testy OCR i import tabel','final/test_ocr.xml','Brak ogólnego modelu wizyjnego i weryfikacji pisma odręcznego.'),
('23',FAIL,'Rejestrator ekranu','Nie wdrożono pełnej funkcji nagrania i tworzenia instrukcji','—','Nie ma kompletnej ścieżki z ukrywaniem fragmentów.'),
('24',FAIL,'Projektant inteligentnych formularzy','Nie wdrożono całego procesu','—','Istniejące edytory nie realizują całej specyfikacji formularzy.'),
('25',PART,'Kontekst projektu','Lokalne źródła, sprawy i wyniki dla wybranego projektu','final/test_connected.xml | run/delivery.log','Brak pełnego rozpoznawania sprzeczności i powrotu po miesiącu.'),
('26',PART,'Kontrola wyniku','Odczyt plików, warunki finansowe, znaczniki czasu, sumy','run/amount.log | film.log','Kontrole techniczne nie poświadczają prawdziwości treści.'),
('27',PART,'Przeciąganie i polecenia','Przypisanie pliku, polska fraza, Enter i wybór języków','final/test_connected.xml','Test dyspozycji przechwytuje otwarcie okna. Eksport sprawdzono oddzielnie.'),
('28',PART,'Szablony','Dokumenty, oferta, kosztorys i komplet firmy','model.log | run/amount.log','Nie sprawdzono wszystkich profesjonalnych szablonów.'),
('29',PART,'Silniki lokalne','Qwen, Whisper, Argos i eSpeak NG','model.log | film.log | media-lock.log','Bez pełnego wyboru modeli według GPU i VRAM, generacji obrazu oraz wszystkich profili mocy.'),
('30',PART,'Instalacja z jednego EXE i dziewięciu części','Rozpakowanie, kontrola pochodzenia i składanie modeli','kit-check.log | install-phase.log','Brak prób instalacji, naprawy, aktualizacji i odinstalowania na Windows 10/11.'),
('31',PART,'Wygląd','Zrzuty i pomiary układu pulpitu i katalogu','gallery.log | run/layout-2.log','Nie obejmuje wszystkich ekranów i natywnego DPI Windows.'),
('32',PART,'Obsługa','Wybór narzędzia klawiaturą i z pulpitu','final/test_connected.xml','Nie było niezależnych badań UX.'),
('33',PART,'Prywatność','Próba z blokadą gniazd IP, sejf i izolacja danych','run/blocked-ip.log | final/test_connected.xml','Nie jest to pełny audyt bezpieczeństwa lub praw do redystrybucji.'),
('34',PART,'Regresja katalogu','Spójność list 119, testy modułów i ikon','run/embedded.log | run/assets.log','Nie ma 119 kompletnych prób końcowych na docelowych systemach.'),
]
def build(base,output):
    tests=set()
    files=list((base/'final').glob('*.xml'))
    assert len(files)==50
    for xml in files:
        suite=ET.parse(xml).find('testsuite')
        assert all(int(suite.get(k))==0 for k in ('skipped','failures','errors'))
        tests.update(t.get('classname')+'.'+t.get('name') for t in suite.iter('testcase'))
    with (ROOT/'docs/rc3/macierz.csv').open(encoding='utf-8-sig') as f:
        historical=list(csv.reader(f))[1:]
    assert set(row[0] for row in historical)==set(ALL) and len(ALL)==119
    rows=[]
    for r in historical:
        key=r[0]
        matched=sorted(t for t in tests if re.search(r'(?<![.\w])'+re.escape(t)+r'(?![.\w])',r[-1]))
        scope,evidence=extra.get(key,('',''))
        for proof in filter(None,evidence.split(' | ')):
            assert (base/proof).is_file(),proof
        evidence=' | '.join(filter(None,[evidence,*matched]))
        if not scope:
            scope=r[9].split(' • ')[0] if matched else 'Brak próby funkcjonalnej'
        if not matched and key not in extra:
            status=NONE
        elif key in bounded and matched: status=PASS
        else: status=PART
        paths=re.sub('#L[0-9]+','',r[3])
        rows.append([key,metadata(key)[0],r[2],status,scope,requirements(key),'Katalog → '+metadata(key)[0],paths,
            'Qt, przekazanie identyfikatora do przechwyconej funkcji. Dalsze czynności tylko w zakresie testów.',
            'Bez osobnej próby odłączonego Windows dla tego narzędzia.',r[12] or 'Dalsze podfunkcje poza próbą',
            updates.get(key,'Regresja istniejącej ścieżki.'),evidence,r[8],r[12]])
    for n,status,area,scope,evidence,limit in new:
        for path in evidence.split(' | '):
            if path!='—': assert (base/path).is_file(),path
        rows.append(['Z'+n,area,'Zakres zamówienia',status,scope,'Linux x64 / Qt w testach. Windows x64 docelowo.',
            'Patrz instrukcja oraz zakres próby.','Testy w scripts/review oraz tests',
            'Zrzuty tylko dla przedstawionych widoków.','Patrz raport i próby z blokadą IP.',limit,area,evidence,'Osobny wymóg','—'])
    with output.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerows([FIELDS,*rows])
    print(len(rows),Counter(r[3] for r in rows))


if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]))
