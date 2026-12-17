# Wallfice

## Instalacja z pendrive’a

To niepodpisany pakiet do testów. Nie ukończono weryfikacji na czystych Windows 10 i 11 x64. Nie wyłączaj ochrony systemu. Przed aktualizacją zrób kopię projektów i dokumentów. Użyj osobnego środowiska do prób.

1. Na komputerze z internetem pobierz cały folder. W jednym miejscu mają być Wallfice-Instaluj.exe, pięć części Wallfice-Qwen.001–005 i cztery części Wallfice-Mowa.001–004. Zostaw nazwy bez zmian. Jeśli pobrano archiwum, rozpakuj je.
2. Skopiuj folder na pendrive z co najmniej 5 GB wolnego miejsca. Dodatkowe instrukcje, manifesty i sumy kontrolne warto zachować przy paczce. Na komputerze docelowym przygotuj co najmniej 7 GB wolnego miejsca dla programu oraz osobne miejsce na projekty i eksport. Modele działają na CPU. Dla dłuższych prac przewiduj 16 GB RAM. Nie wyznaczono minimalnej wydajności sprzętu.
3. Zamknij Wallfice. Uruchom tylko Wallfice-Instaluj.exe. Po sprawdzeniu pochodzenia i sum wybierz Instaluj. Poszczególnych części nie trzeba otwierać, rozpakowywać ani łączyć. Sprawdzenie i kopiowanie kilku gigabajtów może potrwać. Brakująca część zatrzyma instalację. Skopiuj komplet ponownie.
4. Naprawa polega na powtórzeniu instalacji z kompletu. W celu usunięcia użyj listy zainstalowanych aplikacji Windows. Program i dane użytkownika mają oddzielne katalogi. Zachowanie profilu podczas naprawy i usuwania wymaga próby na docelowym systemie.

## Pierwsze kroki

* Otwórz plik albo wybierz Dokument, Arkusz, Prezentację lub PDF. W edytorach zajrzyj do menu Więcej. Dokumenty o złożonej strukturze zapisuj najpierw jako kopie. Makra VBA nie są wykonywane.
* Ctrl+K przenosi do głównego pola. Przykład polecenia brzmi „Utwórz kosztorys remontu”. Jeżeli widzisz kilka możliwości, wybierz właściwą pozycję i potwierdź Enterem. Esc zamyka wyniki.
* W Ustawieniach otwórz Profil i szybkie działania pulpitu. Wybierz profil lub cztery własne skróty. Pełny katalog jest zawsze dostępny.
* Kalendarz i automatyzacje sprawdzaj w aktywnej aplikacji. Zewnętrzna poczta wymaga osobnego połączenia. Nie włączaj go do pracy lokalnej.

## Film, nagranie lub lekcja

Przeciągnij jeden film do pola Ctrl+K i wpisz „Dodaj napisy po polsku, angielsku i hiszpańsku”. Możesz też wybrać Napisy i lektor w katalogu. Zaznacz języki, rozpocznij rozpoznawanie i sprawdź tekst. Jeśli automatyczne rozpoznanie się pomyli, wskaż język ręcznie. Sprawdź cyfry, imiona, tłumaczenia i czas czytania. Zmiana tekstu źródła nie przepisuje ręcznych tłumaczeń.

Kliknięcie wiersza pokazuje kadr filmu. Czas można wpisać w formacie 00:01:02,350. Możesz dzielić i łączyć wiersze lub przesunąć całość w milisekundach. W trzeciej zakładce wybierz pliki i wskaż folder. Aby później poprawić napisy, wybierz to samo nagranie oraz Wznów korektę z pliku Transkrypcja.json. Po zmianie zawartości filmu program odrzuci niezgodną korektę.

