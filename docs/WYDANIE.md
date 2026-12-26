# Podpis wydania Windows

**Kompilacja Windows 3.0.0.11 jest niepodpisana.** Każdy z trzech profilów podpisu wymaga zatwierdzenia przez wydawcę. Zmiana numeru kompilacji wymaga ponowienia odbioru. [Procedura](odbior/WDROZENIE.md) · [Budowanie](BUILD.md)

Nie ma jeszcze podpisanego wydania ani potwierdzonego dostępu do SignPath. Repozytorium i podpis zmiany w Git są niezależne od weryfikacji wydawcy przez Windows. Plików z kompilacji lokalnej oraz artefaktów pośrednich nie należy przedstawiać jako podpisanego wydania.

## Warunki projektu

[SignPath Foundation](https://signpath.org/) deklaruje możliwość weryfikacji projektu bez osobistej identyfikacji autora. [Warunki fundacji](https://signpath.org/terms) wymagają m.in. odpowiedniej licencji zatwierdzonej przez OSI, aktywnego utrzymania, istniejącego wydania, udokumentowanych funkcji i weryfikowalnej reputacji. Przyjęcie zależy od decyzji fundacji.

Kod Wallfice jest dostępny na GPL-3.0-only. Wersja 3.0.0 korzysta z instalatora internetowego. Dołączamy środowisko CPython z jego licencją. Instalator pobiera 32 zewnętrzne pakiety bezpośrednio od dostawców, w tym Qt, kodeki i modele. Lista źródeł i sum jest zapisana w components.json. Szczegóły zawierają [wykaz zależności](Zaleznosci.md) i [opis prywatności](../PRIVACY.md). Zmiana składu instalatora wymaga ponownego sprawdzenia warunków dystrybucji. Każda osoba z dostępem do kodu i podpisu w zespole powinna używać uwierzytelniania wieloskładnikowego.

[Formularz zgłoszenia](https://signpath.org/apply) wymaga niezależnej decyzji dostawcy. Nie przypisujemy fundacji podpisów, których nie udzieliła.

## Konfiguracja po przyjęciu

1. Połącz zatwierdzone repozytorium z [GitHub Trusted Build System](https://docs.signpath.io/trusted-build-systems/github). Przejrzyj kod i uprawnienia, chroń gałąź main i ogranicz dostęp do konfiguracji oraz do podpisywania.
2. Uzgodnij trzy profile artefaktów ZIP. [parts.xml](signpath/parts.xml) obejmuje program i deinstalator. [installer.xml](signpath/installer.xml) obejmuje instalator internetowy, podstawowy offline i Wallfice-Instaluj.exe. [wizard.xml](signpath/wizard.xml) dotyczy wyłącznie kreatora USB. W każdym profilu wymagaj ProductName Wallfice, FileVersion i ProductVersion 3.0.0.11 oraz podpisu Authenticode ze znacznikiem czasu. Sprawdź limity rozmiaru. Nie podpisuj zależności innych autorów jako własnych.
3. Po uzyskaniu dostępu ustaw sekret GitHub Actions SIGNPATH_API_TOKEN i zmienne SIGNPATH_ORGANIZATION_ID, SIGNPATH_PROJECT, SIGNPATH_POLICY, SIGNPATH_PARTS, SIGNPATH_INSTALLER, SIGNPATH_WIZARD i SIGNPATH_SUBJECT. Ostatnia wartość musi odpowiadać pełnemu polu Subject wydawcy z PowerShell. Nie zamieszczaj tokenu w kodzie lub czacie.
4. Po przeglądzie konfiguracji uruchom ręcznie proces podpisu z gałęzi main. Zweryfikuj każdą prośbę w SignPath. Skrypt tools/repack.py osadza podpisane składniki w instalatorach. Po drugim podpisie tools/shipping.py oblicza sumę gotowego Wallfice-Instaluj.exe, sprawdza zamrożone sumy dziewięciu części i buduje kreator. Po trzecim podpisie porównuje pliki wyjęte z kreatora z manifestem i kodem. Archiwum przenośne zawiera podpisany program.
5. Na jednorazowych Windows sprawdź nazwy, wersje, certyfikat, zaufanie i znacznik czasu. Pięć zadań dostarcza oddzielne sumy plików do tools/assemble_verified.py. Próba USB zaczyna się od skopiowania samego instalatora, ponieważ tag publiczny jeszcze nie istnieje. Po publikacji osobno sprawdź pobranie wszystkich dziesięciu plików do pustego folderu. Artefakt Wallfice-3.0.0-zweryfikowany pozostaje oddzielony od publikacji. Pełna ścieżka w usłudze nie została jeszcze przetestowana.
6. Zanim udostępnisz instalator, sprawdź instalowanie, aktualizowanie, uruchamianie, działanie bibliotek zewnętrznych oraz odinstalowanie na czystym Windows 11 z włączoną ochroną. Zasady komputera zarządzanego przez szkołę mogą nadal ograniczać uruchomienie. [Dokumentacja Microsoft](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/code-signing-for-smart-app-control)


## Zasady przy pierwszym podpisanym wydaniu

Po otrzymaniu dostępu uzupełnij sekcję Code signing policy i stronę wydania o wymagane przez [fundację](https://signpath.org/terms) wskazanie dostawcy podpisu i wystawcy certyfikatu. Potwierdź role w zespole oraz odnośnik do prywatności. Beta 1 pozostanie oznaczona jako niepodpisana. Dla podpisanego wydania utwórz nowy tag i oddzielne sumy kontrolne.
