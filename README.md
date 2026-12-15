# Wallfice 1.2.1 RC1

**Dokumenty, arkusze, prezentacje, PDF i multimedia w jednym polskim programie dla Windows.** Pracuj lokalnie, przekształć skan faktury w arkusz lub przygotuj napisy do filmu. Opcjonalny asystent AI korzysta z wybranych przez Ciebie materiałów.

[![Test instalatora Windows](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/test-windows.yml/badge.svg?branch=release%2Ffinal-candidate)](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/test-windows.yml?query=branch%3Arelease%2Ffinal-candidate) [![Kontrola kodu i testy](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/review.yml/badge.svg?branch=release%2Ffinal-candidate)](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/review.yml?query=branch%3Arelease%2Ffinal-candidate) [![Licencja GPLv3](https://img.shields.io/badge/license-GPLv3-00786c)](LICENSE)

**[Pobierz kod RC1](https://github.com/JakubKownacki/Wallfice-Desktop/archive/refs/heads/release/final-candidate.zip)** · [Co się zmieniło](releases/notes-v1.2.1-rc.1.md) · [119 narzędzi](#pełny-katalog-narzędzi) · [English](docs/README.en.md) · [Prywatność](PRIVACY.md)

![Pulpit Wallfice z polskim polem poleceń i skrótami do pracy z plikami](docs/audit/home-1920-125.png)

## Wydania i stan weryfikacji

**15 grudnia 2026 · Kandydat do wydania dla Windows 10 i 11 x64.** W tej wersji naprawiono [awarię pulpitu spowodowaną brakiem ikony Clock](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49311972322). Katalog dopasowuje się do szerokości okna. Poprawiono też zapis arkuszy, wydruk kosztorysów, obsługę anulowania i wybór działań przez lokalne AI.

| Co sprawdzono | Wynik lokalny na Linuksie |
| --- | --- |
| Testy automatyczne | [519 z 519 zaliczonych](docs/audit/testy.csv) |
| Zapis i odczyt dokumentów | 120 prób dla DOCX, XLSX, PPTX i PDF |
| Katalog i wyszukiwanie | [119 narzędzi w 7 kategoriach](docs/audit/macierz.csv). Dla 52 potwierdzono badane operacje, dla 57 część zakresu, 10 czeka na weryfikację. |
| Wyświetlanie pulpitu i katalogu | 3 rozdzielczości i 4 poziomy skalowania Qt |

**Do weryfikacji** pozostają m.in. instalacja na czystych Windows 10 i 11, analiza większych zestawów dokumentów przez lokalny model oraz prawa do dystrybucji części zasobów. RC1 nie ma podpisu cyfrowego. Starszy instalator beta w historii wydań nie zawiera tych poprawek.

[Raport z testów](docs/audit/README.md) · [Scenariusze AI](docs/audit/AI.md) · [Jak odtworzyć testy](docs/audit/PROCEDURA.md) · [Bezpieczeństwo](SECURITY.md) · [Code signing policy](#code-signing-policy)

## Pierwsze uruchomienie z kodu

1. Na oddzielnym koncie testowym Windows x64 zainstaluj Python 3.12 x64 i rozpakuj kod do nowego folderu.
2. Otwórz **[Start_dev.cmd](Start_dev.cmd)**. Przy pierwszym uruchomieniu program pobierze biblioteki i modele napisów. Potrzebujesz połączenia z internetem.
3. Wejdź do katalogu i wyszukaj „Arkusz” lub wybierz **Studio filmu → Przykład PL + EN**. Używaj kopii plików. Do tej próby wystarczy lokalny profil bez połączonej poczty i bez Microsoft Office.

## Jak działa Wallfice?

Wallfice łączy narzędzia biurowe, organizację pracy, multimedia i lokalną sztuczną inteligencję w jednej polskojęzycznej aplikacji dla Windows. Zamiast otwierać osobne programy, użytkownik wybiera narzędzie z pulpitu, dołącza pliki lub opisuje zadanie w polu poleceń. Funkcje edytorów pozostają dostępne również w ich własnych interfejsach.

Przykładowe zastosowania:

- **Biuro i szkoła:** przygotuj pismo, CV, arkusz z obliczeniami, prezentację lub materiały do nauki.
- **Praca z dokumentami:** połącz skany w PDF, odczytaj tekst ze zdjęcia, porównaj dokumenty i wyszukaj potrzebne informacje.
- **Projekty i poczta:** wybierz foldery źródłowe, wyszukuj informacje w materiałach, przygotuj szkic odpowiedzi i plan zadania do zatwierdzenia.
- **Firma:** zestaw rachunki, przygotuj kosztorys i porównaj oferty; sprawdź potencjalne problemy w treści umowy (nie zastępuje konsultacji prawnej).
- **Tworzenie:** przygotuj stronę WWW lub książkę, zmontuj film, wygeneruj napisy PL/EN albo odtwórz lokalną muzykę.

## Pełny katalog narzędzi

Poniższy wykaz zawiera **wszystkie 119 pozycji** z kodu [kandydata do wydania](https://github.com/JakubKownacki/Wallfice-Desktop/tree/release/final-candidate/src/wallfice/ui/tool_catalog.py). To liczba pozycji katalogu, a nie liczba zaliczonych testów ani wszystkich pojedynczych poleceń edytorów. Opublikowana beta może mieć inny zakres i układ interfejsu.

| Obszar | Pozycje | Zastosowanie |
| --- | ---: | --- |
| Dokumenty i biuro | 14 | Dokumenty DOCX, arkusze XLSX, prezentacje PPTX, szablony i biblioteka dokumentów. |
| PDF, zdjęcia i OCR | 15 | Praca z PDF, rozpoznawanie tekstu OCR, konwersje, porównania, zdjęcia i skany. |
| Film, dźwięk i muzyka | 9 | Montaż, napisy PL/EN, nagrywanie, transkrypcja i lokalny odtwarzacz Fala. |
| AI, nauka i tworzenie | 12 | Lokalny model językowy, analiza materiałów, nauka, książki i Studio WWW. |
| Poczta i sprawy | 16 | Opcjonalna poczta, projekty, kalendarz, zadania, reguły i automatyzacje. |
| Finanse, umowy i zakupy | 21 | Kosztorysy, raporty, rachunki, oferty, kontrahenci i przegląd treści umów. |
| Pliki, bezpieczeństwo i system | 32 | Wyszukiwanie i porządkowanie plików, kopie zapasowe, odzyskiwanie, prywatność i ustawienia. |
| **Razem** | **119** | **7 kategorii** |

<details>
<summary><strong>Dokumenty i biuro (14)</strong></summary>

- Dokument
- Arkusz
- Prezentacja
- Nowy PDF
- Otwórz plik
- Wzory pism
- Utwórz CV
- Korespondencja seryjna z DOCX i XLSX
- Porównaj dwa pisma DOCX
- Tekst do pliku DOCX
- Zapisz tekst do PDF
- Kreator prezentacji z tekstu
- Moje zapisane pliki
- Studio dokumentów AI

</details>

<details>
<summary><strong>PDF, zdjęcia i OCR (15)</strong></summary>

- Połącz w PDF
- Dokumenty i zdjęcia do PDF
- Porównaj dwa PDF-y
- Strony PDF jako zdjęcia
- Skopiuj tekst ze skanu
- Skan dokumentu do PDF
- Zasłoń prywatne dane
- Zdjęcia
- Zamień na PNG
- Zamień na WebP
- Zdjęcie do dokumentu
- Edytor zdjęć
- Usuń jednolite tło
- Popraw zdjęcie lub skan
- Tabela ze zdjęcia

</details>

<details>
<summary><strong>Film, dźwięk i muzyka (9)</strong></summary>

- Studio filmu
- Napisy AI
- Film i dźwięk
- Przytnij lub zmniejsz film
- Wyciągnij dźwięk MP3
- Fala – muzyka MP3
- Nagrywanie i dyktowanie
- Notatka ze spotkania
- Wspomnienia

</details>

<details>
<summary><strong>AI, nauka i tworzenie (12)</strong></summary>

- Lokalne AI
- Zapytaj AI o projekt
- Plan AI
- Pamięć komputera
- Znajdź rozwiązanie
- Tekst i notatki
- Przetłumacz tekst
- Nauka
- Czytelnia
- Napisz książkę
- Studio WWW
- Wyjaśnij komunikat błędu

</details>

<details>
<summary><strong>Poczta i sprawy (16)</strong></summary>

- Poczta
- Asystent poczty
- Foldery i poczta
- Podłącz Gmail
- Dodaj folder do projektu
- Czekam na odpowiedź
- Sprawy projektu
- Dostawy
- Zespół
- Historia zmian projektu
- Kalendarz projektu
- Automatyzacje
- Reguły automatyczne
- Grafik pracy
- Projekty
- Wznów pracę

</details>

<details>
<summary><strong>Finanse, umowy i zakupy (21)</strong></summary>

- Z dokumentów
- Umowa B2B
- Licencja B2B
- Sprawdź umowę
- Wydatki
- Rozpoznaj rachunki
- Zestaw rachunki w XLSX
- Zestawienie wydatków
- Abonamenty
- Zakupy i terminy zwrotów
- Gwarancje
- Kontrahenci
- Finanse i raport roczny
- Aktualizuj oferty
- Koszyki zakupowe
- Przygotuj pakiet oferty
- Kosztorys
- Porównaj oferty
- Wynik porównania ofert
- Raporty miesięczne
- Konfiguracja kosztorysu

</details>

<details>
<summary><strong>Pliki, bezpieczeństwo i system (32)</strong></summary>

- Odzyskaj pliki
- Odzyskaj tekst z dokumentu
- Wersje
- Dane lokalne i miejsce na dysku
- Znajdź plik
- Porządki
- Sprawdź duże pliki i duplikaty
- Porządkowanie folderu projektu
- Zmień nazwy kopii
- Spakuj pliki do ZIP
- Rozpakuj ZIP
- Sprawdź plik
- Co wysyłam?
- Zmniejsz załączniki
- Narzędzia schowka
- Połącz z telefonem
- Moja teczka
- Przygotuj teczkę na wizytę
- Kalendarz
- Przenieś dane na nowy komputer
- Dokończ jutro
- Przygotuj instalator i model AI
- Wygląd i kontrast
- Prywatność i tryb offline
- Kopia projektów
- Przywróć kopię projektów
- Profil danych
- Aktualizacja Wallfice
- Rozmiar tekstu w projekcie
- Wybierz zadanie dla plików
- Szybkie pliki
- Ostatnie działania

</details>

## Lokalna AI i prywatność

Podstawowe funkcje edycji oraz narzędzia lokalne nie wymagają podłączania poczty. Model tekstowy Qwen jest opcjonalny i wymaga oddzielnej instalacji. Użytkownik wybiera źródła danych, a zadania AI należy sprawdzać przed zatwierdzeniem. Pobieranie zależności, połączenie z Gmail i udostępnianie plików mogą wymagać internetu; tryb lokalny nie oznacza, że każda funkcja sieciowa działa offline. Więcej: [polityka prywatności](PRIVACY.md).

Wallfice to niezależny projekt open source, nie produkt Microsoft ani Google. Obsługa formatów Office nie oznacza pełnej zgodności ze wszystkimi funkcjami Microsoft Office. Wyniki OCR, AI, tłumaczeń, odzyskiwania danych i analizy umów mogą wymagać weryfikacji.

## Od filmu do polskich i angielskich napisów

1. Na pulpicie wybierz **Studio filmu → Przykład PL + EN**. Wallfice rozpozna mowę w dwóch krótkich nagraniach i zaproponuje montaż.
2. Otwórz **Napisy PL / EN**. Porównaj oba języki, popraw tekst i czasy. Sprawdź szczególnie liczby oraz nazwy własne.
3. Zapisz napisy lub wyeksportuj film MP4. Aby później wrócić do pracy, zachowaj projekt .wfvideo i pliki źródłowe.

| Montaż i podgląd | Korekta tłumaczenia |
| --- | --- |
| [![Montaż dwóch klipów z polskimi i angielskimi napisami](docs/screenshots/video.png)](docs/screenshots/video.png) | [![Tabela z czasami, transkrypcją i tłumaczeniem](docs/screenshots/captions.png)](docs/screenshots/captions.png) |

Zrzuty pokazują wcześniejszą wersję i pochodzą z [testu na Windows](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49294207893/job/151670591442) na pustym profilu. [Skrypt przygotowujący podgląd](scripts/windows/preview.py) używa przykładów dołączonych do programu.

## Instrukcja i zgłaszanie błędów

[Instrukcja po polsku](Start-tutaj-1.2.txt) · [Scenariusze do wypróbowania](docs/TESTY.md) · [Zgłoś błąd lub opisz swój test](https://github.com/JakubKownacki/Wallfice-Desktop/issues/new?template=test-windows.yml)

## Instalacja i usuwanie

Poniższe informacje dotyczą instalatora z [własnej kompilacji testowej](docs/BUILD.md). RC1 używa tej samej lokalizacji programu co wcześniejsza beta 1.2.1. Testuj w odrębnym systemie, aby zachować istniejącą instalację.

Zarezerwuj **1,5 GB wolnego miejsca**. Instalator pobierze około **562 MB** od dostawców i sprawdzi sumy SHA-256. Do edycji dokumentów i tworzenia napisów nie potrzebujesz dodatkowego modelu tekstowego Qwen ani podłączonej skrzynki pocztowej.

Po instalacji otwórz Wallfice z menu Start. Na początek używaj kopii plików. Złożone dokumenty mogą różnić się wyglądem od oryginałów.

Żeby usunąć program, wybierz **Ustawienia Windows → Aplikacje → Wallfice 1.2.1 → Odinstaluj**. Dane profilu pozostaną na dysku. [Prywatność, połączenia i zmiany w systemie](PRIVACY.md)

## Code signing policy

**Wallfice 1.2.1 RC1 is unsigned.** An application has been submitted to the [SignPath Foundation](https://signpath.org/). Approval and a signing certificate have not been confirmed. No signature from the foundation is claimed for this release.

| Role | Responsibility |
| --- | --- |
| Author and committer | [@JakubKownacki](https://github.com/JakubKownacki) maintains the source and build scripts. |
| Reviewer | [@JakubKownacki](https://github.com/JakubKownacki) reviews external contributions before merging. |
| Signing approver | [@JakubKownacki](https://github.com/JakubKownacki) must manually review and approve each signing request once signing is enabled. |

The planned process uses [SignPath.io](https://signpath.io/) for signing and [SignPath Foundation](https://signpath.org/) as the certificate holder, subject to acceptance. Only Wallfice's own launcher, uninstaller and installer are in scope. Third-party binaries are excluded from signing requests. The [manual workflow](.github/workflows/windows.yml) checks the publisher, timestamp, product metadata and installed files. It does not publish releases.

[Privacy policy](docs/PRIVACY.en.md) · [Signing procedure](docs/WYDANIE.md) · [Security reports](SECURITY.md) · [Release evidence](docs/RELEASE.md)

## Kod i licencja

Projekt, kod źródłowy i proces budowania są jawne. Wykaz zależności i noty licencyjne opisują zewnętrzne składniki; zrzuty programu są generowane z rzeczywistych przykładów aplikacji. Nie przypisujemy sobie autorstwa cudzych bibliotek ani modeli.

Kod własny Wallfice udostępniono na licencji [GNU GPL w wersji 3](LICENSE) (GPL-3.0-only). Zewnętrzne biblioteki, modele i zasoby zachowują własne warunki. [Wykaz zależności](docs/Zaleznosci.md) · [Licencje dostawców](docs/licencje) · [Częściowy wykaz składników RC1](docs/audit/candidate.cdx.json)

Dla programistów na Windows dostępny jest [Start_dev.cmd](Start_dev.cmd) z Pythonem 3.12 x64. [Instrukcja budowania](docs/BUILD.md) opisuje odtworzenie instalatora z kodu. [Zasady współpracy i testy](CONTRIBUTING.md) wyjaśniają, jak przygotować zmianę bez prywatnych danych.
