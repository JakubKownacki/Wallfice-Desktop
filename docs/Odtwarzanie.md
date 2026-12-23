# Odtworzenie prób Wallfice 3.0.0 RC2

[Instrukcja dla użytkowników](Instrukcja.md) · [Testy zmian w RC2](TESTY.md) · [Wyniki](RELEASE.md) · [Budowanie instalatorów](BUILD.md)

Na osobnym profilu uruchom testy opisane w [scenariuszach RC2](TESTY.md). W kodzie sprawdza je również [test dziewięciu zmian](../tests/test_three_rounds.py). Pełny przebieg na Windows pobiera publiczne pliki z GitHub Releases. Odpowiada za to [verify-3.yml](../.github/workflows/verify-3.yml).

## Archiwum procedury dla dawnej paczki źródeł

Poniższe identyfikatory, ścieżki i wyniki dotyczą historycznego archiwum. Do odtworzenia RC2 użyj powyższych odnośników.

Archiwum repozytorium zawiera pojedynczy katalog Wallfice z plikami źródłowymi i ukrytym katalogiem .git. Otwórz rozpakowany katalog jako lokalne repozytorium. Nie ma ustawionego serwera docelowego. Historia gałęzi work/wallfice zawiera punkt cf15dbd z repozytorium JakubKownacki/Wallfice-Desktop i zmiany odtworzone z późniejszego archiwum. Lokalne identyfikatory ponownie zastosowanych zmian mogą różnić się od identyfikatorów w dawnych notatkach. O zgodności zawartości świadczy skrót drzewa 04244bd6b969a114c35ee4228ae68acd83f0715e po odtworzeniu trzech zmian. Nazwa produktu pozostaje Wallfice. Numer w instalatorze obsługuje zgodność techniczną.

Wszystkie polecenia wykonano z katalogu głównego projektu w testowym środowisku linuksowym. Przygotowanie bibliotek i zestawu Windows opisano w BUILD.md. Do ponownego zbudowania własnego instalatora potrzebny jest również zaufany plik bazowy zgodny z narzędziem tools/usb_candidate.py. Nie przechowujemy silników ani wielogigabajtowych modeli w Git. Do prób potrzebny jest odrębny katalog roboczy, Python z lokalnymi bibliotekami aplikacji, pytest, PySide6, Playwright, Chromium, eSpeak NG oraz 7-Zip. Test skryptu instalatora wymaga dodatkowego wolnego miejsca na kopię modeli.

Poniższy przykład zakłada, że zmienne USB, CHECK, CHROME, SERVER i MODEL zawierają bezwzględne ścieżki do kompletu na pendrivie, nowego katalogu pracy, przeglądarki, zweryfikowanego linuksowego llama-server i scalonego GGUF. Nie wskazuj profilu użytkownika. Przygotowanie brakujących zależności deweloperskich może wymagać internetu.

```bash
set -eu
export PYTHONPATH="$PWD/src:$PWD"
export QT_QPA_PLATFORM=offscreen
export WALLFICE_HOME="$CHECK/profil"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
mkdir -p "$CHECK/dowody"
E="$CHECK/dowody"
python tools/prepare.py --models-only
python scripts/windows/demo_data.py
python scripts/review/fixtures.py
python scripts/review/legacy_fixture.py
python scripts/review/suite.py "$E/suite" --jobs 3 > "$E/suite.log"
python -I scripts/review/check.py
python -I scripts/review/beta_inventory.py
python scripts/windows/test_components.py -v
python scripts/review/test_installation.py -v
python scripts/review/history_check.py > "$E/history.log"
python scripts/review/resources.py > "$E/resources.log"
python tools/usb_candidate.py "$USB" > "$E/payload-checked.log"
python tools/media_models.py "$USB" > "$E/packs.log"
python scripts/review/site_catalog.py --check
python tools/hosting.py "$USB" "$CHECK/www"
mkdir -p "$E/hosting"
python scripts/review/hosting_check.py "$CHECK/www" "$USB" "$CHROME" "$E/hosting" > "$E/hosting.log"
python tools/usb_check.py "$USB" "$CHECK/www/htdocs/wallfice/SHA256SUMS.txt" "$CHECK/Sprawdz-pendrive.html"
python scripts/review/check_portable.py "$CHECK/Sprawdz-pendrive.html" "$USB" "$CHROME" "$E" > "$E/portable.log"
```

Skrypt beta_inventory sprawdza jedynie historyczny wykaz. Bieżące zestawienie generuje kit_inventory.py z manifestów wydobytych z bieżącego EXE. Nie wykonuj nieznanego instalatora ani nie uruchamiaj testów na danych prywatnych. Dla tej kompilacji katalog programu po rozpakowaniu przez 7-Zip ma nazwę $_26_. W poleceniach poniżej jest odnajdywany przez manifest.

