# Podpis wydania Windows

**Kompilacja Windows 3.0.0.3 jest niepodpisana.** Szablony SignPath i weryfikator wersji mają ten sam numer. Dotychczasowy proces podpisywania obejmuje ściśle określone pliki. Przed publikacją uzgodnij z wydawcą także zakres podpisu kreatora i nośnika USB, przebuduj manifest po podpisaniu oraz ponów próby. [Procedura](odbior/WDROZENIE.md).

**RC2 jest niepodpisane.** Poniżej opisano procedurę dla przyszłego podpisanego wydania. [Stan RC2](RELEASE.md) · [Budowanie RC2](BUILD.md)

Nie ma jeszcze podpisanego wydania ani potwierdzonego dostępu do SignPath. Repozytorium i podpis zmiany w Git są niezależne od weryfikacji wydawcy przez Windows. Plików z kompilacji lokalnej oraz artefaktów pośrednich nie należy przedstawiać jako podpisanego wydania.

## Warunki projektu

[SignPath Foundation](https://signpath.org/) deklaruje możliwość weryfikacji projektu bez osobistej identyfikacji autora. [Warunki fundacji](https://signpath.org/terms) wymagają m.in. odpowiedniej licencji zatwierdzonej przez OSI, aktywnego utrzymania, istniejącego wydania, udokumentowanych funkcji i weryfikowalnej reputacji. Przyjęcie zależy od decyzji fundacji.

Kod Wallfice jest dostępny na GPL-3.0-only. Wersja 3.0.0 korzysta z instalatora internetowego. Dołączamy środowisko CPython z jego licencją. Instalator pobiera 32 zewnętrzne pakiety bezpośrednio od dostawców, w tym Qt, kodeki i modele. Lista źródeł i sum jest zapisana w components.json. Szczegóły zawierają [wykaz zależności](Zaleznosci.md) i [opis prywatności](../PRIVACY.md). Zmiana składu instalatora wymaga ponownego sprawdzenia warunków dystrybucji. Każda osoba z dostępem do kodu i podpisu w zespole powinna używać uwierzytelniania wieloskładnikowego.

[Formularz zgłoszenia](https://signpath.org/apply) wymaga niezależnej decyzji dostawcy. Nie przypisujemy fundacji podpisów, których nie udzieliła.

## Konfiguracja po przyjęciu

1. Połącz zatwierdzone repozytorium z [GitHub Trusted Build System](https://docs.signpath.io/trusted-build-systems/github). Przejrzyj kod i uprawnienia, chroń gałąź main i ogranicz dostęp do konfiguracji oraz do podpisywania.
2. Ustal z dostawcą dwa profile artefaktów ZIP. Gotowe do przeglądu szablony to [parts.xml](signpath/parts.xml) i [installer.xml](signpath/installer.xml). Opierają się na [przykładach SignPath](https://docs.signpath.io/artifact-configuration/examples) i wymagają sprawdzenia w zatwierdzonym projekcie. Przy zmianie wersji zaktualizuj oba pliki. Pierwszy obejmuje pliki Wallfice.exe i Odinstaluj.exe. Drugi obejmuje wyłącznie Wallfice-3.0.0-Windows-x64.exe. W obu wymagaj zgodności FileVersion 3.0.0.0 oraz podpisu Authenticode ze znacznikiem czasu i weryfikacji pól ProductName Wallfice oraz ProductVersion 3.0.0.0. Nie podpisuj zależności innych autorów jako własnych. Potwierdź limit wielkości instalatora i akceptację przez dostawcę.
3. Ustaw sekret GitHub Actions SIGNPATH_API_TOKEN i zmienne SIGNPATH_ORGANIZATION_ID, SIGNPATH_PROJECT, SIGNPATH_POLICY, SIGNPATH_PARTS, SIGNPATH_INSTALLER i SIGNPATH_SUBJECT. Dwie zmienne profilów zawierają identyfikatory konfiguracji artefaktów. Ostatnia zmienna musi odpowiadać pełnej wartości Subject z zatwierdzonego certyfikatu widocznej w PowerShell. Nie zamieszczaj tokenu w kodzie lub czacie.
4. Po przeglądzie konfiguracji uruchom ręcznie proces podpisu z gałęzi main. Zweryfikuj każdą prośbę o podpis w SignPath. Najpierw podpisywane są dwa składniki. Skrypt tools/repack.py osadza je w paczce, porównuje zawartość i przygotowuje instalator do drugiego podpisu.
5. Plik scripts/windows/verify_signed.ps1 sprawdza na Windows podpis całej paczki i obu składników oraz uruchamia testy pakietu. Końcowy artefakt Wallfice-3.0.0-zweryfikowany otrzymuje sumę SHA-256 dopiero po tych kontrolach. Proces nie tworzy publicznego wydania. Pełna ścieżka w usłudze nie została jeszcze przetestowana.
6. Zanim udostępnisz instalator, sprawdź instalowanie, aktualizowanie, uruchamianie, działanie bibliotek zewnętrznych oraz odinstalowanie na czystym Windows 11 z włączoną ochroną. Zasady komputera zarządzanego przez szkołę mogą nadal ograniczać uruchomienie. [Dokumentacja Microsoft](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/code-signing-for-smart-app-control)


## Zasady przy pierwszym podpisanym wydaniu

Po otrzymaniu dostępu uzupełnij sekcję Code signing policy i stronę wydania o wymagane przez [fundację](https://signpath.org/terms) wskazanie dostawcy podpisu i wystawcy certyfikatu. Potwierdź role w zespole oraz odnośnik do prywatności. Beta 1 pozostanie oznaczona jako niepodpisana. Dla podpisanego wydania utwórz nowy tag i oddzielne sumy kontrolne.
