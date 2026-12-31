# Co sprawdziliśmy w Wallfice 1.3.3

31 grudnia 2026 · [Pobierz program](https://jakubkownacki.github.io/Wallfice-Desktop/) · [Lista zmian](notes-v1.3.3.md) · [119 narzędzi i zakres prób](zakres-v1.3.3.csv) · [SHA-256](v1.3.3.sha256)

## Instalacja i praca offline

[Windows Server 2022 x64](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/52967192294) · [Kontrola kodu i zależności](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/52967192283) · [Sprawdzony kod](https://github.com/JakubKownacki/Wallfice-Desktop/tree/9ef723c75df166667c933e66e6dcb6fdc6af8cf4)

Test na Windows Server objął rozpakowanie ZIP, czystą instalację, uruchomienie okna aplikacji, pracę bez pobierania polskiego głosu, wczytanie lokalnego modelu wycinania i eksport PNG. Ponowna instalacja i ciche odinstalowanie pozostawiły bazę użytkownika bez zmian. Osobno sprawdzono usuwanie danych przez program. Nie przeprowadziliśmy prób na Windows 10 ani Windows 11. Instalator nie ma podpisu cyfrowego.

## Wyniki w aplikacji

- W środowisku testowym Linux i Qt przeszło **1096 testów w 88 modułach** oraz 195 prób podrzędnych. Zestaw obejmuje m.in. edycję i ponowne otwieranie dokumentów, budżety, formuły, PDF, multimedia, fiszki, generator stron, tłumaczenie i odzyskiwanie. Pozostały ostrzeżenia środowiska testowego.
- W wersjach 1.3.2 i 1.3.3 uruchomiliśmy **119 poleceń katalogu** w trybie offline. W każdej rundzie zapisaliśmy 84 widoki. W 35 przypadkach zatrzymaliśmy próbę wejścia przy wyborze pliku lub folderu. Dla 116 poleceń tabela wskazuje co najmniej jeden powiązany test. Taki test może sprawdzać tylko część funkcji. Trzy pozycje z samą próbą otwarcia to nagrywanie i dyktowanie, przygotowanie instalatora z modelem i ekran aktualizacji.
- **Kosztorys.** Po wpisaniu 15 zamiast 5 tabela jest widoczna, pasek formuły od razu pokazuje wartość. Po zatwierdzeniu komórki pozycja zmieniła się ze 150 do 450 zł, a suma z 950 do 1250 zł. Sprawdziliśmy cofanie, przewijanie, klawiaturę oraz ponowne otwarcie arkusza.
- **Gosia.** Z pustym profilem sprawdziliśmy wygenerowanie mowy i napisów bez pobierania modelu. Po eksporcie [przykładu filmowego](https://jakubkownacki.github.io/Wallfice-Desktop/film/#nad-jeziorem) odczytaliśmy 300 klatek i cztery odcinki mowy. Szybkie wypowiedzi, nazwiska i skróty nadal warto odsłuchać.
- **Studio Foto.** W próbie z poleceniami otworzyliśmy po eksporcie dwa pliki JPEG z rzeczywistych plików CR2 i NEF, trzy PNG po automatycznej korekcji, wycięte zdjęcia i wynik konwersji negatywu. Sprawdziliśmy zapis przezroczystości i pędzla oraz wykrycie błędnego RAW. Panorama 2167 × 725 powstała z dwóch nakładających się wycinków jednego zdjęcia. Nie potwierdziliśmy poprawnego odczytu prawidłowego RAF ani wszystkich aparatów.
- **Tło.** Na czterech kontrolnych obrazach 960 × 680 porównaliśmy zaznaczenie z dokładnym kształtem. Przy mocnym kontraście na bieli i czerni pokrycie IoU wzrosło z 97,63% do ponad 99,99%. Przy różnicy sześciu poziomów szarości stara wersja odmówiła wycięcia, a nowa przekroczyła 99,7%. To wynik na figurach. Osobna ocena wizualna dziewięciu zdjęć nie daje takiej miary. Włosy, szkło, szprychy i delikatne cienie mogą wymagać poprawek pędzlem.

## Wydajność i wygoda

W pierwszym widoku edytora zdjęć liczba widocznych pól spadła z 13 do 2, a aktywnych przycisków z 26 do 11. To liczba widżetów Qt w oknie, a nie liczba kliknięć. W ścieżce usuwania tła po wyborze pliku nie trzeba już uruchamiać korekcji ręcznie.

W kontrolnej parze przejść po katalogu mediana od wywołania do zarejestrowania okna wyniosła 141,5 ms w 1.3.2 i 140,6 ms w 1.3.3. Próba zawiera oczekiwanie automatu, a okna wyboru pliku mają osobny czas reakcji. Maksymalny odczyt pamięci całego procesu w chwili pomiaru wyniósł odpowiednio 388,3 i 393,9 MiB. Te wyniki nie opisują czasu eksportu ani zapotrzebowania każdego narzędzia z osobna.

Mediana pięciu pomiarów po rozgrzaniu na obrazie kontrolnym z białym tłem zmieniła się z 41,6 na 35,8 ms. Na czarnym wzrosła z 27,3 do 46,3 ms. Pierwsze wywołanie nowego algorytmu trwało 267 ms. W procesie testującym cztery obrazy maksymalne RSS wzrosło z 62 do 103 MiB. Głos i przetwarzanie zdjęć powiększyły pakiet. Zyskiem jest praca bez sieci od pierwszego użycia.

## Strona i zakres kontroli

W lokalnej próbie Chromium sprawdziliśmy galerię, odsyłacze, kopiowanie adresu, poradniki, obsługę błędnego pliku i widoki o szerokości 320, 390, 768, 1366 i 1920 pikseli. Zrzuty ekranu funkcji zmienionych w tym wydaniu wykonano w aplikacji. Część innych ilustracji oraz spot pochodzi z poprzednich wydań.

Wyniki odnoszą się do wymienionych prób. Nie potwierdzają wszystkich kombinacji sprzętu, głosów, dokumentów, danych wejściowych i ustawień ani pełnej zgodności z innymi pakietami. Do ważnych plików zachowaj kopie oryginałów.