* Obsługiwane wejścia zależą od kodeka i poprawnej ścieżki audio. Lista wyboru uwzględnia MP4, M4V, MKV, MOV, AVI, WebM, MP3, WAV, FLAC, M4A, OGG, OPUS i AAC. Maksymalny czas wynosi 4 godziny. Krótki test wykonano na MP4 z polską mową.
* Tłumaczenie napisów i zwykłego tekstu działa z języka polskiego, angielskiego lub hiszpańskiego. Lista wyników obejmuje polski, angielski, hiszpański, niemiecki, francuski, włoski, portugalski, ukraiński, rosyjski, czeski, japoński, koreański, chiński i arabski. Pośrednim językiem bywa angielski. Dla innych języków nagrań z listy wybierz Tylko oryginał. Jakość zależy od pary i nagrania.
* SRT, VTT, TXT, ASS i SSA są plikami tekstowymi. MKV zachowuje pierwszą ścieżkę audio i obrazu i dodaje napisy do wyboru. MP4 z napisami trwale zmienia obraz w kopii. Dla chińskiego, koreańskiego, japońskiego i arabskiego użyj MKV lub tekstu. Źródłowa transkrypcja może też trafić do DOCX i PDF.
* Syntezator eSpeak NG tworzy głos komputerowy. Możesz zmienić jego tempo, ton i głośność. Suwak oryginału przycisza także muzykę. Aby zostawić sam głos, wybierz 0%. Nie ma klonowania głosów ani separacji rozmówców. Długie kwestie mogą brzmieć zbyt szybko.
* Opcja nauki zapisuje cytaty z czasem źródłowym, prezentację, fiszki i test. Możliwe terminy i zadania wymagają potwierdzenia. Nic nie jest wysyłane.

## Projekt i książka

Wpisz „Stwórz kompletny projekt firmy sprzedającej meble”. Wybierz pakiet firmowy. Nadaj nazwę, wpisz lub sprawdź proponowany plan, uzupełnij ilości oraz ceny netto albo brutto w PLN. Zapisz w nowym folderze na pulpicie lub na dysku USB. Pozycje kosztorysu trafią też do katalogu PDF. W prognozie uzupełnij wpływy i koszty za każdy miesiąc. Bez danych saldo pozostaje puste. Harmonogram wymaga wskazania terminów i osób.

ZIP zawiera również dane finansowe. Na stronę przeznaczone są tylko index.html i Logo.svg. Przed publikacją przejrzyj tekst i ceny. Sprawdź zmiany w pakiecie firmowym w Ustawieniach porównuje pliki ze stanem eksportu. Po ręcznej edycji zaktualizuj materiały i przygotuj nową kopię. Stare archiwum nie aktualizuje się samo.

Wpisz „Napisz książkę kryminalną o Jakubie w edytorze dokumentów”. Sprawdź plan i postacie. Model Qwen tworzy szkic i zapisuje pracę etapami. Wróć do rękopisu w Pracowni książek. Zweryfikuj długość, chronologię, powtórzenia i zakończenie przed eksportem DOCX, PDF lub EPUB. Na CPU tworzenie może trwać bardzo długo.

## Poufność i odzyskiwanie

Sejf znajdziesz przez Ctrl+K lub Ustawienia, Prywatność. Zapisz zaszyfrowaną kopię .wfv pod nową nazwą. Limit wynosi 64 MiB. Hasło musi mieć co najmniej 12 znaków. Zachowaj je poza urządzeniem, skopiuj plik na inny nośnik i sprawdź odszyfrowanie. Przy odtwarzaniu wpisz również właściwe rozszerzenie dokumentu. Bez hasła nie ma procedury resetu. Oryginał pozostaje jawny. Odszyfrowane pliki przechowuj poza indeksowanymi folderami.

W przypadku utraty pracy sprawdź szkice, Wersje i kopie projektów. Ratunek służy do prób odczytu nośników i obrazów. Odzyskane dane zapisuj na osobnym nośniku. Wyniku nie można zagwarantować.

## Wyszukiwanie i projekty

Wybierz **Wszystkie narzędzia**. Karty podpowiadają pierwszy krok. Wpisz nazwę albo fragment opisu, także bez polskich znaków. Gdy zostaje jedna karta, Enter ją otworzy. Przy kilku wynikach Enter przeniesie zaznaczenie do pierwszej karty. Naciśnij spację, aby ją uruchomić. Prawy przycisk pozwala dodać ulubione. W oknie **Projekty** zacznij pisać nazwę, sprawdź zaznaczenie i wybierz **Otwórz**.

## Muzyka z dysku

