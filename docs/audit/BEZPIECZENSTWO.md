# Bezpieczeństwo, pochodzenie składników i podpis

> **Archiwum.** Ten materiał opisuje wcześniejsze prace. [Aktualne wydanie 3.0.0 RC2](../RELEASE.md) · [Instrukcja](../Instrukcja.md) · [Galeria](../Galeria.md)

## Wyniki kontroli

| Kontrola | Wynik i ograniczenie |
| --- | --- |
| Historia repozytorium | Do bazowego HEAD sprawdzono 16 commitów i 487 unikalnych obiektów blob. Nie znaleziono obsługiwanych nazw prywatnych plików ani trafień wzorców znanych tokenów i kluczy. Skan nie dowodzi braku wszystkich poświadczeń, nie rozpakowywał rekurencyjnie archiwów i nie obejmuje innych gałęzi. |
| Zależności | pip-audit dla 28 przypiętych wersji Pythona zwrócił 0 znanych podatności i 0 pominiętych pozycji. Dotyczy informacji w bazie użytej w dniu badania. Nie obejmuje kodu natywnego osadzonego w kołach, systemu, modeli, narzędzi CI ani całego łańcucha dostaw. |
| Zapis, import i archiwa | Sprawdzono próbki błędnego formatu, przerwanie zapisu, konflikt nazw, ścieżki archiwum, granice projektu i odwołane prawa. Przerwanie zapisu symulowano przez błąd systemowy. Nie zapełniano rzeczywistego dysku. |
| Lokalność | Testy obejmują reguły sieciowe, zakres dozwolonych źródeł i brak samodzielnej wysyłki w badanych ścieżkach. Brak pełnego przechwytywania ruchu procesów potomnych. Nie otwierano prywatnych skrzynek. Nie skanowano katalogów osobistych. |
| Gmail i WWW | Parowanie jednorazowe z serwerem lokalnym, kontrola stanu OAuth, testy izolacji projektów oraz podgląd strony w sandbox. Rzeczywista usługa Google, odwołanie uprawnień na koncie i działanie na sprzęcie użytkownika pozostają otwarte. |
| Integralność | Porównanie treści pakietu po rozpakowaniu, sumy SHA-256 pobrań, kontrola rozbieżności manifestu i testy niepoprawnych składników. Skrót sumy kontrolnej nie uwierzytelnia wydawcy. Nie przeprowadzono aktualizacji systemowej ani testu SmartScreen. |

## Prawa do dystrybucji

Utrzymano GPLv3 dla kodu projektu zgodnie z LICENSE. Zachowano [historyczny SBOM bety](../../releases/v1.2.1-beta.1.cdx.json). [SBOM kandydata](candidate.cdx.json) ma 43 pozycje i jawnie niepełną kompozycję. Porównuje sumy 32 pobieranych składników, uwzględnia model opcjonalny, słownik, dane OCR, zasoby i manifest. [Pakiety](pakiety.csv) podają wersje, skróty, źródła i pliki licencyjne 28 kół Windows. Pokrycie nie obejmuje osobnego wyliczenia każdego komponentu zlinkowanego w bibliotekach DLL.

- W historii występują trzy pliki MP3. W aktualnej ścieżce Fali są trzy WAV. W katalogu przykładów napisów znajdują się dwa MP4. Potrzebne jest archiwum pochodzenia i uprawnień do nagrań. Historycznych MP3 nie przywracano do pakietu.
- W tools/graphics.zip są 104 maski i 56 grafik WWW. Utrzymano licencję Lucide wraz z informacją o Feather. Własny Clock daje 105 masek. Dla logo, ICO, materiału probny-naklad.jpg, ilustracji, okładek lub innych grafik wytworzonych z tych plików wymagane jest potwierdzenie pochodzenia. Baseline nie zawiera osobnego zestawu weryfikowalnych umów z autorami. Nie stwierdzono na tej podstawie naruszenia. Do wyjaśnienia praw wstrzymano udostępnienie instalatora RC1 w GitHub Releases.
- Pakiet av zawiera avcodec, libx264 i libx265. W pillow_heif stwierdzono libheif, libde265 i libx265. Są pobierane podczas instalacji. Wymagają kontroli konfiguracji, odpowiadających źródeł, ograniczeń kodeków i przekazania wymaganych informacji. [Warunki FFmpeg](https://ffmpeg.org/legal.html) zależą od użytej konfiguracji. Nie wydano opinii o globalnej zgodności.
- CPython ma własny plik runtime/LICENSE.txt i warunki dotyczące Microsoft Distributable Code. Sprawdzić również pochodzenie kopii msvcp140.dll z PySide6 i pozostałe runtime DLL. Nie przypisano im licencji GPL. Nie dołączano pakietu Office ani czcionek systemu Windows.
- [spylls 0.1.7](https://pypi.org/project/spylls/0.1.7/) ma rozbieżne oznaczenia MIT oraz MPL 2.0. Opis wydania i tekst dołączony do wheel wskazują MPL 2.0. W SBOM kandydata wpisano MPL-2.0 z zastrzeżeniem, historycznej bety nie zmieniono. Wymagane potwierdzenie u opiekuna.
- Dołączono NOTICE i THIRD-PARTY-NOTICES.md. Nie potwierdzono pełni praw do rozpowszechniania. Konsultacja prawna powinna objąć także licencje słowników, modelu i bibliotek multimedialnych w dokładnie wybranych wersjach.

## SignPath Foundation

Sprawdzono [warunki programu](https://signpath.org/terms), deklarację ról w README, dwie konfiguracje XML, ręczny proces podpisu, odwołania do artefaktów i kontrolę ich zawartości. Program wymaga m.in. odpowiedniej licencji, utrzymania projektu, istniejącego wydania, dokumentacji i kontroli źródeł. Zakres wniosku powinien obejmować tylko własne binaria projektu. Należy udokumentować zgodność modelu pobierania zależności oraz dołączanych bibliotek z wymaganiami programu.

Repozytorium informuje o złożeniu wniosku. Brak niezależnego potwierdzenia akceptacji, konfiguracji organizacji, zatwierdzających, zabezpieczeń kont i wydania certyfikatu. Nie odczytywano sekretów CI. Lokalny EXE, program startowy i deinstalator mają pusty katalog certyfikatów PE. Nie uruchomiono procesu podpisu. Nie przewidujemy wyniku oceny SmartScreen.

## GitHub i bramki wydania

Zmieniono kontrolę repozytorium i proces przed ręcznym podpisywaniem. Pełny przebieg obejmuje składnię, kontrolę historii i SBOM, testy integralności, bezpieczeństwo zależności, dane testowe, rozszerzenie Gmail, Qt i regresje. Osobny test Windows ma sprawdzać także zainstalowane zasoby i scenariusze kandydata. Błędy propagują się do wyniku zadania. Nie zmieniano ustawień ochrony gałęzi. Stan testów po wysłaniu kodu można odczytać w [Actions](https://github.com/JakubKownacki/Wallfice-Desktop/actions?query=branch%3Arelease%2Ffinal-candidate).

**Migracja w CI.** [Generator](../../scripts/review/legacy_fixture.py) używa wyłącznie publicznego przykładu LT-4. Tworzy odrębną bazę z 33 tabelami na podstawie [schematu wersji 3](../../scripts/review/schema_v3.sql). Dane historycznego profilu nie są przesyłane. Generator nie nadpisuje pliku już obecnego na dysku. W teście kontrolowane są rzeczywista migracja do wersji 11 i integralność SQLite.
