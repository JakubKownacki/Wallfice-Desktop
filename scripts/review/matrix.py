"""Recompute the evidence ledger from the source catalog and two real JUnit runs."""
from pathlib import Path
import ast
import csv
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
import re
from wallfice.ui.tool_catalog import groups_for,metadata
from wallfice.ui.launchpad import ALL

OUT=Path('docs/audit')
UI=Path('src/wallfice/ui')
OK='DZIAŁA'
FIX='NAPRAWIONE I PRZETESTOWANE'
PART='CZĘŚCIOWO DZIAŁA'
FAIL='NIE DZIAŁA'
UNKNOWN='NIEZWERYFIKOWANE'

def write(name,rows):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        csv.writer(f,lineterminator='\n').writerows(rows)

def tests(folder):
    result={}
    for xml in sorted(folder.glob('*.xml')):
        for case in ET.parse(xml).iter('testcase'):
            key=case.get('classname')+'.'+case.get('name')
            if key in result:
                raise ValueError(key)
            child=next(iter(case),None)
            result[key]='OK' if child is None else child.tag+' '+re.sub(r'/workspace/[^ ]*/(repo|baseline)/','',child.get('message','')).splitlines()[0][:130]
    return result

def inventory():
    rows=[['Plik','Bajty','Rodzaj','Liczba definicji','Definicje w kolejności źródłowej']]
    for name in sorted(subprocess.check_output(['git','ls-files','-z']).decode().split(chr(0))):
        if not name or name.startswith('docs/audit/'):
            continue
        file=Path(name)
        defs=[]
        if name.endswith('.py'):
            tree=ast.parse(file.read_text('utf-8-sig'),filename=name)
            defs=sorted((n.lineno,n.name) for n in ast.walk(tree) if isinstance(n,(ast.ClassDef,ast.AsyncFunctionDef,ast.FunctionDef)))
        rows.append([name,file.stat().st_size,file.suffix or 'tekst',len(defs),' · '.join(f'{line} {title}' for line,title in defs)])
    write('pliki.csv',rows)
    print('Files outside audit',len(rows)-1,'definitions',sum(r[3] for r in rows[1:]))

def routes(k):
    found=[]
    for stem in ('project_tools','everyday','utility','assist_home','dom_tools','launchpad','tool_catalog'):
        file=UI/(stem+'.py')
        for line,txt in enumerate(file.read_text('utf8').splitlines(),1):
            if ("'"+k+"'") in txt or ('"'+k+'"') in txt:
                found.append(str(file)+'#L'+str(line))
                break
    return ' | '.join(found[:2])

