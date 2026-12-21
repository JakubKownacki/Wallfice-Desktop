# Wallfice 3.0.0 dla Windows x64

[Wydanie przedpremierowe RC1](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v3.0.0-rc.1) · [Pobieranie offline](USB.md) · [Sumy kontrolne](../releases/SHA256SUMS.txt) · [Licencje i pochodzenie składników](Zaleznosci.md)

Wersja programu ma numer 3.0.0. Tag v3.0.0-rc.1 identyfikuje konkretny zestaw plików. Instalatory i kreator USB nie mają podpisu Authenticode. Przed aktualizacją zachowaj kopie dokumentów i profilu. Nie wyłączaj ochrony systemu. Testy na czystych Windows 10 i 11 x64 oraz kontrola licencji wszystkich dołączonych bibliotek pozostają otwarte.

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
