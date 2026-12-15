# Wallfice

**Jedno miejsce do pracy z dokumentami, plikami, multimediami i lokalną AI.** Niezależny pakiet biurowy i narzędziowy open source dla Windows 10 i 11 x64, z polskim interfejsem.

[![Windows tests](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/test-windows.yml/badge.svg?branch=main)](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/test-windows.yml) [![Repository checks](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/review.yml/badge.svg?branch=main)](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/review.yml)

[English overview](docs/README.en.md) · [Release record](docs/RELEASE.md) · [Code signing policy](#code-signing-policy) · [Prywatność](PRIVACY.md) · [Katalog funkcji](#pełny-katalog-narzędzi) · [Stan wydania](#wydania-i-stan-weryfikacji)

**[Pobierz Wallfice 1.2.1 beta 1](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.2.1-beta.1/Wallfice-1.2.1-Windows-x64.exe)** · EXE, 23 MB · [Opis wydania](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v1.2.1-beta.1) · [Sumy SHA-256](releases/v1.2.1-beta.1.sha256)

> **Wersja testowa bez podpisu cyfrowego.** Windows może zablokować plik. Pozostaw ochronę włączoną. Na komputerze zarządzanym przez szkołę lub firmę uzgodnij instalację z administratorem.

![Pulpit Wallfice z polem poleceń, edytorami i narzędziami do plików](docs/screenshots/home.png)

## Wydania i stan weryfikacji

| Wersja | Dostępność | Stan |
| --- | --- | --- |
| [1.2.1 beta 1](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v1.2.1-beta.1) | Publiczny instalator x64 | Wersja testowa, bez podpisu cyfrowego; historyczne wyniki w [rekordzie wydania](docs/RELEASE.md). |
| [Kandydat do wydania](https://github.com/JakubKownacki/Wallfice-Desktop/tree/release/final-candidate) | Najnowszy kod źródłowy, pełny katalog 119 pozycji | Budowanie pakietu zaliczone; [test Windows z 14.12.2026](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49311972322) niezaliczony (brak ikony Clock podczas otwarcia pulpitu). |
| Wydanie stabilne | Jeszcze nieopublikowane | Wymaga poprawki, nowego pełnego testu i weryfikacji procesu podpisywania. |

Nie przedstawiamy kandydata jako przetestowanego wydania końcowego. Status podpisu: wniosek do SignPath Foundation złożony według dokumentacji projektu; akceptacja niepotwierdzona.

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

Zarezerwuj **1,5 GB wolnego miejsca**. Instalator pobierze około **562 MB** od dostawców i sprawdzi sumy SHA-256. Do edycji dokumentów i tworzenia napisów nie potrzebujesz dodatkowego modelu tekstowego Qwen ani podłączonej skrzynki pocztowej.

Po instalacji otwórz Wallfice z menu Start. Na początek używaj kopii plików. Złożone dokumenty mogą różnić się wyglądem od oryginałów.

Żeby usunąć program, wybierz **Ustawienia Windows → Aplikacje → Wallfice 1.2.1 → Odinstaluj**. Dane profilu pozostaną na dysku. [Prywatność, połączenia i zmiany w systemie](PRIVACY.md)

## Code signing policy

**Wallfice 1.2.1 beta 1 is unsigned.** An application has been submitted to the [SignPath Foundation](https://signpath.org/). Approval and a signing certificate have not been confirmed. No signature from the foundation is claimed for this release.

| Role | Responsibility |
| --- | --- |
| Author and committer | [@JakubKownacki](https://github.com/JakubKownacki) maintains the source and build scripts. |
| Reviewer | [@JakubKownacki](https://github.com/JakubKownacki) reviews external contributions before merging. |
| Signing approver | [@JakubKownacki](https://github.com/JakubKownacki) must manually review and approve each signing request once signing is enabled. |

The planned process uses [SignPath.io](https://signpath.io/) for signing and [SignPath Foundation](https://signpath.org/) as the certificate holder, subject to acceptance. Only Wallfice's own launcher, uninstaller and installer are in scope. Third-party binaries are excluded from signing requests. The [manual workflow](.github/workflows/windows.yml) checks the publisher, timestamp, product metadata and installed files. It does not publish releases.

[Privacy policy](docs/PRIVACY.en.md) · [Signing procedure](docs/WYDANIE.md) · [Security reports](SECURITY.md) · [Release evidence](docs/RELEASE.md)

## Kod i licencja

Projekt, kod źródłowy i proces budowania są jawne. Wykaz zależności i noty licencyjne opisują zewnętrzne składniki; zrzuty programu są generowane z rzeczywistych przykładów aplikacji. Nie przypisujemy sobie autorstwa cudzych bibliotek ani modeli.

Kod własny Wallfice udostępniono na licencji [GNU GPL w wersji 3](LICENSE) (GPL-3.0-only). Zewnętrzne biblioteki, modele i zasoby zachowują własne warunki. [Wykaz zależności](docs/Zaleznosci.md) · [Licencje dostawców](docs/licencje) · [Wykaz składników CycloneDX](releases/v1.2.1-beta.1.cdx.json)

Dla programistów na Windows dostępny jest [Start_dev.cmd](Start_dev.cmd) z Pythonem 3.12 x64. [Instrukcja budowania](docs/BUILD.md) opisuje odtworzenie instalatora z kodu. [Zasady współpracy i testy](CONTRIBUTING.md) wyjaśniają, jak przygotować zmianę bez prywatnych danych.
