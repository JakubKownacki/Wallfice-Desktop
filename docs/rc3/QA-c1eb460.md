# Wallfice 3.0.0 • raport z 16 grudnia 2026

> **Archiwum.** Ten materiał opisuje wcześniejsze prace. [Aktualne wydanie 3.0.0 RC2](../RELEASE.md) · [Instrukcja](../Instrukcja.md) · [Galeria](../Galeria.md)

**Wersja do testów. Wydanie stabilne pozostaje wstrzymane.** Instalatory są niepodpisane. Próby na Windows Server 2022 nie rozstrzygają o działaniu na komputerach z Windows 10 i 11 x64. Pracuj na kopiach materiałów w osobnym profilu. W razie ostrzeżenia systemowego wstrzymaj instalację i pozostaw zabezpieczenia włączone.

[Źródła kompilacji](https://github.com/JakubKownacki/Wallfice-Desktop/tree/c1eb460e1a963d2f4530f3ee8bafee81fd44a7df) · [Windows](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49836982469) · [Kontrole repozytorium](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49837007729) · [Macierz 119 narzędzi](macierz.csv) · [Testy](testy.csv) · [Instrukcja projektu](Projekty.md) · [Pendrive](../USB.md)

## Co sprawdzono w tej kompilacji

| Obszar | Wynik | Granica próby |
| --- | --- | --- |
| Testy lokalne | 49 modułów w oddzielnych procesach, 565 testów oraz 69 podtestów zaliczonych, 0 błędów, 0 pominiętych | Linux x64, Python 3.12.16, Qt 6.8.3, pytest 9.2.0. Raport JUnit wlicza podtesty do 634 sprawdzeń. Wystąpiły ostrzeżenia o przestarzałych interfejsach bibliotek. |
| Narzędzia | 119 identyfikatorów w 7 kategoriach. Na zainstalowanym programie sprawdzono wyszukiwanie i przekazanie wszystkich identyfikatorów do mechanizmu uruchamiania. | W macierzy 52 pozycje mają sprawdzony opisany zakres, a 67 ma zakres częściowy. Nie powtarzano każdego scenariusza ręcznie. |
| Zasoby i układ | Kontrola 178 sum SHA-256, 105 masek i odwołań do ikon. Qt sprawdza pulpit i katalog w czterech rozdzielczościach od 1366 × 768 do 3840 × 2160 oraz przy pięciu skalach od 100 do 200%. | Sprawdzenia układu na Linuksie. Brak pełnego przeglądu 119 narzędzi na natywnych pulpitach Windows. |
| Projekt | Z paska pulpitu do formularza, pięciu zapisanych plików i otwarcia w edytorze slajdów. W osobnym teście 47 kombinacji formatów i ustawienia cen WWW, 128 ponownie odczytanych plików. | Jedna podstawa cen w PLN. Po eksporcie pliki są niezależne. |
| Dane lokalne | Poprawny zapis i odczyt szkiców, kopia oraz przywracanie. W formularzu gwarancji zapisano kartę, przesunięto termin i sprawdzono po otwarciu bazy, że pozostał jeden wpis. | Osobne dane próbne. Szczegóły wcześniejszej migracji z 1.2.1 w [raporcie bazowym](README.md). Pełna aktualizacja starszego instalatora na systemie klienta pozostaje otwarta. |
| Ratunek | Odczyt DOCX, XLSX, PPTX i PDF z kontrolowanego obrazu do drugiego systemu plików. Sprawdzenie zawartości i niezmienności obrazu. Uszkodzony nagłówek WAV nie ukrył kolejnego obrazu PNG. | Bez prób na uszkodzonym sprzęcie. Brak gwarancji odzyskania. |
| Pomoc i nauka | Wyszukanie przez Enter, otwarcie właściwego tekstu źródłowego LT-401, wyzerowanie wyników. Runda trzech pytań, błędna odpowiedź, poprawa przez fiszki i odczyt po ponownym otwarciu bazy. | Wybrane materiały tekstowe. |
| Przeglądarka | Chromium 131, serwer lokalny, 360 × 800 i 1440 × 900. Wersja dla htdocs przeszła filtrowanie, wyszukiwanie, pobranie z obu przycisków ze sprawdzeniem SHA-256 i otwarcie strony pracowni. Osobny projekt kawiarni sprawdzono bez sieci przy szerokościach 360, 768 i 1366 px. | Bez zewnętrznego hostingu i fizycznego telefonu. |

### Przepływ danych między narzędziami

W próbie „Pracownia nad jeziorem” 12 arkuszy po 4,90 zł, 12 kompletów po 18,50 zł oraz 4 godziny po 125 zł dały **780,80 zł netto**. Zweryfikowano formuły i wartość zapisaną w arkuszu. Tytuł i kwota znalazły się również w dokumencie, prezentacji i PDF. Ceny z tabeli trafiają do HTML po zaznaczeniu osobnej opcji. Własny tekst autora trzeba sprawdzić przed publikacją. Program nie wycenia pozycji za użytkownika.

Projekt, pomoc, gwarancje oraz naukę uruchomiono w procesach Qt z blokadą tworzenia gniazd IPv4 i IPv6 przez seccomp. Kontrolne wywołania obu rodzin zostały zablokowane. W tych scenariuszach rejestr Pythona nie zgłosił prób połączenia. To nie dowodzi izolacji całego systemu, instalatora ani innych programów. Model korzysta z osobnego procesu i komunikacji lokalnej. Gmail wymaga zgody i sieci.

[Formularz](../site/project-form.webp) · [Przykładowa strona](../site/pracownia.html) · [Dokument](../site/docx.webp) · [Arkusz](../site/xlsx.webp) · [PDF](../site/pdf.webp) · [Prezentacja](../site/pptx.webp)

### Instalacja i model

- [Online](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49836982469/job/153563338686) przeszedł próbę jednego kliknięcia „Instaluj”, start po instalacji, weryfikację Qwen3 na CPU, utworzenie planu i pięciu plików bez cen na stronie oraz odinstalowanie z zachowaniem profilu.
- [Offline](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49836982469/job/153563338749) przeszedł instalację, próby funkcji lokalnych i odinstalowanie z zachowaniem profilu. Nie zawiera tekstowego Qwen3.
- [Full Offline](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49836982469/job/153563338696) wykorzystał pięć zweryfikowanych części. Obok instalatora nie było całego GGUF. Sprawdzono rzeczywiste generowanie, rozpoznawanie kontrolowanego nagrania, tłumaczenia PL/EN, dokumenty, multimedia, kopię i odtworzenie oraz zachowanie profilu przy deinstalacji. Maszyna CI miała połączenie podczas przygotowania danych. Nie przeprowadzono odizolowanej instalacji na czystym komputerze klienta.
- W każdym z wariantów przeszły również grupy 11, 27 i 5 testów weryfikacyjnych. Wyników z różnych systemów nie dodano do liczby lokalnych testów.
- Przed złożeniem zestawu USB pobrano artefakt 17018628703 i porównano jego sumę z GitHub Actions. Zweryfikowano oba instalatory oraz manifesty. Ponownie złożono dostarczone pięć części oryginalnym mechanizmem instalatora i sprawdzono SHA-256 podczas zapisu i po odczycie.

### Co pokazało pisanie książki

W starszej próbie z poleceniem o Jakubie model potraktował wybór edytora jako element fabuły i przerwał pierwszą scenę na limicie odpowiedzi. Obecny kod oddziela treść od miejsca otwarcia. Po wyczerpaniu limitu ponawia scenę raz z krótszymi akapitami. Nie zapisuje urwanej odpowiedzi. Anulowanie zatrzymuje generowanie.

Na zainstalowanym Qwen3 w kompilacji c1eb460 osobna próba z limitem jednego tokena potwierdziła poprawne ponowienie. W próbie opowieści o zegarmistrzu i zaginionym liście rozdziały miały 98, 109 i 136 słów. Po każdym otwarto bazę ponownie. DOCX zawierał treść rozdziałów, a PDF miał 5 stron i tekst. Łącznie uzyskano **343 słowa** przy celu 480. Pełnej powieści o Jakubie, spójności fabuły na dużej długości i jakości redakcyjnej nie potwierdzono.

### Sumy dostarczonych składników

| Składnik | Bajty | SHA-256 |
| --- | ---: | --- |
| Online | 22 450 732 | `15fa3ba9013cd4a58e1a459196acb018ca078171f00655437e14d3fb1b712dbc` |
| Offline oraz EXE wariantu Full Offline | 498 645 576 | `ff315b87dc2d7aae218c687ef2043fbad3c52409ef47aea9f2c9b10f50d16a19` |
| Qwen3 po złożeniu | 2 497 281 120 | `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597` |

Wariant Full stosuje ten sam kod instalatora pod nazwą wymagającą modelu. Pliki .001–.005 muszą być obok niego. Sumy wszystkich części i manifestów są w SHA256SUMS.txt w zestawie USB. Weryfikacja sum nie zastępuje podpisu wydawcy.

### Wydajność

Mediany trzech naprzemiennych uruchomień scripts/review/performance.py na tej samej maszynie Linux x64, Intel Xeon Platinum 8370C, 9 widocznych CPU, ok. 9,7 GiB RAM. Każdy pomiar uruchamiał nowy proces i tymczasowy profil. Bez czyszczenia systemowej pamięci podręcznej. Wyniki dotyczą Qt w trybie offscreen, nie określają wymagań sprzętowych dla Windows.

| Próba | c9f2f3c | c1eb460 |
| --- | ---: | ---: |
| Do pierwszego obrazu | 2,460 s | 2,424 s |
| Szczyt RSS do pierwszego obrazu | 168,8 MiB | 168,5 MiB |
| 50 cykli katalogu, filtra OCR i powrotu | 4,224 s | 4,186 s |
| 10 000 formuł, suma 100 010 000 | 1,312 s | 1,393 s |

Próba formuł ma wyższą medianę o 0,081 s. Przy tak małej próbie i rozrzucie nie można uznać różnicy za trwałą. Nie powtórzono pełnego zestawu pomiarów sprzętowych, wydruku i OCR na Windows.

## Priorytety przed wydaniem stabilnym

1. Zweryfikować pełny skład pakietów, warunki redystrybucji i podpis wydawcy. Nie potwierdzono zatwierdzenia SignPath. Podpisane pliki wymagają ponownego przejścia testów.
2. Przeprowadzić instalacje i aktualizacje na czystych Windows 10 oraz 11 x64. W obu wariantach offline odłączyć sieć, sprawdzić brak lokalnych składników przed startem i zachowanie danych po deinstalacji.
3. Zamknąć braki wyszczególnione w macierzy, w tym testy poczty z autoryzowanym kontem, urządzeń, przypomnień i wysokiego DPI. Dokończyć ocenę ciemnego motywu oraz starszych okien.
4. Sprawdzić długą książkę po przerwaniu procesu i braku miejsca na dysku. Zmierzyć spójność rozdziałów, długość i czas na komputerze klienta. Dodać czytelny przegląd postaci i wątków, jeśli próba wykaże potrzebę.
5. Przed kolejnym eksportem zestawu warto pokazać różnice cen i ostrzec o ręcznych zmianach w poprzednich plikach. Zachować zapis do nowego folderu.
6. Po przejściu odbioru zaktualizować stronę i wydanie. Pobrać opublikowane pliki z zewnętrznego komputera i porównać sumy z przetestowanym zestawem. Do tego czasu archiwum CI pozostaje tymczasowe.
