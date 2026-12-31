# Wallfice 1.3.3 dla Windows x64

Kod aplikacji odpowiada wydaniu 1.3.3. Archiwum źródłowe z etapu testów zawiera kopię strony poprzedniego wydania. Aktualna strona i README są utrzymywane na gałęzi main. Wersję aplikacji wskazują pyproject.toml, zasoby programu uruchamiającego i instalator.

## Kosztorysy

W zakładce Materiały kliknij ilość i wpisz nową liczbę. Zatwierdź Enterem, przejdź dalej klawiszem Tab albo kliknij inną komórkę. Esc wycofa wpis. Kwoty przeliczają się po zatwierdzeniu. Nagłówek i pierwsza kolumna pozostają na swoich miejscach. W bardzo niskim oknie tytuł i instrukcje przewijają się, by mieściło się aktywne pole. Nie zmienia to ustawień zapisanych w XLSX.

## Lektor

W nowych polskich nagraniach domyślnym głosem jest Gosia. W starszym projekcie z zapisanym głosem klasycznym zmień pole Głos na Gosia. Przygotowanie pierwszego zdania obejmuje kontrolę integralności pakietu i uruchomienie lokalnego silnika. Tekst i nagrania pozostają na komputerze.

Wydania EXE i przenośne ZIP mają oryginalne składniki Piper w katalogu speech/piper. Pliki dla pozostałych głosów są opcjonalne. Opisy dostawców i informacje o źródłach znajdują się w THIRD-PARTY-NOTICES.md oraz w katalogu speech/piper/legal w dystrybucji.

## Budowanie i sprawdzanie

- Kroki dla Linux x64 i Windows Server 2022 zawiera .github/workflows/test-13.yml. Wypakowaną paczkę źródłową można umieścić w lokalnym repozytorium i dodać jej pliki do indeksu Git. Skrypt pakowania źródeł korzysta z git ls-files.
- scripts/review13/assemble.py sprawdza składniki dystrybucji, źródła i pełną zawartość gotowego katalogu poza oddzielnie kompilowanym programem uruchamiającym. Do odtworzenia kompilacji od zera potrzebny jest internet. Model i biblioteki natywne wchodzą w skład aplikacji dla Windows. Paczka źródeł zawiera odnośniki, wersje i sumy kontrolne tych składników.
- tests/test_cost_grid.py sprawdza bezpośrednią edycję, przewijanie, małe okno, cofanie, przeliczenie oraz odczyt XLSX. tests/test_natural_voice.py sprawdza m.in. wybór głosu oraz wymowę i zachowanie pisowni w napisach.
- scripts/windows/check_gosia.py sprawdza działanie lektora na czystym profilu. scripts/windows/check_daily.py otwiera okno, zleca kosztorys i sprawdza jego przeliczenie. scripts/review13/test.ps1 służy do sprawdzania instalacji, ponownej instalacji i odinstalowania na jednorazowym systemie testowym.
- Zawartość examples i pliki testowe Fala służą do pracy nad źródłami. Pełny zestaw testów uruchamiaj na drzewie źródłowym z tymi plikami. Pakiet dla użytkownika nie zawiera tych przykładów.
