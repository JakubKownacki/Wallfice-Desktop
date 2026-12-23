# Wallfice · ocena zestawu na pendrive

> **Archiwum.** Ten materiał opisuje wcześniejsze prace. [Aktualne wydanie 3.0.0 RC2](RELEASE.md) · [Instrukcja](Instrukcja.md) · [Galeria](Galeria.md)

17 grudnia 2026 · Windows 10 i 11 x64 · ocena przed wydaniem

**Instalator pozostaje w testach.** Powstał rzeczywisty, niepodpisany instalator. Weryfikacja obejmuje zawartość gotowego pliku EXE, lokalną pracę modułów i wyniki zapisane na dysku. W tym środowisku nie ma czystego Windows. Nie potwierdzono poprawnej instalacji, naprawy, migracji z poprzedniego wydania, odinstalowania ani stabilności sterowników na Windows.

## Jak rozpoznać komplet

| Pozycja | Wartość |
| --- | --- |
| Nazwa w aplikacji | Wallfice |
| Baza prac | Gałąź work/wallfice-3-review z GitHuba, cf15dbd, oraz trzy późniejsze zmiany z archiwum. Po ich odtworzeniu całe drzewo plików było zgodne z przekazanymi źródłami. |
| Kod aplikacji | W lokalnej historii kod do budowy ma identyfikator baae937. Kolejne zmiany dotyczą narzędzi do weryfikacji, witryny i dokumentacji. |
| Instalator | Wallfice-Instaluj.exe, 498 561 329 bajtów |
| SHA-256 instalatora | 425716a116833eb9c01e7d26f3b2605a9c36c434acace619dd6af37a100fd38c |
| Zestaw | 4 535 550 000 bajtów. Wspólny folder z instalatorem, pięcioma częściami Qwen i czterema częściami Mowa. |
| Model językowy | Qwen3 4B Instruct 2507 Q4_K_M. Po złożeniu 2 497 281 120 bajtów, SHA-256 3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597 |
| Sprzęt do prób | 5 GB miejsca na nośniku i co najmniej 7 GB dla programu na komputerze plus miejsce na dokumenty, eksport i kopie. Przy dłuższych pracach zalecamy rozpoczęcie prób od 16 GB RAM. Nie wyznaczono minimalnej konfiguracji. |
| Źródła i modele | W Git są źródła, historia, przykłady, dokumentacja, testy i narzędzia budowania. Modele i środowisko Windows są oddzielnie. Umieszczenie strony na serwerze wymaga dodania do niej 10 plików zestawu. |

Do nowego instalatora pasuje dziewięć sprawdzonych części modeli z 16 grudnia. Nie należy podstawiać wcześniejszego instalatora. Narzędzie Sprawdz-pendrive.html działa po otwarciu z dysku. Wybiera się dziesięć plików razem. Kontrola nazwy, długości i sumy nie potwierdza wydawcy ani wspólnego folderu.

## Co zmieniono

- Pulpit, wybór projektu, zasoby startowe, skróty, instalator i strona używają tego samego znaku W. W oknie projektów działa filtr bez polskich znaków. Pustego wyniku nie można otworzyć. Katalog ma osobną podpowiedź dla każdej z 119 pozycji. Dotychczasowe narzędzia pozostały. Niektóre zaawansowane widoki nadal mają własne paski i układ.
- Poprawiono dopasowanie okien Czytelnia, Studio WWW, edytor zdjęć i pracownia książek. Na początku ich zrzuty miały od 778 do 810 pikseli wysokości przy profilu 1366 × 768. W powtórzeniu żaden z zarejestrowanych widoków nie przekroczył wysokości tego profilu. Obejmuje to obszar Qt, bez obramowania systemowego.
- Fala ma okładkę albumu, sterowanie pozycją, filtrowanie listy, ulubione i zapis M3U8. Nadal można wybrać starszy wygląd odtwarzacza. Plik M3U8 odwołuje się do lokalnych ścieżek. Nagrania przenosi się osobno.
- Ratunek odczytuje dawne foldery na podstawie zachowanych metadanych. Może skopiować dostępne pary z Kosza oraz odbudować katalog archiwum ZIP i opartych na nim dokumentów w ograniczonym zakresie. Nie obiecuje odtworzenia danych utraconych po nadpisaniu lub TRIM.
- Studio WWW ma pięć dodatkowych struktur stron i kalkulator cen w groszach. Układ można wybrać samemu. Gotowe przykłady są na stronie produktu. Nadal są to szablony. Nie dają swobody automatycznego stworzenia dowolnej aplikacji.
- Pracownia książek wysyła krótsze dane do silnika, prosi o kolejne akapity w jednej odpowiedzi i sprawdza wybrane powtórzenia oraz brak istotnych elementów pomysłu. Po zapisie oblicza tempo i czas pozostałych rozdziałów. Dodano ustawienia obciążenia CPU. Jakość polskiego tekstu wymaga redakcji.
- Instalator sprawdza obecność dziewięciu części przed rozpoczęciem właściwej instalacji. Weryfikator danych sprawdza kompletność i sumy. Wygenerowano nowe zasoby ikony programu i skrótów. Osobna strona do kontroli zawartości pendrive’a działa bez sieci.

