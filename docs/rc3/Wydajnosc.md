# Pomiary 1.2.1 i 3.0.0 na tym samym stanowisku

> **Archiwum.** Ten materiał opisuje wcześniejsze prace. [Aktualne wydanie 3.0.0 RC2](../RELEASE.md) · [Instrukcja](../Instrukcja.md) · [Galeria](../Galeria.md)

Linux x86-64, Intel Xeon Platinum 8370C, dwa dostępne CPU, około 9,7 GiB pamięci środowiska, Python 3.12.16, PySide6 6.8.3, Qt Offscreen, styl Fusion. Każda próba miała nowy proces i osobny profil. Kolejność A, B, B, A, A, B. Tabela podaje mediany z trzech prób dla każdej wersji. Środowisko współdzielone powoduje znaczny rozrzut. Zestawienie zachowuje odczyty z pierwszej sesji. Po odtworzeniu środowiska surowe logi tych pomiarów nie są dostępne.

| Pomiar | 1.2.1 | 3.0.0 |
| --- | --- | --- |
| Pierwszy obraz w nowym procesie (s) | **3,376** | **2,629** |
| Szczyt RSS do pierwszego obrazu (MiB) | **152,3** | **164,0** |
| 50 cykli pulpitu, katalogu, filtra i tekstu (s) | **3,55** | **6,586** |
| 10 000 formuł, suma 100 010 000 (s) | **1,678** | **1,682** |
| Filtr OCR i wyczyszczenie (ms) | **32,7** | **67,45** |
| Eksport DOCX (ms) | **35,74** | **63,35** |
| Otwarcie DOCX (ms) | **635,7** | **758,76** |
| Eksport XLSX (ms) | **6,84** | **4,86** |
| Otwarcie XLSX (ms) | **808,07** | **1088,39** |
| Eksport PDF (ms) | **123,86** | **120,82** |
| Otwarcie PDF (ms) | **421,81** | **577,29** |
| Eksport PPTX (ms) | **86,49** | **76,13** |
| Otwarcie PPTX (ms) | **357,99** | **356,27** |
| OCR skanu oferty (ms) | **2366,94** | **2511,06** |

Skrypt scripts/review/performance.py mierzy utworzenie projektu i wyświetlenie pierwszej klatki w oknie 1366 × 768, następnie 50 zmian widoku i przeliczenie arkusza z iloczynami. Wynik pamięci jest szczytem procesu. Nie mierzono czasu od uruchomienia systemu ani pamięci po długiej pracy.

W dodatkowym pomiarze ustawiano i usuwano filtr OCR 50 razy, eksportowano trzy dwujęzyczne napisy z pamięci i otwierano wygenerowane dane w kolejnych edytorach aż do pierwszej klatki. OCR dotyczy examples/ocr/Oferta-skan.pdf. Wymagana wartość roczna to 2226 zł. Wynik zależy również od pamięci podręcznej i ładowania bibliotek.

Dla Qwen3-4B-Instruct-2507 Q4_K_M odnotowano 702,1 s w pierwszej próbie z jedną poprawnie odczytaną ofertą, 1361,3 s po wydłużeniu limitu, 97,9 s po zawężeniu klasyfikacji z dwiema zaakceptowanymi ofertami i 433,9 s dla trzech ofert po doprecyzowaniu obsługi brakującego okresu. Te próby wykonywano przy różnym obciążeniu CPU i różnym zakresie wyniku. Nie wyznaczają współczynnika przyspieszenia.

Brak pomiarów zimnego startu Windows, przewijania w klatkach na sekundę i porównywalnego powtórzenia dla długich dokumentów.

## Powtórzenie po poprawce PDF

W odtworzonym środowisku testowym porównano 9c84e14 i b70c0f4. Zastosowano ten sam skrypt scripts/review/performance.py, profile tymczasowe i kolejność A, B, B, A, A, B. W archiwum testowym zachowano sześć logów w last/bench. Przed badaniem każdej wersji załadowano zależności ze źródeł. Test dotyczy procesu pod Linuksem, bez rzeczywistego ekranu. Nie opróżniano pamięci podręcznej systemu. Dane w tabeli to mediany.

| Pomiar | 1.2.1 | 3.0.0 po poprawce PDF |
| --- | --- | --- |
| Pierwszy obraz w nowym procesie | 1,816 s | 1,840 s |
| Szczyt RSS do pierwszego obrazu | 160,4 MiB | 172,4 MiB |
| 50 cykli widoków i filtrowania | 2,476 s | 3,289 s |
| 10 000 formuł, suma 100 010 000 | 1,182 s | 1,082 s |

W drugiej serii pierwsza klatka pojawiała się w podobnym czasie. Wcześniejszy wynik nie pozwala obiecać przyspieszenia startu. Zarówno w pierwszej serii, jak i w powtórzeniu pulpit zużywał około 12 MiB więcej, a zmiany widoków z filtrowaniem trwały dłużej. Priorytetem jest ograniczenie pracy nad ukrytymi elementami katalogu. Z trzech prób nie wynika, że każdemu użytkownikowi arkusz przyspieszy.
