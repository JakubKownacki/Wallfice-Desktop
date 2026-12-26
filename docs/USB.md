# Wallfice 3.0.0 RC7 na pendrivie

**Kompilacja testowa 3.0.0.10.** Pobierz zestaw przygotowawczy z testu GitHub Actions. Skopiuj do wybranego folderu tylko Wallfice-Instaluj.exe z tego zestawu. Uruchom kreator na komputerze z internetem. Sprawdza plik i pobiera dziewięć części. Jeżeli suma jest błędna, odłóż wadliwy plik poza folder i ponów. Na odłączonym komputerze uruchom Wallfice-Instaluj.exe obok wszystkich części. Publiczny instalator z innej wersji nie pasuje. Adres v3.0.0 uruchomimy dopiero po zatwierdzeniu wydania. Poniższe odnośniki dotyczą wcześniejszego wydania.

**[Instaluj pełną wersję offline](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.7/Wallfice-3.0.0-USB.exe)** · Windows x64 · kreator 11,6 MB

1. Na komputerze z internetem uruchom pobrany kreator. Wskaż folder na pendrivie z co najmniej 5 GB wolnego miejsca i wybierz **Pobierz**.
2. Poczekaj na potwierdzenie. Komplet to 10 plików o łącznym rozmiarze 4 534 099 479 bajtów. Kreator sprawdza każdą sumę SHA-256. Po przerwie wybierz ponownie ten sam folder. Poprawne, ukończone pliki zostaną pominięte.
3. Na komputerze bez internetu przygotuj 7 GB miejsca. Zamknij Wallfice. Otwórz folder i uruchom tylko **Wallfice-Instaluj.exe**. Zostaw pliki modeli obok niego. Instalator połączy je samodzielnie.

Wydanie przedpremierowe bez podpisu. Przed aktualizacją wykonaj kopię profilu i dokumentów. Zachowaj włączoną ochronę systemu.

## Masz już komplet RC1, RC2, RC3, RC4, RC5 lub RC6?

Wybierz nowy folder. Skopiuj do niego cztery pliki Mowa i pięć części Qwen ze sprawdzonego zestawu RC1, RC2, RC3, RC4, RC5 lub RC6. Uruchom kreator RC7 i wskaż ten folder. Kreator zweryfikuje sumy i pobierze brakujący instalator. Wcześniejszy plik Wallfice-Instaluj.exe zostaw w starym folderze.

## Pobieranie ręczne

Program i kreator pochodzą z RC7. Dziewięć niezmienionych plików modeli jest nadal hostowanych w RC1. O zgodności decydują sumy z [manifestu RC7](../releases/usb-3.0.0.json).

Jeśli nie używasz kreatora, pobierz poniższe pliki do jednego pustego folderu. Pozostaw oryginalne nazwy. Sprawdź [sumy SHA-256](../releases/SHA256SUMS.txt). Sam plik instalatora nie wystarczy do pierwszej instalacji offline.

| Plik | Rozmiar | Zawartość |
| --- | ---: | --- |
| [Wallfice-Instaluj.exe](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.7/Wallfice-Instaluj.exe) | 497,1 MB | Program i instalator |
| [Wallfice-Mowa.001](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Mowa.001) | 363,5 MB | Tłumaczenia i mowa |
| [Wallfice-Mowa.002](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Mowa.002) | 370,5 MB | Tłumaczenia i mowa |
| [Wallfice-Mowa.003](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Mowa.003) | 362,5 MB | Tłumaczenia i mowa |
| [Wallfice-Mowa.004](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Mowa.004) | 443,2 MB | Tłumaczenia i mowa |
| [Wallfice-Qwen.001](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Qwen.001) | 500,0 MB | Model Qwen |
| [Wallfice-Qwen.002](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Qwen.002) | 500,0 MB | Model Qwen |
| [Wallfice-Qwen.003](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Qwen.003) | 500,0 MB | Model Qwen |
| [Wallfice-Qwen.004](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Qwen.004) | 500,0 MB | Model Qwen |
| [Wallfice-Qwen.005](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Qwen.005) | 497,3 MB | Model Qwen |

Aby sprawdzić sumy samodzielnie, w PowerShell otwartym w folderze z plikami uruchom `Get-FileHash -Algorithm SHA256 .\Wallfice-*`. Jeśli rozmiar lub skrót jest inny, pobierz tę część ponownie do pustego folderu. Używaj wyłącznie części zgodnych z manifestem RC7.

[Powrót do pobierania](../README.md) · [Pierwsze kroki](Instrukcja.md#pierwsze-kroki) · [Zakres testów](RELEASE.md)
