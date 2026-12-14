# Wallfice 1.2 dla Windows x64

Polskojęzyczny program do pracy z dokumentami, pocztą i multimediami. Otwiera DOCX, PDF, XLSX i PPTX. W widoku **Dom → Studio filmu → Przykład PL + EN** można przygotować napisy z lokalnego nagrania. [Instrukcja aplikacji](Start-tutaj-1.2.txt)

**Stan wydania**  
Brak potwierdzonego podpisu Windows. Na tym etapie nie udostępniamy podpisanego instalatora. Pozostaw ochronę systemu włączoną. Przeczytaj [informacje o prywatności](PRIVACY.md).

## Licencja

Oryginalny kod Wallfice jest udostępniany na warunkach [GNU GPL w wersji 3](LICENSE) (GPL-3.0-only). Zachowaj informacje o autorach i licencjach. Zewnętrzne biblioteki, modele, słowniki, ikony, materiały i kod w katalogu vendor zachowują własne warunki. Zobacz [wykaz zależności](docs/Zaleznosci.md) i [teksty licencji](docs/licencje).

## Code signing policy

[Plan podpisywania](docs/WYDANIE.md) obejmuje program startowy, deinstalator i na końcu cały instalator. Projekt wymaga przyjęcia przez dostawcę podpisu i konfiguracji poświadczeń. Kontrola Windows sprawdza podpisy Authenticode, wydawcę, wersje i znaczniki czasu, po czym uruchamia test programu na tymczasowym profilu. Proces nie publikuje wydania. Właściciel repozytorium odpowiada za zmiany, ich przegląd i decyzje o zgłoszeniu do podpisu. Nie ma jeszcze aktywnego podpisu fundacji.

## Dla programistów

Pobierz kod na własny komputer przeznaczony do prac programistycznych. Duże zależności są pobierane od ich dostawców i sprawdzane na podstawie SHA-256. W katalogu tools znajdują się listy pakietów, sumy kontrolne i archiwum ikon.

- Do pracy ze źródłami na Windows służy Start_dev.cmd i Python 3.12 x64.
- Na Linuksie x86-64 do zbudowania lokalnej paczki testowej potrzebne są Python 3.12, NSIS 3.08 lub nowszy, binutils i 7-Zip. W świeżym środowisku wirtualnym wykonaj poniższe polecenia z katalogu projektu. Ostatnie polecenie sprawdzi zawartość niepodpisanego instalatora w katalogu out. Użyj świeżej kopii do następnej kompilacji.

```bash
python -m pip install --only-binary=:all: --require-hashes -r tools/compiler.txt
export ZIG="$(python -c 'import ziglang, pathlib; print(pathlib.Path(ziglang.__file__).parent/"zig")')"
python tools/prepare.py
python tools/build.py
```

Skrypt przygotowujący sprawdza 1438 plików środowiska Windows, modele, pakiety i grafiki. Ponowne użycie istniejącej pamięci pobrań umożliwia opcja `--offline`. Archiwa z prywatnymi profilami, skany i dawne dokumenty przykładowe pominięto. Skrypt scripts/windows/demo_data.py generuje fikcyjne materiały instruktażowe. Przykładową książkę można otworzyć w Pracowni książek.

## Testy

Na Windows skrypt scripts/windows/test_release.py sprawdza gotowy pakiet na jednorazowym profilu. Zestaw archiwalnych testów w tests zawiera również scenariusze wymagające starych materiałów testowych. Pełny wynik wcześniejszych testów nie jest wynikiem z tej kopii. Nie dodawaj do repozytorium prywatnych profili, dokumentów, certyfikatów ani kluczy.
