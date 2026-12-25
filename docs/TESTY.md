# Jak sprawdzić Wallfice 3.0.0 RC7

## Odbiór 3.0.0.8

[Wyniki i ograniczenia](odbior/README.md) · [Rejestr](odbior/rejestr.csv). Uruchom `scripts/review/suite.py` dwa razy w odrębnych katalogach. Na czystym profilu dodatkowo uruchom `scripts/review/word_cases.py` z pustym katalogiem wynikowym i `scripts/windows/check_documents.py`. Lokalna próba importu i odzyskania szkiców w `scripts/review/mail_3001.py` blokuje połączenia. `scripts/review/interop_3001.py` wymaga LibreOffice, Popplera, ReportLab i Tesseract z językiem angielskim. Narzędzia kontrolne pozostają poza paczką. Niżej podano wcześniejsze próby.

[Wyniki testów](RELEASE.md) · [Pobieranie](../README.md) · [Instrukcja](Instrukcja.md)

Użyj osobnego projektu i kopii przykładowego dokumentu. Pliki EXE są niepodpisane. Zachowaj włączoną ochronę systemu. Próby generowania tekstu wymagają lokalnego modelu Qwen. Nie trzeba podłączać poczty.

[Próby nowego pulpitu, podziału, okien, Skupienia i samouczka](Proby-pracy-z-plikami.md)

## Jedno polecenie w RC7

1. Sprawdź otwieranie Asystenta wyłącznie przez Ctrl+K. Zamknij okno i w polu na pulpicie wpisz **AI: narzędzia** i zweryfikuj liczbę 119. Wyszukaj „Porównaj dwa pisma DOCX”, dodaj dwa krótkie dokumenty i sprawdź raport z różnicami.
2. Wpisz **AI: Przywróć kopię projektów**, anuluj i sprawdź, czy projekt pozostał bez zmian.
3. Z modelem Qwen przygotuj pokaz i DOCX o sadzeniu ziół. Zmień temat na literaturę, wybierz ciemny zielony motyw i dopisz „bez animacji”. Porównaj ilustracje, treść, animacje i notatki.
4. Dodaj krótki PDF. Wpisz **AI: Zrób prezentację na podstawie tego PDF**. W folderze wynikowym powinien być tylko PPTX. Dodaj „oraz DOCX” i sprawdź również dokument Word.
5. Bez uruchamiania modelu wypróbuj **Materiał:** z instrukcji. Sprawdź, czy obie notatki i oba pytania są w PPTX i DOCX. Dodaj do polecenia „3 slajdy” przy dwóch notatkach. Program powinien zgłosić rozbieżność.

Powtórz każdy przykład z [instrukcji](Instrukcja.md). Sprawdź liczbę slajdów i notatki oraz animacje w PowerPoint. Uruchom dwukrotnie i porównaj foldery. Anuluj przygotowanie kolejnego projektu przed zapisem.

## Studio RC5

1. Otwórz arkusz, zmień komórkę i odłącz kartę dwuklikiem. Wróć do okna głównego. Sprawdź zmianę i historię cofania.
2. Zakreśl część skanu przy dwóch powiększeniach i dodaj dwie notatki. Usuń tylko drugą, cofnij i sprawdź pozycje w zapisanej kopii.
3. Wczytaj przykładowe CV, wybierz zdjęcie, dodaj dłuższą historię zatrudnienia i zapisz projekt. Porównaj obie strony PDF z podglądem.
4. Wstaw treść AI do pustych pól prezentacji. Sprawdź, czy pola ręczne zostały zachowane. Otwórz PPTX i zmień tytuł slajdu.
5. Przetestuj serię zdjęć na kopiach i przejrzyj przykładowy album CBZ. Do prób Ratunku użyj wyłącznie obrazu testowego i oddzielnego dysku docelowego.

## Katalog i pulpit

1. Wpisz „arkuzs” w katalogu. Sprawdź, czy podpowiada Arkusz. Wybierz wynik świadomie.
2. Oznacz Arkusz gwiazdką. Sprawdź filtr Ulubione, usuń gwiazdkę skrótem Ctrl+D i przywróć ją.
3. Przypisz Kalendarz do drugiego, a potem do czwartego pola na pulpicie. Sprawdź, że zostały cztery różne skróty. Uruchom program ponownie i sprawdź zapis ustawień.

## Pliki

1. Otwórz kopię dokumentu. Zamknij edytor i zmień kopię w innym programie. W Plikach odśwież listę i sprawdź filtr zmian.
2. Przypnij dokument. Przenieś go do innego folderu poza programem. Wyszukaj w brakujących, wskaż nową ścieżkę i sprawdź przypięcie.
3. Usuń wpis z ostatnich. Sprawdź w Eksploratorze plików, że kopia nadal istnieje.

## Kalendarz

1. Dodaj trzy próbne spotkania na wczoraj, dziś i jutro. Porównaj wyniki filtrów Dzisiaj i Zaległe.
2. Zarezerwuj dziś 14:30 i 15:00. Przy próbie dodania kolejnego spotkania na 14:30 sprawdź podpowiedź 15:30.
3. Wybierz Odłóż i jutro na 9:00. Zobacz, czy pierwotny termin pozostał bez zmian.

## Zgłoszenie problemu

Zapisz wariant instalacji, wersję Windows, skalę obrazu, kroki, oczekiwany rezultat i wynik. Przed publikacją zrzutu usuń dane osobowe, dokumenty i adresy. [Zgłoś błąd](https://github.com/JakubKownacki/Wallfice-Desktop/issues/new/choose).