# Each record names the exercised contract, not the entire surrounding module.
CASES="""
names|d|candidate_desktop:new_archive|Zmiana dwóch nazw w interfejsie, odczyt ZIP i kontrola oryginałów|Zapis kopii
actions|d|candidate_desktop:new_archive|Dobór akcji dla ZIP, wideo i pary DOCX z XLSX|Trzy zestawy
tomorrow|p|candidate_desktop:save_note|Zapisanie i odczytanie notatki na jutro|Wznowienie audio w połączeniu z kartami
project_profile|p|candidate_desktop:save_note|Zapis i odczyt wyboru profilu podstawowego|Przełączanie odtworzonych kopii
storage|p|candidate_desktop:storage_actual|Panel pokazuje 3,6 kB dla 3600 bajtów|Bez trwałego kasowania
appearance|d|candidate_desktop:theme_and_scale|Zapis wybranego trybu nocnego i rzeczywista zmiana obrazu|Jeden motyw dodatkowy
project_text_size|d|candidate_desktop:theme_and_scale|Zmiana wielkości na 110 procent i odczyt z preferencji|Odrębne od DPI systemu
visit|d|candidate_desktop:visit_and_return|Utworzenie teczki z notatką i identyczną kopią załącznika|Folder tymczasowy
returns|d|candidate_desktop:visit_and_return|Poprawna data 15.01.2027 i numer zwrotu|Jeden paragon testowy
project_roster|p|automation13:schedule_absence|Nieobecności i zatwierdzenie grafiku w arkuszu|Pozostałe zasady organizacji zespołu
project_changes|p|today:dashboard_to|Zmiana terminu i dowód poprzedniej wartości w historii|Pozostałe rodzaje zmian
project_setup|p|first_run16:defaults_do first_run16:cancel_invalid first_run16:folder_to_download|Domyślne ustawienia prywatności i anulowanie|Bez rzeczywistej konfiguracji konta
blank_pdf|d|candidate_flows:photo_conversions|Nowy PDF zawiera prawidłową pustą stronę|Kontrola przez niezależny parser
open|p|desk23:pdf_open word21:open_disk|Otwieranie rzeczywistych plików z dysku|Pozostałe skojarzenia Eksploratora
letter|d|candidate_flows:templates|Zapis próbek wszystkich szablonów do DOCX i PDF|Sprawdzono polskie znaki i otwieranie
cv|d|candidate_flows:templates|Edycja wzoru CV i zachowanie dopisku w DOCX|Próba lokalna
versions_doc|d|candidate_flows:templates rc9:comparison|Rozbieżność ceny 110 i 140 w akapitach DOCX|Próba lokalna
merge|p|candidate_flows:templates|Zamiana tekstu na edytowalny DOCX|Bez pełnego połączenia wielu plików
text_pdf|d|candidate_flows:scanned_invoice|Eksport notatki z kwotą do czytelnego PDF|Próba lokalna
project_studio|p|desk23:report_all rc3:meeting_photo|Złożenie raportu i slajdów ze źródeł|Nie wszystkie tryby i modele
doc|p|candidate_flows:photo_conversions|Utworzenie trzech stron z trzech obrazów|Pozostałe formaty wejściowe
pages|d|candidate_flows:photo_conversions|Dwie strony jako dwa poprawne obrazy w ZIP|Próba lokalna
scan|d|candidate_flows:photo_conversions|Dwa zdjęcia w dwustronicowym skanie A4|Próba lokalna
jpg|d|candidate_flows:photo_conversions|Konwersja i odczyt JPEG 400 × 240|Próba lokalna
png|d|candidate_flows:photo_conversions|Konwersja i odczyt PNG 400 × 240|Próba lokalna
webp|d|candidate_flows:photo_conversions|Konwersja i odczyt WebP 400 × 240|Próba lokalna
retouch|p|rc10:mask_studio|Usunięcie tła i metadanych w kopii|Pozostałe filtry
improve|p|candidate_flows:photo_conversions|Poprawa obrazu z zachowaniem rozmiaru|Jakość słabych skanów
mp3|d|candidate_flows:mp3_from|Trzy sekundy z filmu, prawidłowy strumień MP3 bez obrazu|Tolerancja 0,18 s
meeting|p|candidate_flows:home_ledger|Notatka ze znanym terminem i ilością|Pełna transkrypcja spotkania
learn|p|candidate_flows:home_ledger dom_rc4:study|Notatki i ćwiczenia z wprowadzonego tekstu|Pozostałe tryby nauki
explain|d|candidate_flows:home_ledger|Zrozumiałe objaśnienie braku miejsca i błędu dostępu|Dwa rozpoznane kody lokalne
brief|p|rc3:meeting_photo|Prezentacja ze źródła z ilustracją i notatkami|Pozostałe warianty dokumentów
archive|d|candidate_flows:home_ledger dom_rc4:archive_roundtrip|Zapis, wyszukanie i zachowanie danych po restarcie|Projekt próbny
bill|d|candidate_flows:scanned_invoice|Rozpoznanie 1230,50 PLN i terminu 22.12.2026 z faktury PNG|Czytelny syntetyczny skan
receipts|d|candidate_flows:scanned_invoice|Pozycja i jej zapisana suma w XLSX zgodne z fakturą|Jeden dokument
expense|d|candidate_flows:home_ledger rc9:expenses|Prawidłowa kwota po eksporcie oraz rachunki cykliczne|Projekt próbny
space|p|rc10:migration|Porównanie duplikatów po zawartości|Pomiar całych dysków
check|p|candidate_flows:photo_conversions|Odczyt wymiarów i metadanych zdjęcia|Brak pełnego audytu treści
outbox|p|rc11:private_sheet candidate_flows:photo_conversions|Kontrola plików i prywatności przed wysyłką|Bez wysyłania
send_pack|d|rc10:pack|Podział na archiwa z kontrolą limitu i integralności|Próba lokalna
casepack|d|rc11:bundle|Spis, ZIP i odmowa dla zmienionego pliku|Próba lokalna
migrate|d|rc10:migration|Kopia do innego folderu z zachowaniem oryginału|Próba na jednym komputerze
history|d|candidate_flows:home_ledger|Wznowienie ostatnich czynności bez powtórzeń|Restart bazy
docx|p|word21:edit_across word21:save_shortcut word21:mouse_drag|Edycja wielostronicowa, skrót zapisu i zmiana wymiarów ilustracji|Pełny układ obcych DOCX i druk sprzętowy
sheet|p|spreadsheet17:polish_functions sheet14:formula_crosssheet editors15:macro_container candidate_integrity:disk_full candidate_integrity:macro_extension|Formuły PL i między arkuszami, zachowanie starego pliku przy błędzie i zgodność rozszerzenia|Rzadkie funkcje, makra i zgodność z MS Office
slides|p|rc2:slides rc5:slide_click rc6:presenter_keeps|Układy, zaznaczenie, miniatura, zmiana rozmiaru i pokaz|Animacje i prezentacja na zewnętrznym ekranie
letters|p|rc9:letters|Dane korespondencji seryjnej|Pełna ścieżka wydruku
gift|p|rc7:study_and_deck|Dane i notatki w wygenerowanych slajdach|Jakość różnych prezentacji AI
project_library|p|wallfice12:search_export|Wyszukiwanie i eksport treści|Wszystkie typy biblioteki
pdf|p|office18:pdf_search rc5:pdf_reorder editors15:pdf_text|Wyszukiwanie, kolejność i tekst PDF|Wierność przy kompresji i każdy rodzaj zabezpieczenia
compare|p|delivery12:visual_layout|Różnice, dodana strona i obrót|Wszystkie typy skanów
ocr|f|ocr:real_scan ocr:mixed_pdf|Odczyt skanu i kolejność stron mieszanych|Odtworzono jawne dane treningowe
mask|p|upgrade25:pdf_mask|Zasłonięcie zaznaczenia w próbce PDF|Kontrola wszystkich ukrytych warstw
portrait|d|rc11:photo rc11:print|Przygotowanie próbki zdjęcia i arkusza PDF|Próba lokalna
cut|d|dom_rc4:bg|Usunięcie tła w obrazie testowym|Próba lokalna
picture_table|p|rc7:sheet_from_scan|Przekształcenie wyniku skanu na XLSX, zera wiodące|Złożone obrazy tabel
timeline|d|wallfice12:join_and wallfice12:movie_sound|Montaż i zachowanie ścieżki audio|Dodatkowo qa12/film.py
captions|d|wallfice12:translation_real wallfice12:vtt wallfice12:srt|Tłumaczenie lokalne i napisy SRT/VTT|Dodatkowo qa12/film.py
video|p|wallfice12:movie_sound wallfice12:filters|Filtry i dźwięk filmu|Pozostałe kodeki
mp4|d|wallfice12:join_and|Eksport MP4 H.264 z dźwiękiem AAC|Dodatkowo qa12/film.py
fala|p|final_candidate:real_mp3_decode rc11:playlist|Dekodowanie MP3 i lista odtwarzania|Sprzętowy odsłuch, głośność i przewijanie
memories|p|rc11:memories|Próba materiału wspomnieniowego|Pozostałe ustawienia eksportu
local_ai|p|comparison:missing_engine rc2:model_provenance|Obsługa braku silnika i pochodzenie modelu|Qwen na Linuksie osobno, Windows niepotwierdzony
project_question|p|comparison:stale_snapshot|Odrzucenie nieaktualnych danych|Odpowiedź modelu na trzech PDF bez pełnego wyniku
project_plan|f|candidate_integrity:model_plan upgrade26:operator_and|Odrzucenie niedozwolonych działań i właściwy plan kosztorysu oraz oferty|Poprawiono mylne przejście do podsumowania
project_memory|d|memory13:restart_resume memory13:search_spreadsheet|Wyszukiwanie i wznowienie indeksowania|Projekt próbny
quiz|p|rc7:study_and_deck|Generowanie fiszek z tekstu|Pełna sesja sprawdzianu
reader|p|rc8:open_book rc7:epub_sequence|Otwarcie i kolejność EPUB|Długie czytanie i wszystkie zakładki
writer|p|rc8:book_quality rc7:book_pages|Układ książki i kontrola jakości|Pełna długa książka z modelem
code|d|rc7:local_site rc7:site_copy|Archiwum i wczytanie projektu WWW|Dodatkowo site_check.py, bez hostowania
mail|p|maildesk:preflight_uncertain today:dashboard_to|Weryfikacja treści, zapis szkicu i nowy mail po restarcie|Brak prawdziwego konta
project_mail|p|maildesk:personal_style maildesk:hallucinated_amount|Styl i odrzucanie wymyślonych kwot|Bez poczty zewnętrznej
project_connections|p|office:imap_archive office:folder_changes|Folder oraz symulowane dane poczty|Bez zewnętrznego IMAP
project_connect_mail|p|workflows:gmail_initial workflows:oauth_callback maildesk:bridge_pairing|Testy odpowiedzi OAuth, Gmail i parowania z rozszerzeniem|Brak logowania u Google
project_folder|d|office:timer_indexes office:folder_changes|Indeksowanie i aktualizacja wskazanego folderu|Projekt próbny
project_waiting|p|maildesk:followup_partial candidate_integrity:catalog_filters|Wejście przez wyszukiwarkę i częściowa odpowiedź|Brak realnej synchronizacji
project_cases|d|workflows:case_checklist|Obsługa listy kontrolnej sprawy|Projekt próbny
project_delivery|f|delivery12:exact_invoice delivery12:visual_layout delivery12:receipt_retry|Dostawa, zgodność faktury, ponowienie i porównanie stron|Przywrócono ćwiczenia LT-4 i warianty PDF
project_calendar|p|desk23:calendar_from upgrade25:ics_and|Termin ze źródła i ICS|Zmiany stref czasowych i powiadomienia systemowe
project_automation|d|upgrade26:automation_idempotent automation13:schedule_absence|Powtarzalność i przerwy w harmonogramie|W działającej aplikacji
project_rules|p|automation13:monday_teaching|Reguła tygodniowa|Pozostałe warunki
project_manage|p|delivery12:independent_project|Izolacja danych projektów|Wszystkie operacje zarządzania
project_resume|p|rc3:restore_positions|Przywrócenie pozycji|Odzyskanie po zabiciu procesu
licence|p|licences:expiry_and licences:renewal_date|Daty odnowień|Ocena prawna poza zakresem
law|p|wallfice11:examples wallfice11:negated_assignment|Porównanie przykładów i negacja w klauzulach|Brak opinii prawnej
subs|p|licences:renewal_date|Termin odnowienia|Integracja z realnym dostawcą
project_clients|p|upgrade26:client_source|Źródło danych kontrahenta|Cała historia prawdziwego klienta
project_finance|p|upgrade25:annual_and|Roczne zestawienie|Wszystkie waluty
project_offers|d|offers:manual_restart offers:duplicates_and|Korekty po restarcie i duplikaty|Projekt próbny
project_orders|p|rc3:cart|Koszyk testowy|Cała ścieżka zamówienia
project_quote|f|upgrade25:quote_package upgrade26:change_price candidate_integrity:model_plan|Plan wyceny i przeliczenie po zmianie ceny|Poprawiono wybór pakietu, wymagane dane użytkownika
project_estimate|f|candidate_integrity:estimate_reopen sheet14:cost_sources|Suma 1645 PLN po ponownym otwarciu, anulowanie i cofnięcie dostępu|Nowa ścieżka planu do istniejącego generatora
project_compare|d|comparison:scenario_and comparison:selected_columns|Porównanie ofert i wybór kolumn|Dane próbne
project_reports|d|workflows:monthly_reports|Raport miesięczny projektu|Dane próbne
rescue|d|final_candidate:recovery_readonly final_candidate:recovery_verified|Odczyt i eksport do oddzielnego miejsca|Obraz testowy
recover|p|rc7:study_and_deck|Odczyt tekstu z prezentacji|Rzeczywiście uszkodzone nośniki
find|d|rc7:folder_refresh rc10:finder|Wyszukanie i aktualizacja wyników|Katalog tymczasowy
cleanup|p|home19:move_preview|Podgląd przenoszenia|Dyski sieciowe
project_sort|d|home19:automatic_sort home19:directory_link|Sortowanie i obsługa linku do folderu|Projekt próbny
zip|f|candidate_integrity:zip_interruption dom_rc4:zip|Pakowanie, kolizja i anulowanie|Przerwanie w trakcie strumienia bez pliku szczątkowego
unzip|f|candidate_integrity:zip_interruption dom_rc4:zip_bad|Odtworzenie danych i wycofanie przerwanej operacji|Usuwanie niedokończonego wyniku
clip|p|dom_rc4:clipboard_opt rc5:closed_clipboard|Włączanie i zamknięcie schowka|Integracja natywna Windows
phone|p|rc7:single_file rc7:one_download|Jednorazowy transfer testowy|Brak fizycznego telefonu
agenda|p|rc11:reminders rc9:time_jump|Przypomnienia i skok czasu|Windows po uśpieniu
project_privacy|p|rc2:local_policy upgrade26:rights_and|Polityka dostępu i cofanie zgód|Brak pełnego śledzenia sieci
project_backup|d|workflows:backup_restore|Kopia projektu i sprawdzenie danych|Projekt próbny
project_restore|d|workflows:backup_restore|Odtworzenie kopii projektu|Projekt próbny
tools|f|candidate_integrity:catalog_filters candidate_integrity:icon_inventory|119 kluczy, przeszukanie, zmiana kolumn, ikony i kliknięcia|Clock, kontrola zasobów i przewijanie
"""

