<p align="center">
  <a href="https://jakubkownacki.github.io/Wallfice-Desktop/"><img src="docs/site/wallfice.png" width="72" alt="Wallfice"></a>
</p>

<h1 align="center">Wallfice 1.3.4</h1>
<p align="center">
  <strong>Jeden program do wszystkiego, co robisz na komputerze.</strong><br>
  Dokumenty, zdjęcia, film, głos, prezentacje, PDF, fiszki i strony WWW.<br>
  Po polsku. Bez konta i abonamentu. Także bez internetu.
</p>

<p align="center">
  <a href="https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.3.4/Wallfice-1.3.4-Windows-x64.exe"><strong>Pobierz na Windows x64 · EXE 651,9 MB</strong></a> &nbsp; · &nbsp;
  <a href="https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.3.4/Wallfice-1.3.4-Portable-x64.zip"><strong>Wersja przenośna · ZIP 653,3 MB</strong></a>
</p>
<p align="center">
  <a href="https://jakubkownacki.github.io/Wallfice-Desktop/">Strona główna</a> ·
  <a href="https://jakubkownacki.github.io/Wallfice-Desktop/#katalog">Katalog narzędzi</a> ·
  <a href="https://github.com/JakubKownacki/Wallfice-Desktop/blob/v1.3.4/docs/Instrukcja.md">Pomoc</a> ·
  <a href="https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.3.4/Wallfice-1.3.4-Zrodla.zip">Źródła z zasobami</a> ·
  <a href="https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.3.4/SHA256SUMS.txt">SHA-256</a>
</p>

