# Wallfice 3.0.0 dla Windows x64

[Wydanie przedpremierowe RC1](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v3.0.0-rc.1) · [Pobieranie offline](USB.md) · [Sumy kontrolne](../releases/SHA256SUMS.txt) · [Licencje i pochodzenie składników](Zaleznosci.md)

Wersja programu ma numer 3.0.0. Tag v3.0.0-rc.1 identyfikuje konkretny zestaw plików. Instalatory i kreator USB nie mają podpisu Authenticode. Przed aktualizacją zachowaj kopie dokumentów i profilu. Nie wyłączaj ochrony systemu. Testy na czystych Windows 10 i 11 x64 oraz kontrola licencji wszystkich dołączonych bibliotek pozostają otwarte.

## Testy publicznych plików

[Wydanie z kodu be0f30e](https://github.com/JakubKownacki/Wallfice-Desktop/commit/be0f30e84a16d79d3d897a5d2d437a207c0e0745) sprawdzono 21 grudnia 2026 r. na dwóch oddzielnych maszynach z Windows Server 2022. Testy pobrały pliki z publicznego wydania i porównały je z sumami zapisanymi w repozytorium.

| Wariant | Wynik |
| --- | --- |
| [Instalator internetowy](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/50876436833/job/157036425063) | Po kliknięciu „Instaluj” program pobrał składniki i otworzył pulpit. Model Qwen załadował się i wykonał próbę na procesorze. |
| [Kreator USB i instalator lokalny](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/50876436833/job/157036425508) | Kreator pobrał wszystkie 10 plików. Po niezależnej kontroli ich sum uruchomiono Wallfice-Instaluj.exe z tego folderu. Test korzystał z dysku maszyny wirtualnej. Nie odłączano sieci. |

W obu wariantach sprawdzono 2189 składników, uruchomienie aplikacji, przyciski 119 narzędzi, wyszukiwanie i przekazanie poleceń, 43 testy po instalacji oraz usunięcie programu z zachowaniem profilu testowego. Próba przycisków nie obejmuje każdej możliwej operacji w poszczególnych narzędziach.

Dodatkowo w teście lokalnym usunięto pięć plików z przygotowanych obrazów FAT16, FAT32 w partycji MBR i exFAT. Program wskazał dawne foldery i odzyskał pięć zgodnych kopii. Sumy SHA-256 źródłowych obrazów pozostały bez zmian. [Scenariusz](../scripts/review/removed_files.py) korzysta z obrazów testowych. Rezultat na rzeczywistym nośniku zależy od stanu danych.

## Co sprawdzono przed publikacją

| Zakres | Wynik |
| --- | --- |
| Kod aplikacji | 280 plików Pythona w instalatorze offline zgodnych ze źródłami. Sprawdzono także program startowy, instrukcje, licencje i skrypt kontroli instalacji. |
| Instalator offline | Zweryfikowano 2775 sum w rozpakowanym pakiecie oraz 2189 plików składników z manifestu. Pięć części Qwen daje oczekiwany skrót całego modelu. Zweryfikowano cztery paczki mowy. |
| Instalator internetowy | Złożono lokalnie wersję z 32 pobranych pakietów dostawców i porównano pliki ze wzorcem offline. Po rozpakowaniu EXE sprawdzono 585 plików instalatora. |
| Kreator USB | Skontrolowano środowisko Pythona po rozpakowaniu. Skrypt potwierdził komplet 10 plików. Sprawdzono wznowienie, błędną sumę, ochronę istniejących danych i nieprawidłową ścieżkę. |
| Linux i Qt | 730 testów w 53 modułach bez błędów i pominięć. Użyto kodu aplikacji z rozpakowanego zestawu i bibliotek dla Linuksa. |
| Odzyskiwanie | W próbnej kopii Kosza odnaleziono sześć plików. Odzyskane DOCX i XLSX były identyczne z oryginałami. Zachowano wszystkie sześć źródeł. |

[Przebiegi na GitHubie](https://github.com/JakubKownacki/Wallfice-Desktop/actions) zawierają wyniki odrębnych prób na maszynach wirtualnych. Testy serwerowe nie potwierdzają działania na każdym komputerze. Zrzuty przedstawiają interfejs Qt z przykładowymi danymi. Przy złożonych dokumentach sprawdź formatowanie po zapisie. Wyniki AI, OCR, tłumaczenia i pliki po odzyskaniu wymagają sprawdzenia.

## Materiały dla programistów

[Budowanie](BUILD.md) · [Manifest USB](../releases/usb-3.0.0.json) · [Dane do testów funkcji](Kontrola.csv) · [Weryfikacja wcześniejszej kompilacji](Sprawdzenie.md) · [Zasady podpisywania](WYDANIE.md)
