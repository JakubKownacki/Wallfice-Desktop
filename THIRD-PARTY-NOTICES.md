# Wallfice 3.0.0 · materiały i komponenty zewnętrzne

Szczegóły wersji, autorów i źródeł zawierają [wykaz zależności](docs/Zaleznosci.md), katalog docs/licencje, runtime/LICENSE.txt i metadane dist-info po instalacji. Plik components.json zawiera adresy i sumy pobieranych komponentów. Zachowaj te informacje z aplikacją.

- GPLv3 dotyczy kodu projektu. Własne warunki mają m.in. CPython i biblioteki uruchomieniowe Microsoft. Zachowano oryginalny plik licencji interpretera.
- Qt, PySide6 i Shiboken pozostają oddzielnymi bibliotekami. Dołączone informacje prawne i kod źródłowy wskazany w wykazie zależności służą również użytkownikom modyfikującym te biblioteki.
- Pakiet ikon zawiera zasoby Lucide. Zobacz licencje dla Lucide i Feather. Nowa maska Clock jest własnym rysunkiem geometrycznym przygotowanym dla Wallfice na warunkach projektu.
- Dla spylls 0.1.7 zachowano tekst MPL 2.0 z pakietu. Deklaracja MIT w metadanych wymaga wyjaśnienia u dostawcy. Nie traktuj jej jako rozstrzygającej.
- PyAV, FFmpeg, x264, x265, HEIF, LAME i biblioteki towarzyszące wymagają kontroli warunków konkretnych kompilacji, w tym dostępności odpowiadających źródeł. Sama licencja modułu Pythona nie opisuje ich wszystkich.
- Przed publiczną dystrybucją trzeba udokumentować prawa do grafik WWW, znaku, okładek i nagrań oraz zamknąć kontrolę komponentów natywnych. Wykaz nie stanowi zgody na redystrybucję.

## Zmiany w kandydacie 3.0.0

Krajobraz jeziora wygenerowano na potrzeby Wallfice przy użyciu OpenAI. Ikony dokumentów i ich gradienty rysuje kod Wallfice. Czcionki interfejsu pochodzą z systemu. Dystrybucja Full przewiduje niezmieniony model Qwen3-4B-Instruct-2507 Q4_K_M od Unsloth, opisany w docs/Zaleznosci.md. Podział na części nie zmienia wag. Atrybucję i licencję Apache 2.0 należy przekazać razem z kompletem.
