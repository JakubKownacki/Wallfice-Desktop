# Pulpit, szablony i praca z plikami

## Pierwsze kroki

Po pierwszym uruchomieniu wybierz profil i kliknij **Dopasuj pulpit** lub pomiń ten krok. Menu **••• → Zmień profil pulpitu** pozwala wrócić do wyboru. Zmieniają się cztery skróty, układ widżetów i osiem narzędzi w widoku „Na początek”. Ulubione i dokumenty zostają zachowane.

**Utwórz nowy → Szablony** oraz **••• → Biblioteka szablonów** otwierają wyszukiwarkę z podglądem. Do wyboru jest 107 projektów w 11 kategoriach. Pozycje z kwotami, stawkami, nazwiskami i warunkami umów to przykłady do sprawdzenia. Przed zmianą otwartego projektu WWW kreator prosi o zgodę i zapisuje poprzednią pracę.

W pasku na pulpicie wpisz „Zrób mi CV do pracy w sklepie. Mam 19 lat, skończyłem technikum i pracowałem przez wakacje w restauracji”. Otworzy się edytowalny szkic. Lokalny model tekstowy może dopracować opis. Bez niego działa podstawowe dopasowanie po polskich słowach kluczowych. Sprawdź propozycje, wpisz imię, nazwisko i kontakt. Projekt WCV zawiera także opis źródłowy. Do wysłania pracodawcy wybierz PDF.

## Pliki i Windows

Przeciągnij plik na pulpit. Dla PDF możesz edytować, tłumaczyć, streścić, podpisać, skopiować tekst do DOCX, zmniejszyć rozmiar, łączyć lub zapisać obrazy stron. Tłumaczenie i streszczenie z tego menu wymagają modelu tekstowego. Konwersja do DOCX przenosi tekst bez pierwotnego składu. W zakładce Pliki przeciągnięcie wciąż dodaje elementy do listy roboczej.

W instalatorze zaznacz **Dodaj narzędzia do menu Eksploratora**. Integracja działa na koncie instalującym program. Dostępne polecenia zależą od rozszerzenia. Aby połączyć dokumenty, wskaż pierwszy plik, wybierz **Połącz dokumenty** i dobierz pozostałe pliki. Sprawdź kolejność oraz miejsce zapisu kopii. Wersja przenośna nie rejestruje poleceń.

## Odzyskiwanie

Kopie robocze i układ kart trafiają do projektu lokalnego. Kontrola co 4 sekundy uzupełnia zapis po edycji. Zapisywanie nie nadpisuje pliku źródłowego. Zatwierdź tekst wpisywany bezpośrednio w komórce. Po ponownym otwarciu programu przywracane są zapisane karty, jeśli włączono wznawianie. Zamknięcie ostatniej karty czyści zapamiętany układ.

W edytorach dokumentów **Wersje i porównanie** pozwala wybrać wersję początkową oraz inną zapisaną lub bieżącą. Wiersze oznaczone minusem usunięto, a oznaczone plusem dodano. Porównanie pomija zmiany samego wyglądu i grafiki. Odzyskanie tworzy kopię wersji początkowej. Historia obejmuje do 12 wcześniejszych zapisów, zależnie od wielkości.

Szkice z kreatorów CV i prezentacji mają osobne lokalne kopie awaryjne. Wrócisz do nich po przerwaniu pracy przez **••• → Odzyskaj CV lub prezentację** w odpowiednim projekcie. Wyraźne zamknięcie kreatora bez zapisu usuwa jego kopię awaryjną.

## Powtarzalne sprawdzenie

W środowisku testowym z przykładowym profilem uruchom `python -m pytest -q tests/test_personal.py`. Lokalna próba Qt na Linuxie objęła 10 testów, w tym 107 podglądów, otwarcie wszystkich pięciu rodzajów edytorów, konwersję rzeczywistego PDF do DOCX, podgląd różnic i odtworzenie kart. Testy odpowiedzi AI stosują kontrolowane odpowiedzi. Rejestrację menu po instalacji trzeba też sprawdzić w Eksploratorze na komputerze docelowym.