## Zakres weryfikacji

Macierz Przeglad.csv zawiera 119 narzędzi i 38 szerszych wymagań. Spośród 157 wierszy 43 mają status DZIAŁA I PRZETESTOWANA w podanym zakresie, 2 NAPRAWIONA I PRZETESTOWANA, 109 CZĘŚCIOWO DZIAŁA, 2 NIE DZIAŁA oraz 1 NIEZWERYFIKOWANA. Część pozycji opisuje ten sam proces z perspektywy kilku narzędzi. Nie przeliczamy liczby wierszy na procent gotowości aplikacji.

Pierwsza próba ujawniła cztery zbyt wysokie widoki. Po zmianach sprawdzono tryb nocny, poprawiono ustawianie motywu oraz wysokości kart. Z plików wypakowanych z docelowego EXE ponownie otwarto każdą pozycję w trzech wariantach. W jasnym użyto filtra nazwy. W nocnym i kontrastowym otwierano bez filtra. Razem zarejestrowano 357 przejść. W każdym wariancie 84 zakończyły się widokiem lub komunikatem, 35 wyborem pliku albo folderu.

Dla tych 35 pozycji przeprowadzono dodatkową próbę z lokalnymi danymi. W 20 przypadkach sprawdzono wynik w pliku, tekście lub bazie. Dla pozostałych 15 zapisano widok, prośbę o zgodę lub podgląd. Trzy przejścia po katalogu nie oznaczają trzech ręcznych ocen każdej funkcji edytorów ani pełnego sprawdzenia każdej operacji. Osobne testy automatyczne obejmują część dalszych działań. Archiwum zawiera wyniki pierwszych i poprawionych prób.

## Szesnaście scenariuszy odbioru

Nazwy w ostatniej kolumnie wskazują ścieżki w archiwum dowodów. Testy po rozpakowaniu wykorzystują kod z instalatora i linuksowe odpowiedniki bibliotek. Programów PE i bibliotek DLL nie uruchamiano.

