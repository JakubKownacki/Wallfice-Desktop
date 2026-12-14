# Wallfice 1.2.1 dla Windows x64

[![Test na Windows](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/test-windows.yml/badge.svg)](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/test-windows.yml)

Polskojęzyczny program do pracy z dokumentami, pocztą i multimediami. Otwiera DOCX, PDF, XLSX i PPTX. W widoku **Dom → Studio filmu → Przykład PL + EN** można przygotować napisy z lokalnego nagrania. [Instrukcja aplikacji](Start-tutaj-1.2.txt)

## Instalator Windows 10 i 11 x64

**[Pobierz Wallfice 1.2.1 beta 1 dla Windows x64 (EXE, 23 MB)](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.2.1-beta.1/Wallfice-1.2.1-Windows-x64.exe)** · [Opis wydania i sumy SHA-256](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v1.2.1-beta.1)

Wersja 1.2.1 beta 1 jest **bez podpisu cyfrowego**. Windows może odmówić uruchomienia. Zostaw ochronę włączoną. Na komputerze zarządzanym przez szkołę uzgodnij instalację z administratorem.

Instalator wymaga 1,5 GB wolnego miejsca. Pobiera około 562 MB dodatkowych danych od dostawców i sprawdza każdą sumę SHA-256. Po instalacji otwórz Wallfice z menu Start. Zapoznaj się z [informacjami o prywatności](PRIVACY.md).

## Licencja

Oryginalny kod Wallfice jest udostępniany na warunkach [GNU GPL w wersji 3](LICENSE) (GPL-3.0-only). Zachowaj informacje o autorach i licencjach. Zewnętrzne biblioteki, modele, słowniki, ikony, materiały i kod w katalogu vendor zachowują własne warunki. Zobacz [wykaz zależności](docs/Zaleznosci.md) i [teksty licencji](docs/licencje).

## Code signing policy

[Plan podpisywania](docs/WYDANIE.md) obejmuje program startowy, deinstalator i na końcu cały instalator. Projekt wymaga przyjęcia przez dostawcę podpisu i konfiguracji poświadczeń. Kontrola Windows sprawdza podpisy Authenticode, wydawcę, wersje i znaczniki czasu, po czym uruchamia test programu na tymczasowym profilu. Proces nie publikuje wydania. Za zmiany, przeglądy i zatwierdzenie próśb o podpis odpowiada właściciel repozytorium [@JakubKownacki](https://github.com/JakubKownacki). Nie ma jeszcze aktywnego podpisu fundacji.

## Dla programistów

Pobierz kod na własny komputer przeznaczony do prac programistycznych. Duże zależności są pobierane od ich dostawców i sprawdzane na podstawie SHA-256. W katalogu tools znajdują się listy pakietów, sumy kontrolne i archiwum ikon.

- Do pracy ze źródłami na Windows służy Start_dev.cmd i Python 3.12 x64.
- Na Linuksie x86-64 do zbudowania lokalnej paczki testowej potrzebne są Python 3.12, NSIS 3.11, binutils i 7-Zip 25.01. W świeżym środowisku wirtualnym wykonaj poniższe polecenia z katalogu projektu. Ostatnie polecenie sprawdzi zawartość niepodpisanego instalatora w katalogu out. Użyj świeżej kopii do następnej kompilacji.

```bash
set -eu
source tools/installer-tools.sh
python -m pip install --only-binary=:all: --require-hashes -r tools/compiler.txt
export ZIG="$(python -c 'import ziglang, pathlib; print(pathlib.Path(ziglang.__file__).parent/"zig")')"
python tools/prepare.py
python tools/build.py
```

Skrypt przygotowujący sprawdza 1438 plików środowiska Windows, modele, pakiety i grafiki. Ponowne użycie istniejącej pamięci pobrań umożliwia opcja `--offline`. Archiwa z prywatnymi profilami, skany i dawne dokumenty przykładowe pominięto. Skrypt scripts/windows/demo_data.py generuje fikcyjne materiały instruktażowe. Przykładową książkę można otworzyć w Pracowni książek.

## Testy

[Test 1.2.1 beta 1 na Windows Server 2022](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49289351153/job/151654010858) zakończył się pomyślnie. Obejmował instalację na pustym profilu, sprawdzenie pakietu, otwarcie okna Dom, zamknięcie programu i sprawdzenie zachowania danych po odinstalowaniu. Nie sprawdza zasad Smart App Control w Windows 11 ani polityk szkolnych. [Zgłoś błąd lub przekaż opinię](https://github.com/JakubKownacki/Wallfice-Desktop/issues/new/choose) bez udostępniania prywatnych danych.

Na Windows skrypt scripts/windows/test_release.py sprawdza gotowy pakiet na jednorazowym profilu. Zestaw archiwalnych testów w tests zawiera również scenariusze wymagające starych materiałów testowych. Pełny wynik wcześniejszych testów nie jest wynikiem z tej kopii. Nie dodawaj do repozytorium prywatnych profili, dokumentów, certyfikatów ani kluczy.
