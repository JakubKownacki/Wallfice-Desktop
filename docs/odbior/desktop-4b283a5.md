# Wallfice 1.0 · raport z testów

26 grudnia 2026 · [Kod aplikacji](https://github.com/JakubKownacki/Wallfice-Desktop/tree/4b283a5a95c47c4c840eb77147a84180b174f413) · [Kompilacja i testy Windows](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51951054015)

**Status testowy.** Pliki EXE nie mają podpisu wydawcy. Nie traktuj ich jako zatwierdzonego wydania 1.0. Pozostaw włączoną ochronę systemu, wykonaj kopię dokumentów i korzystaj z osobnego profilu testowego.

## Pobieranie i sprawdzenie pliku

Na [stronie programu](https://jakubkownacki.github.io/Wallfice-Desktop/#instalacja) pobierzesz paczkę bez logowania. Kliknięcie kieruje do zewnętrznej usługi Nightly.link, która przekierowuje do pliku GitHub Actions. Paczki są tymczasowe. W sekcji instalacji możesz lokalnie sprawdzić ZIP instalatora internetowego lub rozpakowany plik EXE. Pozostałe pliki sprawdzisz w PowerShell poleceniem `Get-FileHash -Algorithm SHA256 -LiteralPath 'ścieżka do pliku'`. W przypadku innego wyniku nie uruchamiaj pobranego pliku. Zgodność sum potwierdza zgodność pliku z testowaną paczką. To osobna kontrola od podpisu wydawcy.

| Archiwum GitHub Actions | Bajty | SHA-256 |
| --- | ---: | --- |
| Wallfice-30011-web-test-unsigned.zip | 22583744 | `5e509778b9124757dd1d16da0e18456b5403aa36a3f629df54e69d7a64dababf` |
| Wallfice-30011-portable-test-unsigned.zip | 500467495 | `b3efb8ba0d82476616a4ccd0a90fdd37a7acb614d071732f88bc5468eea55d8e` |
| Wallfice-30011-USB-preparation-test-unsigned.zip | 510011255 | `c509c071c88361c2d4c280c835a2d20e5f5967af849d7ba49bb307feee5ba330` |

| Plik po rozpakowaniu | SHA-256 |
| --- | --- |
| Wallfice-3.0.0-USB.exe | `349f7c7a2d733a798176ba1d3635aa258e42de395e066c00ac1294678f15748f` |
| Wallfice-3.0.0-Windows-x64.exe | `c2a80589d22143a55af1c83f084dd857095c013407bc205e2df7ba0de800ede4` |
| Wallfice-Instaluj.exe | `f197c89f6a7ba29666704828a77ab189dd7337308b6f827e7e1d5736298258bc` |

## Wyniki i ograniczenia

- Testy źródeł na Linuksie obejmowały 70 modułów, 821 testów i 195 podtestów. Wszystkie przeszły. Przeszło także 120 prób zapisu i ponownego odczytu DOCX, XLSX, PPTX i PDF. Sprawdzono strukturę i wybrane treści. Nie potwierdzono identycznego wyglądu w Microsoft Office.
- Pobrano wszystkie trzy ZIP-y bez konta, porównano ich sumy z GitHub Actions i sprawdzono zawartość. W wersji przenośnej 306 modułów Pythona było zgodnych ze źródłami. W przeglądarce sprawdzono kliknięcie przycisku pobierania, kontrolę ZIP-a oraz zachowanie po upływie terminu pobierania.
- Widok „Na początek” zawiera osiem narzędzi. Wyszukiwanie obejmuje wszystkie 119. W arkuszach poprawiono zachowanie wymiarów i kolejności elementów XML. Przy utracie m.in. walidacji danych, obiektów graficznych lub komentarzy wątkowych program może wymagać zapisu pod nową nazwą.
- Windows 11 ARM64 oraz Windows Server 2022 x64 nie zastępują odbioru na komputerach z Windows 10 i Windows 11 x64. Wszystkie 16 zadań budowania i sprawdzania paczek zakończyło się pomyślnie. Wyniki są w dzienniku powyżej.
- [Pillow 13.0.0](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) nadal figuruje w audycie. Paczka pomija ImageMath i _imagingmath. Dodano sprawdzanie pozostałości tych modułów po aktualizacji. [Qt 6.12.1](https://www.qt.io/blog/security-advisory-cve-2026-124650-qt) nadal wymaga poprawki. Dla dołączonych czcionek kod sprawdza sumy przed przekazaniem plików do Qt.
- Potrzebne są też podpisy ze znacznikami czasu i potwierdzenie warunków redystrybucji składników, w tym spylls oraz dodatkowych głosów. [Rejestr zależności](https://github.com/JakubKownacki/Wallfice-Desktop/blob/4b283a5a95c47c4c840eb77147a84180b174f413/THIRD-PARTY-NOTICES.md)
