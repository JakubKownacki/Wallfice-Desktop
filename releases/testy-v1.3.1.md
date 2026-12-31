# Wallfice 1.3.1 · Wyniki prób z 31 grudnia 2026 r.

[Wydanie](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v1.3.1) · [Przebieg kompilacji i test na Windows](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/52866027321) · [Sprawdzony kod](https://github.com/JakubKownacki/Wallfice-Desktop/tree/2aabf7def80767a18ca591202f634874531b84da) · [Instrukcja](https://github.com/JakubKownacki/Wallfice-Desktop/blob/v1.3.1/docs/Instrukcja.md)

## Co sprawdziliśmy

| Obszar | Zakres i wynik |
| --- | --- |
| Instalacja | Windows Server 2022 x64. Instalacja, wersja plików EXE, start i odpowiedź okna, ponowna instalacja i odinstalowanie z zachowaniem bazy profilu. Osobne kontrole wersji przenośnej. |
| Regresja | W lokalnym środowisku testowym Linux i Qt przeszło 1078 testów i 195 podtestów w 84 modułach. Bez pominięć. Wystąpiły ostrzeżenia, m.in. o wycofywanych nazwach w PyAV. |
| Wspólna praca | Dokument → prezentacja → historia → PDF. Wycena → zlecenie → termin → rozliczenie → szkic EML. Grafika produktu → reklama → lektor → film. Sprawdzono rozdzielenie dwóch projektów i ponowne otwarcie profilu. |
| Podpis graficzny | Znak z pola rysowania w DOCX, zapis lokalny i ponowne użycie, obraz ze zdjęcia w PDF. Sprawdzono przezroczystość obrazu. To nie jest podpis kwalifikowany. |
| Tłumaczenie | Polski → angielski. Ponowny odczyt plików DOCX, XLSX, PPTX i PDF. Dodatkowo próba DOCX z 60 tabelami i 60 ilustracjami oraz arkusza z 10 000 wierszy i kontrolą każdej formuły. Anulowanie przed rozpoczęciem przekładu arkusza. |
| Zdjęcia i wydruk | Retusz obiektu na jednolitym tle, odnowienie, barwienie i powiększenie. Plakat na czterech stronach, zdjęcia na A4 i dwustronicowa broszura. Dodatkowo podgląd w Qt i wydruk do wirtualnej drukarki PDF. |
| Film | Automatyczne rozpoznanie lokalnego nagrania, osobne czasy i tekst lektora, grafiki, dodatkowy dźwięk, oczyszczanie, MP4, WAV i SRT, odczyt stanu projektu i przywracanie szkicu. Osobny film bez napisów z warstwą tekstową. |
| Sterowanie | Dziesięć poleceń Ctrl+K, import SRT, przeciąganie krawędzi głosu oraz grafik, dzielenie i łączenie napisów, powiększenie osi czasu, edycja obrazu w retuszu i powrót do filmu, cofanie i ponowienie tłumaczenia. |
| Strona | Lokalnie w Chromium sprawdzono 43 pozycje galerii, powiększanie, odsyłacze, kopiowanie linku na telefonie, odrzucenie błędnego pliku i widoki o szerokości 320, 390, 768, 1366 i 1920 pikseli. |

[![Podgląd montażu filmu z lektorem i napisami](../docs/site/preview/wf131-studio.webp)](https://jakubkownacki.github.io/Wallfice-Desktop/#pracownia-film)

## Pomiary

- Na serwerze testowym Windows rozpoznanie krótkiego polskiego nagrania trwało **9,61 s**. Eksport MP4 o wymiarach 540 × 540 pikseli z lektorem, napisami, dodatkowymi warstwami i oczyszczaniem trwał **3,98 s**. Ścieżki filmu mają po 6,58 s. W pomiarze eksportu użyto ręcznie ustalonych tekstów i czasów, aby porównać wynik z oczekiwanym.
- Lokalna próba czyszczenia 51 s mowy syntetycznej z dodanym przydźwiękiem 45 Hz i szumem zajęła około **0,37 s**. Poziom RMS w końcowej pauzie spadł z −34,6 do −76,1 dBFS. Różnica RMS pomiędzy czterema powtórzeniami mowy o różnej głośności zmalała z 6,0 do 1,9 dB. Po zapisie plik WAV nadal trwał 51 s. Próba dotyczy kontrolowanego sygnału, nie ocenia naturalności głosu.
- W lokalnej próbie dokument z powtarzającymi się wpisami tłumaczył się 1,05 s, a arkusz 0,63 s. Program tłumaczy identyczne frazy raz. Przy różnych treściach czasy będą dłuższe. Odnowienie, retusz fragmentu oraz powiększenie fotografii z 2172 × 724 do 4344 × 1448 zajęło 1,12 s.

Wyniki są pojedynczymi pomiarami na maszynach testowych. Nie są gwarancją czasu pracy na innym sprzęcie.

## Ograniczenia

- Test serwerowy nie zastępuje testu na fizycznych komputerach z Windows 10 i 11. Nie używano rzeczywistej drukarki ani nie przeprowadzono badań z użytkownikami.
- Sprawdzono widoki Qt przy 1366 × 768 i 1920 × 1080 oraz symulowanym skalowaniu. Przy 1366 × 768 i 125–150% dolne narzędzia wymagają przewijania w pionie. Przycisk zapisu MP4 pozostaje widoczny.
- Skan wymaga rozpoznania tekstu. Wynik tłumaczenia PDF to obraz stron. Długie tłumaczenia i pliki o złożonym układzie wymagają kontroli. Barwienie zdjęć nadaje kolory według jasności. Retusz interpoluje otoczenie maski. Nie odtwarza ukrytych szczegółów.
- Wbudowany lektor korzysta z eSpeak NG. Opcjonalne głosy wymagają pobrania. Nie zweryfikowano odsłuchowo wszystkich języków ani wszystkich połączeń narzędzi. Dodatkowe audio i pliki robocze montażu zostają w profilu. Do przenoszenia wyniku użyj MP4.
- Do tej aktualizacji nie dodano bibliotek uruchomieniowych. Sprawdzono metadane użytych zależności i skład pakietu. [Wykaz zależności i uwagi dotyczące Pillow i Qt](https://github.com/JakubKownacki/Wallfice-Desktop/blob/v1.3.1/docs/Zaleznosci.md) oraz [informacje o licencjach](https://github.com/JakubKownacki/Wallfice-Desktop/blob/v1.3.1/THIRD-PARTY-NOTICES.md). Instalator nie ma podpisu cyfrowego.

## Pliki

| Nazwa | Bajty | SHA-256 |
| --- | ---: | --- |
| [Wallfice-1.3.1-Windows-x64.exe](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.3.1/Wallfice-1.3.1-Windows-x64.exe) | 508 401 480 | `97c94da29e8634e4f6bf034eb274b9ea74ec8326594568b3a3471223d6ebcfa5` |
| [Wallfice-1.3.1-Portable-x64.zip](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.3.1/Wallfice-1.3.1-Portable-x64.zip) | 510 625 983 | `89543b7cfadbbaf5e9e30b4f9f23c0f8e2a7cf360201dc6f3677d7cc6e2e5b3e` |
| [Wallfice-1.3.1-Zrodla.zip](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.3.1/Wallfice-1.3.1-Zrodla.zip) | 34 808 626 | `417c5f165f820959bfa5e7ee0637924b63d344e49c71aa38b8f541dcb27a2427` |
