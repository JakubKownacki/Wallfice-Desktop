# Wallfice 1.3.3 · materiały i komponenty zewnętrzne

Szczegóły wersji, autorów i źródeł zawierają [wykaz zależności](docs/Zaleznosci.md), katalog docs/licencje, runtime/LICENSE.txt i metadane dist-info po instalacji. Plik components.json zawiera adresy i sumy pobieranych komponentów. Zachowaj te informacje z aplikacją.

- GPLv3 dotyczy kodu projektu. Własne warunki mają m.in. CPython i biblioteki uruchomieniowe Microsoft. Zachowano oryginalny plik licencji interpretera.
- Qt, PySide6 i Shiboken pozostają oddzielnymi bibliotekami. Dołączone informacje prawne i kod źródłowy wskazany w wykazie zależności służą również użytkownikom modyfikującym te biblioteki.
- Pakiet ikon zawiera zasoby Lucide. Zobacz licencje dla Lucide i Feather. Nowa maska Clock jest własnym rysunkiem geometrycznym przygotowanym dla Wallfice na warunkach projektu.
- Dla spylls 0.1.7 zachowano tekst MPL 2.0 z pakietu. Deklaracja MIT w metadanych wymaga wyjaśnienia u dostawcy. Nie traktuj jej jako rozstrzygającej.
- PyAV, FFmpeg, x264, x265, HEIF, LAME i biblioteki towarzyszące wymagają kontroli warunków konkretnych kompilacji, w tym dostępności odpowiadających źródeł. Sama licencja modułu Pythona nie opisuje ich wszystkich.
- Przed publiczną dystrybucją trzeba udokumentować prawa do grafik WWW, znaku, okładek i nagrań oraz zamknąć kontrolę komponentów natywnych. Wykaz nie stanowi zgody na redystrybucję.

## Informacje o zasobach

Krajobraz jeziora wygenerowano na potrzeby Wallfice przy użyciu OpenAI. Ikony dokumentów i ich gradienty rysuje kod Wallfice. Czcionki interfejsu pochodzą z systemu. Dystrybucja Full przewiduje niezmieniony model Qwen3-4B-Instruct-2507 Q4_K_M od Unsloth, opisany w docs/Zaleznosci.md. Podział na części nie zmienia wag. Atrybucję i licencję Apache 2.0 należy przekazać razem z kompletem.

## Dodatkowe pakiety językowe na USB

* Zestawy Argos Open Tech, https://github.com/argosopentech/argospm-index, udostępnione jako MIT lub CC0 według odpowiedzi opiekuna w https://github.com/argosopentech/argos-translate/issues/533. Używamy wag CTranslate2, słowników i tokenizatorów. Każda para zachowuje metadane oraz README z archiwum. Bez plików Stanza. Źródła i SHA-256 podaje tools/media-lock.json.
* eSpeak NG i dane głosowe, autorzy projektu eSpeak i eSpeak NG, GPL-3.0-or-later, https://github.com/espeak-ng/espeak-ng. Treść GPLv3 w LICENSE. Biblioteka Windows x64 i katalog danych pochodzą z espeakng-loader 0.2.4, https://github.com/thewh1teagle/espeakng-loader, dodatkowy tekst MIT w docs/licencje/espeakng-loader.txt. Nie dołączamy głosów MBROLA.
* Sejf wykorzystuje istniejącą bibliotekę cryptography. Informacje o licencjach zainstalowanych pakietów pozostają w runtime/Lib/site-packages.

Zestaw do oceny. Przed publiczną dystrybucją trzeba udokumentować komplet odpowiadających źródeł i warunki każdego modelu i składnika natywnego, w tym silnika mowy oraz zależności wskazanych w dotychczasowym audycie.

### DM Sans

Copyright 2014 The DM Sans Project Authors (https://github.com/googlefonts/dm-fonts).
Czcionki interfejsu DM Sans Regular i Bold są rozpowszechniane na licencji SIL Open Font License 1.1. Pełny tekst zawiera plik `src/wallfice/resources/DMSans-OFL.txt`.

## Głosy do pracy offline

W wydaniu 1.3.3 dla Windows polski głos Gosia, silnik Piper i jego zależności są dołączone w speech/piper. Pliki licencji są w oryginalnych archiwach .whl, a karta modelu i opis repozytorium (MIT) w speech/piper/legal. Dodatkowe głosy są pobierane za zgodą użytkownika do models/piper. Wersje i SHA-256 określa src/wallfice/office/voice_assets.py.

* [Piper TTS 1.9.2](https://pypi.org/project/piper-tts/1.9.2/) od OHF-Voice, GPL-3.0, wraz z komponentami i danymi wymowy wskazanymi w archiwum. [Źródła](https://github.com/OHF-Voice/piper1-gpl) · [Archiwum źródłowe 1.9.2](https://files.pythonhosted.org/packages/00/f2/633a801ee423c0d8c37f7e18ef9499c1b4fd86bd17e67bcfd4c4801a69e4/piper_tts-1.9.2.tar.gz).
* [ONNX Runtime 1.32.0](https://pypi.org/project/onnxruntime/1.32.0/) od Microsoft, MIT, wraz z powiadomieniami o zależnościach. Zależności z PyPI obejmują flatbuffers 26.12.11, packaging 26.4, pathvalidate 3.3.1 i protobuf 7.37.1.
* [Piper Voices, wersja 6992629](https://huggingface.co/rhasspy/piper-voices/tree/6992629d6fdfcf57cbf19cae34e747a532a390f6). W kartach modeli Gosia i Darkman (PL), Davefx (ES) oraz Thorsten (DE) wskazano zbiory danych CC0. Głos Alba (EN) wykorzystuje [zbiór Uniwersytetu w Edynburgu](https://datashare.ed.ac.uk/handle/10283/3270) na [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Modele pobierane są bez zmian. Karty opisują zbiory treningowe.

## Zdjęcia
- rawpy 0.25.1 (MIT) wraz z LibRaw. https://github.com/letmaik/rawpy
- opencv-python-headless 4.13.0.92 (opakowanie MIT, OpenCV Apache-2.0). https://github.com/opencv/opencv-python
Zachowaj teksty licencji i informacje o składnikach dostarczone z pakietami binarnymi.

* Windows zawiera współdzieloną bibliotekę LibRaw (LGPL 2.1, zobacz LICENSE.LibRaw wewnątrz rawpy). [Źródła i informacje o kompilacji](https://github.com/letmaik/rawpy/tree/v0.25.1). Wydanie zachowuje dołączone informacje o licencjach. Komponent wideo FFmpeg z koła OpenCV jest pominięty. Multimedia obsługuje PyAV.
* [U²-NetP](https://github.com/xuebinqin/U-2-Net) autorstwa Xuebin Qin i współautorów, Apache License 2.0. [Informacja autora o wagach](https://github.com/xuebinqin/U-2-Net/issues/208). Model w formacie [ONNX z rembg](https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx) dołączono bez zmian. SHA-256 `309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8`. Tekst licencji w photo/U2NET-License.txt. Nie dołączamy zbiorów treningowych.
