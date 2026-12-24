# Wallfice 3.0.0 • wdrożenie i wycofanie

## Stan bieżący

Kompilacja 3.0.0.3 służy wyłącznie do testów. Nie została podpisana. Żadna poprzednia kompilacja ani archiwum pobrane z innego zadania nie są zamienne. Adres stabilny v3.0.0 jest zarezerwowany. Publiczne przyciski pozostają przypisane do RC7. Nie wyłączaj ochrony Windows.

## Próby w odizolowanym profilu

1. Na czystym systemie dopasuj nazwę, rozmiar i skrót archiwum do zapisu zadania GitHub Actions. Po rozpakowaniu sprawdź każdy plik poleceniem PowerShell `Get-FileHash -Algorithm SHA256 -LiteralPath 'ścieżka'`. Porównaj z tabelą dla tej kompilacji. Przerwij, gdy choć jeden bajt lub numer się różni.
2. Wariant internetowy wymaga sieci. Pobierze około 562 MB składników. Opcjonalny Qwen zwiększa transfer o około 2,50 GB. Zmierz wolne miejsce przed pobraniem, w trakcie, po instalacji i po odinstalowaniu. Testuj z modelem i bez niego. Nie używaj rzeczywistych dokumentów.
3. Dla USB utwórz nowy folder na nośniku z co najmniej 5 GB wolnego miejsca. Skopiuj do niego Wallfice-Instaluj.exe z paczki testowej. Uruchom kreator Wallfice-3.0.0-USB.exe z komputera połączonego z siecią. Wskaż ten folder. Poprawne części pozostaną na miejscu. Po błędzie sumy odłóż wadliwy plik do innego folderu, pobierz brakujący i powtórz sprawdzanie. Po skopiowaniu sprawdź ponownie sumy całej dziesiątki.
4. Odłącz sieć na drugim komputerze przed instalacją. Na Windows 10 oraz Windows 11 x64 użyj standardowego konta, ścieżki ze spacjami i znakami diakrytycznymi. Zapewnij 7 GB wolnego miejsca. Uruchom Wallfice-Instaluj.exe z kompletem obok. Po restarcie sprawdź lokalny model, transkrypcję, OCR, eksport PDF, mikrofon, projekt i odzyskanie kopii. Oddzielnie przećwicz brak miejsca, odmowę dostępu, odłączenie i naprawę. Usuń aplikację i ponownie zweryfikuj dane testowe.
5. ZIP przenośny rozpakuj w całości do innego katalogu. Uruchom Wallfice.exe. Sprawdź F1 i lokalne ilustracje bez sieci. Nie przenoś plików między kopiami. Są to oddzielne warianty testowe.

## Przejście z RC4 i RC7

Zamknij program, zatrzymaj synchronizację, wykonaj i zweryfikuj kopię projektu, szkiców i profilu w odrębnym miejscu. Zapisz sumy dokumentów i modeli. Najpierw odtwórz kopię w czystym profilu. Sprawdź dokumenty, oryginały, historię zmian i odwołania do plików. Ustawienia wymagające ponownego logowania skonfiguruj dopiero po odtworzeniu. Nie korzystaj z danych roboczych podczas prób.

Pierwsza instalacja podpisanej wersji po niepodpisanej wymaga ręcznego pobrania i potwierdzenia tożsamości wydawcy oraz sumy. W razie niezgodności przerwij. Dla dwóch podpisanych wersji sprawdź odmowę przy starszym pliku, zmienionym podpisie i innym certyfikacie. Nie omijaj kontroli w Aktualizuj.ps1. Przy przerwanej migracji zamknij nową kopię, zachowaj jej profil oddzielnie, wróć do uprzednio zweryfikowanej wersji i zaimportuj kopię sprzed migracji do oddzielnego profilu. Sprawdź spójność i skróty. Nie otwieraj zmigrowanej bazy starszą wersją.

## Właściciel aplikacji Google

Przygotuj osobny projekt Google Cloud z Gmail API, klient OAuth typu Desktop, ekran zgody, dane pomocy i zasady prywatności. Użyj minimalnego zakresu gmail.readonly, istniejącego kodu PKCE i lokalnego adresu zwrotnego. Przeprowadź wymagany proces weryfikacji. Do prób użyj dedykowanego konta bez prywatnej poczty. Nie przesyłaj danych konta w komunikatorze. Własny plik klienta można wskazać w ustawieniach zaawansowanych.

Zatwierdzoną konfigurację dystrybucyjną sprawdź funkcją client_params. Osobny proces wydawcy ma wstawić ją wyłącznie do zasobów kontrolowanego wydania pod nazwą google-desktop.json. Nie zapisuj sekretów klienta webowego, tokenów ani poczty w Git, archiwach raportów czy logach. Każda konfiguracja w aplikacji komputerowej jest odczytywalna. W tej kompilacji nie ma dostarczonego klienta. Potwierdź zgodę, odmowę, anulowanie, zmianę konta, wycofanie dostępu, wylogowanie i usunięcie kopii. Wpisz wyniki do M03–M13.

## Publikacja po odbiorze

* Rozstrzygnij alert Pillow, sprawdź aktualne wydanie z poprawką i uaktualnij pliki blokad wraz z licencjami. Przebuduj z czystych źródeł i ponów obydwie serie. Zarejestruj każdą zmianę kodu paczki z nowym identyfikatorem.
* Sprawdź zakres podpisu w [procedurze wydawcy](https://github.com/JakubKownacki/Wallfice-Desktop/blob/ba162fc4d1ebb748de672b68db3f876571cd452d/docs/WYDANIE.md). Obecny proces podpisywania dotyczy innych nazw wariantu offline. Zanim użyjesz go do pełnego zestawu, uzgodnij także podpis Wallfice-Instaluj.exe i kreatora. Najpierw podpisz składniki, następnie instalator, odtwórz manifest według podpisanych bajtów, zbuduj i podpisz kreator. Ponów wszystkie kontrole z nowych plików. Zmień oznaczenia kanału w kodzie i pomocy przed tym przebiegiem.
* Dołącz pełne dowody dla windows10, windows11, installation, upgrade, restore, offline, full, licences, tools i signature dla jednego manifestu. Brak dowodu zamyka ścieżkę wydania. Nie wstawiaj pozytywnych wyników zastępczych. Zachowaj warunki publish-wallfice.yml. Wydawca uruchamia proces po zatwierdzeniu dokładnego zestawu na main.
* Nie usuwaj RC1 ani dziewięciu części. Wystaw v3.0.0 dopiero po weryfikacji. Z czystego profilu pobierz oba EXE, ZIP i komplet. Potwierdź rozmiary i SHA-256. Dopiero wtedy zaktualizuj stronę, wersje językowe, README, dane strukturalne, manifest USB i linki w katalogu. Powtórz pobieranie z publicznych przycisków. To ostatnie sprawdzenie oczekuje na wdrożenie.
* W razie szkody wstrzymaj wskazywanie wadliwych plików i automatyczną aktualizację. Zachowaj dowody. Przywróć wcześniej zweryfikowane linki albo wstrzymaj pobieranie, jeśli poprzednia wersja nie jest bezpieczna. Nie przesuwaj tagów. Opublikuj informację o zakresie problemu po autoryzacji wydawcy.

## Dokumentacja zewnętrzna

[OAuth dla aplikacji natywnych](https://developers.google.com/identity/protocols/oauth2/native-app) · [Zakresy Gmail](https://developers.google.com/workspace/gmail/api/auth/scopes) · [Komunikat Pillow](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9)
