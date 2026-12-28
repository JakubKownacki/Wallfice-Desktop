# Architektura Wallfice

## Pulpit

Widoki korzystają ze wspólnych elementów w [ui/design](../src/wallfice/ui/design). Warstwa [motion.py](../src/wallfice/ui/design/motion.py) odpowiada za ruch, a [theme.py](../src/wallfice/ui/design/theme.py) za wygląd. [Wyszukiwanie](../src/wallfice/ui/launchpad.py) porządkuje wyniki katalogu i pola Ctrl+K. Zmiana lokalizacji dokumentu aktualizuje listę, przypięcia i metadane w obrębie projektu. [Kalendarz](../src/wallfice/office/planner.py) przechowuje odłożenie alarmu oddzielnie od dnia i cyklu wydarzenia.

## Jedna aplikacja, jeden lokalny obszar danych

Główne okno prowadzi od pliku przez liczbę do źródła i gotowego dokumentu. Desktop Qt obsługuje tabelę i skróty klawiaturowe. Reguły odczytują proste przypadki bez uruchamiania modelu. Czytnik renderuje bieżącą stronę, a tabele odczytuje na osobnym wątku dopiero przy otwarciu odpowiedniej karty lub eksporcie.

| Katalog | Odpowiedzialność |
| --- | --- |
| src/wallfice/ui | Okno, ikony, styl, akcje i model widoku tabeli. Import i analiza działają poza wątkiem interfejsu. |
| src/wallfice/readers | Konwersja PDF, EML, DOCX i TXT na nazwane fragmenty tekstu z metadanymi. |
| src/wallfice/domain | Rozpoznawanie ofert, obliczenia dziesiętne i identyfikacja jednoznacznych terminów licencji. |
| src/wallfice/storage | SQLite, kopie źródeł, historia zmian i kalendarz projektu. |
| src/wallfice/exporters | Tworzenie edytowalnego DOCX, skoroszytu projektu z formułami lub analizy PDF z tabelami XLSX. |
| src/wallfice/integrations | Miejsce na przyszły odczyt poczty i synchronizację kalendarza. |
| src/wallfice/resources, examples | Materiały pierwszego uruchomienia i przykłady do własnych prób. |
| scripts, tests | Składanie środowiska Windows i testy aplikacji. |

## Jak płyną dane

1. Czytnik zwraca oryginalną nazwę, format, sumę SHA-256, treść, metadane i ponumerowane fragmenty. Dla Worda fragmentem może być wiersz tabeli, dla PDF strona, a dla e-maila treść wiadomości lub część załącznika.
2. Warstwa zapisu odkłada kopię w katalogu sources. W jednej transakcji rejestruje źródło w projekcie, odczytane terminy oraz wynik rozpoznania oferty. Unikalna para projekt i skrót pliku zapewnia powtarzalność importu.
3. Oferta wskazuje źródło, fragment i cytat, a wpis kalendarza zachowuje tekst potwierdzający datę. W tabeli można zmienić pola. Historia przechowuje stan przed zmianą i po niej, a flaga ręcznej korekty chroni edytowane pole przy późniejszym odczycie.
4. Okno i eksport pobierają dane z tego samego projektu. Koszty roczne i jednostkowe liczy wspólna funkcja. Dodanie eksportu do innego formatu nie wymaga ponownego odczytu PDF.

## Lokalne przetwarzanie

Pakiet ai zarządza jednym procesem llama-server, sprawdza sumę GGUF, ogranicza kontekst i wydobywa pola z cytatami. Model nie ma operacji zapisu. Pakiet storage zapisuje zatwierdzony zestaw pól wraz z odwołaniami do źródeł i historią w jednej transakcji SQLite. Wersja schematu 3 dodaje tabelę ustawień porównania. Dane wierszy i historię 0.2 aplikacja odczytuje bez przepisywania dotychczasowych zapisów. Szczegóły pierwszego uruchomienia i prób podaje README.

## Poczta i synchronizacja

Moduły office/catalog, office/sync, office/actions i office/assistant odpowiadają za indeks projektu, odczyt folderów i Gmaila, propozycje oraz własne polecenia. Tabele office_ są dodawane do istniejącej bazy. Kopie źródłowe i historia zmian zachowują dotychczasowe identyfikatory.
