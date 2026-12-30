# Wallfice 1.2.2 · 30 grudnia 2026 r.

**[Pobierz instalator na Windows x64 · 498,9 MB](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.2.2/Wallfice-1.2.2-Windows-x64.exe)**  
[Wersja przenośna ZIP · 501,2 MB](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.2.2/Wallfice-1.2.2-Portable-x64.zip) · [Kompletny kod z zasobami · 34,7 MB](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.2.2/Wallfice-1.2.2-Zrodla.zip) · [Sumy SHA-256](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.2.2/SHA256SUMS.txt)

Wallfice to bezpłatny polski pakiet biurowy na Windows 10 i 11 x64. Po pobraniu instalator działa offline. Wersję przenośną rozpakuj do nowego folderu i otwórz **Wallfice.exe**. Obie wersje korzystają z tego samego profilu. Model Qwen do generowania tekstu można pobrać osobno.

### Nowości

- Wybierz **Prezentacja** i od razu pisz na slajdzie. Generowanie z opisu uruchamiasz osobno przez **Zrób z AI**.
- Dokumenty otwierają się w tle. Szkice zapisują się w projekcie. **Ctrl+S** zapisuje plik na dysku.
- W **Ustawienia → Prywatność → Usuń dane** możesz usunąć lokalne projekty, szkice, historię, ustawienia, zapisane dane logowania i modele pobrane do profilu. Wymaga to potwierdzenia. Przy odinstalowaniu również wybierasz, czy zachować profil. Usunięcia danych nie można cofnąć. Pliki poza profilem pozostają na dysku.

### Przed instalacją

Zamknij program i zachowaj kopię ważnych plików. Przygotuj 1,5 GB miejsca lub 4 GB przy przenoszeniu modelu Qwen. Instalator nie ma podpisu cyfrowego. Pozostaw ochronę Windows włączoną i sprawdź sumę pobranego pliku.

[Sprawdź pobrany plik](https://jakubkownacki.github.io/Wallfice-Desktop/#zip-check) · [Pomoc](https://github.com/JakubKownacki/Wallfice-Desktop/blob/v1.2.2/docs/Instrukcja.md) · [Prywatność](https://github.com/JakubKownacki/Wallfice-Desktop/blob/v1.2.2/PRIVACY.md)

Instalację, uruchomienie, aktualizację, odinstalowanie i czyszczenie profilu sprawdzono na [Windows Server 2022 x64](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/52770194562). Nie przeprowadzono osobnych prób na Windows 10 ani 11.

### Kontrola wydania

W testach lokalnych na Linuksie przeszły 994 testy i 195 podtestów w 82 modułach. Dwa testy ponowiono po odtworzeniu pliku testowego starszego profilu i doprecyzowaniu instrukcji instalacji. Kontrola pakietu objęła 2830 plików. 

Na Windows Server 2022 x64 sprawdzono instalator, wersję przenośną, otwieranie okna, ponowną instalację i ciche odinstalowanie z zachowaniem bazy. Próbę anulowania i potwierdzania usunięcia danych wykonano w oknie ustawień na profilu tymczasowym w obu wersjach. W [teście interaktywnego deinstalatora](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/52812001501) na dwóch osobnych maszynach wybrano przyciski **Zachowaj dane** oraz **Usuń dane** w oknach programu. Po pierwszym wyborze suma kontrolna bazy pozostała identyczna. Po drugim baza zniknęła. W obu próbach usunięto plik programu i zachowano plik kontrolny poza profilem. Test sprawdzał wynik operacji na dysku. Końcowe okno deinstalatora zamknęło środowisko testowe.

Sprawdzono także działanie edytorów, kopii, odtwarzania i przekazywania poleceń ze 119 przycisków katalogu. Zewnętrzny model Qwen nie jest składnikiem testowanego pakietu.

[Kontrola opublikowanej strony i zasobów](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/52771910224) · [Próba pobierania z GitHub Releases](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/52771296511) · [Sumy kontrolne](v1.2.2.sha256)