```bash
7z x -y "$USB/Wallfice-Instaluj.exe" -o"$CHECK/rozpakowany"
P=$(dirname "$(find "$CHECK/rozpakowany" -name offline-sha256.json -print -quit)")
test -f "$P/components.py"
export PYTHONPATH="$P/src:$PWD" PYTHONDONTWRITEBYTECODE=1
python -c 'import wallfice; print(wallfice.__file__)'
python scripts/review/resources.py "$P" > "$E/payload-resources.log"
python scripts/review/kit_inventory.py "$P" "$E" > "$E/inventory.log"
python scripts/review/install_parts.py "$P" "$USB" > "$E/assembly.log"
python -m pytest -q tests/test_wallfice_review.py tests/test_connected.py tests/test_connected_projects.py > "$E/payload-suite.log"
cp "$USB"/Wallfice-Mowa.00? "$P/speech/"
python scripts/review/pack_check.py "$E" > "$E/company.log"
mkdir -p "$E/media-usb"
python scripts/review/media_check.py "$E/media-usb" > "$E/media-usb.log" 2>&1
cp -r "$E/media-usb/Napisy – polski" "$E/"
python scripts/review/gallery_check.py "$E" > "$E/gallery.log" 2>&1
python scripts/review/crash_check.py > "$E/crash.log" 2>&1
python scripts/review/recovery_check.py "$E" /dev/shm > "$E/recovery.log" 2>&1
export WALLFICE_CAPTURE="$E"
WALLFICE_FILTER=1 python scripts/review/catalog_walk.py final > "$E/walk3.log" 2>&1
WALLFICE_CAPTURE="$E/verified" python scripts/review/catalog_walk.py dark > "$E/walk4.log" 2>&1
WALLFICE_CAPTURE="$E/verified" python scripts/review/catalog_walk.py contrast > "$E/walk5.log" 2>&1
python scripts/review/file_cases.py "$E" > "$E/file-cases.log" 2>&1
for s in 1 1.25 1.5 2
do
  QT_SCALE_FACTOR=$s python scripts/review/layout.py "$E/layouts" > "$E/layout-$s.log" 2>&1
done
python scripts/review/site_check.py "$E/web-check" "$CHROME" > "$E/site-check.log"
python scripts/review/site_variants.py "$E/sites-usb" "$CHROME" > "$E/sites-usb.log"
python scripts/review/ai_series.py "$SERVER" "$MODEL" "$E" > "$E/ai-series.log"
python scripts/review/book_roundtrip.py "$E/chapters" > "$E/roundtrip.log"
"$(dirname "$SERVER")/llama-bench" -m "$MODEL" -t 2,4,6,8 -ngl 0 -r 2 -p 128 -n 48 -o json > "$E/bench.json"
```

Sprawdź kody procesów w ai-series.log i jakość wyników ręcznie. Ocenę autorstwa i poprawności tekstu wykonuje człowiek. Nie kopiuj oceny poprzednich prób do nowego wydania bez ponownego sprawdzenia zakresów. recovery_check.py zakłada, że /dev/shm ma odmienny identyfikator systemu plików. Tryb Qt offscreen ogranicza miarodajność pomiaru dla Windows.

Po weryfikacji wyników odtwórz listy w docs i przewodnik w nowym katalogu. Zrzuty przedstawiają wyłącznie profile testowe.

```bash
python scripts/review/review_matrix.py "$E"
python scripts/review/manual.py "$E" "$CHECK/Wallfice-przewodnik.html"
python scripts/review/check_manual.py "$CHECK/Wallfice-przewodnik.html" "$CHROME" "$E"
```

## Wymagane próby na Windows

Do każdej próby zachowaj sumę zestawu, wydanie systemu, informacje o sprzęcie, godzinę, log i zrzut. Nie publikuj plików zawierających ścieżki użytkownika, klucze i treść prywatnych dokumentów.

1. Windows 10 oraz Windows 11 x64 na czystych maszynach. Odłącz sieć. Uruchom niezmieniony instalator zwykłym kontem, używając danych testowych. Przetestuj przerwany zestaw i odmowę dla podmiany pliku na osobnej kopii. Nie dezaktywuj ochrony systemu.
2. Zweryfikuj uruchomienie przez skrót, polskie znaki w ścieżkach, dostępność z klawiatury, DPI, wyszukiwanie i zamknięcie w trakcie pracy. Powtórz wszystkie 16 prób z Raport.md w systemie docelowym. Nie otwieraj odzyskanego pliku bez sprawdzenia źródła.
3. Porównaj profile i sumy dokumentów przed aktualizacją, po naprawie oraz po usunięciu programu. Przetestuj odtworzenie odrębnej kopii na drugim komputerze. Zachowaj nienaruszone oryginały. Powtórz próby dla podpisanych plików przed publikacją.
