# Wallfice 3.0.0 RC6 dla Windows x64

[Instalator internetowy](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.6/Wallfice-3.0.0-Windows-x64.exe) · [Zestaw offline](USB.md) · [Wydanie na GitHubie](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v3.0.0-rc.6) · [Sumy SHA-256](../releases/SHA256SUMS.txt)

**Wydanie testowe, bez podpisu cyfrowego.** Przed aktualizacją zamknij Wallfice i wykonaj kopię dokumentów oraz profilu. W systemie i w aplikacji pozostaje numer 3.0.0. Wariant instalatora rozpoznasz po oznaczeniu RC6 i sumie SHA-256.

## Jedno polecenie

Nowy tryb łączy przygotowanie tekstu, skład i zapis w oddzielnym folderze. Obsługuje prezentacje, raporty w kilku formatach, CV z projektem do dalszej edycji, arkusz zadań, kosztorysy z podanymi cenami, wybrane operacje na zdjęciach i łączenie PDF. [Przykłady i ograniczenia](Instrukcja.md#jedno-polecenie-w-rc6). Pozostałe narzędzia mogą wymagać obsługi ręcznej.

Prezentacje mogą powstawać z własnych kart TXT albo w trybie swobodnym z planu całego pokazu. Przykład ogólny o kosmosie wykorzystuje wbudowane polskie materiały z odnośnikami do NASA Science. Lokalny model wybiera tematy. Program zachowuje treść kart. To nie jest internetowa weryfikacja dowolnych wypowiedzi modelu.

## Zmiany zachowane z RC5

- PDF. Przeciągnij po skanie lub kliknij tekst. Adnotacje mają własny wygląd w zapisanym pliku. Notatki można umieszczać, poprawiać i usuwać pojedynczo.
- Okna. Dwuklik w kartę, przycisk ↗ i upuszczenie na środku tego samego panelu otwierają osobne okno z bieżącym dokumentem.
- Kreatory CV i slajdów. Wybierz jeden z 12 projektów i zmień jego wygląd. Dostępne są 24 motywy w czterech układach. Zacznij od przykładu, pustego projektu albo lokalnego AI. Zapisz projekt, wyeksportuj CV do PDF lub otwórz edytowalną prezentację PPTX.
- Studio WWW. Nowy układ strony aplikacji ma interaktywny podgląd funkcji i opcjonalne przyciski pobierania. Adresy HTTPS podaje autor strony.
- Zdjęcia. Galeria folderów, ZIP i CBZ, podgląd EXIF, tryb czytania, pokaz oraz eksport maksymalnie siedmiu rozmiarów.
- Ratunek. Przeszukiwanie obrazu pod kątem możliwych utraconych partycji, dodatkowe formaty, filtry typu i rozmiaru oraz porównanie kopii przed odzyskaniem.
- Zależności i wersje modeli są takie jak w RC4. [Informacje o poprawkach PDF i obrazów](Zaleznosci.md#poprawki-w-rc4).

## Weryfikacja

Lokalny zestaw regresji na Linuksie obejmuje 760 testów razem z podtestami w 57 modułach. Wszystkie zakończyły się powodzeniem. Test lokalny obejmuje zapis PPTX z 15 slajdami, połączenie obrazów w PDF i zmianę rozmiaru zdjęcia. Nie potwierdzono animacji w Microsoft PowerPoint.

[Budowa i testy na Windows](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51575865458) obejmują wersję internetową i zestaw USB. Testy korzystają z jednorazowych środowisk Windows Server 2022 x64 oraz Windows 11 ARM64 z emulacją x64. W przypadku USB kreator sprawdza umieszczony wcześniej instalator i pobiera dziewięć plików modeli z RC1.

[Sumy kontrolne](../releases/SHA256SUMS.txt) · [Budowanie](BUILD.md) · [Instrukcja](Instrukcja.md)

## Ograniczenia i otwarte sprawy

- [Audyt wersji](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51553200335/job/159330003853) nadal zgłasza Pillow 13.0.0. Wyłączenie modułu dotyczy gotowych paczek Wallfice. Pełny pakiet Pillow zainstalowany osobno przez pip zawiera ten kod.
- Pozostają próby na czystych Windows 10 i 11 x64, instalacja na odłączonym komputerze z fizycznego pendrive’a oraz pełna weryfikacja licencji dołączonych bibliotek.
- Ratunek pracuje na obrazie i nie odtwarza tablic partycji na dysku. Wykrycie sygnatury nie gwarantuje spójności pliku. Galeria i Ratunek obsługują wybrane formaty oraz systemy plików.
- Sprawdzenie przycisków nie obejmuje każdej operacji wewnątrz narzędzi. Przy złożonych dokumentach sprawdź układ po zapisie. Wyniki AI, OCR i tłumaczenia porównaj ze źródłami.

[Próby do powtórzenia](TESTY.md) · [Prywatność](PRIVACY.md) · [Zależności](Zaleznosci.md) · [Raport wydania RC5](https://github.com/JakubKownacki/Wallfice-Desktop/blob/6af64ed90313f10e6376ab2a6905a1af872138a4/docs/RELEASE.md)
