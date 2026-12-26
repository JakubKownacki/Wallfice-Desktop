<p align="center"><img src="docs/site/wallfice.png" width="72" alt=""></p>
<h1 align="center">Wallfice</h1>
<p align="center"><strong>Polskie biuro na Windows</strong><br>
Twórz dokumenty, arkusze i prezentacje, edytuj pliki PDF i dodawaj napisy do filmów.<br>
Pracuj na swoim komputerze, bez konta i bez Microsoft Office.</p>

<p align="center">
  <a href="https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.7/Wallfice-3.0.0-Windows-x64.exe"><img src="docs/site/pobierz.svg" width="294" alt="Pobierz na Windows x64"></a>
  <a href="https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.7/Wallfice-3.0.0-USB.exe"><img src="docs/site/offline.svg" width="294" alt="Instaluj pełną wersję offline"></a>
</p>

<p align="center">3.0.0 RC7 · Windows x64 · Wersja testowa bez podpisu<br>
<a href="https://jakubkownacki.github.io/Wallfice-Desktop/">Strona programu</a> · <a href="#którą-wersję-pobrać">Instalacja</a> · <a href="docs/RELEASE.md">Znane ograniczenia</a> · <a href="docs/README.en.md">English</a></p>

**W tej gałęzi** przygotowujemy Wallfice 1.0. Numery techniczne Windows zachowują ciągłość wersji 3.0.0.x. Kompilacja 3.0.0.10 jest testowa i niepodpisana. Przyciski powyżej prowadzą do dotychczasowej wersji publicznej. Zestaw offline przygotuj wcześniej na komputerze z internetem. [Instrukcja](docs/Instrukcja.md) · [Poczta bez konta](docs/Poczta.md) · [Stan sprawdzenia](docs/odbior/README.md)


https://github.com/user-attachments/assets/3e622f54-4259-40f7-b133-0f66aa2e9fc0

## Co nowego w RC7?

**Ctrl+K** otwiera okno Asystenta. Aby przeszukać katalog, wpisz **AI: narzędzia** w polu na pulpicie. Wybierz dowolne ze [119 poleceń](docs/Funkcje.md) albo wpisz od razu np. **AI: Znajdź plik Kosztorys**. Część działań wymaga załączników, potwierdzenia lub pracy w otwartym edytorze.

> AI: Przygotuj prezentację o sadzeniu ziół na balkonie, 8 slajdów oraz DOCX

