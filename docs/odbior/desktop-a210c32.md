# Wallfice 1.0 dla Windows x64

27 grudnia 2026 · wersja pliku 3.0.0.11 · [kod a210c32](https://github.com/JakubKownacki/Wallfice-Desktop/tree/a210c328c3792563728f8fd8b0d170a9a0cb8cf5) · [pobieranie](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/wallfice-1.0-a210c32)

**Instalator wyświetla „Wersja testowa”.** Pliki nie mają podpisu cyfrowego. Pozostaw włączoną ochronę systemu. Przed aktualizacją zamknij program i zrób kopię profilu oraz dokumentów. Kilka wydań korzysta z numeru 3.0.0.11. Porównaj sumę pobranego pliku z tabelą.

## Fiszki z dokumentu

1. Naciśnij **Ctrl+K**. Wpisz **zrób mi fiszki** lub np. **zrób mi 10 fiszek**.
2. Przeciągnij dokument, wybierz **Dodaj dokument** lub wklej notatki. W edytorze tekstu możesz użyć zaznaczenia. Jeśli materiał jest krótki, zestaw może zawierać mniej kart, niż podano w poleceniu.
3. Zatwierdź polecenie. Wallfice Edu zapisze zestaw i pokaże pierwszą kartę. W bibliotece możesz wznowić przerwaną rundę.

Szybkie tworzenie działa lokalnie i nie wymaga modelu. Najczytelniejsze karty powstają z definicji, dat, liczb z jednostkami oraz par typu „Francja – Paryż”. Po rozpoznaniu tekstu ze zdjęć sprawdź pisownię. Aby model dopracował pytania, wybierz **+ Nowy**, dodaj materiał i kliknij **Ułóż z AI**. Opcje przedmiotu, terminu i liczby pytań rozwiniesz w formularzu.

## Czasy z prób

Pomiary na Linuksie w oknie Qt od zatwierdzenia materiału do pierwszej karty, bez czasu wybierania pliku. To pojedyncze przykłady. Sprzęt, format i długość dokumentu wpływają na wynik.

| Plik | Przykład | Czas |
| --- | --- | ---: |
| DOCX | 6 państw i stolic | 1,09 s |
| TXT | 3 państwa i stolice | 0,27 s |
| PDF tekstowy | 3 państwa i stolice | 0,36 s |
| PPTX | 3 slajdy | 0,60 s |
| PNG z rozpoznawaniem tekstu | 3 państwa i stolice | 4,41 s |

W osobnej próbie odczyt dokumentu DOCX z 2400 definicjami i wybór 10 fiszek z całego materiału zajęły 0,25 s. Ten pomiar nie obejmował uruchomienia okna i zapisu. Sprawdzono też połączenie materiału z EPUB i Markdown oraz tworzenie kart z zaznaczonego tekstu.

W próbie z ośmioma kartami lokalny Qwen3 4B poprawił sześć pytań w 37 s. Zachował odpowiedzi i źródła. Limit generowania w Edu wynosi 45 s. Podczas dwóch prób z przekroczeniem limitu podgląd był gotowy po około 47 s, po zatrzymaniu modelu. Zawierał wszystkie osiem kart utworzonych z materiału. Limit nie obejmuje pobierania modelu, odczytu pliku ani OCR.

## Wyniki kontroli

- Lokalnie przeszło 868 testów w 74 modułach. Ponownie wykonano 21 testów Edu na kodzie wypakowanym z EXE. Wszystkie 321 plików Pythona aplikacji w EXE było zgodnych ze źródłami. Przy skalowaniu od 100% do 200% co 25 punktów procentowych sprawdzono tworzenie kart przez Ctrl+K po wybraniu pliku, wklejeniu tekstu i podaniu treści w poleceniu.
- [Kompilacja i testy instalatorów](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/52150136200) objęły Windows Server 2022 x64 oraz Windows 11 ARM64. Wszystkie 16 zadań zakończyło się pomyślnie. Były wśród nich próby instalacji internetowej, USB, wersji przenośnej oraz aktualizacji i odtwarzania kopii.
- [Wersja przenośna i audyt](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/52150722252) przeszły dodatkową kontrolę. Na Windows Server 2022 uruchomiono 21 testów Edu z dołączonym środowiskiem programu. W teście Ctrl+K sprawdzono dokument DOCX, utworzenie i odczyt zestawu oraz przejście do treningu.
- Audyt objął 28 zależności i 117 plików Pillow. W pełnym Pillow 13.0.0 nadal widnieje zgłoszenie [CVE-2026-137940](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). Audyt paczki potwierdził pominięcie modułów ImageMath i _imagingmath.
- Sprawdzono pobieranie bez logowania oraz sumy wszystkich czterech plików z GitHub Releases. Porównano też 321 plików Pythona w ZIP ze źródłami. Przy szerokości 320, 390 i 1366 pikseli strona mieściła się w oknie. Weryfikator rozpoznał właściwe EXE i ZIP oraz odrzucił oba po zmianie jednego bajtu.

## Pliki i sumy SHA-256

| Plik | Bajty | SHA-256 |
| --- | ---: | --- |
| Wallfice-3.0.0-Windows-x64.exe | 22646959 | `5e8403953769cced1e31640319c3fbbf1a84055668a00238f7391999a3570dc7` |
| Wallfice-1.0-Instalator.zip | 22648380 | `59a096c9a1bc4cc63c36cda06018ab81178bc79d9a2791a7d03122de0401831f` |
| Wallfice-1.0-USB.zip | 510076467 | `ce3e7442bab51ea5388d78f3626c6df5212577d2cd504087d5ac00e36858113f` |
| Wallfice-3.0.0-Windows-x64.zip | 500530927 | `6d74771bfd2f40b5084f119e7ced6f9a4fafdf5d69c32f73a67481be2be5761e` |

[Sprawdź instalator internetowy w przeglądarce](https://jakubkownacki.github.io/Wallfice-Desktop/#zip-check) · [Pobierz sumy SHA-256](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/wallfice-1.0-a210c32/SHA256SUMS.txt)

## Ograniczenia

Brakuje osobnych prób na zwykłych Windows 10 x64 i Windows 11 x64 oraz podpisu wydawcy. Pozostają otwarte kwestie [Qt 6.12.1](https://github.com/JakubKownacki/Wallfice-Desktop/blob/main/docs/odbior/desktop-4b283a5.md) i potwierdzenia warunków redystrybucji wybranych składników, w tym spylls i opcjonalnych głosów. [Rejestr zależności](https://github.com/JakubKownacki/Wallfice-Desktop/blob/a210c328c3792563728f8fd8b0d170a9a0cb8cf5/THIRD-PARTY-NOTICES.md)
