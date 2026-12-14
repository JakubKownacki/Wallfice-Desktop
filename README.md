# Wallfice

**Dokumenty, arkusze i napisy do filmów po polsku.** Aplikacja na Windows 10 i 11 x64. Po instalacji możesz pracować z plikami i tłumaczyć napisy między polskim i angielskim na swoim komputerze.

[![Windows tests](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/test-windows.yml/badge.svg?branch=main)](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/test-windows.yml) [![Repository checks](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/review.yml/badge.svg?branch=main)](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/review.yml)

[English overview](docs/README.en.md) · [Release record](docs/RELEASE.md) · [Code signing policy](#code-signing-policy) · [Prywatność](PRIVACY.md)

**[Pobierz Wallfice 1.2.1 beta 1](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.2.1-beta.1/Wallfice-1.2.1-Windows-x64.exe)** · EXE, 23 MB · [Opis wydania](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v1.2.1-beta.1) · [Sumy SHA-256](releases/v1.2.1-beta.1.sha256)

> **Wersja testowa bez podpisu cyfrowego.** Windows może zablokować plik. Pozostaw ochronę włączoną. Na komputerze zarządzanym przez szkołę lub firmę uzgodnij instalację z administratorem.

![Pulpit Wallfice z polem poleceń, edytorami i narzędziami do plików](docs/screenshots/home.png)

## Od filmu do polskich i angielskich napisów

1. Na pulpicie wybierz **Studio filmu → Przykład PL + EN**. Wallfice rozpozna mowę w dwóch krótkich nagraniach i zaproponuje montaż.
2. Otwórz **Napisy PL / EN**. Porównaj oba języki, popraw tekst i czasy. Sprawdź szczególnie liczby oraz nazwy własne.
3. Zapisz napisy lub wyeksportuj film MP4. Aby później wrócić do pracy, zachowaj projekt .wfvideo i pliki źródłowe.

| Montaż i podgląd | Korekta tłumaczenia |
| --- | --- |
| [![Montaż dwóch klipów z polskimi i angielskimi napisami](docs/screenshots/video.png)](docs/screenshots/video.png) | [![Tabela z czasami, transkrypcją i tłumaczeniem](docs/screenshots/captions.png)](docs/screenshots/captions.png) |

Zrzuty pochodzą z [testu na Windows](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49294207893/job/151670591442) na pustym profilu. [Skrypt przygotowujący podgląd](scripts/windows/preview.py) używa przykładów dołączonych do programu.

## Co jeszcze można zrobić

- Napisz pismo w DOCX, utwórz arkusz XLSX lub przygotuj prezentację PPTX.
- Połącz zdjęcia w PDF i wyszukaj fragment tekstu w dokumencie za pomocą **Ctrl+Shift+F**.
- Pracuj z korespondencją i załącznikami. Podłączenie poczty jest opcjonalne.
- Utwórz lokalną kopię profilu. Przed aktualizacją zachowaj też oryginały ważnych dokumentów.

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

Kod własny Wallfice udostępniono na licencji [GNU GPL w wersji 3](LICENSE) (GPL-3.0-only). Zewnętrzne biblioteki, modele i zasoby zachowują własne warunki. [Wykaz zależności](docs/Zaleznosci.md) · [Licencje dostawców](docs/licencje) · [Wykaz składników CycloneDX](releases/v1.2.1-beta.1.cdx.json)

Dla programistów na Windows dostępny jest [Start_dev.cmd](Start_dev.cmd) z Pythonem 3.12 x64. [Instrukcja budowania](docs/BUILD.md) opisuje odtworzenie instalatora z kodu. [Zasady współpracy i testy](CONTRIBUTING.md) wyjaśniają, jak przygotować zmianę bez prywatnych danych.
