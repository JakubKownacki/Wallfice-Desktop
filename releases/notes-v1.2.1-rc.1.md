# Wallfice 1.2.1 RC1 dla Windows x64

**15 grudnia 2026 · Kandydat do wydania · Polski interfejs · GPL-3.0-only**

W tej wersji naprawiliśmy start pulpitu, poprawiliśmy pracę na małym ekranie i dodaliśmy zabezpieczenia zapisu. Najłatwiej sprawdzić zmiany na przykładowym projekcie, bez podłączania poczty.

## Co się zmieniło

- **Pulpit.** Brak ikony zegara zatrzymywał start aplikacji. Dodaliśmy ikonę i kontrolę zasobów. Uszkodzona ikona dostaje widoczny zamiennik, a program zapisuje ostrzeżenie.
- **Katalog.** Wyszukiwanie obejmuje 119 narzędzi w siedmiu kategoriach. Przy małej szerokości jedna kolumna ułatwia przewijanie listy.
- **Arkusze.** Wallfice ostrzega przy pracy z XLSM i chroni rozszerzenie pliku. Zestawienia kosztorysu mieszczą się na szerokości jednej strony. Podsumowanie używa A4, a szerokie arkusze szczegółowe A3.
- **Asystent.** Poprawiliśmy wybór polecenia przy tworzeniu kosztorysu i oferty. Po anulowaniu zadania asystent nie zgłasza sukcesu. Po zmianie projektu wymagana jest ponowna weryfikacja kontekstu.
- **Dane.** Program rozpoznaje bazę utworzoną w nowszej wersji przed rozpoczęciem migracji. Anulowanie pakowania usuwa niedokończone archiwum utworzone przez daną operację.

## Jak rozpocząć próbę

1. Pobierz kod tej wersji. Na Windows x64 przygotuj Pythona 3.12 i rozpakuj katalog w osobnym środowisku testowym.
2. Uruchom `Start_dev.cmd`. Pierwszy start wymaga internetu do pobrania bibliotek i modeli napisów. Podstawowe edytory działają bez Microsoft Office i bez modelu tekstowego Qwen.
3. Na pulpicie wyszukaj „Arkusz”. Wpisz 6 do B2, 7 do E4 i `=E4*B2` do F4. Wynik powinien wynieść 42. Zmień B2 na 5, zapisz kopię i otwórz ją ponownie. W F4 powinno być 35.

## Stan weryfikacji

W środowisku Linux z Qt przeszło 519 testów oraz 120 prób zapisu i odczytu plików. Z 119 narzędzi dla 52 potwierdzono operację w opisanym zakresie, 57 sprawdzono częściowo, a 10 wymaga dalszych prób. [Macierz narzędzi](https://github.com/JakubKownacki/Wallfice-Desktop/tree/release/final-candidate/docs/audit/macierz.csv) wskazuje osobno dowody dla każdego wpisu.

RC1 jest przeznaczony do testowania kodu. Brakuje pełnych prób na czystych Windows 10 i 11, potwierdzenia dystrybucji części składników i podpisu cyfrowego. Analiza trzech PDF przez lokalny model dwukrotnie przekroczyła limit czasu. Poczta była testowana lokalnie na danych fikcyjnych. Używaj kopii plików i oddzielnego profilu. Wcześniejsza beta korzysta z tego samego katalogu instalacji 1.2.1.

[Raport i zrzuty ekranu](https://github.com/JakubKownacki/Wallfice-Desktop/tree/release/final-candidate/docs/audit) · [Testy GitHub Actions](https://github.com/JakubKownacki/Wallfice-Desktop/actions?query=branch%3Arelease%2Ffinal-candidate) · [Prywatność](https://github.com/JakubKownacki/Wallfice-Desktop/tree/release/final-candidate/PRIVACY.md) · [English](https://github.com/JakubKownacki/Wallfice-Desktop/tree/release/final-candidate/docs/README.en.md)
