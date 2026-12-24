# Wallfice 3.0.0 • kompilacja Windows 3.0.0.3

**JESZCZE NIEGOTOWE** · 24 grudnia 2026 · niepodpisane pliki testowe

[Źródła](https://github.com/JakubKownacki/Wallfice-Desktop/commit/ba162fc4d1ebb748de672b68db3f876571cd452d) · [44 zmienione pliki](pliki.csv) · [Przebieg kompilacji i testów](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51662993275) · [Wdrożenie i powrót](WDROZENIE.md)

Nie utworzono nowego tagu ani wydania. Na [stronie produktu](https://jakubkownacki.github.io/Wallfice-Desktop/) oba przyciski instalatorów wskazywały publiczne RC7 podczas kontroli. Wygląd strony i główna gałąź pozostały bez zmian. Portalu nie należy przełączać na te pliki testowe.

## Najważniejsze zmiany od 3.0.0.2

- **Materiały do prezentacji.** Do paska można dodać dokument i wpisać „AI: Prezentacja z fragmentów, 6 slajdów oraz DOCX”. Program wybiera zdania z różnych części materiału i zachowuje odniesienia do źródła. Tryb cytatów nie wymaga modelu. Pozwala zmieniać nagłówki, chroni cytat i jego pochodzenie. Generowanie swobodnego tekstu ma odrębne kontrole dat, kwot, adresów i cytatów. Model nadal może popełnić błędy.
- **Podgląd i poprawki.** W zakładce „Popraw treść” autor może poprawić treść własnych kart przed zapisem. W próbie sześciu slajdów o dojeździe rowerem anulowano pierwszą edycję, zmieniono zdanie i ponownie odczytano PPTX, DOCX, PDF, XLSX i HTML. LibreOffice otworzył PPTX i wyrenderował wszystkie sześć stron. Przykład w folderze „proba” archiwum dowodów korzysta z dostarczonych w teście notatek. Nie mierzy jakości samodzielnego doboru faktów przez model.
- **Poczta.** Pauza i wznowienie, odłączenie konta z zachowaniem kopii, oddzielne usunięcie lokalnych kopii. Sprawdzono anulowanie, zachowanie ręcznych zmian, usunięcie indeksowanych danych testowych, niezmienność współdzielonych plików, odmowę po zmianie zakresu i ponowienie po blokadzie. Usunięcie kopii lokalnych nie usuwa wiadomości na serwerze ani wcześniejszych archiwów. Testy używają fikcyjnych danych i symulacji synchronizacji.
- **Archiwa i zdjęcia.** Program sprawdza ZIP i czeka na potwierdzenie. Zmiana projektu w trakcie przygotowywania kopii przerywa zapis. Dodano obsługę JPEG w tym przebiegu, również dla obrazów z przezroczystością.
- **Instalacja.** Dwie próby przejścia z publicznych RC4 i RC7 do 3.0.0.3 obejmowały projekt z polskimi znakami, plik EML, treść szkicu, kontrolę spójności SQLite, odinstalowanie, ponowną instalację wcześniejszego programu i odtworzenie kopii w odrębnym profilu. Obie wykonano na jednorazowych maszynach Windows Server 2022.

## Odczyt wyników

| Zakres | Wynik i ograniczenia |
| --- | --- |
| [Rejestr 187 pozycji](rejestr.csv) | 15 wymagań ogólnych, 13 pocztowych, 119 narzędzi, 30 poleceń, 10 scenariuszy. Odwołania do logów i obrazów dotyczą archiwum dowodów. |
| [119 narzędzi](narzedzia.csv) | 119 przycisków oraz 119 dokładnych nazw z „AI:” sprawdzono w Qt w profilu offline. W 117 pozycjach istnieje też przynajmniej próba części operacji lub powiązanego mechanizmu. Dla 2 potwierdzono tylko dojście do okna lub komunikatu. Pełny odbiór według wszystkich kryteriów dla danego narzędzia ma 0 pozycji. 9 z 119 wymaga dodatkowego sprzętu, konta lub podpisów. |
| [Polecenia](commands.csv) | 30 sformułowań w języku naturalnym. Zapisano wybór pierwszej czynności, bez oceny całego wyniku. Nie potwierdzono samodzielnego wykonywania 119 zadań przez model. |
| [Elementy interfejsu](akcje.csv) | 1246 wystąpień wybranych konstrukcji w drzewie składniowym kodu. Nie jest to liczba unikatowych przycisków na ekranie. W katalogu 119 środków kafelków w zasięgu myszy i 119 osiągalnych klawiaturą w każdej z sześciu prób. Nie potwierdzono dostępności wszystkich okien. |
| Regresja | Dwa przebiegi po 937 przypadków w 62 modułach. Zero błędów, porażek i pominięć w plikach JUnit. Osobno wykonano próby z 35 zestawami wejść. W 20 sprawdzono wynik w skrypcie, w pozostałych zatrzymano próbę na granicy interakcji. Oryginały zachowano. |
| Dokumenty | 120 prób struktury, 40 niezależnych odczytów, 200 pism DOCX i 200 PDF z kontrolą kodu i adresata. Odmowa przy 201 osobach, brak zgody na automatyczny wybór arkusza i przerwanie partii. Ponowiono próbę zakreślania i notatek PDF oraz odpinania karty arkusza przez przeciągnięcie i dwuklik. |
| Strony i media | Przykładowe strony otwarto w Chromium 143. Sprawdzono dziewięć wariantów biznesowych. Test napisów objął trzy języki, wznowienie i próbne tłumaczenia na 14 języków. Brak oceny językowej i próby lektora w tym przebiegu. |
| Wydajność | Pojedynczy pomiar Linux x64 z Qt offscreen. Pierwsze wyświetlenie 2,379 s i 177,3 MiB szczytu procesu. Obliczenie 10 000 formuł zajęło 0,717 s. Nie przenosić wyniku na komputery użytkowników. |
| [Wyniki Windows](windows.csv) | Jedno zadanie budowy i 15 zadań Windows zakończonych powodzeniem. W 13 zwykłych próbach instalatora lub ZIP sprawdzono dokumenty i katalog. W 8 uruchomiono Qwen na CPU, w 4 potwierdzono 10 części zestawu USB w folderze. W 9 wykonano dodatkowe testy poczty i eksportu. Dwie pozostałe próby dotyczyły aktualizacji. |

W porównaniu z wcześniejszym podglądem Wallfice autor może teraz poprawić jedno zdanie przed wygenerowaniem zestawu, co zmniejsza liczbę ręcznych edycji w osobnych edytorach. W tym oknie brakuje podglądu układu strony po każdej zmianie. Odłączenie skrzynki i usuwanie kopii mają osobne przyciski. Dla użytkownika poczty pozostaje do sprawdzenia ponowne logowanie u dostawcy. Obrazy porównawcze 3.0.0.2 i 3.0.0.3 znajdują się w folderze „porownanie” archiwum dowodów.

## Paczki i kontrola składników

[Archiwa z GitHub Actions](artefakty.csv) · [Pliki wewnętrzne](paczki.csv) · [SHA-256](SHA256SUMS.txt) · [Manifest USB](usb-3.0.0.json) · [28 bibliotek](biblioteki.csv) · [123 informacje o składnikach i licencjach](informacje.csv)

Trzy archiwa mają sumy zgodne z zadaniem budowy. Sprawdzono sześć plików dystrybucyjnych i metadanych, 13 wpisów sum oraz 10 pozycji USB. Pobrano osobno dziewięć części modeli z RC1 i porównano ich rozmiary i skróty. SHA-256 po złączeniu strumieni pięciu części Qwen jest zgodna z przypiętą sumą modelu. Przetestowano instalację z przygotowanego folderu. Kreator USB wymaga wcześniejszego pobrania części z sieci.

Sprawdzono pochodzenie, rozmiar, sumę i integralność 28 archiwów Windows. W przenośnym ZIP-ie porównano pliki licencyjne z archiwami bibliotek. Dla CTranslate2 i SentencePiece sprawdzono osobno dokumenty w katalogu licencji Wallfice. Skan nazw w ZIP-ie nie stanowi oceny praw do redystrybucji. Do rozstrzygnięcia pozostają m.in. różnice w deklaracji spylls i warunki dystrybucji binariów kodeków wymienione w [informacjach o dostawcach](https://github.com/JakubKownacki/Wallfice-Desktop/blob/ba162fc4d1ebb748de672b68db3f876571cd452d/THIRD-PARTY-NOTICES.md).

## Co nadal blokuje stabilne wydanie

| ID | Brakująca próba lub zasób | Jak dokończyć |
| --- | --- | --- |
| G07, M03, M04, M12, M13 | Rzeczywiste logowanie Google, wycofanie zgody i zachowanie danych po ponownym podłączeniu | Użyć osobnego konta i klienta OAuth, przejść zgodę, odmowę i odwołanie oraz odebrać rozszerzenie w Chrome i Edge. |
| G08 | Audyt zgłasza CVE-2026-137940 dla Pillow 13.0.0. Modułów ImageMath i _imagingmath nie było w sprawdzonym ZIP-ie ani w testach zainstalowanego programu. | Zweryfikować wydanie z poprawką dostawcy i powtórzyć audyt, próby HEIF, obrazów, OCR oraz PDF. Zamknąć kontrolę praw do dystrybucji wszystkich składników. Bez wyciszania alertu. |
| G09, G10, F115 | Brak autoryzowanego podpisu i testu przejścia między dwiema podpisanymi wersjami | Użyć zatwierdzonego procesu wydawcy, zweryfikować znaczniki czasu, odmowę po zmianie pliku, numer wersji i cofnięcie. Powtórzyć testy na ostatecznych plikach. |
| G11, F025, F036, F088, F103, F107, F109 | Brak fizycznych Windows 10 i 11 x64, USB, drugiego komputera, telefonu, rejestratora i wydruku | Wykonać próby na osobnych urządzeniach testowych. Odłączyć sieć przed instalacją z USB i sprawdzić użycie modeli na komputerze docelowym. |
| G02–G06, G12–G15 | Niepełne próby ręczne, zgodność w aplikacjach odbiorcy, długie sesje, dostępność, obsługa błędów i jakość merytoryczna AI | Dokończyć niezależny odbiór wyników, odmów, anulowania, przywracania i błędów według rejestru. Wykonać dwa pełne przebiegi na tych samych podpisanych plikach. |

Szczegóły pierwszych nieudanych prób pomocniczych oraz sposób ich powtórzenia opisuje plik „Przebieg.txt” w archiwum dowodów. Ocenę ograniczono do wymienionego kodu i archiwów.
