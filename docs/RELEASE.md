# Wallfice 3.0.0 RC7 dla Windows x64

## Budowana wersja 3.0.0, kompilacja Windows 3.0.0.4

Wersja do prób, bez podpisu. Przed zapisem korespondencji wybierz właściwy arkusz i sprawdź pisma w podglądzie. Raport zmian obejmuje nagłówki i stopki sekcji. W porównaniu PDF można przełączać dokumenty i zmienić krycie. F1 otwiera pomoc z dysku. Zapis kopii sprawdza dane przed nadaniem docelowej nazwy. Wersja publiczna pozostaje bez zmian. [Warunki publikacji i powrotu](odbior/WDROZENIE.md).

[Instalator internetowy](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.7/Wallfice-3.0.0-Windows-x64.exe) · [Zestaw offline](USB.md) · [Wydanie na GitHubie](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v3.0.0-rc.7) · [Sumy SHA-256](../releases/SHA256SUMS.txt)

**Wydanie testowe, bez podpisu cyfrowego.** Przed aktualizacją zamknij Wallfice i wykonaj kopię dokumentów oraz profilu. W systemie i w aplikacji pozostaje numer 3.0.0. Wariant instalatora rozpoznasz po oznaczeniu RC7 i sumie SHA-256.

## Jedno polecenie

Polecenie **AI: narzędzia** otwiera katalog wszystkich 119 funkcji. Każdą można wywołać po nazwie. Bezpośredni zapis kopii obejmuje m.in. konwersję obrazów, notatki, archiwa i porównanie dwóch dokumentów DOCX. Dostęp do poczty i przywracanie kopii wymagają potwierdzenia. Edytory mogą wymagać dalszych decyzji użytkownika.

Generator PPTX dobiera ilustracje według treści. Do wzorów astronomicznych doszło 16 grup rysunków z kształtów i wariant abstrakcyjny. Polecenie może łączyć prezentację z dokumentem DOCX. Użytkownik może też wyłączyć animacje. Styl literacki ma zielone tło, szeryfowe nagłówki i jasne pole na cytat. Tryb **Materiał:** zachowuje treść podanych notatek bez modelu. Jeśli tworzysz swobodny szkic z Qwen, zweryfikuj informacje. Testy wykryły błędy językowe i rzeczowe w przykładowych tekstach. Automatyczna kontrola alfabetu nie sprawdza poprawności faktów.

Tryb wprowadzony w RC6 łączy przygotowanie tekstu, skład i zapis w oddzielnym folderze. Obsługuje prezentacje, raporty w kilku formatach, CV z projektem do dalszej edycji, arkusz zadań, kosztorysy z podanymi cenami, wybrane operacje na zdjęciach i łączenie PDF. [Przykłady i ograniczenia](Instrukcja.md#jedno-polecenie-w-rc7). Pozostałe narzędzia mogą wymagać obsługi ręcznej.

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

Lokalny zestaw regresji na Linuksie obejmuje 887 testów razem z podtestami w 58 modułach. Wszystkie zakończyły się powodzeniem. Sprawdzono przekierowanie każdej ze 119 nazw do odpowiedniego narzędzia, z zastąpieniem wykonania operacji w teście. W osobnej próbie w interfejsie Qt uruchomiono 119 poleceń na pustym profilu offline, zatrzymując się przy pierwszym widoku lub pytaniu o dane albo zgodę. Test lokalny obejmuje zapis PPTX z 15 slajdami, połączenie obrazów w PDF i zmianę rozmiaru zdjęcia. Nie potwierdzono animacji w Microsoft PowerPoint.

[Budowa i testy na Windows](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51609948283) obejmują wersję internetową i zestaw USB. Testy korzystają z jednorazowych środowisk Windows Server 2022 x64 oraz Windows 11 ARM64 z emulacją x64. Próba z Qwen na Windows Server obejmuje dwa pokazy PPTX (15 slajdów o kosmosie i 8 o uprawie ziół), ponowne otwarcie DOCX oraz rozpoznawanie 119 nazw w instalacji. Dodatkowy test bez modelu składa sześć slajdów z notatek do [„Romantyczności” Adama Mickiewicza](https://wolnelektury.pl/katalog/lektura/ballady-i-romanse-romantycznosc.html). W przypadku USB kreator sprawdza umieszczony wcześniej instalator i pobiera dziewięć plików modeli z RC1.

[Sumy kontrolne](../releases/SHA256SUMS.txt) · [Budowanie](BUILD.md) · [Instrukcja](Instrukcja.md)

## Ograniczenia i otwarte sprawy

- [Audyt wersji](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51553200335/job/159330003853) nadal zgłasza Pillow 13.0.0. Wyłączenie modułu dotyczy gotowych paczek Wallfice. Pełny pakiet Pillow zainstalowany osobno przez pip zawiera ten kod.
- Pozostają próby na czystych Windows 10 i 11 x64, instalacja na odłączonym komputerze z fizycznego pendrive’a oraz pełna weryfikacja licencji dołączonych bibliotek.
- Ratunek pracuje na obrazie i nie odtwarza tablic partycji na dysku. Wykrycie sygnatury nie gwarantuje spójności pliku. Galeria i Ratunek obsługują wybrane formaty oraz systemy plików.
- Sprawdzenie przycisków nie obejmuje każdej operacji wewnątrz narzędzi. Przy złożonych dokumentach sprawdź układ po zapisie. Wyniki AI, OCR i tłumaczenia porównaj ze źródłami.

[Próby do powtórzenia](TESTY.md) · [Prywatność](PRIVACY.md) · [Zależności](Zaleznosci.md) · [Raport wydania RC6](https://github.com/JakubKownacki/Wallfice-Desktop/blob/68eaf05ecec006e8613daa7965c50cbaf7b6de5b/docs/RELEASE.md)