def matrix(data):
    cases={}
    for line in CASES.strip().splitlines():
        key,status,refs,scope,note=line.split('|')
        if key in cases or key not in ALL:
            raise ValueError(key)
        used=[]
        for ref in refs.split():
            module,name=ref.split(':')
            matches=[k for k in data if k.removeprefix('tests.').startswith('test_'+module+'.') and k.split('.')[-1].startswith('test_'+name)]
            if not matches:
                raise ValueError(ref)
            used.extend(matches)
        cases[key]=({ 'p':PART,'f':FIX,'d':OK }[status] if all(data[x]=='OK' for x in used) else FAIL,scope,note,' | '.join(used))
    rows=[['Kategoria','Klucz','Nazwa','Cel','Kod','UI','AI','Warunki','Próba','Oczekiwany wynik','Wynik','Problemy i granice','Poprawka','Status','Dowody']]
    for category,keys in groups_for(ALL):
        for k in keys:
            name,art,desc=metadata(k)
            status,scope,note,proof=cases.get(k,(UNKNOWN,desc,'Brak dowodu wykonania do końca',''))
            req='Lokalny profil i Qt'
            if k.startswith('project_'):req+=' + projekt'
            if k in ('project_mail','project_connect_mail','mail','project_connections'):req+=' + sieć i zgoda do synchronizacji'
            if k in ('captions','timeline','translate'):req+=' + modele mowy lub tłumaczenia'
            if k in ('local_ai','project_plan','project_question'):req+=' + llama.cpp i GGUF do pracy z modelem'
            action='Kliknięcie i przekazanie klucza. '+('Próba funkcji według wskazanego testu' if proof else 'Do wykonania z próbką i kontrolą wyniku')
            actual='Przekazano klucz. '+('Brak potwierdzenia rezultatu' if not proof else ('Niepowodzenie testu' if status==FAIL else 'Zaliczone asercje dla podanego zakresu'))
            fix=note if status==FIX else ('Ochrona zapisu i formatu' if k=='sheet' else 'Pierwsza miniatura' if k=='slides' else 'Ikona Clock' if k=='project_waiting' else '—')
            if k in ('project_setup','project_roster','project_changes'):
                note+=' · test powiązanej funkcji, osobno sprawdzono przekazanie klucza'
            rows.append([category,k,name,desc,routes(k),'Pulpit → katalog · '+art,'Propozycja po potwierdzeniu (Start.choose_ai)',req,action,scope,actual,note,fix,status,proof or 'Tylko candidate_integrity.test_catalog_filters_keyboard_and_dispatch'])
    assert len(rows)==len(ALL)+1
    print(Counter(r[-2] for r in rows[1:]))
    write('macierz.csv',rows)

if __name__=='__main__':
    before,after=map(tests,map(Path,sys.argv[1:3]))
    for run in (before,after):
        print(len(run),Counter(x.split(' ')[0] for x in run.values()))
    write('testy.csv',[['Test','Przed','Po']]+[[k,before.get(k,'—'),after.get(k,'—')] for k in sorted(before.keys()|after.keys())])
    matrix(after)
    inventory()
