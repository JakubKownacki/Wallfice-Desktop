# Skład paczki Windows x64

## Wallfice 3.0.0.11

Składniki są odtwarzane z przypiętych źródeł i sprawdzane według SHA-256. Wersja Pillow 13.0.0 pozostaje przedmiotem kontroli GHSA-rr9w-vmjp-9cg9. Brak modułów ImageMath i _imagingmath w dystrybucji ogranicza zakres ekspozycji. Kontrola wersji pozostaje otwarta. Brak zatwierdzonego odstępstwa.

W interfejsie aplikacji użyto DM Sans w odmianach Regular i Bold. Pliki i [licencja SIL Open Font License 1.1](../src/wallfice/resources/DMSans-OFL.txt) są w katalogu zasobów. [Lista zmian i kontrola zależności](RELEASE.md) · [Manifest USB](../releases/usb-3.0.0.json).

W kompilacji 3.0.0.11 zaktualizowano Qt, PySide6 i Shiboken do 6.12.1. Nadal trwa kontrola [CVE-2026-124650](https://www.qt.io/blog/security-advisory-cve-2026-124650-qt). Aplikacja rejestruje tylko dwa własne pliki DM Sans po potwierdzeniu SHA-256. Należy sprawdzić wydanie z poprawką producenta przed zakończeniem przeglądu.

## Instalator internetowy 3.0.0

Instalator Online zawiera kod Wallfice na GPLv3, program startowy, instrukcje, zasoby, licencje oraz oficjalną dystrybucję osadzoną CPython 3.13.17 dla Windows x64. W pakiecie zachowano runtime/LICENSE.txt i warunki dostawców. Zmieniono konfigurację ścieżek Pythona i dodano qt.conf. Instalator powstaje przy użyciu [NSIS](https://nsis.sourceforge.io/License). Kody i skrypty wydania znajdują się w [repozytorium](https://github.com/JakubKownacki/Wallfice-Desktop).

Oprogramowanie zawiera interpreter objęty licencją Python Software Foundation. Wiążące informacje dostawcy są w runtime/LICENSE.txt. Microsoft Distributable Code podlega osobnym ograniczeniom wskazanym w tym pliku. Nie wolno zmieniać jego oznaczeń prawnych, sugerować poparcia Microsoft, dystrybuować tego kodu do działania poza platformami Microsoft ani używać go w oprogramowaniu złośliwym, wprowadzającym w błąd lub niezgodnym z prawem.

## Poprawki w RC4

- [pypdf 7.4.2](https://pypi.org/project/pypdf/7.4.2/) zawiera poprawkę [CVE-2026-150312](https://github.com/py-pdf/pypdf/security/advisories/GHSA-vxwm-8m4v-3m2w).
- Pillow 13.0.0 pochodzi z oficjalnego pakietu dla Windows x64. Instalatory i ZIP pomijają nieużywany moduł PIL.ImageMath oraz rozszerzenie PIL._imagingmath, którego dotyczy [CVE-2026-137940](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9). Wersja źródłowa instalowana bezpośrednio przez pip może zawierać ten moduł. Ostrzeżenie audytu wersji pozostaje widoczne do aktualizacji Pillow.

## Składniki instalowane od dostawców

Instalator Online pobiera 28 pakietów z PyPI, silnik llama.cpp oraz trzy pakiety modeli. Składniki są weryfikowane przed rozpakowaniem. Dokładne adresy, sumy SHA-256 i listę pobranych plików zawiera components.json. Qt i PySide6 (LGPLv3), FFmpeg oraz biblioteki x264 i x265 pobierają się podczas instalacji. EXE ich nie zawiera. Program korzysta z osobnych bibliotek, które można wymieniać. W katalogu docs/licencje znajdują się teksty licencji. Szczegóły pozostałych licencji zawierają katalogi dist-info. Wydanie nie wprowadza ograniczeń wykonywania prawa do modyfikacji i debugowania bibliotek na zasadach ich licencji.

 Interpreter oraz biblioteki Qt są osobnymi, wymiennymi plikami w folderze runtime. Źródła aplikacji ładowane są z src. Skrypt tools/prepare.py pobiera składniki od dostawców i sprawdza ich sumy SHA-256.

| Składnik | Wersja | Dystrybucja lub kod źródłowy |
| --- | --- | --- |
| CPython | 3.13.17 | https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip |
| Qt | 6.12.1 | https://download.qt.io/archive/qt/6.12/6.12.1/single/ |
| PySide6 Essentials, shiboken6 | 6.12.1 | https://pypi.org/project/PySide6-Essentials/6.12.1/ oraz https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.12.1 |
| pypdf | 7.4.2 | https://pypi.org/project/pypdf/7.4.2/ |
| python-pptx | 1.0.2 | https://pypi.org/project/python-pptx/1.0.2/ |
| python-docx | 1.2.0 | https://pypi.org/project/python-docx/1.2.0/ |
| lxml | 6.2.1 | https://pypi.org/project/lxml/6.2.1/ |
| typing-extensions | 4.16.0 | https://pypi.org/project/typing-extensions/4.16.0/ |
| PDFium / pypdfium2 | 5.13.0 (pypdfium2) | https://pypi.org/project/pypdfium2/5.13.0/ |
| pdfplumber, pdfminer.six | 0.11.9, 20251230 | https://pypi.org/project/pdfplumber/0.11.9/ |
| XlsxWriter | 3.2.9 | https://pypi.org/project/XlsxWriter/3.2.9/ |

OCR korzysta z lokalnej biblioteki tesserocr 2.13.0 z Tesseractem 5.5.4 i Leptonicą 1.87.0. Wersja przenośna zawiera oficjalny wheel cp313-win_amd64 z PyPI i jego biblioteki DLL. Dane językowe pol i eng pochodzą z tessdata_fast, rewizja 87416418657359cb625c412a48b6e1d6d41c29bd. Pliki językowe znajdują się w src/wallfice/resources/tessdata, a ich licencja w docs/licencje/ocr. Źródła dystrybucji: https://pypi.org/project/tesserocr/2.13.0/ i https://github.com/tesseract-ocr/tessdata_fast.

Pakiety zależne czytnika tabel obejmują Pillow, charset-normalizer, cryptography, cffi i pycparser. Numery wersji i informacje dystrybucyjne znajdują się w katalogach dist-info.

Dołączone informacje o licencjach są w runtime/LICENSE.txt, runtime/Lib/site-packages w metadanych poszczególnych pakietów oraz w docs/licencje. Paczka zawiera wariant Qt i PySide6 z publicznej dystrybucji PyPI, ładowany dynamicznie.

## Lokalne AI w wersji 0.3

Dołączony **llama.cpp b8075** (commit zaczynający się od cceb1b4e3) pochodzi z wydania CPU dla Windows x64. Folder engine zawiera llama-server.exe, biblioteki GGML, llama, mtmd, OpenMP oraz biblioteki uruchomieniowe Microsoft dostarczone z pierwotnym środowiskiem. Serwer ładuje dostępny wariant CPU i nasłuchuje na 127.0.0.1. Kod i licencja MIT projektu są dostępne w przypiętej wersji. Dołączone informacje o licencjach znajdują się w docs/licencje/llama. Archiwum źródłowe dystrybucji binarnej miało SHA-256 4490222578160a1e52bf0b13f212d7fbe33b14ae9dc58bf387550cf1ae11fa34.

- [Wydanie b8075 i binaria dostawcy](https://github.com/ggml-org/llama.cpp/releases/tag/b8075)
- [Instrukcja serwera dla b8075](https://github.com/ggml-org/llama.cpp/blob/b8075/tools/server/README.md)
- [Kod źródłowy silnika](https://github.com/ggml-org/llama.cpp/tree/b8075)

Model Qwen3-4B-Instruct-2507 pochodzi z projektu Qwen. Kwantyzację GGUF Q4_K_M udostępnia Unsloth. Wagi są objęte licencją Apache 2.0. Tekst licencji znajduje się w docs/licencje/Qwen-Apache-2.0. Pobierany plik ma 2 497 281 120 bajtów. Rewizja to 1e1094e82febb22ad75c2802fc1cbc94c74f8481, SHA-256 to 3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597.

- [Karta oryginalnego modelu Qwen](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507)
- [Dokładny plik GGUF](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/blob/1e1094e82febb22ad75c2802fc1cbc94c74f8481/Qwen3-4B-Instruct-2507-Q4_K_M.gguf)

## Pulpit 0.5

XLSX czyta openpyxl 3.1.5 z et_xmlfile 2.0.0. Paczki i licencje znajdują się w runtime/Lib/site-packages. Czytnik zwraca zapisane wartości komórek; nie wykonuje makr ani nie przelicza formuł. IMAP, TLS, CSV i obsługa lokalnego indeksu korzystają z bibliotek dostarczonych z Pythonem.

## Edytor Word w wersji 0.20

Podgląd i druk korzystają z modułu QtPrintSupport w tej samej wersji PySide6 Essentials 6.12.1 co pozostałe widżety. Korektę pisowni wykonuje czysto pythonowy spylls 0.1.7 (licencja w licencje/spylls.txt). Polski słownik Hunspell pochodzi z materiałów SJP dystrybuowanych z phunspell 0.1.6. Informacje autora i warunki słownika są w src/wallfice/resources/slownik/README_en.txt.

## Ikony edytora Word 0.21

Piktogramy wstążki pochodzą z projektu Lucide. Licencje i informacje autorów znajdują się w pliku licencje/Lucide.txt.

## Dom i multimedia w RC4

- Pillow HEIF 1.9.0 i biblioteki obrazu z koła Windows. Teksty dostawcy są w folderze licencje oraz pillow_heif-1.9.0.dist-info.
- PyAV 19.1.0 z bibliotekami FFmpeg i kodekami z koła Windows, w tym x264. Lameenc 1.9.0 koduje MP3. Lista plików binarnych jest w av.libs w dystrybucji. Wersje i sumy kontrolne pakietów zawiera tools/wheels.txt.
- Projekty źródłowe są dostępne pod adresami https://github.com/bigcat88/pillow_heif, https://github.com/PyAV-Org/PyAV, https://github.com/PyAV-Org/pyav-ffmpeg, https://ffmpeg.org/, https://www.videolan.org/developers/x264.html, https://github.com/chrisstaite/lameenc i https://lame.sourceforge.io/.
- Przed ewentualną redystrybucją pełnego katalogu zainstalowanego programu trzeba zweryfikować warunki kodeków i zapewnić materiały źródłowe odpowiadające konkretnym kompilacjom. Repozytorium zawiera kod Wallfice i instrukcje pobrania binariów. Nie zawiera pełnego kodu źródłowego bibliotek zewnętrznych.

## Nagrania i napisy w wersji 1.2

Modele są pobierane przez instalator i wykorzystywane lokalnie. Podczas budowania wydania skrypt sprawdza ich sumy SHA-256 z pliku speech/SHA256SUMS.

- Whisper Small, model OpenAI w kwantyzacji q5_1 z repozytorium https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-small-q5_1.bin (plik bez dalszej modyfikacji). Silnik whisper.cpp przez pywhispercpp 1.5.1. Teksty licencji MIT znajdują się w docs/licencje i metadanych pakietu.
- Tłumaczenia OPUS-MT. Autorzy Jörg Tiedemann i Santhosh Thottingal, „OPUS-MT — Building open translation services for the World”, EAMT 2020. Paczki Argos Translate 1.9 z https://argos-net.com/v1/translate-pl_en-1_9.argosmodel oraz https://argos-net.com/v1/translate-en_pl-1_9.argosmodel. Zachowane wagi, konfiguracja, słownik i informacje autorów. Pominięto katalogi stanza, podział zdań i tokenizację BPE obsługuje aplikacja. Oryginalny model na licencji CC BY 4.0, https://creativecommons.org/licenses/by/4.0/. Źródłowe informacje są w każdym folderze translate w speech.
- CTranslate2 4.9.3 (MIT), SentencePiece 0.2.3 (Apache 2.0), NumPy 2.3.5 i PyYAML 6.0.4. Podczas budowy pakiety Windows x64 dla Pythona 3.13 trafiają do scripts/windows/wheels. Wersje i informacje dostawców znajdują się w plikach dist-info. Plik msvcp140.dll w runtime to kopia biblioteki uruchomieniowej z PySide6.
- Próbki mowy wygenerowano lokalnie za pomocą eSpeak NG 1.52.0. Wersja programu dla użytkownika nie uruchamia eSpeak NG ani zewnętrznego ffmpeg.

## Zestawy testowe 3.0.0

Pakiet Offline zawiera rozpakowane składniki tych samych wersji. Manifest offline-sha256.json opisuje ich bajty, a components.json wskazuje źródła archiwów. Full dołącza powyższy model Qwen w pięciu częściach albo w całości. Wagi są opcjonalne dla edytorów. Niniejszy spis nie oznacza zatwierdzenia redystrybucji. Wymaga wyjaśnienia m.in. różnica między metadanymi spylls a jego plikiem licencji.

## Zintegrowane wydanie do oceny

Wallfice-Instaluj.exe wykorzystuje niezmieniony program rozruchowy i składniki Windows z instalatora offline o SHA-256 ff315b87dc2d7aae218c687ef2043fbad3c52409ef47aea9f2c9b10f50d16a19. Pliki źródłowe, skrypt sprawdzający oraz sumy są budowane ponownie. Wariant ten wymaga niezależnie od nazwy instalatora pięciu części Qwen lub pełnego zgodnego GGUF oraz czterech części Mowa. Zestaw nie pobiera brakujących składników.

Plik tools/media-lock.json określa źródła wejściowe. Program tools/media_models.py odtwarza z nich archiwa z kontrolą sum. Polecenie python tools/usb_candidate.py SCIEZKA_DO_BAZY KATALOG_USB buduje i ponownie rozpakowuje EXE. Wskaż bazowy instalator o powyższej sumie i folder zawierający sprawdzone części. Wymaga Pythona 3.12, NSIS i 7-Zip, dostępnych tylko na komputerze budującym. Wymagania dla użytkownika są w Instrukcja.md.
