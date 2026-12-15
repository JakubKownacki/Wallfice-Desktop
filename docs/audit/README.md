# Wallfice 1.2.1 · audyt wydania z 15 grudnia 2026 r.

> Archiwalny raport z etapu lokalnego. [Aktualny instalator, suma SHA-256 i wyniki z Windows Server](../RELEASE.md).

**NIEGOTOWA DO PUBLIKACJI.** Raport z lokalnej weryfikacji kodu RC1 przed wysłaniem na gałąź testową. Naprawiono start pulpitu z kodu, ale brakuje dowodów instalacji na dwóch docelowych systemach, zamknięcia praw do wszystkich materiałów i pełnych prób części narzędzi. Instalator nie jest podpisany. Poniższe sumy kontrolne dotyczą lokalnej kompilacji.

| Obszar | Stan |
| --- | --- |
| Kod bazowy | [release/final-candidate, de2cf47](https://github.com/JakubKownacki/Wallfice-Desktop/commit/de2cf47c0c70ccb78bd60ce4369b5a258727f503) |
| Katalog | 119 unikatowych pozycji w 7 kategoriach. Wszystkie przyciski, wyszukiwanie i przekazanie klucza do obsługi sprawdzone w Qt. |
| Próby funkcji | 44 DZIAŁA, 8 NAPRAWIONE I PRZETESTOWANE, 57 CZĘŚCIOWO DZIAŁA, 0 NIE DZIAŁA, 10 NIEZWERYFIKOWANE |
| Środowisko | Linux x86-64, Python 3.12.16, PySide6 Essentials 6.8.3, Qt offscreen. Pakiet docelowy zawiera CPython 3.13.17 dla Windows. |
| Testy pytest | Przed naprawą 428 zaliczonych i 70 nieudanych z 498. Po zmianach 519 zaliczonych z 519 w 45 izolowanych modułach. Bez doliczania podtestów i powtórek. |
| Windows | Zbudowano lokalnie internetowy instalator x64. Instalacja, rozruch EXE, aktualizacja oraz odinstalowanie w Windows 10 i 11 niewykonane. |
| GitHub i podpis | Raport obejmuje lokalne testy. [Bieżące wyniki zdalne](https://github.com/JakubKownacki/Wallfice-Desktop/actions?query=branch%3Arelease%2Ffinal-candidate). Nie ma potwierdzonego podpisu ani potwierdzenia akceptacji przez SignPath. |

## Powtórzenie z czystej kopii RC1

Druga seria na Linuksie potwierdziła te same 519 wyników w 45 modułach. Archiwum do testu migracji powstało od zera z demonstracyjnego projektu LT-4 i schematu 3. Wszystkie identyfikatory oraz wyniki testów porównano z pierwszym przebiegiem. Prywatne dane oraz archiwum historyczne nie są potrzebne w CI.

## Jak czytać wyniki

[Macierz 119 narzędzi](macierz.csv) zawiera ścieżki, cel, wymagania, dostęp przez pulpit, ograniczenia i identyfikatory prób. [Testy przed i po](testy.csv) podają komplet wyników według metody, w tym początkowe błędy. [Wykaz plików](pliki.csv) obejmuje pliki śledzone poza wynikami audytu, z numerami linii definicji Pythona. [Skrót dowodów](wyniki.txt) i [zmiany względem bazy](zmiany.txt) obejmują także dokumentację. [Instrukcja powtórzenia](PROCEDURA.md) opisuje zależności i próby.

Status dotyczy wyniku opisanego w wierszu. Na przykład próba MP3 obejmuje odczyt ścieżki z filmu i pomiar czasu. Nie rozstrzyga jakości dźwięku na karcie konkretnego użytkownika. Przy braku dowodu operacji pozostawiono status NIEZWERYFIKOWANE nawet po zaliczeniu kliknięcia. Kolumna AI opisuje możliwość zaproponowania narzędzia przez model i zgodę użytkownika na otwarcie. Każde z 119 narzędzi ma wpis w tym samym zbiorze. Nie wykonywano 119 sesji modelu. Metody wewnętrzne, przełączniki i podpolecenia nie są liczone jako nowe narzędzia. Przegląd AST całego drzewa nie daje dowodu wykonania każdej gałęzi kodu.

Dziesięć pozycji bez wystarczającego potwierdzenia operacji to nagrywanie i dyktowanie, pomoc w projekcie, tłumaczenie zwykłego tekstu, tablica zespołu, generator umowy B2B, gwarancje, otwieranie zapisanego wyniku porównania, widok wersji, komplet instalatora z modelem i aktualizacja Wallfice. Rozpoznawanie gotowego nagrania oraz tłumaczenie napisów przeszły odrębne testy.

## Stan wyjściowy i przyczyny

- W bazie było 439 plików w 16 dostępnych rewizjach. Sprawdzono zawartość obiektów Git i spójność historii. Wyszukiwanie otwartych i zamkniętych zgłoszeń nie zwróciło pozycji. Dostępne wydanie v1.2.1-beta.1 jest starszą rewizją. Wykaz nie potwierdził obecności instalatora 1.2 do sprawdzenia.
- Spośród 16 wpisów Actions trzy miały status failure. [49288748949](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49288748949) zakończył się błędem wypakowania przez 7-Zip, [49293382065](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49293382065) asercją o brakującym „Dziękuję” w teście Windows. Obie próby dotyczyły main. Po wcześniejszej udanej [49307420555](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49307420555) pojawił się błąd kandydata.
- [49311972322](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49311972322) z 14 grudnia dotyczył ac49475. Pakiet powstał, test zainstalowanego programu przerwał ValueError związany z Clock. W dwóch kolejnych rewizjach zmieniono dokumentację. Ścieżka błędu prowadziła od src/wallfice/ui/tool_catalog.py przez dom_widgets.btn do src/wallfice/ui/word_icons.py. Wynik powtórzono lokalnie na kodzie bazowym.
- Niepowodzenia testów miały wspólne przyczyny. Brakowało ikony, przykładów wejściowych i historycznego profilu, a część materiałów ćwiczeniowych nie zawierała stron lub danych zakładanych przez testy. Liczba nieudanych metod nie jest liczbą niezależnych wad produktu.
- W toku prób znaleziono również problemy skalowania, miniatury slajdu przy obciążeniu, wyboru planu AI, potwierdzania wyniku wyceny, obsługi zapisu, kontroli wersji bazy, anulowania archiwizacji i wydruku kosztorysu. Szczegóły poniżej.

## Co zmieniono i jak sprawdzono

1. **Pulpit.** Dodano własną maskę Clock.png do źródeł i wyjątek w .gitignore. Przy błędnym zasobie aplikacja rysuje znak ostrzegawczy i rejestruje ostrzeżenie. Brak lub podmiana nadal zatrzymują kontrolę kompilacji. Sprawdzono 177 skrótów SHA-256, 105 masek PNG, nazwy w kodzie i dynamiczne odwołania katalogu. Zastąpiono 45 domyślnych oznaczeń konkretnymi ikonami. Przy mniejszej szerokości dostępne są jedna kolumna, zwinięty pasek i przewijanie.
2. **Pomiary GUI.** Dla 1366 × 768, 1920 × 1080 oraz 2560 × 1440 wykonano po cztery próby przy skali Qt 100, 125, 150 i 200 procent. W 12 kombinacjach okno miało zadane wymiary logiczne. Oba poziome paski badanego katalogu miały zakres zero, żaden przycisk nie był węższy od sizeHint. Zachowano 24 obrazy pulpitu i katalogu. Dotyczy to wybranych ekranów na Linuksie. Nie jest to pomiar natywnych fontów i DPI Windows całej aplikacji.
3. **Dokumenty.** Testy obejmują pracę między stronami, otwarcie z dysku, ręczne podziały, przeciąganie obrazu, listy, tabelę, obramowania, format, skrót zapisu i ponowne otwarcie. Próby word20, word21 i roundtrip nie wykazały zgłaszanej utraty dalszych stron ani potrzeby użycia Microsoft Word w tych scenariuszach. Nie potwierdzono każdej kombinacji nagłówków, stopek, zawijania i drukarek. W prezentacjach wykryto 12 układów oraz trzy style Bałtyk, Bursztyn i Atrament. Zaprzestano ciągłego przesuwania renderowania pierwszej miniatury przy zmianach rozmiaru.
4. **Arkusze.** Dodano odmowę otwarcia niejednoznacznego kontenera, ochronę rozszerzeń makr, komunikat XLSM oraz próby awarii zastąpienia pliku. Testy obejmują zmianę odwołań, funkcje PL, waluty, przeliczanie, arkusze i zachowanie testowego kontenera makr. Nie uruchamiano VBA. Komórka F4 z formułą mnożenia po zmianie wartości dała 35 zamiast wcześniejszego 42. Po symulacji braku miejsca plik pozostał identyczny. Rozdzielono ustawienia wydruku nowych kosztorysów od dokumentów użytkownika. Przy tych samych dwóch pozycjach LibreOffice wyeksportował po poprawce 4 strony zamiast 14, po jednej na arkusz, z sumą 1645 PLN. Ustawiono poziome A4 dla podsumowania i A3 dla szerokich arkuszy z cytatami, dopasowanie do szerokości jednej strony i nagłówki powtarzane w pionie. Na drukarce A4 należy dobrać skalę dla stron szczegółów.
5. **PDF, OCR i biuro.** Sprawdzono operacje stron, obrót, zaznaczenia, wyszukiwanie, formularze i odczyt treści w zakresie testów. Obraz syntetycznej faktury przeszedł przez rzeczywisty OCR, lokalną bazę, odczyt 1230,50 PLN i terminu 22.12.2026, arkusz oraz PDF z kwotą. Ten scenariusz uruchomiono kodem, bez automatycznego zatwierdzania w imieniu użytkownika. Zachowanie korekt po restarcie i stron mieszanych sprawdzają testy OCR. Nie mierzono jakości dla całego zbioru słabych skanów.
6. **Praca z plikami.** 30 serii po cztery formaty dało 120/120 wyników dla kontroli struktury, wybranych treści i wersji sprzed zapisu. LibreOffice otworzył i wyeksportował ofertę DOCX, kosztorys XLSX i pięcioslajdowy PPTX. W niezależnym odczycie widoczne były kwoty 687,50 PLN i 1645 PLN. Nie dowodzi to pełnej zgodności z Microsoft Office. Przenoszenie danych, odzyskiwanie plików i próby awarii prowadzono na danych jednorazowych. Nie wykonano testu z wymuszonym zakończeniem procesu w każdym edytorze.
7. **AI.** Przed naprawą rzeczywisty Qwen kierował kosztorys i ofertę do samego podsumowania. Teraz operator wiąże intencję z zatwierdzonymi krokami, odrzuca zmianę kontekstu i nie pozwala zastąpić anulowania sukcesem. Obowiązuje ograniczenie do dozwolonych źródeł, także po cofnięciu zgody. Rzeczywisty Qwen, model symulowany i deterministyczne wykonanie są raportowane oddzielnie w [scenariuszach](AI.md).
8. **Dane i poczta.** Weryfikacja user_version poprzedza teraz włączenie WAL i DDL. Nowsza baza z testu zachowała identyczne bajty. Migrację schematu 10 do 11 oraz odczyt oryginalnego profilu testowego programu 0.10 sprawdzono oddzielnie. Trzy sesje GUI zachowały ręcznie poprawiony szkic po nowym mailu. Symulacja Gmail korzystała z prawdziwego kodu rozszerzenia i lokalnego serwera, testowego DOM oraz jednorazowego parowania. Wykryła różnicę 140 i 110 PLN na stronie drugiej i zapisała zadanie. Brak logowania u Google i wysyłki.
9. **Multimedia i WWW.** Rzeczywiste nagrania z repozytorium przeszły rozpoznawanie, lokalne tłumaczenie, ręczną korektę i eksport. ffprobe potwierdził H.264 w 1280 × 720 przez 12,246667 s oraz AAC przez 12,240000 s. Różnica długości wynosi ok. 6,7 ms. Nie jest to pomiar synchronizacji każdego słowa. Sprawdzono MP3 wycięte z filmu, listę utworów i dekodowanie. Nie odsłuchano fizycznego sprzętu. Chromium 143 otworzył pięć stron wygenerowanego projektu kawiarni przy szerokościach 360, 768 i 1366 px, bez poziomego przepełnienia. Sprawdzono lokalny podgląd w izolowanej ramce i scenariusz telefonu w przeglądarce, bez urządzenia fizycznego.
10. **Kopie, ZIP i instalacja.** Przerwanie pakowania lub odczytu jest sprawdzane w trakcie strumienia. Testy potwierdziły brak pozostawionego wyniku po anulowaniu, odmowę kolizji i zachowanie oryginałów. Po błędzie odczytu wariantu /SOLID zlib zmieniono ustawienie NSIS na zlib z osobnymi strumieniami. Nadal wymagane jest pełne porównanie bajtów. Dodano kontrolę zasobów przed budową, po przygotowaniu drzewa i po instalacji w teście Windows.

## Pomiary i granice środowiska

Próba z ograniczeniem do jednego logicznego CPU w Linuksie dała 3,240 s do pierwszego zrzutu okna i 155,5 MiB szczytowej pamięci procesu. Następne 50 przełączeń z filtrowaniem trwało 5,398 s. Szczyt pozostał 155,5 MiB. Załadowanie arkusza i odczyt 10 000 formuł trwały 2,737 s. Suma wyniosła 100 010 000, a szczyt procesu 188,7 MiB. Pomiar nie obejmuje tworzenia syntetycznego XLSX. Nie był to wielogodzinny test wycieków ani porównanie dwóch komputerów. Kod bazowy zatrzymywał się przed pierwszym ekranem, więc nie podajemy fikcyjnego przyspieszenia.

## Ocena etapów projektu

| Etap | Ustalenie |
| --- | --- |
| 0.26 | Pulpit, karty, wyszukiwanie, wznowienie i wybrane operacje wielu edytorów sprawdzone lokalnie. Brak pełnego DPI Windows. |
| 0.27 | Plany i rzeczywiste narzędzia działają w części scenariuszy. Brak dowodu autonomicznego wykonania wszystkich 10 poleceń. |
| 0.28 | Indeksowanie, korekty, wznawianie, izolacja projektu i część CRM potwierdzone. Brak pełnej synchronizacji prawdziwej poczty. |
| 0.29 | Sprawdzone przeliczanie wyceny po zmianie ceny, historia, ponowienia i reguły. Harmonogram na zamkniętym Windows oraz wszystkie strefy czasowe pozostają otwarte. |
| 0.30 | Podstawy edycji i wybrane przypadki zaawansowane przechodzą próby. Pełnej wierności plików Office i PDF nie stwierdzono. |
| 0.40 | Wzmocnione kontrole integralności i zapisu. Brak kompletnego przeglądu binariów, wielogodzinnego testu i dwóch środowisk Windows. |
| 1.0 | Cel jakości publicznej pozostaje otwarty pomimo numeru plików 1.2.1. |

## Pakiet i decyzja

Instalator Wallfice-1.2.1-Windows-x64.exe ma 22 161 590 bajtów. Wartość SHA-256 wynosi `1299021e09158de8a31eb89ff65ea69f398530e97c9e9f799710573fa22c84d9`. [Obie sumy kontrolne](SHA256SUMS.txt) zawierają również skrót components.json. Po rozpakowaniu przez 7-Zip potwierdzono zgodność 550 plików. Odtworzone drzewo instalacji zawierało 3229 zgodnych plików, w tym 2679 z pobieranych komponentów. Z kodu wyodrębnionego z EXE w środowisku testowym przeszło 11 prób integralności. Pełne przygotowane drzewo przeszło również test uruchomienia pulpitu oraz czterech edytorów na Linuksie.

To instalator internetowy dla bieżącego użytkownika. Pobiera 32 składniki o łącznym rozmiarze 561 971 839 bajtów. Są to 28 pakietów Pythona, llama.cpp i trzy modele mowy lub tłumaczenia. Dane Tesseract PL i EN znajdują się w zasobach, silnik wymaga instalacji komponentów. Osobny Qwen ok. 2,5 GB jest opcjonalny. Kod w pakiecie uruchomiono ze środowiskiem Linux. Nie uruchamiano Windows PE. Kontrola wersji, skrótów, praw użytkownika, DPAPI, uaktualnienia, restartu, wycofania aktualizacji i odinstalowania na Windows pozostaje otwarta.

[Bezpieczeństwo, licencje i SignPath](BEZPIECZENSTWO.md) · [SBOM kandydata](candidate.cdx.json) · [Wykaz 28 pakietów](pakiety.csv). Do wyjaśnienia praw wstrzymano dystrybucję instalatora RC1 w GitHub Releases. Test na Windows Server jest osobną próbą techniczną. Nie zastępuje testów na systemach biurkowych.

## Zrzuty z testów

![Pulpit przy skali 125 procent](home-1920-125.png)

![Katalog przy skali 200 procent](tools-1366-200.png)

![Projekt z dwiema rozbieżnościami](desktop.png)

![Korekta napisów polskich i angielskich](napisy.png)
