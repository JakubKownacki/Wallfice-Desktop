# Wallfice 1.3.1

**Polski pakiet biurowy na Windows 10 i 11 x64.** Dokumenty, arkusze, prezentacje, PDF, fiszki i Studio WWW w jednym oknie. Bez konta i abonamentu. Po pobraniu pakietu instalacja i edytory działają bez internetu.

[Strona Wallfice](https://jakubkownacki.github.io/Wallfice-Desktop/) · [Wydania](https://github.com/JakubKownacki/Wallfice-Desktop/releases) · [Instrukcja](docs/Instrukcja.md) · [Prywatność](PRIVACY.md)

## Nowości w 1.3.1

**Użyj dalej** przekazuje plik lub treść otwartej karty do kolejnego narzędzia. Wynik znajdziesz także w ostatnich plikach projektu. Z wyceny przejdziesz do zlecenia, terminu w kalendarzu i lokalnego szkicu wiadomości z załącznikiem. [Jak to działa](docs/Instrukcja.md#użyj-dalej)


Wybierz **Dla firmy** przy pasku poleceń lub wpisz nazwę w **Ctrl+K**. W Pracowni znajdziesz Studio marki, Studio reklamy, Kalkulator wyceny, Centrum firmy, Aplikacje WWW, Studio produktu, Studio druku, Montaż reklamy, Lektor polski oraz Naprawę strony. Wbudowany lektor działa lokalnie. Głosy Piper można pobrać oddzielnie. Szczegóły w instrukcji.

**Film, napisy i lektor** łączy podgląd, napisy, lektora, grafikę i nagrania na osi czasu. Z poziomu filmu poprawisz zdjęcie lub usuniesz tło. Szkic i pliki robocze pozostają na komputerze.

Naciśnij **Ctrl+K** i wpisz „podpisz PDF”, „przetłumacz dokument”, „odnów stare zdjęcie”, „wyczyść głos” lub „wydrukuj broszurę”. Podpis jest grafiką. Tłumaczenie PDF tworzy kopię obrazową, a skan wymaga rozpoznania tekstu.

## Dotychczasowe funkcje

- Kliknij **Prezentacja** i od razu pisz na slajdzie. Generowanie z opisu uruchamiasz osobno przez **Zrób z AI**.
- Odczyt dokumentów działa w tle. Wallfice zapamiętuje szkice w projekcie. **Ctrl+S** zapisuje plik na dysku.
- W **Ustawienia → Prywatność → Usuń dane** możesz usunąć profil z tego komputera. Deinstalator również pozwala wybrać, czy zachować dane. Aktualizacja zachowuje profil.

## Pierwsze uruchomienie

Zamknij program i zachowaj kopię ważnych plików. Uruchom pobrany instalator EXE lub rozpakuj cały ZIP i otwórz **Wallfice.exe**. Obie wersje korzystają z lokalnego profilu na koncie Windows. Ręczne usunięcie folderu programu pozostawia profil na dysku.

Pakiet nie ma podpisu cyfrowego. Porównaj sumę SHA-256 pobranego pliku z sumą udostępnioną w wydaniu. Pozostaw ochronę Windows włączoną. Model Qwen do generowania dowolnych treści jest opcjonalny i pobierany oddzielnie. Wbudowane edytory działają bez niego.

## Dla programistów

Paczka **Wallfice-1.3.1-Zrodla.zip** zawiera również zasoby aplikacji. Budowę wydania z kodu, weryfikację plików i próby instalacji opisuje [procedura budowania dla Windows](.github/workflows/test-13.yml). Skrypt [assemble.py](scripts/review13/assemble.py) sprawdza sumę poprzedniego pakietu przed użyciem jego środowiska uruchomieniowego. Pliki źródłowe Pythona pochodzą z tego wydania. Weryfikacja obejmuje cały wynik poza osobno kompilowanym plikiem uruchamiającym.

[Licencja GPLv3](LICENSE) · [Składniki](THIRD-PARTY-NOTICES.md) · [Zgłoś błąd](https://github.com/JakubKownacki/Wallfice-Desktop/issues/new/choose)
