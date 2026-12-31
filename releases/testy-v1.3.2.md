# Wallfice 1.3.2 • wyniki audytu z 31 grudnia 2026 r.

[Pobieranie i instalacja](https://jakubkownacki.github.io/Wallfice-Desktop/) · [Lista zmian](notes-v1.3.2.md) · [Zakres prób dla 119 narzędzi](zakres-v1.3.2.csv) · [Testy aplikacji w Windows](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/52920977655) · [Kontrola kodu i zależności](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/52920977670)

## Co faktycznie sprawdziliśmy

Punktem odniesienia był [kod wydania 1.3.1](https://github.com/JakubKownacki/Wallfice-Desktop/tree/v1.3.1). Porównaliśmy 804 śledzone pliki z paczką źródłową i kopią roboczą. Gałąź główna miała pięć własnych commitów, tag osiem. [Scalenie](https://github.com/JakubKownacki/Wallfice-Desktop/commit/02522cc96f0275dc5efb9e61ccaa134ab2af0437) zachowuje obie historie, nowszy serwis i kod aplikacji z wydania. Kopia poprzedniej gałęzi to `backup/main-before-1.3.2-a8eb181`. Poprawiono numer w pyproject.toml, metadanych Windows, instalatorze i pomocy. Stara nazwa katalogu instalacji pozostaje dla zgodności z aktualizacjami.

- **Regresja lokalna.** W 85 modułach przeszło 1079 testów oraz 195 prób podrzędnych. W logach pozostały ostrzeżenia, m.in. bibliotek i środowiska graficznego. Testy korzystały z Qt bez fizycznego wyświetlacza.
- **Przejście po narzędziach bez sieci.** Uruchomiono wszystkie 119 wpisów katalogu. Zarejestrowano 84 widoki. W 35 przypadkach próbę otwarcia zakończono w oknie wyboru pliku. Dla 116 pozycji znaleziono też powiązane testy. Arkusz CSV wskazuje, co konkretnie obejmowały. Nagrywanie z mikrofonu, aktualizowanie i zestaw z opcjonalnym modelem wymagają prób w środowisku użytkownika. Osobno sprawdzono 10 pozycji pracowni w skrypcie [check_atelier.py](../scripts/windows/check_atelier.py).
- **Obsługa.** Ctrl+K uwzględnia m.in. literówki, określenia potoczne i zaprzeczenia. Testy intencji obejmują 14 poleceń. Przy dłuższych operacjach sprawdzano obsługę przerwania i błędów w wybranych ścieżkach. Nie każdy zewnętrzny proces da się przerwać w dowolnej chwili.
- **Odzyskiwanie.** Wybór zdarzenia, miejsca, typu i fragmentu nazwy poprzedza ustawienia techniczne. Próba na kopii Kosza potwierdziła filtrowanie, blokadę zapisu na nośnik źródłowy i zachowanie wszystkich sześciu plików wejściowych. Dwie odzyskane kopie na osobnym systemie plików miały zgodne SHA-256. To była symulacja z drugim punktem montowania. Brakuje próby na dwóch fizycznych dyskach USB oraz na uszkodzonym sprzęcie. Przerwij używanie źródła, zapisuj na osobnym nośniku. Nadpisanych danych można już nie odzyskać.
- **Sesje i pliki.** Sprawdzono zamknięcie i ponowne otwarcie profilu, odtworzenie danych między trzema sesjami oraz zachowanie wcześniejszej wersji przy błędach zapisu. Wybrany plik źródłowy po retuszu pozostał bez zmian.

## Praca pomiędzy narzędziami

| Próba | Potwierdzony wynik i ograniczenie |
|---|---|
| Dokument → slajdy → PDF | Zapis wyniku w historii i ponowne otwarcie profilu. |
| Napisy → fiszki → lektor | Z pliku SRT powstały trzy fiszki. Zweryfikowano przekazanie pytań i odpowiedzi do lektora z podstawionym odbiornikiem w teście. Samo tworzenie dźwięku sprawdzono oddzielnie. |
| Zdjęcie → retusz → Studio WWW | Wycofanie i ponowienie retuszu, porównanie obrazów, przekazanie wybranego zdjęcia do strony. |
| Produkt → reklama → głos → film | Powstał MP4 z głosem, widoczny w ostatnich plikach tego samego projektu. |
| Wycena → zlecenie → kalendarz → rozliczenie | Zaktualizowano termin i utworzono szkic EML z jednym załącznikiem. Bez wysłania wiadomości. |
| Nagranie → napisy → tłumaczenie → głos | Sprawdzono rozpoznawanie, czasy, tłumaczenie, cofanie, nakładkę, czyszczenie i eksport. Próby etapowe na krótkich nagraniach. |

Opisane próby nie potwierdzają przejścia przez wszystkie kombinacje. Szczególnie długi ciąg od skanu przez OCR, tłumaczenie, podpis i druk wymaga jeszcze próby łącznej na sprzęcie.

## Dokumenty, druk i zdjęcia

[Próba zapisów i ponownych odczytów](../scripts/qa11/roundtrip.py) zakończyła się wynikiem **120/120**. Po 30 razy sprawdzano DOCX, XLSX, PPTX i PDF, w tym strukturę, wybrane treści i kopie sprzed zapisu. To powtórzenia kontrolowane, a nie 120 różnych projektów klientów.

W dodatkowej próbie tłumaczenia angielskiego na polski przed i po operacji otwarto dokumenty w LibreOfficeDev 26.8 w Linuksie i utworzono PDF. Liczba stron pozostała taka sama dla tekstu z różnymi krojami (1), prezentacji z polami (9), pisma z tabelą, nagłówkami i zdjęciem (8) oraz arkusza z 50 formułami, wykresem, scaleniami i zdjęciem (7). Trzy pliki bez tekstu nadającego się do tłumaczenia zostały odrzucone. Po dopisaniu tytułów do ich kopii zachowano 1, 1 i 8 stron oraz zawartość 93 części wykresów i multimediów w prezentacji. Materiały kontrolne obejmowały zewnętrzne próbki [python-docx](https://github.com/python-openxml/python-docx) i [python-pptx](https://github.com/scanny/python-pptx). Liczba stron i zachowane obiekty nie dowodzą identyczności wszystkich wierszy tekstu. Nie wykonano testów w Microsoft Office.

- Tłumaczony PDF ma obraz strony i warstwę tekstu do zaznaczania i wyszukiwania. Kolumny i kolejność kopiowania trzeba sprawdzać. Zbadano obsługę formularzy i ochronę dokumentów podpisanych. Podpis odręczny lub wczytany ze zdjęcia to wyłącznie grafika. Sprawdzono przezroczystość, zapis lokalny i umieszczenie w edytorze dokumentów i w PDF.
- Kontrola układu objęła wiele zdjęć na arkuszu, plakat i broszurę. Brak prób z fizyczną drukarką, jej marginesami i automatycznym drukiem dwustronnym.
- Usuwanie obiektu korzysta teraz z fragmentów pobliskiej faktury i uwzględnia przezroczystość. Na wzorze kontrolnym błąd bezwzględny RGB zmalał z 58,38 do 0 na skali 0–255. Taki wynik dotyczy powtarzalnego tła. Nie przewiduje jakości naprawy twarzy, włosów ani przecinających się linii. Korekta i wyostrzanie zdjęć pozostają filtrami. Nie dodano modelu rekonstrukcji.

## Obraz i dźwięk

Wysokość ścieżki wzrosła z 22 do 26 pikseli. Ctrl i kółko myszy zmieniają powiększenie przy wskaźniku. Alt podczas przeciągania wyłącza przyciąganie. Strzałki przesuwają zaznaczenie o 0,1 s, a z Shiftem o sekundę. Podgląd wykorzystuje ostatnią klatkę i buforuje napisy. Testy układu edytora filmu dla 1366 × 768 oraz 1920 × 1080 przy skali Qt 100%, 125% i 150% wykazały widoczny eksport MP4 i brak przewijania w poziomie. Na mniejszym ekranie przy 125% i 150% dolna część panelu wymaga przewijania o 87 i 189 pikseli. To symulacja Qt, bez testu rzeczywistej zmiany DPI pulpitu Windows.

- [Przykładowy wynik z edytora](https://jakubkownacki.github.io/Wallfice-Desktop/film/#nad-jeziorem) ma 12 s, 1280 × 720, 25 kl./s, H.264 i AAC. Klatka w 3,92 s różniła się od podglądu średnio o 1,89 na 255 na kanał. Sprawdzono też film z napisami, grafiką, lektorem i oczyszczaniem dźwięku oraz wariant bez napisów. Długości ścieżek w pierwszym z tych krótkich eksportów wyniosły po 6,583 s. Taka próba nie dowodzi zgodności każdego efektu ani płynności długiego filmu w 4K.
- Do czyszczenia użyto także [autentycznej próbki mowy z testów Whisper](https://github.com/openai/whisper/blob/main/tests/jfk.flac). Przetwarzanie trwało 0,369 s. Zachowano wszystkie 176 000 próbek (11 s). Udział próbek o amplitudzie bezwzględnej od 0,999 spadł z 0,0534% do zera. Rozpoznawanie zwróciło te same słowa z różnicą w interpunkcji. Zmiana poziomu sygnału nie przesądza o odczuwalnej poprawie jakości. Brakuje odsłuchów wielu polskich nagrań w hałasie.
- Lektor rozwija polskie skróty i kwoty. Zmodyfikowano ograniczanie szczytów głośności. Podstawowy głos wciąż brzmi syntetycznie. Dodatkowe głosy oraz generowanie swobodne z Qwen nie brały udziału w tej serii testów. W prostych zadaniach program wybiera treści na podstawie materiału źródłowego bez uruchamiania dużego modelu. Nie trenowano nowego modelu.

## Pomiary przed zmianami i po nich

Mediany trzech osobnych uruchomień w tym samym współdzielonym środowisku Linux z Qt. Do czasu pierwszego obrazu wliczono importy. [Drugi scenariusz](../scripts/review/performance.py) od początku ładuje też biblioteki arkusza. Próby wykonano przed końcową korektą uchwytów Windows i skalowania porównania zdjęć. Wielkości paczek dotyczą faktycznych plików wydania. MB oznacza milion bajtów.

| Mierzona czynność | 1.3.1 | 1.3.2 |
|---|---:|---:|
| Otwarcie pulpitu | 3,043 s | 2,925 s |
| Szczyt RAM przy otwarciu pulpitu | 156,1 MiB | 131,1 MiB |
| Pierwszy obraz z importem bibliotek arkusza | 5,298 s | 3,034 s |
| Szczyt RAM w drugim scenariuszu przy pierwszym obrazie | 177,7 MiB | 152,6 MiB |
| 50 cykli zmiany widoku i wyszukiwania OCR | 9,721 s | 6,454 s |
| 10 000 formuł, ten sam wynik | 2,346 s | 1,412 s |
| 120 pozycji w filmie 1080p, podgląd 720p | 1,672 s | 1,693 s |
| 200 powrotów do tej samej klatki | 1,415 s | poniżej 0,001 s |
| Instalator | 508,40 MB | 453,22 MB |
| Wersja przenośna | 510,63 MB | 509,80 MB |

Najwyraźniejszą różnicę w filmie widać przy wielokrotnym odświeżaniu zatrzymanej klatki. Odczyt kolejnych klatek był nieznacznie wolniejszy. Spadek rozmiaru EXE wynika głównie z kompresji LZMA. Nie zmierzono porównawczo czasu instalacji na dwóch identycznych komputerach Windows.

## Bezpieczeństwo i licencje

Przy odczycie archiwów dokumentów sprawdzane są m.in. składowe i limity rozmiaru. Przygotowanie wydania obejmuje sprawdzenie plików, manifestu oraz zgodności sum. Weryfikacja skrótu pobranego z tego samego serwisu nie potwierdza tożsamości wydawcy.

- Instalator i program nie mają podpisu Authenticode. Podpisanie wymaga dostępu do zweryfikowanego podmiotu i usługi podpisującej lub certyfikatu. Nie wyłączaj zabezpieczeń Windows.
- Skontrolowano 28 wersji pakietów Pythona i 117 plików Pillow. W pełnym Pillow 13.0.0 pozostaje [ostrzeżenie dla ImageMath](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). Moduły ImageMath i _imagingmath są pomijane w dystrybucji Windows. Ocena instalacji deweloperskiej z pełnym pakietem jest inna.
- Qt 6.12.1 podlega [ostrzeżeniu o ładowaniu czcionek](https://www.qt.io/blog/security-advisory-cve-2026-124650-qt). Aplikacja sprawdza sumy obu dołączonych czcionek DM Sans przed ich rejestracją. To ograniczenie ryzyka. Pełna poprawka wymaga przejścia na poprawione Qt, np. 6.12.2, i ponownej weryfikacji paczki.
- Nie dodano zależności wykonawczych. [Wykaz składników](../docs/Zaleznosci.md) i [informacje o licencjach](../THIRD-PARTY-NOTICES.md) obejmują różne warunki dla bibliotek i modeli. Oddzielnej kontroli wymagają odpowiadające źródła natywnych kodeków, obowiązki dystrybucji, pochodzenie części grafik oraz warunki każdego dodatkowego głosu. To audyt techniczny, bez opinii prawnej.

## Wnioski z porównania sposobu pracy

Porównaliśmy konkretne zadania z opisem funkcji w dokumentacji producentów. Nie mierzono szybkości konkurencyjnych produktów.

| Punkt odniesienia | Wniosek dla użytkownika Wallfice |
|---|---|
| [Microsoft 365 i historia w OneDrive](https://support.microsoft.com/pl-pl/onedrive/restore-a-previous-version-of-a-file-stored-in-onedrive) | Historia projektu i kopie sprzed zapisu pomagają wrócić do wcześniejszej pracy. Lokalny profil nie chroni przed utratą całego komputera. |
| [LibreOffice i dokumenty Office](https://help.libreoffice.org/latest/en-US/text/shared/guide/ms_user.html) | Niezależne ponowne otwarcie ujawnia problemy z układem. Przed wysłaniem złożonego dokumentu sprawdź wydruk i zachowaj oryginał. |
| [PDF24 i podpisy](https://tools.pdf24.org/en/sign-pdf) | Najkrótsza ścieżka to rysunek lub zdjęcie, podgląd, wstawienie i zapis. Trzeba odróżniać wygląd podpisu od weryfikacji podpisu elektronicznego. |
| [Canva i usuwanie obiektów](https://www.canva.com/help/magic-eraser/) | Pędzel, cofanie i widok przed i po ułatwiają ocenę wyniku. Na złożonym tle lokalny retusz może pozostawić powtórzenia. |
| [Clipchamp i napisy](https://support.microsoft.com/en-us/clipchamp/how-to-use-autocaptions-in-clipchamp) | Tekst trzeba móc poprawić i ustawić w czasie bez wychodzenia z filmu. Sprawdzono skróty, edycję i krótki eksport. |
| [Audacity i szum](https://manual.audacityteam.org/man/noise_reduction.html) | Przy redukcji szumu warto sprawdzać też zachowanie słów i długość nagrania. Potrzebne dalsze testy na silnych zakłóceniach. |
| [Recuva i odzyskiwanie](https://support.ccleaner.com/articles/en_US/Master_Article/recovering-your-files) | Na początku liczy się miejsce utraty i typ pliku. Zapis na innym nośniku ma pierwszeństwo przed wygodą. |
| [Anki i nauka](https://docs.ankiweb.net/manual/studying) | Krótkie pytania przygotowane z materiału można poprawić i odsłuchać. Nie badano skuteczności nauki w długim okresie. |

## Witryna

[Pełny zrzut dla komputera](pulpit-132.webp) · [Pełny zrzut dla telefonu](telefon-132.webp)

Zachowano adres serwisu i istniejące potwierdzenie Google. Uzupełniono instrukcje, nowe zrzuty, podgląd retuszu oraz film z napisami. Na 17 stronach sprawdzono statycznie 337 odwołań. W Chromium sprawdzono m.in. 320, 390, 768, 1024, 1366 i 1920 pikseli szerokości, 44 widoki galerii, menu, filtrowanie 129 pozycji, obsługę klawiaturą, kopiowanie linku oraz odrzucenie błędnego pliku. Film uruchomił się przy szerokości 390 i 1366 px. W 22 kontrolach axe-core (11 stron w dwóch szerokościach) nie zgłoszono naruszeń w badanym zakresie. Nie zastępuje to pełnego audytu WCAG, testu czytnika ekranu ani prób w Safari i Firefox.

| Lighthouse 13.9.1, lokalny serwer HTTP i Chromium | Wydajność | Dostępność | Dobre praktyki | SEO | LCP | CLS |
|---|---:|---:|---:|---:|---:|---:|
| Komputer | 100 | 100 | 100 | 100 | 0,5 s | 0 |
| Symulacja telefonu | 88 | 100 | 100 | 100 | 2,6 s | 0 |

Pierwszy pomiar roboczej strony 1.3.2 na telefonie pobrał 715 KiB i osiągnął 64 punkty wydajności. Po zmianie rozmiarów obrazów i późniejszym ładowaniu podglądu filmu było to 390 KiB i 88 punktów. Porównanie dotyczy dwóch przebiegów prac nad stroną 1.3.2. Wynik mobilny pozostaje poniżej celu 95. Rzeczywista sieć i urządzenie mogą dać inne wyniki.

## Instalacja i publikacja

Na publicznej gałęzi testowej sprawdzono [dokładnie tę wersję kodu](https://github.com/JakubKownacki/Wallfice-Desktop/commit/bf1a0593e20e89f0d9492b829d471ab68534f802). Po wykryciu błędu dostępu do Kosza na Windows x64 poprawiono przekazywanie uchwytów do funkcji systemowych i powtórzono próby. Zadania kontroli repozytorium i przygotowania paczek zakończyły się powodzeniem.

Na **Windows Server 2022 x64** sprawdzono rozpakowaną wersję portable z dołączonym środowiskiem, instalację EXE, działanie edytorów, generowanie napisów i MP4, faktyczne otwarcie i zamknięcie okna Wallfice, ponowną instalację tej samej wersji i ciche odinstalowanie z zachowaniem sumy bazy użytkownika. Osobno sprawdzono czyszczenie profilu. Ponowna instalacja nie pokrywa każdej ścieżki migracji z poprzednich wydań. **Nie wykonano oddzielnych testów na Windows 10 ani Windows 11.**

[Proces publikacji i kontrola pobrań](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/52922514899) wymaga poprawnych wyników obu kontroli dla tego samego kodu. [Tag i pliki 1.3.2](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v1.3.2) odpowiadają wersji testowanej. Gałąź główna zawiera również aktualizację serwisu i ten raport.

Ponownie pobrano bez logowania pliki z GitHub Releases. Potwierdzono sumy SHA-256 z [manifestu wydania](v1.3.2.sha256), rozmiary i CRC obu ZIP-ów. W paczce portable porównano 2842 pliki z przygotowanym środowiskiem. Osobno skompilowany program uruchamiający był testowany w Windows. W archiwum źródeł z 1014 plikami wszystkie 835 plików śledzonych w testowanej wersji zgadzało się z Git. Weryfikator witryny zaakceptował wszystkie trzy pobrane pliki. [Wdrożenie witryny](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/52922874045) zachowało dotychczasowy adres.

### Dalsze utrzymanie

Po scaleniu gałęzi na main uruchomił się także dawny proces tworzący pakiet 3.0.0. Nie jest to instalator udostępniony na stronie. [Budowanie bieżącej aplikacji](../.github/workflows/test-13.yml) odtwarza obecny pakiet z przypiętych plików i porównuje zawartość przed próbą instalacji. Przy zmianach w aplikacji trzeba ponownie sprawdzić manifest w [assemble.py](../scripts/review13/assemble.py). [Niezależna kontrola publicznych plików](../.github/workflows/test-windows.yml) pobiera EXE i ZIP-y, porównuje je z manifestem przechowywanym w repozytorium i dopiero potem uruchamia je w Windows. Stare skrypty dla zestawów 3.0.0 i USB mają charakter historyczny.
