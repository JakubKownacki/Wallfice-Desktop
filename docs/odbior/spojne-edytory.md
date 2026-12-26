# Zapisywanie, cofanie i ponawianie w Wallfice

| Polecenie | Skrót | Jak działa |
| --- | --- | --- |
| Zapisz | Ctrl+S | Zapisuje bieżący dokument albo projekt. Przy pierwszym zapisie pliku wybierasz miejsce. |
| Zapisz jako… | Ctrl+Shift+S lub F12 | Pozwala wskazać nową nazwę. Kolejne zapisy dotyczą nowej kopii. |
| Cofnij | Ctrl+Z | Cofa zmianę w aktywnym edytorze. |
| Ponów | Ctrl+Y lub Ctrl+Shift+Z | Przywraca cofniętą zmianę do czasu wprowadzenia nowej. |

## Gdzie trafia praca

| Edytor | Zapis | Gotowy materiał |
| --- | --- | --- |
| Dokumenty, PDF, arkusze i slajdy | DOCX, PDF, XLSX lub XLSM, PPTX | Zapisany plik. Eksport slajdów do PDF zachowuje powiązanie z prezentacją. |
| Kreatory CV i prezentacji | Projekt WCV lub WSLIDES z opisem i danymi do edycji | Osobny przycisk PDF albo PPTX |
| Studio WWW | Lokalna wersja w menu Projekty. „Zapisz jako…” pozwala nadać nazwę. | Zapisz ZIP |
| Pracownia książek | Lokalny rękopis w Moich książkach | Eksportuj do EPUB, DOCX, TXT albo PDF |
| Zdjęcia | Historia zmian WFOTO powiązana z oryginałem | Zapisz kopię |
| Montaż filmu | Projekt WFVIDEO z odwołaniami do klipów | Eksportuj MP4 |
| Napisy i lektor | Korekta JSON z tekstem, językami, czasami i pozycjami napisów | Zapisz film MP4 lub nagranie |

Zachowaj zdjęcia i filmy źródłowe. Do ponownego otwarcia korekty potrzebne jest to samo nagranie. Parametry głosu i styl napisów ustawiasz przy eksporcie. Projekt CV może zawierać prywatne notatki. Do wysłania pracodawcy wybierz PDF.

## Granice historii

Zmiany wprowadzane szybko po sobie mogą tworzyć jeden krok. W nowych historiach kreatorów, montażu i napisów zmieści się do 24 stanów, zależnie od rozmiaru projektu. Edytor zdjęć przechowuje operacje osobno dla każdego zdjęcia. W książce skróty dotyczą tekstu bieżącego pola. Wyszukiwarki mają własną historię wpisywania. Cofanie dotyczy pracy w edytorze. Zachowuje już wyeksportowane pliki na dysku.

## Pomiar lokalny

Porównanie z wersją 9ef471c w tym samym środowisku Linux, Python 3.12 i Qt w trybie offscreen. Mediany pięciu pomiarów po jednej rozgrzewce. Wyniki opisują konkretne operacje i mogą się różnić na innym sprzęcie.

| Operacja | Przed | Po |
| --- | ---: | ---: |
| Osiem zmian zapytania od „f” do „faktura” i wyczyszczenie pola wśród 107 szablonów | 31,57 ms | 0,81 ms |
| Pięć podglądów faktur w kolejności 1, 2, 3, 2, 1 po rozgrzewce | 86,39 ms | 11,26 ms |
| Otwarcie i zamknięcie kreatora z pierwszym szablonem prezentacji | 176,22 ms | 114,19 ms |
| Ponowna kontrola niezmienionej prezentacji przed eksportem | 46,32 ms | 0,02 ms |
| Aktualizacja tekstu o 12 kolejnych znaków w tabeli 1000 napisów | 154,85 ms | 0,12 ms |

Pomiar napisów obejmuje obsługę zmian tekstu w danych edytora. Rysowanie klatek, odroczony zapis historii i kodowanie filmu wymagają osobnego pomiaru. Przed zapisem program wciąż sprawdza całą tabelę. Podglądy szablonów mają wspólny limit 24 MiB na okno biblioteki.