| Nr | Próba | Wynik i ograniczenie | Dowód |
| --- | --- | --- | --- |
| 1 | Instalacja offline | Częściowa. Zbudowano EXE, dwukrotnie sprawdzono zawartość. Zgodne 3257 sum aplikacji, w tym 2679 plików zależności oraz 272 źródła Pythona identyczne z repozytorium. Skrypt z instalatora odrzucił zmianę pliku i brak modeli. Sprawdził cztery pakiety mowy i złożył Qwen. Brak testu instalacji na Windows. | build.log, payload-checked.log, assembly.log, portable.log |
| 2 | Napisy | Polski MP4 o długości 6,58 s, rozpoznanie mowy, 2 fragmenty PL, EN i ES. 29 plików, w tym SRT, VTT, TXT, ASS, SSA, trzy MP4 po 158 klatek i MKV z trzema ścieżkami napisów. Sprawdzono czasy, dekodowanie i wznowienie korekty. Bez testu długiego filmu i oceny tłumaczeń przez native speakerów. | media-usb.log, media-usb, gallery/subs.png |
| 3 | Lektor | Angielski WAV i MP4 zawierają zmienny sygnał audio, różnica czasu nagrania poniżej 0,25 s. Brak oceny odsłuchowej i pełnej separacji głosu od tła. | media-usb.log, media-usb |
| 4 | Książka | Częściowa próba z przygotowanym planem trzech krótkich rozdziałów. Szczegóły poniżej. Nie potwierdzono pełnej powieści. | writer.log, writer2.log, writer3.log, writer-usb.log, ai-series.log, roundtrip.log, chapters |
| 5 | Firma | Dąb i Len. Utworzono 11 składników i porównano każdy z kopią w ZIP. Otwarto DOCX, XLSX, PPTX i PDF. Danymi były podany plan i wycena. | company.log, Projekt Dąb i Len, gallery.log |
| 6 | Kosztorys | Zmiana liczby stołów z dwóch na trzy przeliczyła sumę z 4891,00 na 6241,50 zł. Sprawdzono ponownie otwarty arkusz i wykrycie rozbieżności. W osobnej próbie agent wybrał kosztorys i wynik wyniósł 1645 zł. | company.log, model-usb.log, estimate |
| 7 | Odzyskiwanie | Wymuszone zakończenie procesu po autozapisie, ponowne otwarcie szkicu i kontrola SQLite. Osobno otwarto odbudowane DOCX, XLSX, PPTX i ZIP z utraconym katalogiem. W symulowanym Koszu wybrano 2 z 6 plików według dawnego folderu, porównano kopie i zachowano oryginały. Brak próby fizycznie uszkodzonego dysku. | crash.log, recovery.log, suite/test_wallfice_review.xml |
| 8 | Faktura i reguły | Rozpoznano z obrazu kwotę 250,00 PLN, datę i numer. Przetestowano reguły i dodawanie folderu osobno. Nie potwierdzono całego automatycznego procesu zmiany nazwy, wpisu do arkusza i kalendarza. | suite/test_automation13.xml, suite/test_ocr.xml, file-cases.log |
| 9 | Nagranie | Przetworzono krótką próbkę na notatki, ćwiczenia i slajdy. Transkrypcja zawiera czasy. Nie potwierdzono wiarygodnej listy ustaleń z wieloosobowego spotkania. | media-usb, media-usb.log |
| 10 | Wyszukiwanie | Test kwot, oddzielenia dwóch projektów i powiązania z tekstem źródłowym. Odróżniono 2500 od 2501. Brakuje niezależnego pomiaru trafności wyszukiwania semantycznego dla dużego zbioru. | suite/test_connected.xml, suite/test_memory13.xml |
| 11 | Strony | Pięć nowych układów w Chromium przy 360 i 1440 px, łącza, menu i kalkulator. Osobno wielostronicowa witryna. W portfolio naprawiono zerową szerokość opisu. Strona produktu wczytała katalog 119 pozycji i 10 plików zestawu przez lokalny serwer. Porównano rozmiary i sumy rzeczywiście pobranych plików. | sites-usb.log, site-check.log, sites-usb, hosting.log |
| 12 | Bezpieczeństwo | Odrzucenie złych ścieżek, błędnego CRC, pomyłki hasła, podmiany pliku oraz niedozwolonych działań modelu. Pozostałe granice opisano poniżej. | suite/test_wallfice_review.xml, suite/test_connected.xml, suite/test_candidate_integrity.xml, repo.log |
| 13 | Przeniesienie | ZIP odtworzono w innym folderze i sprawdzono treść. Z interfejsu wykonano i odtworzono kopię do oddzielnego profilu. Nie używano drugiego komputera. | company.log, file-cases.log |
| 14 | Interfejs | Pulpit i katalog zmierzono przy 1366 × 768, 1920 × 1080, 2560 × 1440 i 3840 × 2160 w skalach 100, 125, 150 i 200%. W 16 próbach bez przyciętych kart według pomiarów Qt. Bez natywnego skalowania Windows. | layouts, layout-*.log, final, verified, wejscia |
| 15 | Wydajność | Pomiary na jednym współdzielonym komputerze, bez dwóch klas sprzętu i bez GPU. Czasy zależą od obciążenia. | bench.json, ai-series.log, media.log, media-usb.log |
| 16 | Regresja | 51 modułów, 597 testów oraz 69 podtestów zaliczonych, bez pominięć. Dodatkowo ponowiono 52 testy na kodzie wypakowanym z EXE. Są częścią głównego zestawu. Ostrzeżenie o wycofywanym interfejsie wtyczki anyio pozostaje w logach. | suite.log, suite, payload-suite.log, matrix.log |

