# Wallfice 3.0.0 • raport z 15 grudnia 2026 r.

> **Archiwum.** Ten materiał opisuje wcześniejsze prace. [Aktualne wydanie 3.0.0 RC2](../RELEASE.md) · [Instrukcja](../Instrukcja.md) · [Galeria](../Galeria.md)

**Decyzja o wydaniu — wyłącznie testy na osobnym profilu.** Brak podpisu i prób na czystych klientach Windows 10 oraz 11. Gałąź robocza pozostawia main, publiczne wydanie 1.2.1 i GitHub Pages bez zmian.

[Pulpit jasny](../site/desk.webp) · [Pulpit ciemny](../site/night.webp) · [Wydajność](Wydajnosc.md) · [Katalog](KATALOG.md) · [Macierz 119 narzędzi](macierz.csv) · [Wyniki testów](testy.csv) · [Przeniesienie na USB](../USB.md)

## Instalacja z jednego ekranu • 8febd3f

[Kod](https://github.com/JakubKownacki/Wallfice-Desktop/commit/8febd3ffbd8acb8dd3b6810edab8e848a19a4f1f) · [Próby instalacji na Windows Server 2022](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49657766838) · [Testy](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49657780774) · [Tymczasowy pakiet GitHub Actions](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49657766838/artifacts/16936280052)

W wariancie Online zaznaczony model Qwen3 pobiera się wraz ze składnikami po kliknięciu „Instaluj”. Wybór można zmienić przed rozpoczęciem pobierania. Cicha instalacja /S nie inicjuje dodatkowego pobrania modelu i nie otwiera okna programu. Warianty offline korzystają z lokalnych plików. Ustawienia Gmail i uprawnienia do folderów pozostają osobnymi decyzjami.

Test Online otwiera program instalacyjny, identyfikuje przycisk „Instaluj” i aktywuje go bez dalszych wyborów. Sprawdza automatyczny start okna głównego, odczyt modelu i odpowiedź procesu na CPU. Dla Offline i Full Offline używany jest tryb cichy. Zakres weryfikacji 119 pozycji pozostaje taki sam jak w macierzy. Potwierdzenie podpisu i testy na docelowych systemach pozostają otwarte.

SHA-256 archiwum z GitHub Actions `925fb63cba8b4b66d368c2a7518f01fa5189d3b00026a7f372fa404dcdd27213`

```text
c47800ed600daebc397bb6862ed3492c5b9e91367d3eb78d2a41c751d7140fa6  Wallfice-3.0.0-Offline-x64.exe
050161a9cec1369fdaf569817114b2d12fe68bdd63a8b20560cd538692149a92  Wallfice-3.0.0-Windows-x64.exe
3dc2d79004b0927fec2d99d370dd03a68decb605b20032546d68e073005b140d  components.json
ea03e0fd9ffb36a741fe073fe829ca1abb17914e4a90aad2d6a48be931df3e53  offline-sha256.json
```

---

## Poprzedni kandydat a41a003

[Kod](https://github.com/JakubKownacki/Wallfice-Desktop/commit/a41a0038c88a9d1b19784c062a6f38b5ccbd4be5) · [Kompilacja i testy Windows](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49654814532) · [Kontrole repozytorium](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49654825110)

Po wybraniu konfiguracji kosztorysu w katalogu otwiera się właściwy panel. Przed poprawką test widoczności nie przechodził. Po zmianie sprawdzono wskazanie folderu, przeliczenie kosztorysu i 1645 zł w zapisanym XLSX. Z osobnej próby po ponownym otwarciu bazy wynika, że raport trzech ofert zachował informację o brakującym okresie. Wykonano 542 testy w 47 izolowanych modułach na Linuksie. Wszystkie przeszły. Lista uwzględnia sześć prób kontroli pakowania. Zmiana procesu podpisywania wymaga zatwierdzenia konfiguracji w SignPath i odrębnego przebiegu na main.

Poniższe sumy dotyczą niepodpisanego zestawu z GitHub Actions. Full Offline używa identycznego pliku jak Offline pod nazwą wymagającą modelu. Pliki modelu są osobne. Nie zatwierdzono publikacji.

```text
045888c245acde15842ba74c019477d01f89eec0f1525df0f17d79b7cd3fb016  Wallfice-3.0.0-Offline-x64.exe
7861bd365af6a70d565aa545b6f68057a57555035a5f197c7e6c4f156a54a4d1  Wallfice-3.0.0-Windows-x64.exe
3dc2d79004b0927fec2d99d370dd03a68decb605b20032546d68e073005b140d  components.json
fe78b2532763b6b334d85271b53ec208b4be55a331bc7955b6a67f7e96a3eb3e  offline-sha256.json
```

---

## Poprzedni kandydat b70c0f4

Poniższy zapis dotyczy poprzedniej kompilacji, w tym jej instalatorów i sum. Macierz i lista testów podlinkowane na górze dotyczą aktualizacji a41a003.

## Zakres i odtwarzalność

- Punktem odniesienia jest 9c84e14f2499fb37d5abe3d2f2065c6cb15e2d40, 486 plików, 118 modułów Python w UI, siedem kategorii i 119 identyfikatorów. Audyt 1.2.1 pozostaje historyczny.
- [Kod aplikacji użyty do budowy instalatorów](https://github.com/JakubKownacki/Wallfice-Desktop/commit/b70c0f40ff2190748f81e3c626591598384bbe56) zawiera poprawki wyboru sekcji ustawień, sortowania rozmiarów plików i obsługi widoku katalogu. [Kontrole repozytorium](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49645281167) przeszły, w tym audyt przypiętych wersji bibliotek i kontrola konfiguracji podpisu.
- W osobnych procesach wykonano 519 testów w 45 modułach przed zmianą i 534 w 46 modułach po zmianie. Wszystkie przeszły. Po wznowieniu pracy i ponownym przygotowaniu zależności oraz pytest powtórzono oba zestawy. Wyniki XML pochodzą z powtórki. Skrypty scripts/review/suite.py i scripts/review/workbench_evidence.py generują wyniki i ich zestawienie. Test startu po zmianie nawigacji używa pozycji „Projekty” i weryfikuje faktyczną zmianę widoku. Pierwsza próba ze starym selektorem zgłosiła błąd.
- Test przekazania identyfikatorów sprawdził 119 przycisków. **W 52 pozycjach potwierdzono opisany zakres. Dla pozostałych 67 wyniki są częściowe.** Część dowodów pochodzi z testu modułu powiązanego z narzędziem. Odrębne przejście przez wszystkie podfunkcje w obu motywach pozostaje otwarte. Końcowa zmiana eksportu nie zmieniła sposobu otwierania narzędzi. Galeria i pierwsza seria pomiarów dotyczą poprzedzającego ją kodu 99ab986.

## Instalacja i tożsamość plików

[Przebieg Windows, pięć części](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49645266152) · [Archiwum CI](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49645266152/artifacts/16929556830) · [Wcześniejsza próba z całym GGUF](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49627740986)

Po pobraniu archiwum z GitHub Actions zweryfikowano jego SHA-256 i wszystkie cztery wpisy z SHA256SUMS.txt. Archiwum ma 522 019 565 bajtów. Dostęp do artefaktu jest ograniczony czasowo. Po zapisaniu prywatnych paczek ponownie pobrano pliki. Ich instalatory EXE i manifesty zgadzają się z oryginałami z GitHub Actions. Pełny model sprawdzono strumieniowo w kolejności .001–.005. Każda część ma również własny skrót w scripts/review/check-usb.ps1. W osobnej próbie na Linuksie moduł instalatora złożył pięć dostarczonych części, po czym ponownie sprawdzono gotowy GGUF. W drugiej próbie brak .003 zatrzymał operację przed utworzeniem katalogu docelowego. W obu próbach rejestr gniazd i uruchomień podprocesów Pythona był pusty. Wydane do prób ZIP-y z instrukcjami mają osobne sumy.

| Obiekt | SHA-256 |
| --- | --- |
| Archiwum CI | `65779e5221ebcf568a1c69d3bd17af58f94e1cd3c78ac21dcec6601057d4d8f7` |
| Online | `49ceeb5f09adbda67b07cd7ca8eb8fe4f920508515c6022417b10cb791b5c518` |
| Offline i Full Offline | `0aa5143e62757d13616a28c672ccf5218c91cbbf32cffbb68652ea75b675c0cb` |
| Qwen3-4B-Instruct-2507 Q4_K_M | `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597` |

| Próba | Wynik i zakres |
| --- | --- |
| Online | Windows Server 2022, instalacja z pobraniem zależności, uruchomienie, 43 testy, zamknięcie i odinstalowanie z zachowaniem profilu. |
| Offline | Windows Server 2022, te same kontrole oraz ponowna instalacja tej samej wersji i kontrola profilu. Weryfikator sprawdza pliki przed aktywacją. |
| Full Offline | Ten sam EXE pod nazwą wymagającą modelu. Przygotowano pięć części o sprawdzonych sumach i usunięto pełny plik wejściowy. Instalator złożył model, a uruchomiony z instalacji silnik CPU zwrócił 37 dla 12 + 25. Przeszły też 43 testy oraz deinstalacja z zachowaniem profilu. |
| Testy negatywne | Brak składnika, nadmiarowy plik, uszkodzenie manifestu lub fragmentu modelu i czyszczenie pliku tymczasowego. Testy jednostkowe z małym podzielonym plikiem są oddzielne od pełnej próby Qwen. |
| Windows 10 i 11 x64 | Nie wykonano. Maszyna serwerowa ma internet i narzędzia deweloperskie. Przygotowanie plików wymagało sieci. Nie potwierdzono czystej instalacji na odłączonym komputerze bez Pythona, Office i wcześniejszych modeli ani przywracania po utracie zasilania. |

## Dane i prywatność

Próba na Linuksie użyła 1.2.1 do utworzenia profilu z dwoma projektami, trzema źródłami, szkicem DOCX oraz terminem 4 maja 2027 o 12.35. W 3.0.0 otwarto kopię profilu, a osobno odtworzono archiwum do nowego profilu. W obu przypadkach nazwy projektów i źródeł, ceny 1200, 110 i 920 zł, data i czas oraz SHA-256 szkicu były identyczne. SQLite przeszedł kontrole integralności i kluczy obcych. Drugi projekt nie miał dostępu do dokumentu ani cen.

Regresja obejmuje też migrację profilu 0.10, wycofanie uprawnień, błędy zapisu, anulowanie OCR, przerwanie zapisu XLSX, kolizje nazw i odtwarzanie bez danych logowania. Aktualizacja EXE z 1.2.1 na 3.0.0 na Windows pozostaje do wykonania. Przy braku referencyjnego instalatora aktualizacja zatrzymuje się. Nie sprawdzono pobrania podpisanego wydania. Przed zmianą wersji wykonaj niezależną kopię profilu i plików zewnętrznych. Starszą wersję otwieraj na jej własnej kopii danych.

Audyt operacji gniazd Pythona nie wykrył prób łączności podczas uruchamiania, wyszukiwania, przeglądania katalogu i sprawdzania informacji o aktualizacji. Kontrolne zapytanie DNS zostało odrzucone. Wynik nie obejmuje wszystkich bibliotek natywnych ani procesów potomnych. Pozostają testy pełnego ruchu systemowego, powiadomień po uśpieniu oraz integracji z telefonem i kontem Gmail. Nie wysyłano wiadomości.

## Kontrole wyników

- Z panelu plików sprawdzono zmianę kolejności i połączenie stron PDF, przeniesienie tekstu dwóch źródeł do DOCX, ZIP i rozpakowanie, konwersje do JPG, PNG i WebP oraz zachowanie wejścia. Wyniki odczytano z plików.
- 120 prób zapisu i odczytu obejmowało po 30 plików DOCX, XLSX, PPTX i PDF, ich strukturę, wybrane treści i kopie poprzednich wersji. Pozostają zaawansowane formaty, wierność układu i druk sprzętowy. Próba PDF sprawdzała usunięcie załącznika, oznaczonego tekstu i danych tytułu w kontrolowanym materiale. Nie daje gwarancji pełnej anonimizacji dowolnego dokumentu.
- W kontrolowanych ofertach A-17 koszt roczny to 1200 zł, B-17 to 110 zł × 12 = 1320 zł. Przy C-17 brakuje okresu dla 920 zł. Ranking pozostał niedostępny również po otwarciu projektu. Sprawdzono eksport arkusza i jego wartości. Osobna próba kosztorysu dała 1645 zł. Po uzupełnieniu warunków sprawdzono DOCX, PDF i szkic EML. Cena 10 palet po 45 zł, z transportem za 100 zł i marżą 20%, wyniosła 687,50 zł netto we wszystkich trzech materiałach. Szkic nie miał adresatów, a jego załącznik był identyczny z PDF.
- Wcześniejszy plik PDF prezentował słowo „netto” poprawnie, lecz podczas kopiowania znikały obie litery „t”. Wyłączono opcjonalne ligatury w mechanizmie składu stron. Test test_offer_text_survives_pdf_export odtwarza błąd przed poprawką, a po niej potwierdza pełną frazę wraz z kwotą przy użyciu pypdf i PDFium. Powtórzono generowanie pakietu i budowę instalatorów. Niezależnie wyeksportowano 80 pozycji na trzech stronach. PDFium, pypdf i pdfplumber odczytały wszystkie frazy z kwotami, łącznie z zapisem „netto”.
- Na rzeczywistym Qwen pierwsza analiza trzech PDF zwróciła wiarygodne dane jednej oferty. Wydłużenie limitu nie wystarczyło. Dla prostych ofert z jedną stawką program pobiera wartości z cytatów i żąda potwierdzenia rodzaju, numeru i jawnie wskazanego okresu. W ostatnim pomiarze zweryfikowano odpowiednio 8, 8 i 7 pól. Brak okresu C-17 i warunków rezygnacji nadal wymaga uzupełnienia. Tryb ogólny dłuższych plików i skanów pozostaje częściowo sprawdzony. Po wznowieniu pracy powtórzono analizę na zweryfikowanym modelu złożonym z pięciu części zestawu Full. Ponownie uzyskano 8, 8 i 7 pól, ceny 1200, 110 i 920 oraz brak okresu dla trzeciej oferty. Powtórzenie trwało 50,1 s. W archiwum testowym odpowiadają mu evidence/three-replay.json i evidence/three-replay.log. Surowe wyniki pierwszej serii nie zachowały się. Niezależnym dowodem uruchomienia modelu jest [próba Full Offline](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49645266152/job/152906939374). Porównanie regułowe i odczyt XLSX powtórzono osobno.
- Po przekroczeniu limitu pierwszej próby montaż powtórzono i otwarto wyeksportowany MP4. Zdekodowano 295 klatek H.264 i 528 ramek AAC, czas 12,246667 s. Dla PL, EN i wariantu dwujęzycznego porównano po pięć wpisów SRT i VTT. Zgadzały się treść i kolejność, czas końcowy 12,060 s mieścił się w filmie. Rozpoznano nagranie i przetłumaczono dwa krótkie zdania. Brak próby z rzeczywistym mikrofonem i odsłuchem sprzętowym.
- Raport z narzędzi obejmuje m.in. generator umowy usługowej, znalezienie źródła pomocy w projekcie, zapis zmian tablicy, termin gwarancji i przywrócenie osobnej kopii wersji. Ocena prawna, jednoczesna praca na udziale sieciowym i pełne ścieżki interfejsu pozostają poza potwierdzonym zakresem.

## Ekrany i dostępność

Dla każdego ze 119 przycisków włączono oba motywy w osobnych profilach kategorii. Zarejestrowano 238 wejść do funkcji i 168 obrazów pierwszego widoku bez przechwyconych wyjątków Pythona. W 70 przypadkach anulowano systemowe okno pliku lub folderu bez wykonywania zdjęcia. W pierwszej próbie skrypt pomijał zapis motywu profilu. Po powtórzeniu przez przełącznik pulpitu okna projektowe przyjęły tryb ciemny. Samo otwarcie lub pytanie o dane nie stanowi dowodu wykonania funkcji.

Wykonano 20 prób Qt dla pulpitu i katalogu przy 1366 × 768, 1920 × 1080, 2560 × 1440 i 3840 × 2160 oraz skali 100, 125, 150, 175 i 200%. Sprawdzono rozmiar okna, brak przewijania w poziomie i szerokości przycisków. Zweryfikowano sumy 178 zasobów i 105 masek ikon. Przetestowano dopasowanie skrótów wyszukiwania, Enter, Esc i przełączanie motywów. W edytorze tekstu hiperłącze ma Ctrl+Shift+K, a wyszukiwanie główne Ctrl+K.

Wspólna paleta i elementy UI obejmują pulpit i wiele narzędzi. Pozostają starsze układy okien, wstążki, częściowo jasne powierzchnie w studiu filmu oraz formularze. Nie zakończono pełnej przebudowy paneli kontekstowych, wszystkich widoków projektu, przeglądu kontrastu i systemowego DPI Windows. Testy własne nie zastępują badania z niezależnymi użytkownikami. W Chromium sprawdzono szerokości 320, 390 i 1366 px, dekodowanie zdjęć i filtrowanie 119 pozycji w siedmiu kategoriach. Nie wykonano testu na fizycznym telefonie.

## Licencje i dopuszczenie do wydania

Częściowy spis CycloneDX obejmuje 43 wpisy. Porównano wszystkie 32 pobierane składniki z wykazem. [Uwagi o prawach](../../THIRD-PARTY-NOTICES.md) i [wykaz źródeł](../Zaleznosci.md) wskazują dalsze kontrole. W szczególności pozostają sprzeczne dane spylls oraz warunki rozpowszechniania konkretnych bibliotek natywnych i kodeków. Brak potwierdzonej akceptacji SignPath. Samo sprawdzenie skrótu nie uwierzytelnia wydawcy. Wydanie, tag i promocja strony wymagają zamknięcia warunków odbioru oraz ponownej kontroli dokładnych podpisanych plików.
