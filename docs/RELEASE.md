# Wallfice 3.0.0 RC5 dla Windows x64

[Instalator internetowy](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.5/Wallfice-3.0.0-Windows-x64.exe) · [Zestaw offline](USB.md) · [Wydanie na GitHubie](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v3.0.0-rc.5) · [Sumy SHA-256](../releases/SHA256SUMS.txt)

**Wydanie testowe, bez podpisu cyfrowego.** Przed aktualizacją zamknij Wallfice i wykonaj kopię dokumentów oraz profilu. W systemie i w aplikacji pozostaje numer 3.0.0. Wariant instalatora rozpoznasz po oznaczeniu RC5 i sumie SHA-256.

## Co się zmieniło

- PDF. Przeciągnij po skanie lub kliknij tekst. Adnotacje mają własny wygląd w zapisanym pliku. Notatki można umieszczać, poprawiać i usuwać pojedynczo.
- Okna. Dwuklik w kartę, przycisk ↗ i upuszczenie na środku tego samego panelu otwierają osobne okno z bieżącym dokumentem.
- Kreatory CV i slajdów. Wybierz jeden z 12 projektów i zmień jego wygląd. Dostępne są 24 motywy w czterech układach. Zacznij od przykładu, pustego projektu albo lokalnego AI. Zapisz projekt, wyeksportuj CV do PDF lub otwórz edytowalną prezentację PPTX.
- Studio WWW. Nowy układ strony aplikacji ma interaktywny podgląd funkcji i opcjonalne przyciski pobierania. Adresy HTTPS podaje autor strony.
- Zdjęcia. Galeria folderów, ZIP i CBZ, podgląd EXIF, tryb czytania, pokaz oraz eksport maksymalnie siedmiu rozmiarów.
- Ratunek. Przeszukiwanie obrazu pod kątem możliwych utraconych partycji, dodatkowe formaty, filtry typu i rozmiaru oraz porównanie kopii przed odzyskaniem.
- Zależności i wersje modeli są takie jak w RC4. [Informacje o poprawkach PDF i obrazów](Zaleznosci.md#poprawki-w-rc4).

## Weryfikacja

Lokalny zestaw regresji na Linuksie obejmuje 750 testów w 56 modułach. Wszystkie zakończyły się powodzeniem. Dodatkowo sprawdziliśmy zakreślenia i pozycje notatek przy czterech obrotach i trzech powiększeniach oraz zapis projektu CV ze zdjęciem.

[Budowa i testy na Windows](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51564913744) obejmują wersję internetową i zestaw USB. Testy korzystają z jednorazowych środowisk Windows Server 2022 x64 oraz Windows 11 ARM64 z emulacją x64. W przypadku USB kreator sprawdza umieszczony wcześniej instalator i pobiera dziewięć plików modeli z RC1.

[Sumy kontrolne](../releases/SHA256SUMS.txt) · [Budowanie](BUILD.md) · [Instrukcja](Instrukcja.md)

## Ograniczenia i otwarte sprawy

- [Audyt wersji](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51553200335/job/159330003853) nadal zgłasza Pillow 13.0.0. Wyłączenie modułu dotyczy gotowych paczek Wallfice. Pełny pakiet Pillow zainstalowany osobno przez pip zawiera ten kod.
- Pozostają próby na czystych Windows 10 i 11 x64, instalacja na odłączonym komputerze z fizycznego pendrive’a oraz pełna weryfikacja licencji dołączonych bibliotek.
- Ratunek pracuje na obrazie i nie odtwarza tablic partycji na dysku. Wykrycie sygnatury nie gwarantuje spójności pliku. Galeria i Ratunek obsługują wybrane formaty oraz systemy plików.
- Sprawdzenie przycisków nie obejmuje każdej operacji wewnątrz narzędzi. Przy złożonych dokumentach sprawdź układ po zapisie. Wyniki AI, OCR i tłumaczenia porównaj ze źródłami.

[Próby do powtórzenia](TESTY.md) · [Prywatność](PRIVACY.md) · [Zależności](Zaleznosci.md) · [Raport poprzedniego wydania RC4](https://github.com/JakubKownacki/Wallfice-Desktop/blob/f502ebf1360a8aeade4bb00e98b194f325e45336/docs/RELEASE.md)
