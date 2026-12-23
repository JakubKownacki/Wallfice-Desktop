# Odtworzenie audytu Wallfice 1.2.1

> **Archiwum.** Ten materiał opisuje wcześniejsze prace. [Aktualne wydanie 3.0.0 RC2](../RELEASE.md) · [Instrukcja](../Instrukcja.md) · [Galeria](../Galeria.md)

Pracuj w nowym katalogu, na koncie testowym i bez prywatnej poczty. Pobierz pełną historię gałęzi z poprawkami RC1. Nie używaj płytkiej kopii do kontroli pochodzenia składników.

```bash
git clone --branch release/final-candidate https://github.com/JakubKownacki/Wallfice-Desktop.git
cd Wallfice-Desktop
```

## Środowisko testowe

Na Linuksie potrzebny jest Python 3.12 z venv, Git, Node z npm, biblioteki systemowe Qt, fonty DejaVu i do testów multimediów odpowiednie biblioteki natywne. Użyj pełnej historii Git do porównania historycznego SBOM. Poniższe polecenia wykonaj z głównego katalogu repozytorium. Zależności Linuksa mają wersje pakietów Windows. Sumy w pliku wheels.txt dotyczą wyłącznie kół Windows. Instalator weryfikuje je osobno.

```bash
set -eu
export QA="$(mktemp -d)"
python3 -m venv "$QA/env"
source "$QA/env/bin/activate"
export QT_QPA_PLATFORM=offscreen QT_MEDIA_BACKEND=ffmpeg PYTHONDONTWRITEBYTECODE=1
export WALLFICE_HOME="$QA/profile" PYTHONPATH="$PWD/src:$PWD"
cut -d' ' -f1 tools/wheels.txt > "$QA/pins.txt"
python -m pip install --only-binary=:all: -r "$QA/pins.txt" pytest
python -m pip check
python tools/prepare.py --models-only
python scripts/windows/demo_data.py
python scripts/review/fixtures.py
python scripts/review/resources.py
python -m compileall -q src tests scripts tools
python -I scripts/review/check.py
python -I scripts/review/beta_inventory.py
python scripts/review/history_check.py
python scripts/windows/test_components.py -v
python scripts/review/test_installation.py -v
```

Generator fixtures.py ma działać raz w pustym drzewie przykładów po demo_data.py. Zatrzymuje się zamiast nadpisywać istniejące wejścia. Do publicznych testów migracji służy generator fikcyjnych danych projektu LT-4 i utrwalona definicja schematu 3 z wersji 0.10. Generator odmawia nadpisania archiwum. Test sprawdza przeniesienie odręcznej korekty, szkicu, daty i czterech źródeł do schematu 11. Osobną próbę na oryginalnym przykładzie historycznym wykonano lokalnie podczas audytu. Nie kopiuj żadnego prywatnego profilu do repozytorium lub CI.

```bash
python scripts/review/legacy_fixture.py
python scripts/review/suite.py "$QA/results" --jobs 3
python scripts/windows/test_release.py
python scripts/qa11/roundtrip.py
python tests/scenariusz_desktop.py "$QA/desktop.png"
python tests/scenariusz_dostawy12.py "$QA/dostawy"
for s in 1 1.25 1.5 2; do
    QT_SCALE_FACTOR=$s python scripts/review/layout.py "$QA/layout"
done
taskset -c 0 python scripts/review/performance.py
python scripts/qa12/film.py "$QA/media"
python scripts/qa12/home.py
```

Skrypt suite.py wymaga nowego katalogu wyników. Każdy moduł ma osobny proces, profil, log, XML i limit czasu. Błąd modułu kończy serię kodem niezerowym. Porównanie wykonuje się z wcześniejszymi XML z audytu. Polecenie poniżej nadpisuje lokalne CSV w docs/audit.

```bash
python scripts/review/matrix.py "$KATALOG_XML_PRZED" "$QA/results"
```

## Integracje opcjonalne