## Pomiary i nieudane próby

Linux x86-64, Python 3.12.16, Qt w trybie offscreen, Chromium 131.0.6778.0, procesor raportowany jako Intel Xeon Platinum 8370C. Czas utworzenia testowego okna z profilem i bibliotekami wyniósł 4,26–10,27 s. Uruchomienie głównego modułu zakończono zewnętrznym limitem po 28 s. Kod 124 w start.log pochodzi z tego limitu. Utworzona baza przeszła kontrolę integralności. Nie jest to pomiar startu gotowej aplikacji na Windows.

Silnik llama.cpp b8075 pracował bez GPU. Przy dwóch powtórzeniach i generowaniu 48 tokenów średnie wyniosły 4,05 tokenu/s dla dwóch wątków, 4,73 dla czterech, 4,06 dla sześciu i 5,46 dla ośmiu. Nie da się na tej podstawie wyliczyć czasu pełnej książki na innym sprzęcie. Kod wylicza przewidywany czas dopiero z ukończonych etapów bieżącej sesji.

W pierwszej próbie pisania powstało 305 słów, w drugiej 427. Zwiększenie objętości nie poprawiło niezawodnie języka i logiki. W próbie obciążenia uruchomiłem poza normalną blokadą interfejsu dwa oddzielne procesy Qwen jednocześnie, podczas kontroli plików. Oba przerwały połączenie. Nie ustalono jednoznacznej przyczyny. Zwykła ścieżka w aplikacji blokuje drugi proces lokalnego AI w tym samym profilu. Przy powtórzeniu kolejno zadania kosztorysu i oferty zakończyły się w 50,28 s łącznie. Wartość szczytowa zgłoszona przez wait4 wyniosła 5 429 304 KiB. Nie jest to suma użycia pamięci wszystkich procesów. Zapis próby obciążeniowej i wyniki ponowienia zawierają model-stress.log, writer3.log i ai-series.log.

Ostateczna próba pisania trwała 1349,09 s (22 min 29 s). Szczytowa wartość podana przez wait4 wyniosła 5 406 380 KiB. Qwen otrzymał gotowy plan, założenia i zakończenie oraz cel 160 słów na rozdział. Powstało 560 słów w trzech rozdziałach liczących 170, 215 i 175 słów. Po każdym zapisano i odczytano bazę SQLite. Teksty dwóch zachowanych punktów kontrolnych zgadzają się z eksportem. Ponownie otwarto trzy pliki. Akapity rozdziałów w DOCX i EPUB są identyczne, spis EPUB prowadzi do wszystkich rozdziałów, a w dziewięciostronicowym PDF odnaleziono trzy nagłówki. Automatyczna kontrola treści nie zgłosiła ostrzeżeń. Przy lekturze widać niespójny opis rąk Jakuba i położenia zaginionego rękopisu oraz błędy językowe. Ten krótki szkic wymaga redakcji. Nie potwierdzono możliwości napisania dobrej pełnej książki w 40 minut.

Dla filmu czas rozpoznania z tłumaczeniami wyniósł w dwóch próbach 27,51 oraz 104,74 s, a pełny eksport 55,64 oraz 157,46 s. Środowisko było równolegle obciążone innymi zadaniami. Pierwszą próbę wykonano ze źródeł, drugą po wypakowaniu EXE. Próba 14 języków dotyczy dwóch krótkich kwestii i obecności wyniku. Nie poświadcza jakości gramatycznej, synchronizacji innych nagrań ani głosów Windows. Zakres formatów i języków podano w Instrukcja.md.

Pierwszy przebieg dodatkowych prób z plikami ujawnił błąd środowiska testowego. Po zmianie katalogu domowego proces OCR nie widział biblioteki tesserocr, a test wziął tekst poprzedniego dokumentu za wynik. Dodatkowo zakończono proces przed domknięciem indeksowania folderu. Poprawiłem ścieżki bibliotek, wyczyściłem pole przed próbą, wymagam konkretnych słów i kwoty z faktury oraz czekam na zakończenie indeksowania. W powtórzeniu wszystkie 35 ścieżek przeszło przypisane im kontrole. Oba logi są w archiwum.

