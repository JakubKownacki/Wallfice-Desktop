<div align="center">
  <img src="docs/site/wallfice.png" width="270" alt="Wallfice">
  <h1>Twoje biuro w jednym oknie</h1>
  <p>Dokumenty, arkusze, prezentacje, PDF i napisy do filmów w jednym polskim programie na Windows.</p>
  <a href="https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.2.1/Wallfice-1.2.1-Windows-x64.exe"><img alt="Pobierz Wallfice dla Windows x64" height="48" src="docs/site/pobierz.svg"></a>
  <p><b>Wallfice 1.2.1</b> · Windows 10 i 11 x64 · EXE, 22 MB</p>
  <p><a href="#funkcje">Funkcje</a> · <a href="#instalacja">Instalacja</a> · <a href="PRIVACY.md">Prywatność</a> · <a href="docs/README.en.md">English</a></p>
</div>

![Pulpit Wallfice z polem poleceń, skrótami do edytorów i wyszukiwarką](docs/audit/home-1920-125.png)

## Funkcje

| Chcę… | Co mogę zrobić w Wallfice |
| --- | --- |
| Przygotować dokument | Napisz pismo lub CV w DOCX, utwórz prezentację PPTX i zapisz dokument jako PDF. |
| Policzyć koszty | Wprowadź wydatki do arkusza XLSX, zastosuj formuły lub przygotuj kosztorys. |
| Pracować ze skanami | Połącz zdjęcia w jeden PDF, rozpoznaj polski tekst i popraw odczyt. |
| Dopilnować sprawy | Porównaj ofertę z wiadomością, przygotuj szkic odpowiedzi i zaplanuj przypomnienie. |
| Zmontować film | Przytnij nagranie, popraw napisy po polsku i angielsku, zapisz MP4, SRT lub VTT. |
| Skorzystać z lokalnego AI | Wybierz materiały i poproś o projekt oferty lub podsumowanie. Zweryfikuj dane przed zatwierdzeniem. |

<details>
<summary><strong>Zobacz przykłady pracy w programie</strong></summary>

### Porównanie zamówienia z wiadomością

![Widok dokumentów i wiadomości z rozbieżnymi cenami i terminami](docs/audit/desktop.png)

### Korekta napisów w dwóch językach

![Edycja polskich i angielskich napisów do filmu](docs/audit/napisy.png)

</details>

## Instalacja

1. [Pobierz instalator na Windows x64](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.2.1/Wallfice-1.2.1-Windows-x64.exe). Przygotuj ok. 1,5 GB wolnego miejsca.
2. Otwórz plik EXE. Instalator pobierze około 562 MB składników. Osobny model tekstowy AI jest opcjonalny i zajmuje około 2,5 GB.
3. Uruchom **Wallfice** z menu Start. Wybierz edytor albo wyszukaj narzędzie, np. „Połącz w PDF”.

Po instalacji podstawowe edytory, OCR i tworzenie napisów działają lokalnie. Poczta wymaga połączenia z internetem. Do pracy z dokumentami nie potrzebujesz Microsoft Office. Złożone dokumenty mogą wyglądać inaczej.

> Wydanie przedpremierowe bez podpisu cyfrowego. Używaj kopii plików i pozostaw włączone zabezpieczenia Windows. Instalator sprawdzono na Windows Server 2022. Pełne próby na Windows 10 i 11 pozostają do wykonania. [Sprawdź sumę SHA-256](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.2.1/SHA256SUMS.txt).

[Instrukcja](Start-tutaj-1.2.txt) · [Zgłoś błąd](https://github.com/JakubKownacki/Wallfice-Desktop/issues/new?template=test-windows.yml) · [GPLv3](LICENSE) · [Informacje techniczne](docs/RELEASE.md)

<details>
<summary>Code signing policy</summary>

## Code signing policy

**Wallfice 1.2.1 is unsigned.** An application has been submitted to the [SignPath Foundation](https://signpath.org/). Approval and a signing certificate have not been confirmed. No signature from the foundation is claimed for this release.

| Role | Responsibility |
| --- | --- |
| Author and committer | [@JakubKownacki](https://github.com/JakubKownacki) maintains the source and build scripts. |
| Reviewer | [@JakubKownacki](https://github.com/JakubKownacki) reviews external contributions before merging. |
| Signing approver | [@JakubKownacki](https://github.com/JakubKownacki) must manually review and approve each signing request once signing is enabled. |

The planned process uses [SignPath.io](https://signpath.io/) for signing and [SignPath Foundation](https://signpath.org/) as the certificate holder, subject to acceptance. Only Wallfice's own launcher, uninstaller and installer are in scope. Third-party binaries are excluded from signing requests. The [manual workflow](.github/workflows/windows.yml) checks the publisher, timestamp, product metadata and installed files. It does not publish releases.

[Privacy policy](docs/PRIVACY.en.md) · [Signing procedure](docs/WYDANIE.md) · [Security reports](SECURITY.md) · [Release evidence](docs/RELEASE.md)

</details>