[![Przykład montażu filmu w Wallfice](docs/site/preview/wf133-studio.webp)](https://jakubkownacki.github.io/Wallfice-Desktop/film/#nad-jeziorem)

## Co zmieniło się w 1.3.4

- **Zdjęcia i CV**. Wciśnij Ctrl+K, dodaj zdjęcie i wpisz „Usuń tło ze zdjęcia i dodaj je do CV”. Wycięcie możesz poprawić pędzlem.
- **Dokumenty**. OCR powiększa drobny druk. Podczas tłumaczenia program zachowuje adresy e-mail i linki w dokumencie.
- **Napisy i głos**. Edytor ostrzega, gdy zabraknie czasu na przeczytanie napisu. Zmieniliśmy odszumianie oraz sposób, w jaki lektor czyta godziny i numery telefonów.
- **Studio WWW**. Opisz, dla kogo tworzysz stronę. Możesz określić godziny otwarcia lub poprosić o stronę bez formularza.
- **Usuwanie danych**. Potwierdzenie odinstalowania usuwa domyślny profil Wallfice z bieżącego konta Windows. Jeśli chcesz zaktualizować program, uruchom nowy instalator bez odinstalowywania poprzedniej wersji.

[Zakres prób dla 119 narzędzi](releases/zakres-v1.3.4.csv) · [Testy wydania](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/test-13.yml)

## Pracownia dla firm

Wybierz **Dla firmy** przy polu poleceń lub użyj **Ctrl+K**. [Obejrzyj 10 widoków Pracowni](https://jakubkownacki.github.io/Wallfice-Desktop/#pracownia).

[![Studio marki i wybór 12 wariantów logo](docs/site/preview/wf13-0.webp)](https://jakubkownacki.github.io/Wallfice-Desktop/#pracownia)

| Zadanie | Narzędzia w Pracowni |
| --- | --- |
| Przygotuj logo i materiały w siedmiu formatach | Studio marki i Studio reklamy |
| Przelicz stawkę, zapisz wycenę i przyjmij zlecenie | Kalkulator wyceny i Centrum firmy |
| Zbuduj lokalny rejestr lub sprawdź stronę HTML | Aplikacje WWW i Naprawa strony |
| Przymierz nadruk, przygotuj etykiety i wizytówki | Studio produktu i Studio druku |
| Połącz ujęcia i dodaj mowę oraz napisy | Montaż reklamy i Lektor polski |

Polski głos Gosia jest w zestawie i działa offline. Pozostałe głosy Piper można pobrać osobno. Dane z wygenerowanych aplikacji WWW pozostają w przeglądarce. Rób kopie JSON.

## Instalacja

1. Zamknij Wallfice i zachowaj kopię ważnych plików. Przygotuj 2 GB wolnego miejsca lub 4 GB, jeśli przenosisz model Qwen.
2. Pobierz [instalator EXE](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.3.4/Wallfice-1.3.4-Windows-x64.exe) i [sprawdź sumę SHA-256](https://jakubkownacki.github.io/Wallfice-Desktop/#zip-check). Instalator nie ma podpisu cyfrowego. Pozostaw włączoną ochronę systemu.
3. Uruchom pobrany plik i wybierz **Instaluj**. Po pobraniu pakietu nie potrzebujesz internetu. Jeśli wolisz wersję przenośną, rozpakuj cały ZIP w nowym folderze i otwórz **Wallfice.exe**.

Po potwierdzeniu odinstalowania Wallfice usuwa lokalne dane z domyślnego profilu na bieżącym koncie Windows, także przywrócone projekty, kopie poczty, projekty filmowe, modele i pliki robocze. Aktualizacja zachowuje profil. EXE i ZIP używają tego samego profilu. Przed usunięciem zapisz potrzebne pliki poza nim. Odinstalowanie w trybie cichym również usuwa dane. Aktywna sesja lub blokada hasłem zatrzyma ciche odinstalowanie. W takim przypadku zamknij program i użyj zwykłego deinstalatora. Program nie usuwa dokumentów i kopii zapasowych poza profilem, folderów wskazanych przez WALLFICE_HOME ani danych innych kont.

## Pierwsze kroki

[![Pulpit Wallfice](docs/site/preview/wf13-Pulpit.webp)](https://jakubkownacki.github.io/Wallfice-Desktop/#galeria)

| Chcesz | Zacznij tutaj |
| --- | --- |
| Otworzyć plik | Naciśnij **Ctrl+O** lub przeciągnij plik do okna programu. |
| Wrócić do pracy | Wybierz plik w sekcji **Ostatnie**. |
| Przygotować fiszki | Naciśnij **Ctrl+K**, wpisz „zrób mi fiszki” i dodaj notatki. |
| Stworzyć [stronę WWW](https://jakubkownacki.github.io/Wallfice-Desktop/#studio-www) | Opisz stronę, wybierz **Zrób z AI**, sprawdź widok telefonu i zapisz ZIP. |
| Znaleźć pomoc | Naciśnij **F1**. Instrukcja jest dostępna offline. |

Pierwszy projekt WWW i edytory działają bez pobierania modelu. Do swobodnego generowania tekstów możesz oddzielnie dodać lokalny model Qwen.

## Wydanie z 1 stycznia 2027 r.

Przeznaczone dla Windows 10 i 11 x64. Próby instalacji w GitHub Actions korzystają z Windows Server 2022 x64. Nie przeprowadzono oddzielnych prób na komputerach z Windows 10 i 11. Instalator nie ma podpisu cyfrowego. Szczegóły kontroli zależności i znane ograniczenia opisuje [skład paczki](docs/Zaleznosci.md).

**Kod stabilnego wydania** jest pod [tagiem v1.3.4](https://github.com/JakubKownacki/Wallfice-Desktop/tree/v1.3.4). Do pracy z kompletem zasobów pobierz [Wallfice-1.3.4-Zrodla.zip](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.3.4/Wallfice-1.3.4-Zrodla.zip). Gałąź główna zawiera również pliki deweloperskie i stronę projektu.

[Wydanie](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v1.3.4) · [Prywatność](https://github.com/JakubKownacki/Wallfice-Desktop/blob/v1.3.4/PRIVACY.md) · [Licencja](LICENSE) · [Składniki](https://github.com/JakubKownacki/Wallfice-Desktop/blob/v1.3.4/THIRD-PARTY-NOTICES.md) · [Zgłoś błąd](https://github.com/JakubKownacki/Wallfice-Desktop/issues/new/choose)
