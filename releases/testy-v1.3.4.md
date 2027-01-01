# Co sprawdziliśmy w Wallfice 1.3.4

1 stycznia 2027 · [Wydanie i pliki do pobrania](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v1.3.4) · [Sumy SHA-256](v1.3.4.sha256) · [Zakres prób dla 119 narzędzi](zakres-v1.3.4.csv)

## Aktualizacja i usuwanie danych

**Aktualizując Wallfice, nie odinstalowuj poprzedniej wersji.** Zrób kopię ważnych plików poza profilem, zamknij program i uruchom instalator. Wersja instalowana i przenośna korzystają z tych samych danych.

Po potwierdzeniu odinstalowania wersja 1.3.4 usuwa dane Wallfice z domyślnego profilu na bieżącym koncie Windows. Obejmuje to lokalne projekty, przywrócone profile, pocztę zapisaną w aplikacji, ustawienia, modele i pliki robocze. Zewnętrzne dokumenty, kopie zapasowe, niestandardowe foldery użytkownika oraz osobny profil wersji testowej pozostają na dysku. W przypadku samego ZIP-a najpierw użyj **Ustawienia → Prywatność → Usuń dane**, a potem usuń rozpakowany folder.

Ta operacja nie nadpisuje wolnego miejsca, kopii systemowych ani dzienników Windows. W trybie cichym odinstalowanie także usuwa dane. Aktywna sesja lub blokada profilu zatrzymuje usuwanie w tym trybie.

## Windows Server 2022 x64

[Budowa i próby pakietów](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/53154754372) objęły instalator i wersję przenośną. Użyto tymczasowych profili oraz przykładowych danych.

- Instalator otworzył działające okno programu. Powtórna instalacja tej samej wersji zachowała identyczną sumę kontrolną testowej bazy użytkownika.
- Po cichym odinstalowaniu zniknął domyślny profil testowy wraz z przywróconym profilem, plikami źródłowymi, wynikami, projektami filmowymi, modelami i pamięcią podręczną. Osobny katalog z danymi użytkownika pozostał nienaruszony.
- W wersji przenośnej oraz zainstalowanej sprawdzono usuwanie danych z poziomu aplikacji. Osobne testy kodu obejmują anulowanie odinstalowania, niepełny profil bez bazy, równoczesną pracę, blokadę hasłem i odmowę przechodzenia przez dowiązania.
- Próby funkcji objęły m.in. tłumaczenie dokumentów, podpis graficzny, kosztorys po ponownym otwarciu, retusz zdjęć, lokalne wycinanie tła, automatyczne napisy, generowanie mowy przez Gosię, odszumianie oraz zapis filmu MP4 z głosem i napisami.

Nie wykonano osobnych prób na Windows 10 ani 11. Ponowna instalacja 1.3.4 nie obejmuje wszystkich możliwych migracji z wcześniejszych wydań. Instalator nie ma podpisu cyfrowego.

## Kontrola kodu i publikacji

- [Testy repozytorium](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/53154754310) zakończyły się powodzeniem w 94 modułach. Tabela zakresu wskazuje ograniczenia każdego scenariusza. Część prób kończy się przy wyborze pliku lub urządzenia.
- [Publikacja](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/53178586672) obejmowała porównanie archiwum z testowanym pakietem oraz pobranie wszystkich czterech plików bez logowania. Instalator, ZIP programu, ZIP źródeł i plik z sumami były identyczne z opublikowanymi wzorcami.
- W lokalnym podglądzie strony w Chromium sprawdzono 46 widoków galerii przy szerokościach 320, 390, 768, 1024 i 1366 pikseli, powiększanie nowych ujęć na telefonie i komputerze, nawigację, odsyłacze, sumy i rozmiary w formularzu oraz odrzucenie niewłaściwego pliku. Zrzuty przedstawiają interfejs Qt z danymi demonstracyjnymi. Wygląd na Windows może się nieznacznie różnić. Film z głosem Gosi pozostaje przykładem z 1.3.3.
- Pakiet zawiera Qt 6.12.1. [Komunikat producenta o CVE-2026-124650](https://www.qt.io/blog/security-advisory-cve-2026-124650-qt) dotyczy wczytywania niezaufanych czcionek. Wallfice sprawdza sumy swoich dwóch plików DM Sans przed rejestracją. Pozostaje sprawdzenie wydania Qt z poprawką. [Opis zależności](../docs/Zaleznosci.md).
