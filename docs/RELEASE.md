# Wallfice 3.0.0 RC4 dla Windows x64

[Instalator internetowy](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.4/Wallfice-3.0.0-Windows-x64.exe) · [Zestaw offline](USB.md) · [Wydanie na GitHubie](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v3.0.0-rc.4) · [Sumy SHA-256](../releases/SHA256SUMS.txt)

**Wydanie testowe, bez podpisu cyfrowego.** Przed aktualizacją zamknij Wallfice i wykonaj kopię dokumentów oraz profilu. W systemie i w aplikacji pozostaje numer 3.0.0. Wariant instalatora rozpoznasz po oznaczeniu RC4 i sumie SHA-256.

## Co się zmieniło

- PDF. Program korzysta z pypdf 7.4.2, które zawiera poprawkę CVE-2026-150312.
- Obrazy. Oba instalatory i ZIP pomijają nieużywany kod ImageMath objęty CVE-2026-137940. [Wersje i komunikaty dostawców](Zaleznosci.md#poprawki-w-rc4).
- Instalacja. Zachowano ponawianie próby zmiany nazwy folderu po chwilowej blokadzie w Windows. Po udanej aktualizacji instalator sprząta pozostałości poprzednich bibliotek. Wersję ZIP rozpakuj do nowego folderu.

## Testy

Pobraliśmy z GitHub Releases wszystkie pięć załączników. Ich sumy SHA-256 zgadzają się z kopiami z kompilacji. Po rozpakowaniu porównaliśmy 593 pliki instalatora internetowego i 2782 pliki instalatora offline.

Obie instalacje przeszły testy na Windows Server 2022. W każdym wariancie sprawdziliśmy 2187 plików zależności, działanie pypdf 7.4.2 oraz brak obu modułów ImageMath. Testy objęły uruchomienie aplikacji, cztery edytory, kopię i odtworzenie danych, mowę, multimedia oraz odinstalowanie z zachowaniem profilu testowego.

- [Budowanie i kontrola paczek](BUILD.md) · [Próby pracy z plikami](Proby-pracy-z-plikami.md)
- [Instalacja i uruchomienie na Windows Server 2022](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51553966734)
- [Kontrola kodu i audyt wersji bibliotek](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51554457154)

## Ograniczenia i otwarte sprawy

- [Audyt wersji](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51553200335/job/159330003853) nadal zgłasza Pillow 13.0.0. Wyłączenie modułu dotyczy gotowych paczek Wallfice. Pełny pakiet Pillow zainstalowany osobno przez pip zawiera ten kod.
- Pozostają próby na czystych Windows 10 i 11 x64, instalacja na odłączonym komputerze z fizycznego pendrive’a oraz pełna weryfikacja licencji dołączonych bibliotek.
- Sprawdzenie przycisków nie obejmuje każdej operacji wewnątrz narzędzi. Przy złożonych dokumentach sprawdź układ po zapisie. Wyniki AI, OCR i tłumaczenia porównaj ze źródłami.

[Próby do powtórzenia](TESTY.md) · [Prywatność](PRIVACY.md) · [Zależności](Zaleznosci.md) · [Raport poprzedniego wydania RC3](https://github.com/JakubKownacki/Wallfice-Desktop/blob/39549aaf0d5e971a782488a2c5bb1e2dc7606831/docs/RELEASE.md)