Otwórz **Multimedia → Fala**. Dodaj pliki albo folder. Dwuklik włącza nagranie. Kliknij serce, aby oznaczyć wybrany utwór. Filtr obok wyszukiwania pozwala szukać w nazwach albumów, tytułach i wykonawcach. **Eksportuj listę** zapisuje widoczne pozycje w M3U8. Lista wskazuje pliki na tym komputerze. Do zabrania samych nagrań służy **Na USB**. Zmiana widoku pod okładką przywraca klasyczne pokrętło. Usunięcie utworu z kolejki pozostawia plik na dysku.

## Kiedy plik zniknął

1. Jeśli awarii uległ edytor, najpierw sprawdź szkice, **Wersje** i kopie projektów. Ostatnie znaki przed zapisem mogły nie zostać zapamiętane.
2. Przy podejrzeniu skasowania z dysku ogranicz zapis na tym urządzeniu. Nie instaluj na nim programu. Dla uszkodzonego fizycznie nośnika przerwij próby.
3. W **Odzyskaj pliki → Sprawdź Kosz** wskaż dysk lub folder z kopiami par $I i $R. Lista zawiera dostępne pliki z Kosza, datę i wcześniejszy folder. Podgląd wpisu pokazuje metadane. Filtruj po miejscu, zaznacz plik i wybierz inny dysk fizyczny. Program zapisze osobny katalog z raportem i sumami. Nie zmienia zawartości Kosza. Raport zawiera prywatne ścieżki.
4. **Skanuj obraz dysku** czyta kopię sektorową IMG, DD, BIN lub RAW. Przy zachowanym wpisie FAT32 lub exFAT możesz zobaczyć ścieżkę. Krótkie nazwy FAT32 mogą być niepełne. Nieznanych folderów NTFS i plików znalezionych po sygnaturze program nie zgaduje. Plik z końcówką .fragment może być niekompletny. Nie uruchamiaj go. Nadpisanie, szyfrowanie i TRIM mogą uniemożliwić odzyskanie.

## Kiedy dokument się nie otwiera

W **Odzyskaj pliki** wybierz problem z otwieraniem dokumentu i **Odbuduj kopię**. Metoda odtwarza brakujący końcowy katalog ZIP w plikach DOCX, XLSX, PPTX i ZIP do 128 MB. Wymaga całych lokalnych rekordów z poprawnymi długościami i sumami CRC. Obowiązują limity 2048 części, 32 MB na część i 128 MB po rozpakowaniu. Szyfrowanie, niektóre osadzone obiekty i odnośniki zewnętrzne nie są obsługiwane. Przejrzyj treść nowego pliku. Zgodność sum nie dowodzi kompletności ani bezpieczeństwa dokumentu. Jeśli ta metoda nie pasuje, spróbuj **Odzyskaj tekst z dokumentu** lub kopii zapasowej.

## Studio WWW

Wpisz „Strona restauracji”, „Portfolio”, „Strona książki”, „Wydarzenie” lub „Katalog, Stół 1250,50 zł, Krzesło 210 zł”. Zmień **Układ**. W projekcie katalogu kalkulator liczy tylko jednoznaczne, stałe ceny w złotych. Dane możesz też wczytać przez **Projekty → Cennik z XLSX**. Nazwy wpisz w kolumnie A, ceny w B. Podgląd w edytorze jest poglądowy. F5 uruchamia podgląd w przeglądarce. Przed wysłaniem na hosting otwórz rozpakowany index.html i sprawdź menu, dane kontaktowe i ceny. Wstaw własne zdjęcia i opisy. Formularz kontaktowy przygotowuje treść do wysłania w programie pocztowym.

## Ile potrwa pisanie

W **Lokalne AI** wybierz obciążenie procesora. Zmiana działa od kolejnego uruchomienia modelu. Najpierw przetestuj jeden rozdział. Więcej wątków nie zawsze przyspiesza pisanie. Przy pisaniu całego szkicu po zapisaniu rozdziału pojawi się szacowany czas dla pozostałych rozdziałów. Dotyczy bieżącej sesji i podobnych długości. Przerwaną pracę można kontynuować z zapisu. Sprawdź język, przebieg zdarzeń i zgodność z pomysłem także wtedy, gdy automatyczna kontrola nie zgłasza uwag.
