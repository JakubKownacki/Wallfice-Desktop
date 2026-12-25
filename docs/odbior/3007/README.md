# Wallfice 3.0.0 • kompilacja Windows 3.0.0.7

**JESZCZE NIEGOTOWE** · 25 grudnia 2026 · niepodpisane pliki testowe

[Sprawdzony kod](https://github.com/JakubKownacki/Wallfice-Desktop/commit/9de99fbe2152e6edbda445e4b6bdbabba3d93c54) · [57 zmienionych plików](pliki.csv) · [Próby Windows](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51795720981) · [Instalacja testowa, wdrożenie i wycofanie](WDROZENIE.md)

## Co się zmieniło od 3.0.0.3

**Asystent** jest dostępny z pulpitu i katalogu. Po wyborze dowolnego z 119 narzędzi pokazuje pierwszy krok i potrzebne dane. Pozwala otworzyć narzędzie lub wstawić polecenie do poprawienia. Dla 14 zadań można od razu wpisać szczegóły albo użyć przykładu. Część czynności wymaga później wskazania pliku, ustawień lub potwierdzenia. Rozpoznanie nazwy nie dowodzi automatycznego wykonania całego zadania przez AI.

**Prezentacja i CV** zaczynają się od opisu. Można wybrać lokalny model, samodzielną edycję lub gotowy wzór. Przed przyjęciem treści z AI jest miejsce na poprawki. Doświadczenie, wykształcenie i slajdy można dodawać osobno, zmieniać kolejność i usuwać wpisy. W prezentacji działa też skład z notatek bez modelu. Pierwszy wiersz to tytuł, każdy następny tworzy slajd. Program blokuje eksport przykładowego dokumentu po wpisaniu własnego, jeszcze niewykorzystanego opisu. Zachowano format tekstowy starszych projektów. Zmiany kreatorów nie wymagają migracji bazy.

**Studio WWW** prowadzi od opisu, typu strony i palety do podglądu oraz eksportu ZIP. Przed wstawieniem tekstu można przejrzeć propozycję AI. Szablony działają bez modelu. Próbna strona kawiarni wyświetliła ostrzeżenie o braku kontaktu. Po świadomym zatwierdzeniu rozpakowano wynik i sprawdzono go bez sieci w Chromium przy szerokościach 320, 360, 768, 1366 i 1920 px. Oddzielnie przetestowano dziewięć przykładów biznesowych i pięć układów przy 360 i 1440 px.

**Małe okna i katalog.** W kompilacji 3.0.0.5 przy próbie 683 × 384 Studio WWW zajmowało 825 px szerokości, a prezentacja 711 px. Teraz przyciski zapisu pozostają widoczne. Przyciski katalogu przestały przesuwać się w trakcie kliknięcia. Wcześniej trzy częściowo odsłonięte pozycje wymagały ponownego kliknięcia. Poprawiono też usuwanie plików tymczasowych po anulowaniu nagrania i zachowanie kopii po błędzie zapisu.

## Jak czytać wyniki

| Zakres | Wynik |
| --- | --- |
| [Rejestr](rejestr.csv) | 187 pozycji. 15 wymagań ogólnych, 119 narzędzi, 30 poleceń, 13 wymagań pocztowych i 10 scenariuszy. W prywatnym archiwum po rozpakowaniu otwórz START.html. Ścieżki w kolumnie „Dowód” są względne wobec tego archiwum. |
| [119 narzędzi](narzedzia.csv) | 119 częściowych, 0 zweryfikowanych w całym zakresie i 0 sprawdzonych wyłącznie przez otwarcie. Dla każdej pozycji istnieje próba przynajmniej fragmentu operacji lub powiązanego mechanizmu. Wśród 119 jest 9 wymagających dodatkowego zasobu, w tym 6 sprzętowych. |
| Nawigacja | Po 119 pozycji z katalogu w trzech motywach i 119 po pełnej nazwie z paska. W 35 dialogach wyboru danych użyto plików lub folderów. Dla 20 skrypt odnotował kontrolę konkretnego rezultatu. 714 dojść klawiaturą i 1428 kliknięć po przewijaniu w sześciu układach. Zdarzenia Qt, bez fizycznego touchpada. W teście kliknięć rejestrowano wybór narzędzia bez wykonania operacji. |
| Okna | 20 kombinacji rozdzielczości i skali pulpitu z katalogiem. 32 próby rozmiaru Asystenta i kreatorów, w tym 659 × 320 punktów. Symulacja Qt pod Linuksem. |
| [Polecenia](commands.csv) i [elementy interfejsu](akcje.csv) | W 30 scenariuszach sprawdzono wybór pierwszej czynności. Spis 1268 wywołań w kodzie ma 18 osobnych przypisań prób częściowych. Pozostałe oznaczono jako niezweryfikowane osobno. |
| Dokumenty | Ponowny odczyt 200 DOCX i 200 PDF z kontrolą odbiorcy i numeru. Odmowa przy 201 pozycjach. Sprawdzono 40 próbek zgodności. Aktualizacja kosztorysu z 4 891,00 do 6 241,50 zł przeniosła się do kopii DOCX, PDF i PPTX. Pierwotne pliki zachowały treść. |
| Próby lokalne | Po 959 testów głównych i 3 podpróby w 65 modułach. Obie serie na źródłach przeszły. Na kodzie z ZIP-a w pierwszej serii jeden test nie znalazł podpowiedzi „Dostępność” po 240 ms. Kolejne 10 prób spełniło pierwotny limit. Cała powtórzona seria z paczki przeszła przy dwóch równoległych procesach. Przyczyna pierwszego błędu pozostaje otwarta. Uruchomiono interpreter Linuksa i Qt offscreen. |
| Kreatory | Przejście od Asystenta do edycji i odczytu plików powtórzono na obu kopiach kodu. LibreOffice otworzył pięć slajdów z notatek z poprawionym slajdem na pozycji czwartej. W PDF odczytano zmienione imię. Wrócono też do zapisanego projektu slajdów. W teście dialogów podstawiono wybór ścieżek i przykładową odpowiedź AI. |
| [Windows](windows.csv) | 16 z 16 zadań zakończonych powodzeniem. Budowa, 13 prób pakietów i 2 aktualizacje z RC4 i RC7 z odtworzeniem profilu. Windows Server 2022 x64 oraz Windows 11 ARM64. W 9 zadaniach wykonano też testy Asystenta i małych okien. W 8 zadaniach uruchomiono Qwen na CPU i sprawdzono odczyt PDF z CV oraz PPTX. Próby USB na maszynach CI korzystały z katalogu. |
| [Archiwa](artefakty.csv) i [pliki](paczki.csv) | Kontrola trzech pobranych archiwów, sześciu plików, 13 sum SHA-256 i zgodności 300 plików źródłowych. Zestaw offline ma 10 plików i 4 534 280 874 bajty. Odtworzono modele z dziewięciu części i sprawdzono odrzucenie brakującej części w folderze testowym. |
| [Biblioteki](biblioteki.csv) i [informacje o autorach i licencjach](informacje.csv) | Potwierdzono sumy 28 archiwów Windows i spis 122 plików z informacjami w wersji przenośnej. Kontrola wersji nadal zgłasza Pillow. Spis nie zamyka oceny praw do dystrybucji. |

## Czego wymaga wydanie stabilne

Nie utworzono nowego tagu ani wydania. Gałąź główna i wygląd strony pozostały bez zmian. Proces podpisywania rozdziela składniki, instalatory i kreator USB. Nie wykonano podpisu. Pliki z kompilacji testowej nie mogą zastąpić podpisanych artefaktów w odbiorze.

| ID | Brakująca próba lub zasób | Jak dokończyć |
| --- | --- | --- |
| G07, F051, F054, M03, M04, M12, M13 | Rzeczywiste logowanie Google, wycofanie zgody i zachowanie danych po ponownym podłączeniu | Użyć osobnego konta i klienta OAuth, przejść zgodę, odmowę i odwołanie oraz odebrać rozszerzenie w Chrome i Edge. |
| G08 | Audyt zgłasza CVE-2026-137940 dla Pillow 13.0.0. Modułów ImageMath i _imagingmath nie było w sprawdzonym ZIP-ie ani w testach zainstalowanego programu. | Sprawdzić dostępność [poprawki 13.1.0](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) lub nowszej w [PyPI](https://pypi.org/project/pillow/). 25 grudnia sprawdzenie pakietów CPython 3.13 dla Windows x64 zwróciło najwyżej 13.0.0. Zaktualizować blokady i powtórzyć audyt, próby HEIF, obrazów, OCR oraz PDF. Zamknąć kontrolę praw do dystrybucji wszystkich składników. Bez wyciszania alertu. |
| G09, G10, F115 | Brak autoryzowanego podpisu i testu przejścia między dwiema podpisanymi wersjami | Użyć zatwierdzonego procesu wydawcy, zweryfikować znaczniki czasu, odmowę po zmianie pliku, numer wersji i cofnięcie. Powtórzyć testy na ostatecznych plikach. |
| G11, F025, F036, F088, F103, F107, F109 | Brak prób na zwykłych Windows 10 i 11 x64, USB, drugiego komputera, telefonu, rejestratora i wydruku | Wykonać próby na osobnych urządzeniach testowych. Odłączyć sieć przed instalacją z USB i sprawdzić użycie modeli na komputerze docelowym. |
| G02–G06, G12–G15 | Pojedynczy brak podpowiedzi w pierwszej próbie z paczki, niepełne próby ręczne, zgodność w aplikacjach odbiorcy, długie sesje, dostępność, obsługa błędów i jakość merytoryczna AI | Dokończyć niezależny odbiór wyników, odmów, anulowania, przywracania i błędów według rejestru. Wykonać dwa pełne przebiegi na tych samych podpisanych plikach. |

Szczegóły pierwszych nieudanych prób pomocniczych oraz sposób ich powtórzenia opisuje plik „Przebieg.txt” w archiwum dowodów. Ocenę ograniczono do wymienionego kodu i archiwów.
