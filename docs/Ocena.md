# Wallfice · ocena pakietu do testów

> **Archiwum.** Ten materiał opisuje wcześniejsze prace. [Aktualne wydanie 3.0.0 RC2](RELEASE.md) · [Instrukcja](Instrukcja.md) · [Galeria](Galeria.md)

16 grudnia 2026 · nazwa aplikacji Wallfice · wersja techniczna 3.0.0 · Windows x64

**Decyzja wydawnicza — wstrzymać publikację.** Powstał jeden niepodpisany zestaw USB z instalatorem i lokalnymi modelami. Weryfikacja obejmuje zawartość gotowego pliku instalatora oraz pracę kodu z niego wypakowanego na Linuksie. Nie wykonano czystej instalacji na Windows 10 ani 11. Nie używać jako potwierdzenia zgodności, podpisu lub pełnej gotowości do dystrybucji. Zachować kopię profilu przed próbą.

## Co się zmieniło

- Z jednego pola pulpitu można przejść od filmu i polecenia do wybranych języków, korekty i eksportu. Dodano warianty napisów, ścieżki MKV, lektora, wznowienie korekty po sprawdzeniu materiału i notatki z czasem źródłowym.
- Pakiet firmowy korzysta ze wspólnych danych w dokumentach, kosztorysie, katalogu i na stronie. Eksport obejmuje raport kontroli, logo i ZIP. Zmienione pliki można porównać ze stanem eksportu.
- Wprowadzono dziewięć profili skrótów. Ustawienia generowania prozy oddzielono od ustawień zadań liczbowych. Kontrola długości rozróżnia szkic AI i własny tekst autora. Ulepszono wyszukiwanie kwot w obrębie projektu. Dodano szyfrowane kopie.
- Pakiet sprawdza składniki mowy i model językowy. Strona umożliwia pobranie dziesięciu plików do jednego folderu na obsługiwanej przeglądarce. Odświeżono instrukcje, katalog i obrazy z pracującej aplikacji.

## Zakres dowodów

W archiwum Wallfice-testy.zip nazwy z kolumny „Dowód” są ścieżkami względnymi. Katalog final zawiera 50 raportów JUnit i dzienniki. Wybrane próby powtórzono na kodzie wyjętym z instalatora. Część scenariuszy UI przechwytuje wywołanie okna docelowego. Osobno uruchomiono silniki na plikach. Testy z atrapami służą wyłącznie badaniu granic modułów.

**574 testy i 69 dodatkowych podtestów** zakończyło się powodzeniem w 50 izolowanych modułach. W JUnit brak błędów, porażek i pominięć. Dodatkowe 29 powtórzonych testów z wypakowanego programu nie podwyższa tego wyniku. Punkt odniesienia z wcześniejszego uruchomienia wersji wejściowej wynosił 565 testów i 69 podtestów w 49 modułach. W załączonych plikach zachowano pełne bieżące wyniki. Starsze dane z audytu 1.2.1 dotyczą innej wersji.

W Macierz.csv znajdują się 119 identyfikatorów w siedmiu kategoriach oraz 38 wierszy rozszerzeń. Dla 41 narzędzi potwierdzono wskazaną operację, 78 oceniono częściowo. Dla rozszerzeń potwierdzono cztery scenariusze i jedną poprawkę, 30 ma zakres częściowy, dwa nie działają, jednego nie zweryfikowano. Wiersze rozszerzeń obejmują też wymagania dotyczące tych samych narzędzi. Nie należy dodawać ich do liczby pozycji katalogu. Zamiast uogólniać status na wszystkie podfunkcje, należy odczytać kolumny zakresu, dowodu i ograniczeń.

## Szesnaście prób odbiorowych

