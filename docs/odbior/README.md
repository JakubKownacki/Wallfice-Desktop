**[Najnowsza kontrola kompilacji 3.0.0.7](3007/README.md)**

[Poprzednia kontrola 3.0.0.3](3003/README.md)

Poniżej zachowano historyczne wyniki dla 3.0.0.2.

# Wallfice 3.0.0 • odbiór kompilacji 3.0.0.2

**JESZCZE NIEGOTOWE** · 24 grudnia 2026 · niepodpisana kompilacja testowa

Naprawiono wybór listy adresatów, wykrywanie zmian w nagłówkach i stopkach, dopasowanie katalogu do wąskiego okna oraz kontrolę pustego PDF. Do stabilnej dystrybucji pozostały między innymi odbiór sprzętowy, zgody Google, podpisanie, zamknięcie kontroli składników i pełne próby pracy użytkowników. Nie utworzono nowego wydania ani tagu. Serwis publiczny udostępnia RC7.

[Źródła bazowe RC7](https://github.com/JakubKownacki/Wallfice-Desktop/commit/128373daa9d74e144faa567d32e55f527dadc45e) · [Źródła testowanej kompilacji](https://github.com/JakubKownacki/Wallfice-Desktop/commit/b9da68fb5d4fb5b874e6e4e270b6d71f12161cb8) · [Porównanie](https://github.com/JakubKownacki/Wallfice-Desktop/compare/128373daa9d74e144faa567d32e55f527dadc45e...b9da68fb5d4fb5b874e6e4e270b6d71f12161cb8) · [Przebieg kompilacji](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51627813192)

## Jak odczytać wyniki

| Zestaw | Pomiar | Granice wyniku |
|---|---|---|
| Katalog F001–F119 | 119 otwarć, 55 częściowych prób, 64 z potwierdzonym tylko otwarciem | 0 pełnych odbiorów według całej specyfikacji na docelowych Windows. Otwarcia obejmują dialogi wyboru wejścia. |
| Zewnętrzny sprzęt, konto lub usługa | 9 wyróżnionych pozycji F025, F036, F051, F054, F088, F103, F107, F109, F115 | To podzbiór 119. Zależnie od scenariusza potrzebny jest również drugi odbiorca, drukarka lub środowisko zgodności. |
| Pliki i foldery | 35 prób z wejściem, w 20 skrypt sprawdził wynik | Te same liczby co w bazie. Próby korespondencji i innych operacji policzono osobno w rejestrze, bez podwajania narzędzi. |
| Regresja | 887 w 58 modułach przed zmianą, następnie 917 w 60 modułach dwukrotnie | Obie serie bez błędów i pominięć. Przybyło 15 przypadków dokumentów i 15 przypadków integralności. Liczby z JUnit zawierają podtesty. |
| Dokumenty | 120 prób struktury i 40 wybranych prób niezależnego odczytu | W drugiej grupie po 10 plików DOCX, XLSX, PPTX i PDF po dwóch zmianach. LibreOfficeDev 26.8 alpha, Poppler, PDFium i Tesseract. Brak ręcznego odbioru w Wordzie, Excelu i PowerPoint. |
| Polecenia | Rozpoznawanie 119 nazw oraz pierwszego działania dla 30 fraz | Automatyczny wybór akcji nie potwierdza całego zadania. To samo dotyczy 10 scenariuszy przekrojowych, w których zapisano oddzielne próby poszczególnych operacji. |

[Rejestr 187 wymagań](rejestr.csv) obejmuje G01–G15, F001–F119, M01–M13, K01–K30 i S01–S10. W polach kroków i wyniku oczekiwanego opisano cel. Faktycznie wykonane czynności podano oddzielnie. Nazwy plików z wynikami odnoszą się do katalogu win2 w prywatnym archiwum dowodów, a przed zmianami do before. Ścieżki scripts i docs prowadzą do repozytorium.

[Spis akcji wewnętrznych](akcje.csv) obejmuje 1238 miejsc w kodzie zidentyfikowanych statycznie. Wspólna funkcja może tworzyć wiele przycisków, a kilka miejsc może obsługiwać tę samą czynność. To lokalizacje do sprawdzenia, bez indywidualnego odbioru. [Zakres plików](pliki.csv) grupuje 72 zmienione pliki oraz pozostawione materiały. Dowody dodano po budowie, poza zawartością instalacji.

## Wyniki najważniejszych prób

* **G01–G03.** Na podstawie porównania z RC7 odtworzono błąd wyboru arkusza i pominięcie zmian poza tekstem głównym. Część z 15 niepowodzeń na bazie wskazywała na brak nowych funkcji walidacji. Test z zamianą kolejności kart potwierdził jawny wybór. W próbie 200 adresatów ponownie otwarto każde pismo i sprawdzono odbiorcę, tabelę, obraz, sekcje, nagłówek, stopkę i listę. Zestaw 201 odrzucono. Sprawdzono zmianę 7 na 21 dni w sześciu rodzajach nagłówków i stopek. Nadal trzeba ocenić wygląd wydruku oraz ostrzeżenia przy nietypowych obiektach.
* **G04 i G12.** Przy oknie 1092 × 614 liczba przycisków dostępnych na środku po przewinięciu wzrosła z 12 do 119. Nadmiar szerokości zmalał z 63 do 0 pikseli. W oknie 683 × 384 wzrost wyniósł z 3 do 119. W sześciu próbach każdorazowo sprawdzono fokus Tab, trafienie w środek każdego przycisku i kliknięcie pierwszego. W osobnej serii 16 kombinacji ekranu i skali 100–200% katalog nie wykazał poziomego przewijania ani obciętych etykiet. Pomiary Qt bez ekranu nie dają wyniku testu czytnika ekranu. Pozostaje obserwacja pięciu użytkowników.
* **G05 i G06.** Potwierdzono ponowne otwarcie zapisu automatycznego DOCX i spójność SQLite po zakończeniu procesu. Wykryto równoległą zmianę przed zapisem pakietu. W próbie odzyskiwania sprawdzono sumy dwóch kopii i zachowanie danych źródłowych. Przy zasłanianiu danych w PDF badano też tekst ukryty, formularz, adnotacje, załącznik i tytuł. Wyniki dotyczą plików syntetycznych. Fizyczne odłączenie podczas zapisu pozostaje otwarte.
* **G07.** W próbie symulowanej kolejka pięciu wiadomości malała do 3, 1 i 0. Duża wiadomość 30 MiB pozostała w metadanych. Sprawdzono ponowny import EML, dwa załączniki o takiej samej nazwie, adres odpowiedzi i odczyt wybranych bajtów szkicu. Rozszerzenie testowano na symulowanym DOM. Wymagany rzeczywisty odbiór M03, M04 i M12 oraz sprawdzenie usuwania kopii M13. Nie wysłano wiadomości.
* **G13 i G14.** Zmiana kwoty 4891,00 na 6241,50 zł przeszła do DOCX, PDF i PPTX bez utraty ręcznej notatki. Lokalny model Qwen 4B przygotował kosztorys na 1645 zł, pakiet oferty oraz szkic pięciu slajdów o rowerze z dokumentem. W szkicu wystąpiły błędy językowe i zbyt kategoryczne stwierdzenie o braku strat energii. Wymagana redakcja. Inna próba obejmowała trzy krótkie rozdziały na podstawie przygotowanego konspektu oraz kontrolę DOCX, PDF i EPUB. Porównanie trzech ofert pozostawiło brakujący okres bez wartości. Sprawdzono napisy PL, EN i ES, trzy pionowe fragmenty oraz odczyt stron offline w Chromium, w tym 9 profili firm i usunięcie formularza zgodnie z poleceniem.
* **Wydajność.** W jednej lokalnej próbie pierwszy obraz pojawił się po 2,694 s przy maksymalnym zużyciu 177,1 MiB. 50 cykli zajęło 4,77 s, a 10 tys. formuł 0,692 s. Maksymalna pamięć po obliczeniach wyniosła 210,4 MiB. Inne próby działały równolegle. Wynik nie określa minimalnego sprzętu Windows.

## Porównanie wygody na podstawie wykonanych czynności

W odniesieniu do wzorców z edytorów biurowych i Obsidian sprawdzono odzyskanie szkicu i zachowanie oryginału, ale wciąż brakuje próby całej sesji po migracji. W odniesieniu do Outlooka i Thunderbirda oceniono dostęp do podglądu i zapis odpowiedzi. Nadal potrzebna jest próba zmiany aktywnego konta podczas analizy. W pracy z PDF sprawdzono dopasowanie po wstawieniu strony oraz kontrolę zasłoniętej treści, istotne przy porównaniu z Acrobatem i PDF24. Przy pracy na plikach wzorem były podgląd kolizji i oddzielenie dysku docelowego. Brakuje próby na rzeczywistym wymiennym dysku. Nie mierzono czasu pracy w produktach porównawczych.

## Budowa, wersje i pozostałe blokady

[Wyniki Windows](windows.csv) · [Paczki i SHA-256](paczki.csv) · [Manifest USB](usb-3.0.0.json) · [Sumy plików](SHA256SUMS.txt) · [Biblioteki Windows](biblioteki.csv) · [Instrukcja wdrożenia i powrotu](WDROZENIE.md)

Dwa wstępne przebiegi ujawniły zawartość testową NumPy i różnicę w przygotowaniu przykładów. [Kompilacja 3.0.0.1](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51626351033) zatrzymała się na pustym odczycie PDF w trybie Qt bez ekranu na Windows. W 3.0.0.2 dodano czcionkę zapasową, zatrzymanie eksportu pustej treści i próbę dokumentu w natywnym trybie Windows. Utrzymano kontrolę właściwego odbiorcy i zer w kodzie. Identyfikator 3001 w nazwie pliku procesu jest historyczny.

**G08.** Sprawdzono ponownie rozmiary, sumy SHA-256, spójność archiwów i wersje w metadanych wszystkich 28 pakietów Windows. Dla bibliotek z wykazem runtime.json porównano wskazane pliki, w pozostałych zastosowano filtr dystrybucji. Pierwszy skrypt pomocniczy sprawdzał cały oryginalny pakiet Pillow zamiast faktycznie wybranej zawartości. Oryginał zawiera ImageMath. Wybrane pliki oraz próby importu po instalacji potwierdziły brak ImageMath i _imagingmath. Osobny pip-audit 2.10.1 dla 28 pozycji zakończył się kodem 1 z CVE-2026-137940 dla Pillow 13.0.0. Nie dodano wyjątku. Trzeba rozstrzygnąć zgłoszenie i powtórzyć audyt przed podpisaniem kolejnej kompilacji.

Spis podaje deklaracje z metadanych, bez rozstrzygania praw dystrybucji. W spylls 0.1.7 pole licencji zawiera UNKNOWN, klasyfikator MIT, a dołączony tekst MPL 2.0. CTranslate2 i SentencePiece mają osobne teksty w docs/licencje. Źródła i warunki dla silnika AI, modeli, słowników, czcionek, ikon, grafik i kodeków opisują [skład dystrybucji](../Zaleznosci.md) i [informacje o dostawcach](../../THIRD-PARTY-NOTICES.md). Potrzebne jest potwierdzenie właściciela dla materiałów wizualnych i dalsza weryfikacja odpowiadających źródeł kodeków.

**G09–G11 i G15.** Testy Windows obejmują Server 2022 x64 oraz Windows 11 ARM64 uruchamiający program x64. Wariant USB w CI przygotowano w folderze z wcześniej umieszczonym nowym instalatorem oraz dziewięcioma pobieranymi częściami z RC1. Pełny zestaw ma 4 534 263 798 bajtów. Sam kreator i archiwum przygotowawcze wymagają internetu. Próba ponownej instalacji tej samej wersji nie potwierdza aktualizacji z RC4 ani RC7. Potrzebne są rzeczywiste urządzenia, testy bez sieci, podpisy wydawcy, próby cofania zmian i dwa pełne odbiory. Przebiegi automatyczne nie zmieniają tej decyzji.

### Wynik procesu Windows

Wszystkie 13 zadań po zbudowaniu paczek zakończyło się powodzeniem. Dla każdej z dwóch platform wykonano dwie próby instalacji internetowej, dwie próby USB w folderze oraz dwa uruchomienia wersji przenośnej. Dodatkowo sprawdzono instalację bezobsługową na ARM64. W 13 zadaniach odczytano dokumenty i sprawdzono katalog, w 8 potwierdzono pracę Qwen przy tworzeniu CV i slajdów, w 4 potwierdzono rozpoznawanie wszystkich nazw poleceń AI, w 4 ponowiono instalację, a w 9 sprawdzono usunięcie programu z zachowaniem profilu. W tabeli Windows kreska oznacza brak wyniku danej próby w tym zadaniu.

Wspólne archiwum procesu zawiera także [ZIP przenośny](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51627813192/artifacts/17785062175). Dwa oddzielne archiwa [instalatora internetowego](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51627813192/artifacts/17784927527) i [przygotowania USB](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51627813192/artifacts/17784448527) pobrano i ponownie zweryfikowano niezależnie od procesu. Zbiorczego archiwum nie udało się pobrać lokalnie. Jego zawartość sprawdzono na maszynach CI. Pliki zadań wymagają dostępu do GitHub i wygasają 7 stycznia 2027 r. Żaden z tych adresów nie jest przeznaczony do publicznego przycisku pobierania.
