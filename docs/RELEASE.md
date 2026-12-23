# Wallfice 3.0.0 RC3 dla Windows x64

[Instalator internetowy](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.3/Wallfice-3.0.0-Windows-x64.exe) · [Zestaw offline](USB.md) · [Wydanie na GitHubie](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v3.0.0-rc.3) · [Sumy SHA-256](../releases/SHA256SUMS.txt)

**Wydanie testowe, bez podpisu cyfrowego.** Przed aktualizacją zamknij Wallfice i wykonaj kopię dokumentów oraz profilu. W systemie i w aplikacji pozostaje numer 3.0.0. Wariant instalatora rozpoznasz po oznaczeniu RC3 i sumie SHA-256.

## Co się zmieniło

[Ustaw pulpit po swojemu](Instrukcja.md#nowości-w-rc3), otwórz dwa pliki obok siebie, przenieś kartę do innego okna lub włącz Skupienie. W menu Pomoc znajdziesz pięciostopniowe ćwiczenie z przykładowym cennikiem i ofertą.

## Testy

Po publikacji ponownie pobrano oba instalatory, kreator USB, archiwum ZIP i plik z sumami. Wszystkie pięć plików było identycznych z lokalnymi kopiami. [Testy aplikacji w Qt](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51452357224/job/158996729429) oraz [kontrola instalatorów i zakresu podpisywania](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51452357224/job/158996729909) zakończyły się powodzeniem.

- [Praca z plikami](Proby-pracy-z-plikami.md) i [wyniki modułów](Wyniki-pracy-z-plikami.csv). Próby Qt na Linuksie obejmowały m.in. przenoszenie kart, wznowienie ćwiczenia i odzyskanie dwóch kart po wymuszonym zakończeniu procesu po autozapisie.
- [Pakowanie instalatorów](BUILD.md). Po rozpakowaniu sprawdzono 593 pliki wariantu internetowego oraz 2784 pliki wariantu offline. Zweryfikowano 2783 sumy offline i zgodność manifestu kreatora z instalatorem USB.
- [Testy opublikowanych plików na Windows Server 2022](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51452938519) dla tagu v3.0.0-rc.3.

## Ograniczenia i otwarte sprawy

- [Audyt zależności](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/51452357224/job/158996730025) zakończył się błędem. Narzędzie pip-audit zgłosiło Pillow 13.0.0 (CVE-2026-137940) i pypdf 6.21.4 (CVE-2026-150312). W RC3 zachowano te same wersje bibliotek. Do prób wybieraj własne, zaufane dokumenty i obrazy.
- Pozostają próby na czystych Windows 10 i 11 x64, instalacja na odłączonym komputerze z fizycznego pendrive’a oraz pełna weryfikacja licencji dołączonych bibliotek.
- Sprawdzenie przycisków nie obejmuje każdej operacji wewnątrz narzędzi. Przy złożonych dokumentach sprawdź układ po zapisie. Wyniki AI, OCR i tłumaczenia porównaj ze źródłami.

[Próby do powtórzenia](TESTY.md) · [Prywatność](PRIVACY.md) · [Zależności](Zaleznosci.md) · [Raport poprzedniego wydania RC2](https://github.com/JakubKownacki/Wallfice-Desktop/blob/260930eb082efd831f13c9c1d8530087adeea510/docs/RELEASE.md)