| Nr | Próba i wynik | Dowód |
|---|---|---|
| 1 | **Niewykonana na Windows.** Po ekstrakcji sprawdzono 3253 sumy, 2679 plików zależności oraz zgodność 268 źródeł Python. Skrypt zweryfikował i złożył model. W paczkach mowy sprawdzono 437 wpisów. | kit-check.log, install-phase.log, media-lock.log, run/installation.log, run/components.log |
| 2 | **Zaliczona na próbce.** Polski MP4 6,583 s, dwa fragmenty. Rozpoznanie Whisper, napisy PL, EN i ES, korekta, pliki SRT, VTT, TXT, ASS, SSA, 3 ścieżki w MKV i kopie MP4. Sprawdzono czasy, dekodowanie 158 klatek w każdym z pięciu filmów, sygnał audio oraz ponowne wczytanie JSON. | film.log, run/blocked-media.log, gallery/subs.png |
| 3 | **Częściowa.** Angielski lektor eSpeak NG w WAV i MP4 z dźwiękiem. Bez separacji mowy od podkładu, identyfikacji osób, klonowania głosu ani próby biblioteki DLL na Windows. | film.log, gallery/export.png |
| 4 | **Niespełnione kryterium całej książki.** Qwen napisał 110, 105 i 100 słów według dostarczonego planu. W każdym rozdziale cel wynosił 160 słów. Trzy ostrzeżenia prawidłowe. Po każdym etapie ponownie otwarto bazę. Sprawdzono DOCX, ośmiostronicowy PDF i strukturę EPUB. Szkic zawiera błędy składniowe i niespójny motyw dłoni. Potrzebuje redakcji. | writer.log, final/test_connected.xml |
| 5 | **Zaliczona dla podanych danych.** Dąb i Len, 11 plików oraz ZIP. Sprawdzono zgodność każdego pliku z archiwum. Nazwę, plan i trzy pozycje dostarczono w teście. Prognoza czeka na dane użytkownika. | run/amount.log, website-final.log, gallery/project-form.png |
| 6 | **Zaliczona.** Zmiana liczby stołów z 2 na 3 daje 4891,00 → 6241,50 PLN po eksporcie i otwarciu. Program wykrył rozbieżność z pakietem. Po uzupełnieniu prognozy w drugim teście saldo wyniosło 1608,50 PLN. | run/amount.log, final/test_connected_projects.xml |
| 7 | **Zaliczona po autozapisie.** Po wpisaniu tekstu odczekano 1,8 s, zakończono proces bez procedury zamknięcia i ponownie otwarto szkic w drugim procesie. Tekst i integralność SQLite poprawne. Nie obejmuje ostatnich znaków wpisanych tuż przed awarią. | run/crash-check.log |
| 8 | **Częściowa.** Sprawdzono oddzielne reguły i OCR. Nie wykazano ciągłego przepływu od faktury w obserwowanym folderze aż po zmianę nazwy, arkusz i termin z zamkniętym oknem. | final/test_automation13.xml, final/test_ocr.xml |
| 9 | **Częściowa.** Z krótkiej próbki powstały transkrypcja z czasami, notatki, slajdy, fiszki i test. Brakuje długiego spotkania, kontroli przypisania mówców oraz potwierdzonych ustaleń. | film.log, archiwum przykładów |
| 10 | **Częściowa.** Sprawdzono wyszukiwanie kwoty z polskim zapisem i separację projektów. Nie potwierdzono wyszukiwania wektorowego wszystkich formatów, w tym odręcznych notatek. | final/test_connected.xml, final/test_ocr.xml |
| 11 | **Zaliczona lokalnie w sprawdzonym zakresie.** Witryna firmy, projekt pięciu podstron oraz strona produktu. Chromium 131, widoki strony produktu 360 i 1440 px, 119 pozycji, odnośniki i pobranie wszystkich części ze sprawdzeniem SHA-256. Wykorzystano pamięć prywatną przeglądarki do wyboru folderu. | run/browser.log, website-final.log, download-final.log, web-360.png, web-1440.png |
| 12 | **Częściowa.** Sprawdzono uszkodzone części, separację źródeł, szyfrowaną kopię, niepoprawne hasło, podmienione dane i pracę wybranych modułów z blokadą IP. Nie przeprowadzono pełnego audytu kodu natywnego ani wszystkich możliwych operacji cofania. | final/test_connected.xml, run/blocked-ip.log, run/blocked-media.log, run/installation.log |
| 13 | **Częściowa.** Zgodność 11 plików ZIP, odtworzenie kopii projektu oraz próba odzyskiwania na innym systemie plików. Fizyczne przeniesienie między komputerami i praca w LAN niezweryfikowane. | run/amount.log, run/blocked-ip.log, final/test_connected_projects.xml |
| 14 | **Częściowa.** 1366×768, 1920×1080, 2560×1440, 3840×2160 przy 100, 125, 150, 175 i 200%. W 20 kombinacjach Qt test pulpitu i katalogu nie wykrył uciętych kontrolowanych etykiet ani poziomego przewijania. Osobno wykonano zrzuty edytorów i motywów. Brakuje rzeczywistego Windows DPI i przeglądu każdej podfunkcji. | run/layout-*.log, display, gallery |
| 15 | **Częściowa.** Dwa przebiegi przed i po na jednym komputerze. Brakuje drugiej klasy sprzętu i Windows. | perf-before-*.log, perf-after-*.log |
| 16 | **Częściowa.** Zestaw automatyczny przeszedł, podobnie 120 prób zapisu i odczytu DOCX, XLSX, PPTX i PDF. Zweryfikowano 178 sum zasobów, 105 ikon i przekazanie 119 identyfikatorów w Qt. Nie ma 119 pełnych prób od wejścia po wynik na komputerze użytkownika. | final.log, final, run/embedded-tests.xml, run/roundtrip.log, run/assets.log, run/embedded.log |

