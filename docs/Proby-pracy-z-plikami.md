# Próby pracy z plikami • 23 grudnia 2026

Wersja lokalna na bazie RC2. Testy korzystają z odrębnych profili tymczasowych i fikcyjnego cennika. Zrzuty wykonano metodą QWidget.grab w Qt na Linuksie bez fizycznego ekranu.

| Funkcja | Wcześniej | Zmiana | Gdzie | Próba i wynik |
| --- | --- | --- | --- | --- |
| Pulpit | Cztery sekcje ze stałą kolejnością | Siedem sekcji, wybór widoczności i szerokości, przeciąganie | Dostosuj pulpit | Po ponownym otwarciu zachował układ. Anulowanie nie zmieniło ustawień. Reset zachował plik, przypięcie i ulubione. |
| Podział | Jeden widoczny edytor w oknie | Dwa edytory, separator, obrót i zamiana stron | Karta → Pokaż obok | PDF pozostał na stronie 3. Zadziałały cztery pary edytorów, wymiana danych tabelarycznych przez schowek i powrót do kart. |
| Okna | Podstawowe odłączanie kart | Wybór panelu, podgląd celu, Esc i cofnięcie nieudanej operacji | Karta → Przenieś do okna… | Cofnięcie w drugim oknie i ponowienie po powrocie zachowały treść. Błąd dodania karty nie zgubił dokumentu. |
| Skupienie | Narzędzia edytora pozostawały widoczne | Powiększenie aktywnego panelu, formatowanie tekstu, zapis i wyjście | Ctrl+Alt+J | Układ około 70/30 wrócił po wyjściu. Przy otwartym Ctrl+K pierwsze Esc zamknęło wyszukiwarkę, drugie przywróciło widok. |
| Samouczek | Brak wspólnej próby z cennikiem i ofertą | Pięć kroków na tymczasowym profilu | Pomoc → Poznaj nowe funkcje | Po dwóch krokach ponownie otwarto profil. Wznowiono krok 3, poprawiono kwotę i zapisano DOCX. Pominięcie zapisuje decyzję. |

## Jak czytać wyniki

Zestaw projektu uruchomiono w osobnych procesach dla modułów. Po zmianach powtarzano testy obszarów, których dotyczyły poprawki. Liczby w zestawieniu obejmują testy uruchamiane również przez inne moduły projektu. Kolejnych uruchomień tego samego modułu po poprawkach nie dodawano do łącznej liczby.

Próba 12-minutowa była automatyczna. Skrypt co pół minuty zmieniał treść dokumentu w osobnym oknie, obserwował autozapis, wrócił do głównego okna i zapisał DOCX. Po kolejnej zmianie i zapisie szkicu proces zakończył się wymuszoną awarią. Proces kontrolny odzyskał dwie karty. PDF wskazywał stronę 3. Dopisek „Tylko w szkicu” pozostał w projekcie. DOCX na dysku zawierał wersję z chwili ręcznego zapisu. Próba nie potwierdza odzyskania znaków wpisanych tuż przed autozapisem.

Pulpit i katalog zmierzono przy skalach 100%, 125% i 150% w Qt, w tym dla 1366 × 768 oraz 1920 × 1080. Próby motywów dotyczą pulpitu. W próbie skrótów wywołania wyszukiwarki i drukowania przechwycono w teście, aby sprawdzić, do którego dokumentu trafia polecenie. Nie wykonano fizycznego wydruku. Próby Windows oraz dwóch monitorów opisano w PRACA-START.md.