Lokalny model Qwen układa plan i tekst. Wallfice dobiera edytowalne ilustracje i zapisuje dokumenty w nowym folderze w Dokumentach. Możesz wybrać własny temat, motyw i liczbę slajdów. Przed wykorzystaniem sprawdź treść. Jeśli masz własne notatki, dopisz **Materiał:** i oddziel je średnikami. Ten tryb działa bez modelu. Aby uzyskać zielone tło i jasne pole na cytat, wybierz **styl literacki**. [Przykłady i wymagania](docs/Instrukcja.md#jedno-polecenie-w-rc7)

### Także w RC5

Wybierz **Utwórz CV** albo **Prezentacja** i zacznij samodzielnie, z lokalnym AI lub od jednego z 12 przykładów. Możesz przełączać 24 motywy, zachować projekt oraz wyeksportować CV do PDF albo edytowalne slajdy do PPTX. Kreator WWW ma nowy układ strony aplikacji.

W PDF kliknij **Zakreśl** i przeciągnij po stronie. Notatkę możesz przypiąć obok wybranej treści. Dwuklik w kartę otwiera dokument w osobnym oknie. W zdjęciach znajdziesz galerię, czytnik CBZ oraz eksport w kilku rozmiarach. W Ratunku możesz sprawdzić obraz nośnika pod kątem utraconych partycji i pominąć duplikaty przed zapisem.

[Jak użyć nowych funkcji](docs/Instrukcja.md) · [Testy i ograniczenia RC7](docs/RELEASE.md)

## Praca z kilkoma plikami

Otwórz cennik PDF, a obok niego ofertę. W menu karty wybierz **Pokaż obok**. Przesuń separator lub przenieś dokument do drugiego okna. Gdy chcesz zająć się pisaniem, włącz **Skupienie** skrótem Ctrl+Alt+J. Esc przywraca podział.

[![Cennik i oferta obok siebie w Wallfice](docs/site/rc3-obok.png)](docs/site/rc3-obok.png)

Wybierz **Dostosuj pulpit**, żeby zmienić kolejność, widoczność i szerokość sekcji. W menu **Pomoc → Poznaj nowe funkcje** przećwiczysz pracę na przykładowych plikach.

[Instrukcja](docs/Instrukcja.md#nowości-w-rc3) · [Galeria](docs/Galeria.md)

## Od pomysłu do gotowych plików

Kliknij pole na pulpicie i wpisz „Utwórz kosztorys, prezentację i stronę dla pracowni”. Wskaż materiały, sprawdź kwoty i wybierz folder. Każdy z wyników możesz później otworzyć osobno.

| Dokumenty i skany | Arkusze i kosztorysy |
| --- | --- |
| [![Edytor DOCX](docs/site/docx.webp)](docs/site/docx.webp) | [![Kosztorys w arkuszu](docs/site/xlsx.webp)](docs/site/xlsx.webp) |
| Napisz ofertę, dodaj tabelę i zapisz PDF. Odczytaj tekst ze skanu przez OCR. | Wprowadź ilości i ceny, przelicz formuły i porównaj oferty. |
| **Prezentacje i projekty** | **Filmy, napisy i dźwięk** |
| [![Slajdy projektu](docs/site/pptx.webp)](docs/site/pptx.webp) | [![Edycja napisów w aplikacji](docs/site/subs.webp)](docs/site/subs.webp) |
| Zmień układ slajdów i przygotuj paczkę dla klienta. [Zobacz przykładową stronę pracowni](https://jakubkownacki.github.io/Wallfice-Desktop/site/pracownia.html). | Przeciągnij film, popraw transkrypcję i czas wyświetlania. Zapisz SRT, VTT lub wideo z napisami. |

## Odzyskiwanie plików

<img align="right" src="docs/site/rescue.webp" alt="Odzyskaj pliki z Kosza według nazwy i dawnego folderu" width="45%">

**Po awarii edytora** zajrzyj do szkiców i wcześniejszych wersji. Otwórz zapis jako osobną kopię.

**Po usunięciu pliku** sprawdź Kosz. Jeśli zniknął z pendrive’a, przestań zapisywać na nim dane. W narzędziu **Odzyskaj pliki** otwórz obraz nośnika. Przy zachowanych wpisach FAT16, FAT32 lub exFAT możesz wyszukać dawny folder.

**Gdy dokument się nie otwiera**, opcja **Odbuduj kopię** może naprawić brakujący spis zawartości DOCX, XLSX, PPTX lub ZIP.

Obraz i wyniki zapisuj na **innym dysku fizycznym**. Odzyskanie danych zależy od ich stanu. [Instrukcja krok po kroku](docs/Instrukcja.md#kiedy-plik-zniknął)

<br clear="all">

## Którą wersję pobrać?

Instalatory RC7 nie mają podpisu cyfrowego. Przed aktualizacją zrób kopię dokumentów i profilu. [Sprawdź ograniczenia i wyniki audytu](docs/RELEASE.md) · [Sumy kontrolne](releases/SHA256SUMS.txt)

| Sytuacja | Wybierz | Co dalej |
| --- | --- | --- |
| Ten komputer ma internet | [Instalator 22,4 MB](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.7/Wallfice-3.0.0-Windows-x64.exe) | Uruchom instalator. Pobierze ok. 562 MB składników lub 3,06 GB z modelem Qwen. Zostaw 5 GB miejsca. |
| Chcę pełny zestaw na pendrive | [Kreator offline 11,6 MB](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.7/Wallfice-3.0.0-USB.exe) | Na komputerze z internetem wybierz folder, do którego kreator pobierze 4,53 GB. Przenieś wszystkie 10 plików. Na docelowym komputerze uruchom tylko **Wallfice-Instaluj.exe**. Zostaw 7 GB miejsca. |
| Chcę uruchomić program z folderu | [Wersja przenośna ZIP, 499 MB](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.7/Wallfice-3.0.0-RC7-Windows-x64.zip) | Rozpakuj cały ZIP i otwórz **Wallfice.exe**. Duży model AI pobiera się oddzielnie. |

Wersja offline zawiera również dodatkowe pary językowe i lektora. [Jak pobrać pliki ręcznie](docs/USB.md) · [Pełna instrukcja](docs/Instrukcja.md)

## Co jeszcze potrafi Wallfice?

- **Lokalna AI** pomaga ułożyć plan, napisać rozdział i przygotować materiały. Model działa na procesorze. Sprawdź treść, liczby i tłumaczenia przed użyciem.
- **Poczta i kalendarz** pozwalają przejść od wiadomości do zadania i terminu. Lokalnie zaimportujesz EML. Gmail wymaga konfiguracji oraz Twojej zgody.
- **Fala i studio wideo** porządkują lokalną muzykę, kolejkę odtwarzania i montaż klipów. Z nagrania ekranu możesz zbudować instrukcję.
- **Pliki i bezpieczeństwo** pomagają znaleźć duplikaty, zabezpieczyć kopie w sejfie i przygotować paczkę do przekazania. Pełne archiwum projektu może zawierać prywatne finanse.

**[Przeszukaj wszystkie 119 narzędzi](https://jakubkownacki.github.io/Wallfice-Desktop/#katalog)** · [Lista funkcji na GitHubie](docs/Funkcje.md)

<details>
<summary><strong>Informacje techniczne, licencje i zgłaszanie błędów</strong></summary>

Kod programu jest w katalogu <code>src</code>. Testy i narzędzia programistyczne zostają w repozytorium. Do instalacji wystarczy wybrany powyżej wariant. Archiwa „Source code” służą do pracy z kodem.

[Wydanie 3.0.0](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v3.0.0-rc.7) · [Budowanie](docs/BUILD.md) · [Weryfikacja](docs/RELEASE.md) · [Scenariusze testów](docs/TESTY.md) · [Testy instalatorów](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/verify-3.yml) · [Zgłoś błąd](https://github.com/JakubKownacki/Wallfice-Desktop/issues/new/choose) · [Prywatność](docs/PRIVACY.md) · [Bezpieczeństwo](SECURITY.md) · [GPLv3](LICENSE) · [Składniki](THIRD-PARTY-NOTICES.md)

</details>
