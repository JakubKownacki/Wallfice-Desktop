# Archiwalne sprawdzenie wcześniejszego instalatora

[Aktualne wydanie i wyniki kontroli](RELEASE.md)

**Pakiet prywatny do sprawdzenia na Windows 10 i 11 x64. Publikacja stabilna wstrzymana.** Instalator jest niepodpisany. Odbiór techniczny obejmuje zawartość instalatora oraz próby na Linuksie. Na tym stanowisku nie było Windows, fizycznego pendrive’a ani drugiego komputera.

SHA-256 instalatora wynosi 8316e61d5b9d14f54b4e8797edaab8fa86c88095a9420d81199e8a9e3a3ec862.

## Co zmieniło się w pracy

- Pulpit rozpoznaje polecenia z załącznikami, językami oraz wykluczeniami. Poprawiono rozpoznawanie Kosza, ostatniego pliku, muzyki i dwóch zapisów ilości z cenami. Zachowano jeden katalog. Okna projektów, planera, pracowni, muzyki, odzyskiwania i edytorów korzystają ze wspólnych elementów wyglądu.
- Przy awarii możesz wrócić do autozapisu. Przy skasowaniu z urządzenia można skorzystać z obrazu FAT16, FAT32 lub exFAT. Odzyskanie zależy od zachowanych danych. Przy utraconym spisie zawartości niektórych archiwów ZIP i dokumentów Office program podejmuje próbę odbudowy kopii.
- Nowa kopia projektu może przenieść poprawiony opis i zatwierdzone ceny. Konflikt źródła przerywa odświeżanie. Rozdzielono materiały dla klienta, pliki WWW i pełne archiwum właściciela.
- W kreatorze stron wybór działalności zmienia również funkcje strony. Dodano formularze z kontrolą sprzecznych wartości, instrukcje z klatek filmu oraz eksport krótkich klipów pionowych. Przy pisaniu program pokazuje postęp i zapisuje ukończone rozdziały. Realne czasy i jakość zależą od komputera i materiału.
- Wyszukiwanie płatności wskazuje cytat z kwotą także przy odstępie tysięcznym. Podczas próby ze skanem pierwszy wynik prowadził do dobrej strony, ale podgląd zawierał sam nagłówek. Po poprawce test sprawdza również treść cytatu.
- Instalator sprawdza zestaw i obsługuje ponowne użycie zgodnych lokalnych modeli. Przy pierwszej instalacji wymagany jest komplet dziesięciu plików. Do uruchomienia służy jeden EXE.

## Jak czytać wyniki

Pakiet zbudowano i ponownie rozpakowano. Pliki aplikacji porównano ze źródłami. Uruchomiono moduły z katalogu przygotowanego do spakowania na Linuksie z Qt, z lokalnymi silnikami dla tego systemu. Przeprowadzono dodatkowe próby integracyjne w toku prac. Po ostatniej zmianie w zaznaczaniu cytatu powtórzono pełny zestaw testów automatycznych oraz próbę nowego skanu z wykorzystaniem plików wydobytych z EXE. Poszczególne zrzuty i nagrania testowe pochodzą z kolejnych etapów prac. Logi serii testów mogą zawierać ostrzeżenia bibliotek oraz ścieżki zastąpione znacznikami. Liczby przypadków nie są procentem gotowości produktu.

