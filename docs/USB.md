# Wallfice 3.0.0 na pendrivie

**[Instaluj pełną wersję offline](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-3.0.0-USB.exe)** · Windows x64 · kreator 11,6 MB

1. Na komputerze z internetem uruchom pobrany kreator. Wskaż folder na pendrivie z co najmniej 5 GB wolnego miejsca i wybierz **Pobierz**.
2. Poczekaj na potwierdzenie. Komplet to 10 plików o łącznym rozmiarze 4 534 015 872 bajtów. Kreator sprawdza każdą sumę SHA-256. Po przerwie wybierz ponownie ten sam folder. Poprawne, ukończone pliki zostaną pominięte.
3. Na komputerze bez internetu przygotuj 7 GB miejsca. Zamknij Wallfice. Otwórz folder i uruchom tylko **Wallfice-Instaluj.exe**. Zostaw pliki modeli obok niego. Instalator połączy je samodzielnie.

Wydanie przedpremierowe bez podpisu. Przed aktualizacją wykonaj kopię profilu i dokumentów. Zachowaj włączoną ochronę systemu.

## Pobieranie ręczne

Jeśli nie używasz kreatora, pobierz poniższe pliki do jednego pustego folderu. Pozostaw oryginalne nazwy. Sprawdź [sumy SHA-256](../releases/SHA256SUMS.txt). Sam plik instalatora nie wystarczy do pierwszej instalacji offline.

| Plik | Rozmiar | Zawartość |
| --- | ---: | --- |
| [Wallfice-Instaluj.exe](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Instaluj.exe) | 497,0 MB | Program i instalator |
| [Wallfice-Mowa.001](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Mowa.001) | 363,5 MB | Tłumaczenia i mowa |
| [Wallfice-Mowa.002](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Mowa.002) | 370,5 MB | Tłumaczenia i mowa |
| [Wallfice-Mowa.003](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Mowa.003) | 362,5 MB | Tłumaczenia i mowa |
| [Wallfice-Mowa.004](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Mowa.004) | 443,2 MB | Tłumaczenia i mowa |
| [Wallfice-Qwen.001](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Qwen.001) | 500,0 MB | Model Qwen |
| [Wallfice-Qwen.002](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Qwen.002) | 500,0 MB | Model Qwen |
| [Wallfice-Qwen.003](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Qwen.003) | 500,0 MB | Model Qwen |
| [Wallfice-Qwen.004](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Qwen.004) | 500,0 MB | Model Qwen |
| [Wallfice-Qwen.005](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.1/Wallfice-Qwen.005) | 497,3 MB | Model Qwen |

Aby sprawdzić sumy samodzielnie, w PowerShell otwartym w folderze z plikami uruchom `Get-FileHash -Algorithm SHA256 .\Wallfice-*`. Jeśli rozmiar lub skrót jest inny, pobierz tę część ponownie do pustego folderu. Nie łącz części z różnych wydań.

[Powrót do pobierania](../README.md) · [Pierwsze kroki](Instrukcja.md#pierwsze-kroki) · [Zakres testów](RELEASE.md)