## Polecenia, obliczenia i źródła

Prawdziwy Qwen3-4B-Instruct-2507 Q4_K_M z pięciu części pracował na CPU przez lokalny llama.cpp b8075 dla Linuksa. Wybranie zadania kosztorysu zajęło 33,43 s od początku, łącznie z drugim poleceniem oferty 52,01 s. Na wskazanych danych silnik kosztorysu dał 1645 PLN. Po podaniu brakujących warunków sprawdzono ofertę DOCX, PDF oraz szkic EML. Nie wysłano wiadomości. W osobnej próbie rozszerzenia przetestowano lokalną stronę zastępczą Gmail, parowanie i odłączenie. Autoryzacja u dostawcy nie była częścią tej próby. Dowody znajdują się w model.log i run/mail-local.log.

Trzy PDF sprawdzono przez model oraz reguły powiązane z cytatami. Odczyt i eksport trwały 79,7 s. PDF A-17 zawiera 1200 PLN netto za rok, B-17 zawiera 110 PLN miesięcznie na drugiej stronie, czyli 1320 PLN rocznie. Każdy pakiet obejmuje trzy stanowiska. Rocznie za stanowisko jest to odpowiednio 400 i 440 PLN. W C-17 widnieje 920 PLN bez okresu. Sprawdzono te kwoty ze źródłami oraz tabelami w otwartych ponownie DOCX i XLSX. Program odmówił wyznaczenia zwycięzcy i wskazał brakujący okres. Dowody znajdują się w offers.log, gallery/compare.png i gallery/comparison-result.png.

Dla polskiego nagrania powstał tekst w 14 wariantach docelowych. Źródła tłumaczenia to PL, EN i ES. Wyjścia obejmują PL, EN, ES, DE, FR, IT, PT, UK, RU, CS, JA, KO, ZH i AR. Wykorzystano również angielski jako język pośredni. Odczyt chińskiego powitania był błędny. Samo wygenerowanie wszystkich wersji nie potwierdza ich jakości. Dla JA, KO, ZH i AR zalecane są osobne napisy lub MKV. Nie wykonano odsłuchu przez niezależnych recenzentów.

## Pomiary

Linux x86_64, Intel Xeon Platinum 8370C 2,80 GHz, 9 widocznych CPU, 10 206 444 KiB RAM widoczne w systemie, Python 3.12.16, PySide6 6.8.3, Qt offscreen. Pulpit 1366×768, oddzielny profil tymczasowy na przebieg, identyczne zasoby. Podano oba pomiary. Nie wymuszano opróżniania pamięci podręcznej systemu.

| Pomiar | Przed integracją | Po integracji |
|---|---|---|
| Pierwszy obraz okna | 2,067 i 2,085 s | 1,991 i 2,110 s |
| Szczyt pamięci procesu do pierwszego obrazu | 169,2 i 168,8 MiB | 169,8 i 170,0 MiB |
| 50 przejść przez katalog i szukanie OCR | 2,949 i 3,082 s | 3,066 i 3,567 s |
| Odczyt i przeliczenie 10 000 iloczynów, suma 100 010 000 | 0,988 i 1,031 s | 1,004 i 1,050 s |

W tych pomiarach obsługa katalogu i arkusza była wolniejsza. Liczba prób jest zbyt mała do oceny stałego trendu. Dla filmu rozpoznanie i napisy zajęły 17,27 s, cały eksport 28,53 s. Z blokadą IP zmierzono odpowiednio 17,87 i 34,20 s. Szkic trzech rozdziałów z eksportem zajął 491,3 s. Brak danych do obietnic o czasie wykonania dłuższych zadań.

## Ochrona danych i ograniczenia