| Nr | Scenariusz | Ocena próby | Wynik i granice |
| --- | --- | --- | --- |
| 1 | Instalacja bez internetu | Częściowo | 10 z 10 plików zgodnych. Rozpakowano instalator, porównano 280 modułów aplikacji i 2679 plików zależności. Na kopii sprawdzono ponowne użycie Qwen i czterech pakietów mowy. Brak uruchomienia instalatora na czystych Windows oraz próby naprawy i odinstalowania. |
| 2 | Napisy PL, EN i ES | Próba zaliczona | Polski film 6,58 s, dwa fragmenty. Sprawdzono pliki napisów, trzy wypalone kopie MP4 i przełączalne ścieżki MKV. Dekodowanie po 158 klatek. Osobno trzy pionowe klipy z angielskimi napisami. Bez długiego materiału i niezależnej oceny języka. |
| 3 | Lektor angielski | Częściowo | Powstały WAV i MP4 z angielskim lektorem. Kontrola długości i energii dźwięku. Brak oceny naturalności i separacji głosów od tła. |
| 4 | Książka o Jakubie | Częściowo | Po przerwaniu wczytano dwa rozdziały z zachowanej kopii stanu. Qwen dokończył trzeci. Liczby słów wyniosły 167, 196, 218. Sprawdzono tekst w DOCX i EPUB, spis treści oraz nagłówki w PDF. To krótki szkic według podanego planu. Polski tekst wymaga redakcji. W pierwszej scenie zabrakło ważnej cechy bohatera. Brak pełnej powieści. |
| 5 | Projekt firmy | Próba zaliczona | Dąb i Len. Sprawdzono zgodność 11 plików w ZIP z utworzonymi materiałami. Odrębne paczki dla klienta i na hosting. Odświeżanie zablokowane po kolejnej zmianie źródła. Prognoza wymaga własnych danych. |
| 6 | Kosztorys | Próba zaliczona | Po zmianie ilości suma zmieniła się z 4891,00 na 6241,50 zł. DOCX, PDF i PPTX po odświeżeniu zawierają nową kwotę i zachowany ręczny wpis. Dwa szyki słów dla malowania i farby dały po 950 zł. |
| 7 | Awaria edytora | Próba zaliczona | Po wymuszonym zatrzymaniu procesu otwarto autozapis DOCX i potwierdzono spójność bazy. Osobno odzyskano dwa wybrane dokumenty z próbnego Kosza i pięć plików z obrazów. Bez fizycznego pendrive’a. |
| 8 | Faktura w folderze | Częściowo | Po dołączeniu skanu do obserwowanego folderu synchronizacja odczytała 1230,50 PLN. W arkuszu zapisano wartość i nazwę źródła. Sprawdzono brak duplikatu, propozycję folderu Faktury i zapis terminu 22.12.2026 po zatwierdzeniu. Bez automatycznej zmiany nazwy i testu usługi w tle. |
| 9 | Analiza nagrania | Częściowo | Krótka wypowiedź, transkrypcja z czasami, notatki, prezentacja, fiszki i test. Z klatki filmu utworzono instrukcję PDF i PPTX. Bez godzinnego wykładu, wielu mówców i nagrania pulpitu Windows. |
| 10 | Wyszukiwanie lokalne | Częściowo | Skan umowy z 2 500 PLN i osobny dokument z 2501 PLN. Poprawiono wybór cytatu. W wyniku widnieje właściwy plik, strona i kwota. Drugi projekt odizolowany. Wyszukiwanie korzysta z indeksu i słownika, bez ogólnego modelu semantycznego. |
| 11 | Witryna offline | Próba zaliczona | Chromium. Pięć typów stron i dziewięć przykładów branżowych przy 360 i 1440 px. Dodatkowo pięć podstron w trzech szerokościach. Bez publikacji i serwera formularzy. |
| 12 | Ochrona danych | Częściowo | Sprawdzono błędne sumy, brak modelu, ochronę oryginałów, separację projektów, błędne hasło, zmieniony szyfrogram i konflikt zapisu. Brak pełnego niezależnego audytu, podpisu i testu uprawnień Windows. |
| 13 | Przeniesienie projektu | Częściowo | Pliki z archiwum porównano z materiałami projektu. Odczyt na tym samym komputerze. Nie sprawdzono przeniesienia na drugi komputer z innym profilem Windows. |
| 14 | Interfejs | Częściowo | Pulpit i katalog w Qt przy 1366×768, 1920×1080, 2560×1440 i 3840×2160. Każdy przy 100, 125, 150 i 200%. Bez przepełnień wykrytych w tej próbie. Dodatkowo 357 przejść w trzech motywach. Natywne okna i skalowanie Windows wymagają weryfikacji. |
| 15 | Wydajność | Częściowo | Jeden host Linux x64, CPU, bez GPU. Dwa wybory narzędzia z Qwen trwały 35,01 i 50,29 s. Zapis pierwszej krótkiej sceny po około 298 s. Obciążenie zmienne. Brak porównania komputerów i pomiaru RAM na Windows. |
| 16 | Regresja | Częściowo | 661 testów i 69 podtestów w 53 modułach. Dodatkowo 30 poleceń pulpitu i 35 wejść z plikami, w tym 20 sprawdzonych wyników. Otwieranie narzędzia nie potwierdza wszystkich dostępnych w nim działań. |

## Prywatność i zakres kontroli

W próbach stosowano sztuczne dane, tymczasowe profile, lokalne silniki i kopie obrazów nośników. Nie użyto osobistego konta poczty. Testy obejmowały osłony podglądu witryny, odrzucanie zmian zawartości pakietu i zaszyfrowanej kopii, izolację projektów oraz osobny wybór danych dla klienta. Suma SHA-256 wykrywa zmianę względem tej listy. Tożsamość wydawcy pozostaje niepotwierdzona. Nie wyłączaj ochrony Windows. Chroń kopie nośników oraz raporty zawierające nazwy i ścieżki. Przed wysłaniem paczki otwórz każdy jej plik i przejrzyj własny tekst.

Do oceny składników przygotowano wykaz źródeł, skrótów i informacji licencyjnych. Wykaz nie jest pełnym audytem praw do dystrybucji. Do potwierdzenia pozostają warunki udostępniania poszczególnych modeli, bibliotek, kodeków i wymaganych źródeł, uprawnienia procesu odzyskiwania, bezpieczeństwo integracji sieciowych oraz zachowanie użytkownika bez uprawnień administratora.

## Do sprawdzenia przed wydaniem

1. Zainstalować i ponownie uruchomić pakiet bez sieci na świeżych Windows 10 i 11 x64. Sprawdzić edytory, rozpoznawanie mowy, tłumacza, Qwen, brak miejsca, uszkodzenie części, naprawę, zachowanie profilu i odinstalowanie.
2. Na poświęconych do prób nośnikach o znanej zawartości sprawdzić tworzenie obrazu, przerwanie, wznowienie, wybór dysku wynikowego i odzyskiwanie po usunięciu. Nie wykonywać próby na jedynej kopii danych.
3. Porównać długi tekst z wymaganiami i planem bohaterów. Krótki szkic przeszedł kontrolę techniczną mimo błędów językowych. Sprawdzić dłuższy film, synchronizację, mowę, maskowanie ekranu, nagrywanie, urządzenia audio i jakość tłumaczeń.
4. Sprawdzić synchronizację między dwoma komputerami, działanie automatyzacji w tle oraz odsłuch i dostępność z klawiatury przy różnym skalowaniu. Nie potwierdzono kompletu funkcji pracy w sieci, rozpoznawania obrazów, dynamicznych wykresów i edycji grafiki.
5. Zakończyć przegląd wątków bezpieczeństwa i licencji, podpisać pakiet, odtworzyć sumy i ponownie sprawdzić podpisaną paczkę. Publiczne wydanie wymaga osobnej decyzji właściciela.

[Macierz narzędzi i wymagań](Kontrola.csv) · [Instrukcja](Instrukcja.md)
