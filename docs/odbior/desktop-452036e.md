# Wallfice 1.0 · pliki i wyniki testów

26 grudnia 2026 · Windows x64 · 3.0.0.11 · [kod 452036e](https://github.com/JakubKownacki/Wallfice-Desktop/tree/452036ea4a550dc9451bfe78c5a32082a0e87b92) · [kompilacja i testy na Windows](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/52003471540)

**Wersja testowa bez podpisu cyfrowego.** Zachowaj włączoną ochronę systemu i pracuj na kopiach dokumentów. Kilka kompilacji ma ten sam numer 3.0.0.11. Rozpoznasz tę paczkę po sumach poniżej.

## Jak sprawdzić pobrany plik

Na [stronie Wallfice](https://jakubkownacki.github.io/Wallfice-Desktop/#instalacja) pobierzesz paczkę bez logowania. Pliki z [GitHub Releases](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/wallfice-1.0-452036e) nie mają terminu wygaśnięcia. Instalator EXE i przenośny ZIP są dostępne bez dodatkowego opakowania. Zestaw USB i alternatywny ZIP instalatora są identyczne z archiwami z GitHub Actions. [Sumy plików do pobrania](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/wallfice-1.0-452036e/SHA256SUMS.txt)

W sekcji [Sprawdź instalator](https://jakubkownacki.github.io/Wallfice-Desktop/#zip-check) wybierz pobrany instalator internetowy EXE lub jego archiwum ZIP. Przeglądarka porówna sumę SHA-256 lokalnie. Inne pliki sprawdzisz w PowerShell poleceniem `Get-FileHash -Algorithm SHA256 -LiteralPath 'ścieżka do pliku'`. Jeśli suma się różni, nie uruchamiaj pliku. Zgodność z kompilacją nie potwierdza tożsamości wydawcy.

| Oryginalne archiwum GitHub Actions | Bajty | SHA-256 |
| --- | ---: | --- |
| Wallfice-30011-web-test-unsigned.zip | 22614751 | `9301b7dd45a7649f02efcaa029cdbf576deb445f54796f4a092ddb224e426f2b` |
| Wallfice-30011-portable-test-unsigned.zip | 500497686 | `813cd6ba3885024ed9e9e1a92aaa3033a0e577b2b126a9291310218e6e938de7` |
| Wallfice-30011-USB-preparation-test-unsigned.zip | 510042499 | `f6ce904a55a3429f8dcef96e500ed35c29fc0176341ca2264913edacae4f8750` |

| Plik po rozpakowaniu | SHA-256 |
| --- | --- |
| Wallfice-3.0.0-USB.exe | `57813910eb59a9757c5c5c25ea8b8646f1cf54f28dfae0e128cff02c425ddedb` |
| Wallfice-3.0.0-Windows-x64.exe | `1dc7a7d9a132973ea7f51cb941145989eeff4a3c4917bc4681e0ce9a9b0db919` |
| Wallfice-3.0.0-Windows-x64.zip | `7e4f9a29361635e83d97b8281b3fff097a2f78d7200374dd959860584c1d9d69` |
| Wallfice-Instaluj.exe | `736cbb017e72fb368340cf358edbf4ed5b95772a26cc45c44612b823a50ce5c6` |

## Co sprawdzono

- Wszystkie 16 zadań budowania i weryfikacji na GitHubie zakończyło się pomyślnie. Obejmowały instalację przez internet, wariant USB, wersję przenośną i dwie próby aktualizacji. Środowiska to Windows 11 ARM64 i Windows Server 2022 x64.
- Na Linuksie przeszło 847 testów i 195 podtestów w 72 modułach. Sprawdzono między innymi obsługę skrótów z klawiatury, zmianę nazwy pliku, anulowanie zapisu i cofanie zmian w aktywnej karcie.
- Pobrano wszystkie trzy archiwa bez logowania. Ich rozmiary i sumy odpowiadają danym z GitHub Actions. W instalatorze internetowym oraz wersji przenośnej porównano ze źródłami 314 plików Pythona.
- W przeglądarce przy szerokościach 320, 390 i 1366 pikseli sprawdzono przycisk pobierania. Weryfikator rozpoznał prawidłowe pliki ZIP i EXE, odrzucił wcześniejszą paczkę oraz zmieniony plik o takim samym rozmiarze. Po przejściu na GitHub Releases usunięto mechanizm wygaszania linków. W symulacji daty 2 lutego 2028 wszystkie siedem odnośników do plików pozostało dostępnych. Pobrano też cztery pliki i listę sum z GitHub Releases bez logowania. Sumy wszystkich plików były zgodne.
- [Pulpit, 107 szablonów i odzyskiwanie szkiców](https://github.com/JakubKownacki/Wallfice-Desktop/blob/452036ea4a550dc9451bfe78c5a32082a0e87b92/docs/odbior/pulpit-szablony.md) · [Zapisywanie, cofanie i pomiary szybkości](https://github.com/JakubKownacki/Wallfice-Desktop/blob/452036ea4a550dc9451bfe78c5a32082a0e87b92/docs/odbior/spojne-edytory.md)

## Kontrola Pillow

[Audyt 28 zależności](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/52019779212/job/160841186004) obejmuje również pełne Pillow 13.0.0. W tej bibliotece zgłoszono [CVE-2026-137940](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). Moduły, których dotyczy zgłoszenie, nie są częścią środowiska Wallfice dla Windows.

Porównano 117 plików z oryginalnym pakietem Pillow według SHA-256. Sprawdzono listę składników instalatora internetowego, zawartość Wallfice-Instaluj.exe z zestawu USB i wersję przenośną. We wszystkich trzech wariantach pominięto dokładnie ImageMath.py, _imagingmath.cp313-win_amd64.pyd oraz _imagingmath.pyi. Instalator usuwa te pliki także podczas aktualizacji.

Polecenie `python scripts/review/audit_runtime.py --portable Wallfice-3.0.0-Windows-x64.zip` na gałęzi main wymaga pip-audit i dostępu do PyPI. Sprawdza archiwum przed oceną zgłoszeń. Zmiana zawartości biblioteki, pominięcie pakietu w raporcie, inna podatność lub wskazanie poprawionej wersji przez audyt zatrzyma kontrolę. Ocena dotyczy tylko powyższych pakietów Windows. Pełne instalacje Pillow, np. w środowisku programisty, nadal wymagają aktualizacji po wydaniu poprawki.

## Ograniczenia

- Nadal brakuje prób na zwykłych komputerach z Windows 10 x64 i Windows 11 x64 oraz podpisu wydawcy.
- [Poprzedni raport](https://github.com/JakubKownacki/Wallfice-Desktop/blob/main/docs/odbior/desktop-4b283a5.md) opisuje również otwartą kwestię Qt 6.12.1. Testy instalacji nie zamykają tych kwestii.
- Do potwierdzenia pozostają warunki redystrybucji niektórych składników, w tym spylls i opcjonalnych głosów. [Rejestr zależności](https://github.com/JakubKownacki/Wallfice-Desktop/blob/452036ea4a550dc9451bfe78c5a32082a0e87b92/THIRD-PARTY-NOTICES.md)
