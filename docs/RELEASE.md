# Wallfice 3.0.0 RC2 dla Windows x64

[Pliki do pobrania](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v3.0.0-rc.2) · [Instrukcja](Instrukcja.md) · [Galeria](Galeria.md) · [Sumy SHA-256](../releases/SHA256SUMS.txt)

**23 grudnia 2026 · wydanie przedpremierowe.** W aplikacji widnieje numer 3.0.0. Tag `v3.0.0-rc.2` wskazuje [kod tej kompilacji](https://github.com/JakubKownacki/Wallfice-Desktop/commit/c13f1a48ea760d0f9815f8785c81eadbed4dd16c). Instalatory i kreator USB nie mają podpisu Authenticode. Przed aktualizacją zachowaj kopię dokumentów i profilu. Zostaw włączoną ochronę systemu.

## Co się zmieniło

Nowy pulpit ma odświeżone logo, ikony i animacje. Do [119 narzędzi](Funkcje.md) prowadzi wspólna wyszukiwarka. [Dziewięć usprawnień](Instrukcja.md#nowości-w-rc2) ułatwia codzienną pracę.

- **Narzędzia** podpowiadają wyniki po literówce. Oznacz ulubione gwiazdką i wybierz cztery skróty na pulpicie.
- **Pliki** pokazują zmiany i brakujące dokumenty. Po przeniesieniu wskaż nową ścieżkę. Możesz też wyczyścić wpis z historii bez usuwania pliku.
- **Kalendarz** pozwala zobaczyć dzisiejsze i zaległe sprawy, podpowiada inną godzinę przy zajętym terminie i pozwala odłożyć przypomnienie. Porównuje godziny rozpoczęcia wydarzeń.

## Który plik wybrać

| Wariant | Co zrobić |
| --- | --- |
| [Instalator internetowy, 22,3 MB](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.2/Wallfice-3.0.0-Windows-x64.exe) | Otwórz plik na komputerze z internetem. Wybierz, czy pobrać też duży model AI. |
| [Kreator offline, 11,6 MB](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.2/Wallfice-3.0.0-USB.exe) | Na komputerze z internetem przygotuj folder z 10 plikami, łącznie 4,53 GB. Przenieś go w całości. Uruchom Wallfice-Instaluj.exe. [Instrukcja i ponowne użycie modeli z RC1](USB.md). |
| [Wersja przenośna, 499 MB](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.2/Wallfice-3.0.0-9-ulepszen-Windows-x64.zip) | Rozpakuj cały ZIP. Uruchom Wallfice.exe. Duży model AI pobiera się oddzielnie. |

## Wyniki kontroli

Wszystkie pięć publicznych załączników RC2 pobrano ponownie i porównano z oryginałami. Oba instalatory, kreator USB, archiwum ZIP i plik z sumami były identyczne bajt po bajcie.

| Zakres | Wynik |
| --- | --- |
| [Instalator internetowy na Windows Server 2022](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51436935307/job/158944139892) | Po pobraniu zweryfikowano 2189 składników. Program uruchomił się. Model Qwen załadował się i przeszedł próbę na procesorze. Przeszły 43 testy po instalacji. Odinstalowanie zachowało profil testowy. |
| [Kreator USB na Windows Server 2022](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51436935307/job/158944139075) | Kreator pobrał 10 plików. Test sprawdził ich sumy i zainstalował program z lokalnego folderu na maszynie wirtualnej. Po sprawdzeniu 2189 składników przeszły 43 testy. Odinstalowanie zachowało profil testowy. |
| [Kod aplikacji i Qt](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51435075446/job/158937650613) | Na Linuksie przeszły próby w 54 modułach. Osobno sprawdzono 119 przycisków katalogu, wyszukiwanie i przekazanie poleceń. |
| [Zawartość EXE](../tools/preview_rc2.py) | Po rozpakowaniu porównano 589 plików instalatora internetowego i 2780 plików instalatora offline. Sprawdzono 2779 sum w pakiecie offline oraz 181 sum zasobów, w tym 105 ikon. |
| Odzyskiwanie plików | Na danych próbnych sprawdzono kopie DOCX i XLSX przez SHA-256. Zachowano wszystkie sześć źródeł. Możliwość odzyskania zależy od stanu danych. |
| [Strona i zrzuty](https://jakubkownacki.github.io/Wallfice-Desktop/#galeria) | Na profilu testowym wykonano 27 zrzutów z aplikacji Qt. Sprawdzono galerię, powiększanie, filtry i katalog na stronie przy szerokościach 320, 390, 900 oraz 1440 px. |

W [pierwszej próbie Windows](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51435909742) test układu katalogu wykonywany w trybie Qt offscreen wykrył jedną kolumnę zamiast dwóch. [Powtórka](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51436935307) korzysta z natywnego wyświetlania okien Windows. Zmieniono [ustawienie środowiska testowego](https://github.com/JakubKownacki/Wallfice-Desktop/commit/3446d71e8f19935c3c68cbe155c416f0a4619a51). Pliki wydania i wymagania testu pozostały takie same.

## Ograniczenia i otwarte sprawy

- [Audyt zależności](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51435075446/job/158937650721) zakończył się błędem. Narzędzie pip-audit zgłosiło Pillow 13.0.0 (CVE-2026-137940) i pypdf 6.21.4 (CVE-2026-150312). RC2 nadal zawiera te wersje. Do prób wybieraj własne, zaufane dokumenty i obrazy.
- Pozostają próby na czystych Windows 10 i 11 x64, instalacja na odłączonym komputerze z fizycznego pendrive’a oraz pełna weryfikacja licencji dołączonych bibliotek.
- Sprawdzenie przycisków nie obejmuje każdej operacji wewnątrz narzędzi. Przy złożonych dokumentach sprawdź układ po zapisie. Wyniki AI, OCR i tłumaczenia porównaj ze źródłami.

[Scenariusze testów](TESTY.md) · [Budowanie](BUILD.md) · [Manifest USB](../releases/usb-3.0.0.json) · [Zależności](Zaleznosci.md) · [Podpisywanie](WYDANIE.md) · [Archiwalny raport RC1](https://github.com/JakubKownacki/Wallfice-Desktop/blob/87a47d2e3b8eb0e8059932a25704f4a36c7b8076/docs/RELEASE.md) · [Sumy RC1](../releases/v3.0.0-rc.1.sha256)