## Bezpieczeństwo i prywatność

Przegląd dotyczył konkretnych zabezpieczeń. Nie zastępuje niezależnego audytu.

- Włączono tryb lokalny w izolowanych profilach. Polecenia modelu podlegają kontroli dozwolonych czynności. Materiały testowe nie zawierały kont użytkowników. Nie wysłano wiadomości, nie publikowano strony ani nowej wersji. Nie potwierdzono całego ruchu sieciowego na Windows.
- Zweryfikowano odmowę zapisu kopii z Kosza na tym samym systemie plików, zmianę źródła między odczytem i kopiowaniem, niebezpieczne ścieżki, niezgodną długość, odmowę dla dowiązania i niepoprawne archiwum. Przetestowano osobny docelowy system plików w pamięci, nie odrębny fizyczny dysk Windows.
- Próba odbudowy obsługuje dokumenty do 128 MB z kompletnymi rekordami lokalnymi. Obowiązuje limit liczby i wielkości części. Odtworzenie katalogu nie gwarantuje zachowania całego pierwotnego dokumentu. Raport odzyskiwania zawiera nazwy i ścieżki. Trzeba chronić go tak jak dokumenty.
- Zaszyfrowana kopia ma ograniczenie 64 MiB i nie usuwa jawnego źródła. Nie wdrożono pełnego sejfu z automatyczną blokadą wszystkich otwartych dokumentów. Synchronizacja Gmail wymaga zgody i internetu. Kopia projektu oraz paczka biznesowa mogą zawierać prywatne finanse.
- Weryfikator instalatora odrzucił uszkodzoną kopię programu. W osobnym teście sprawdzono 178 sum zasobów, w tym komplet 105 ikon. Przegląd nazewnictwa plików i wzorców sekretów w historii nie zastępuje ręcznej kontroli kodu. Przed publiczną dystrybucją wymagają oceny m.in. natywne biblioteki, import obcych plików, obsługa lokalnej sieci, uruchamianie kodu i aktualizacje.
- Skladniki.csv, pliki manifestów i THIRD-PARTY-NOTICES.md dokumentują pochodzenie składników. Sprawdzono 32 źródła, w tym 28 archiwów wheel, oraz spójność 2679 wpisów z instalatorem. Osobno sprawdzono 437 wpisów w czterech częściach mowy. Lista nie jest pełną analizą praw do redystrybucji. Pozostają do wyjaśnienia m.in. rozbieżność MIT i MPL w spylls, obowiązki dotyczące redystrybucji bibliotek Qt, kodeków, głosów, tłumaczeń i danych modeli. Nie wydano opinii prawnej ani potwierdzenia braku podatności.

## Co blokuje wydanie stabilne

1. Czyste Windows 10 i 11 x64 bez internetu, zwykłe konto, pierwszy start, stare profile, awaria instalacji, powtórna instalacja, deinstalacja i potwierdzenie zachowania danych.
2. Długi test z rzeczywistym mikrofonem, głośnikami, nośnikiem i dwoma urządzeniami. Pomiar ograniczeń RAM, w tym przy łączeniu pracy z filmem i modelem językowym.
3. Dopracowanie jakości długiej narracji oraz sprawdzenie pełnej książki. Kontrola redakcyjna treści, terminów i czytelności tłumaczeń.
4. Uzupełnienie brakujących procesów. Pełny rejestrator ekranu tworzący instrukcje i pełny projektant inteligentnych formularzy nie są wdrożone. Niepotwierdzone pozostaje sprzętowe sterowanie głosowe. Brakuje m.in. kompletnej kolejki zadań, synchronizacji połączonych wykresów, pełnej współpracy LAN oraz pełnego procesu obsługi faktur w tle.
5. Niezależny przegląd bezpieczeństwa i praw do dystrybucji, podpisanie wynikowych programów, powtórzenie prób po podpisaniu oraz akceptacja właściciela przed publikacją. Zmiana EXE wymaga nowych sum i ponownego zbudowania strony.

Instrukcja uruchomienia znajduje się w Instrukcja.md. Lista narzędzi jest w Narzedzia.csv. Techniczny sposób odtworzenia prób opisuje Odtwarzanie.md. Ocena.md i Macierz.csv zachowują poprzedni stan historyczny.