- Testy migracji istniejącego projektu i przywracania do osobnego profilu obejmuje final/test_workflows.xml. Wersje i kopie warto zachować poza dyskiem roboczym. Test kontrolowanego przerwania nie obejmuje awarii samego nośnika, utraty zasilania w trakcie wymiany pliku ani pełnego dysku Windows.
- Sejf zapisuje osobną kopię do 64 MiB z użyciem biblioteki cryptography, AES-256-GCM i Argon2id z 64 MiB pamięci. Oryginał pozostaje jawny. Utraconego hasła nie można zresetować. Zaszyfrowaną kopię trzeba odtworzyć pod nową nazwą i sprawdzić. Nie ma gwarancji usunięcia jawnego tekstu z całej pamięci systemu.
- W dwóch próbach linuksowych seccomp odmawiał tworzenia nowych gniazd IPv4 i IPv6 nawet dla localhost. Po próbie kontrolnej audyt Pythona odnotował 0 takich prób. W logach zachowano komunikat UCX o niedostępnym gnieździe VFS. Kontrola Pythona nie obserwuje całego kodu natywnego. Osobna próba Qwen korzystała z pętli lokalnej. Ograniczenia te nie zastępują odłączenia sieci w Windows.
- Pierwsze wywołanie systemowej przeglądarki nie wystartowało. W run/log.txt pozostał pierwotny kod 1. Powtórzenie przy użyciu Chromium 131 zakończyło się powodzeniem. Ścieżki lokalne i nazwę maszyny zanonimizowano w kopiach dzienników.
- Brakuje pełnej kolejki zadań ze wznowieniem i cofaniem dla całego katalogu, pełnego edytora warstw, synchronizacji zmienionych wykresów, pełnej współpracy LAN, rejestratora ekranu i projektanta inteligentnych formularzy. Sterowanie głosowe, mikrofon, drukarki, fizyczny telefon i rzeczywista skrzynka pocztowa nie mają kompletnego potwierdzenia. Część widoków projektowych zachowuje wcześniejszy układ. Nie przeprowadzono niezależnego badania UX.

## Identyfikacja i warunki wydania

Zestaw zawiera 4 535 667 614 bajtów w dziesięciu obowiązkowych plikach. Uruchamia się tylko Wallfice-Instaluj.exe. Jego rozmiar wynosi 498 678 943 bajty. SHA-256 wynosi `5542cfa02c39654ba058c90a53afa6c1418d4bc7d3b3c5b26394dced6ca07484`. Model po złożeniu ma 2 497 281 120 bajtów i SHA-256 `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597`. Pozostałe wartości znajdują się w USB w SHA256SUMS.txt. Do zestawu dołączono też dziewięć plików instrukcji, licencji i manifestów.

Wykorzystano istniejący sprawdzony program rozruchowy i środowisko Windows x64. Nowe źródła, mechanizm weryfikacji i manifesty spakowano przez NSIS. Narzędzia w tools/usb_candidate.py i tools/media_models.py służą do kontroli pakietu. W docs/BUILD.md rozróżniono kontrolę obecnego instalatora i budowanie kolejnego. Każdy nowy lub podpisany plik wymaga odrębnych prób. Odrębnych nowych wariantów Online i bez modelu nie zweryfikowano.

Zachowano nazwę Wallfice. Bazą jest drzewo a4ce305bae8a914baeb54bf74688c73d0d86235c z rewizji cf15dbd2a109c0d132dca02142cd0b3fc6e437f0 w poprzedniej gałęzi przeglądowej. Odtworzono je lokalnie jako ae5d40b. Zmiany aplikacji są w 402f8bc, narzędzia i witryna w 6c12346. Kolejny commit zawiera uzupełnienia dowodów i zrzutów. Lokalna gałąź work/wallfice-integracja nie zmienia historii GitHuba. Nie utworzono tagu ani wydania, nie zmieniono głównej gałęzi ani publicznej witryny.

Przed dystrybucją trzeba udokumentować prawa i odpowiadające źródła składników natywnych oraz modeli, w tym eSpeak NG, FFmpeg i zależności wymienionych w THIRD-PARTY-NOTICES.md i docs/Zaleznosci.md. Nie potwierdzono podpisu SignPath. Nie wyłączać zabezpieczeń komputera.

Na każdym czystym Windows 10 i 11 x64 trzeba sprawdzić ten sam plik EXE przy odłączonej sieci, bez zainstalowanego Pythona i Office. Próby powinny objąć brakującą i uszkodzoną część, pierwszy start, wszystkie modele, otwarcie i zapis w edytorach, multimedia, DPI, migrację na kopii starszego profilu, naprawę i deinstalację z zachowaniem danych. Publiczna weryfikacja pobranych artefaktów pozostaje niewykonana. Operacje zdalne wymagają odrębnej akceptacji właściciela.