```bash
npm install --prefix "$QA/dom" --ignore-scripts --no-fund --no-audit jsdom@26.1.0
NODE_PATH="$QA/dom/node_modules" python scripts/review/mail_check.py
python -m pip install playwright
python scripts/review/site_check.py "$QA/site" "$CHROMIUM"
WALLFICE_TEST_CHROMIUM="$CHROMIUM" python tests/scenariusz_telefon12.py "$QA/telefon.png"
python scripts/review/model_check.py "$LLAMA_SERVER" "$GGUF" "$QA/ai"
python tests/proba_z_modelem.py --silnik "$LLAMA_SERVER" --gguf "$GGUF" --raport "$QA/model.json" src/wallfice/resources/Oferta_*.pdf
```

CHROMIUM oznacza lokalną ścieżkę wykonywalną. Testy Gmail korzystają z lokalnego serwera na 127.0.0.1, token jest tymczasowy. Test telefonu wymaga Playwright. Próby AI wymagają sprawdzonych wcześniej binariów llama.cpp b8075 zgodnych z systemem i wag Qwen3-4B-Instruct-2507 zgodnych z src/wallfice/ai/engine.py. Zamknij inne serwery modelu. Pliki modelu nigdy nie trafiają do repozytorium.

Do kontroli wersji pakietów użyj w osobnym środowisku pip-audit z opcjami --disable-pip --no-deps --strict -r "$QA/pins.txt". Zapytania do rejestru ujawniają nazwy i wersje pakietów. Do niezależnej kontroli otwórz syntetyczne DOCX, XLSX i PPTX w LibreOffice. Sprawdź również wyniki po przeliczeniu i eksporcie przez soffice --headless --convert-to pdf.

## Instalator

W świeżym środowisku kompilacji wykonaj kroki z [BUILD.md](../BUILD.md), zachowując bieżącą gałąź i lokalne poprawki. Katalog out musi być nowy. Do budowy potrzebne są Zig 0.14.1, NSIS 3.11 i 7-Zip 25.01. Po wczytaniu tools/installer-tools.sh, instalacji tools/compiler.txt z kontrolą sum i ustawieniu ZIG wykonaj poniższe polecenia.

```bash
python tools/prepare.py
python tools/build.py
cp out/web/components.json out/files/
(cd out/files && sha256sum Wallfice-1.2.1-Windows-x64.exe components.json > SHA256SUMS.txt && sha256sum -c SHA256SUMS.txt)
python scripts/windows/inspect_install.py "$PWD/out/stage" "$PWD/out/files/components.json"
python scripts/review/candidate_inventory.py out/files docs/audit
```

Do uruchomienia z kodu po przygotowaniu zależności wystarczy python -m wallfice. Do bieżącego kandydata nie używaj skrótów z poprzednich instalacji. W szczególności nie instaluj na komputerze z jedyną kopią danych. Zbudowany EXE używa tego samego katalogu wersji co beta 1.2.1.

## Kontrola przed wydaniem

1. Na czystych, odrębnych maszynach Windows 10 i Windows 11 x64 wykonaj migawkę. Użyj zwykłego konta bez Office, Pythona i narzędzi deweloperskich. Sprawdź SHA-256 oraz stan podpisu. Nie omijaj zabezpieczeń Windows.
2. Przetestuj pobranie wszystkich pakietów, przerwanie transferu, ponowienie, ścieżki z polskimi znakami, wpis HKCU, skróty, start z menu, ponowne logowanie, pracę bez sieci po instalacji, druk i dźwięk. Porównaj pliki z components.json. Użyj osobnych kopii profili.
3. Na osobnej migawce zweryfikuj aktualizację beta 1, zachowanie danych po błędzie, eksport i odzyskanie niezapisanego dokumentu po przerwaniu procesu. Po deinstalacji porównaj sumy danych użytkownika.
4. Uruchom testy na rzeczywistym DPI, porównaj z pomiarami Qt i przeprowadź długą sesję. Windows Server w Actions nie zastępuje obu komputerów docelowych.
5. Oddzielnie domknij prawa do zasobów, konfigurację SignPath, przegląd binariów i zgodę na publikację. Podpisywanie ma własny ręczny workflow na main. Nic w procedurze lokalnej nie wymaga publikacji.
