# Prywatność w Wallfice 1.3.4

[English privacy notice](https://github.com/JakubKownacki/Wallfice-Desktop/blob/main/docs/PRIVACY.en.md) · [Bezpieczeństwo](https://github.com/JakubKownacki/Wallfice-Desktop/blob/main/SECURITY.md)

W Wallfice 1.3.4 import EML działa lokalnie. Brakuje konfiguracji Google wydawcy. Zaawansowane połączenie wymaga osobnej konfiguracji. Zapamiętanie hasła aplikacji jest domyślnie wyłączone. Odłączenie źródła nie usuwa zaimportowanych kopii z projektów i archiwów.

## Pobieranie przy instalacji

W tym wydaniu instalator działa bez internetu i nie pobiera modelu Qwen. Model jest opcjonalny. Można go wskazać z dysku albo pobrać oddzielnie.

Zasady dostawców można sprawdzić w serwisach [PyPI](https://policies.python.org/pypi.org/Privacy-Notice/), [GitHub](https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement), [Hugging Face](https://huggingface.co/privacy) i [Argos Translate](https://argosopentech.com/).

## Na tym komputerze

Program przetwarza otwarte dokumenty, obrazy, nagrania i treści dodane do projektów. Rozpoznawanie tekstu, tworzenie napisów PL i EN oraz analiza za pomocą zainstalowanego modelu lokalnego odbywają się na komputerze. Program może zapisywać kopie danych, treść wiadomości, załączniki, wyniki analizy, ścieżki do plików, indeks wyszukiwania i ustawienia. Automatyczny import może dalej działać po włączeniu go przez użytkownika.

Domyślny katalog danych w Windows to `%LOCALAPPDATA%\Wallfice`. Zmienna WALLFICE_HOME pozwala użyć innej lokalizacji. Eksporty, kopie zapasowe i pliki w folderach synchronizowanych mogą pozostawać poza tym katalogiem. Kto ma dostęp do odblokowanego konta systemowego, może mieć też dostęp do danych programu.

## Kiedy dane mogą trafić poza komputer

- **Gmail.** Po podłączeniu skrzynki program komunikuje się z Google za pomocą interfejsu Gmail lub IMAP przez TLS. Pobiera wiadomości do analizy na komputerze. Połączenie OAuth korzysta z uprawnienia odczytu. Opcjonalne rozszerzenie przeglądarki łączy się z usługą Wallfice na tym samym komputerze. Wyłączenie synchronizacji nie kasuje zaimportowanych kopii. Uprawnieniami można zarządzać na [koncie Google](https://myaccount.google.com/connections).
- **Naturalny lektor.** W wersji 1.3.4 dla Windows Gosia jest częścią programu. Mowa powstaje lokalnie. Dla dodatkowych głosów po osobnej zgodzie, także w trybie offline, program pobiera pliki z PyPI i Hugging Face oraz ich serwerów dystrybucyjnych. Dostawcy widzą adres IP i nazwę pakietu. Tekst i nagrania pozostają na komputerze. Po pobraniu synteza działa bez sieci. Aby usunąć pobrane pakiety, zamknij aplikację i usuń podfolder `models/piper` z katalogu danych.
- **Pobieranie AI.** Wybranie pobierania dodatkowego modelu tekstowego łączy program z Hugging Face i jego dostawcami plików. Dostawca może otrzymać adres IP i informacje o pobieranym pliku. Zamiast pobierania można wybrać lokalny model lub pominąć tę funkcję.
- **Przeglądarka.** Wybranie wyszukiwania w Google przekazuje wpisaną frazę do Google. Otwarcie linku lub podglądu strony może połączyć przeglądarkę z serwerami wskazanymi w treści. Nie umieszczaj poufnych danych w wyszukiwanej frazie.
- **Urządzenia w tej samej sieci.** Skaner, odbiór dostawy i przesyłanie plików mogą uruchomić tymczasową usługę sieciową. Skaner, formularz dostawy i przesyłanie plików korzystają z HTTPS z tymczasowym certyfikatem sesji. Porównaj odcisk SHA-256 na komputerze i telefonie. Jeśli nie możesz potwierdzić zgodności, przerwij połączenie. Używaj ich w zaufanej sieci. Udostępniaj kody QR i odnośniki sesji wyłącznie właściwemu odbiorcy. Zamknij sesję po zakończeniu.
- **Usługi zewnętrzne.** Obowiązują zasady [Google](https://policies.google.com/privacy), [Hugging Face](https://huggingface.co/privacy) i operatorów odwiedzanych stron. Pobieranie kodu lub zgłoszenie problemu na GitHubie podlega [zasadom GitHuba](https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement).

## Zmiany w systemie

Instalator zapisuje program w katalogu użytkownika, dodaje skróty w menu Start i rejestruje deinstalator. Integracja z Eksploratorem, skrót na pulpicie i pobieranie modelu tekstowego są opcjonalne. Włączenie przypomnień poza otwartym programem wymaga osobnego potwierdzenia. [Zadanie w Harmonogramie Windows](src/wallfice/ui/alarm_task.py) może wtedy sprawdzać terminy co pięć minut po zalogowaniu. Możesz je usunąć za pomocą tego samego ustawienia.

## Kontrola nad danymi

Aby przerwać import, wyłącz powiązane źródła i synchronizację w programie. Unieważnij zbędne uprawnienia lub hasła aplikacji u dostawcy. 

Wybierz **Ustawienia → Prywatność → Usuń dane**. Po potwierdzeniu program zamknie się i usunie lokalne projekty, szkice, historię, ustawienia, zapisane dane logowania, kopie wczytanych plików oraz modele pobrane do profilu. Obejmuje to także profile przywrócone z kopii. Operacji nie można cofnąć. Przed potwierdzeniem zapisz ważne pliki poza folderem danych.

Po potwierdzeniu odinstalowania Wallfice usuwa lokalne dane z domyślnego profilu na bieżącym koncie Windows, także przywrócone projekty, kopie poczty, projekty filmowe, modele i pliki robocze. Aktualizacja zachowuje profil. EXE i ZIP używają tego samego profilu. Przed usunięciem zapisz potrzebne pliki poza nim. Odinstalowanie w trybie cichym również usuwa dane. Aktywna sesja lub blokada hasłem zatrzyma ciche odinstalowanie. W takim przypadku zamknij program i użyj zwykłego deinstalatora. Program nie usuwa dokumentów i kopii zapasowych poza profilem, folderów wskazanych przez WALLFICE_HOME ani danych innych kont.

Dokumenty, archiwa i kopie zapasowe poza folderem danych pozostają na dysku. Usuwanie dotyczy danych aplikacji na tym koncie Windows. Nie jest to bezpieczne nadpisywanie nośnika ani usuwanie danych z usług zewnętrznych. Na współdzielonym komputerze używaj tylko własnego konta i danych, do których masz uprawnienia.

Nie umieszczaj dokumentów, wiadomości, profili, tokenów ani danych osobowych w publicznych zgłoszeniach. Do opisania problemu użyj sztucznych danych.

## Instalacja z nośnika

Kreator USB pobiera części zestawu z GitHub Releases. Instalacja z gotowego nośnika wymaga kompletu dziesięciu plików. Weryfikator nie pobiera brakujących danych. Ochrona operacji Pythona nie zastępuje zapory systemowej i nie izoluje wszystkich bibliotek natywnych ani procesów potomnych.

## Sejf i transkrypcja

Sejf jest narzędziem do szyfrowania osobnych kopii. Nie dodaje ścieżek do historii Wallfice. Do indeksu nie trafia odszyfrowana treść z sejfu. Jawne kopie umieszczone przez użytkownika w monitorowanym folderze mogą być indeksowane. Oryginał pozostaje na miejscu. Program nie kontroluje historii okien systemowych, kopii systemowych, pamięci wirtualnej ani cudzych aplikacji. Hasło jest usuwane z pól po operacji, zamknięciu lub po 90 sekundach od ostatniej edycji. Nie zapewniamy fizycznego wymazania pamięci.

Pliki transkrypcji zawierają jawny tekst. JSON obejmuje nazwę i SHA-256 źródła, czasy, języki i teksty. Pracuj tylko na nagraniach, do których masz uprawnienia. Aplikacja nie uruchamia mikrofonu przy przepisywaniu pliku. Zestaw firmowy ZIP zawiera również poufne kwoty, nawet jeśli pominięto je na stronie.

Historia ostatnich plików projektu zapisuje w profilu do 60 ścieżek z rozmiarem i znacznikiem czasu. Wyczyścisz ją w zarządzaniu danymi. Dodanie terminu zlecenia do wspólnego kalendarza wymaga użycia przycisku. Eksport EML jest lokalny i nie wysyła poczty. Zapisane poza profilem dokumenty i wiadomości pozostają na dysku po usunięciu danych programu.

## Podpis i materiały montażowe

Zaznaczenie „Zapamiętaj obraz lokalnie w tym projekcie” przechowuje obraz podpisu w bazie profilu. Osoba z dostępem do profilu lub jego kopii może odczytać obraz. W oknie podpisu możesz usunąć zapamiętany znak. Dokumenty z wstawionym podpisem pozostaną bez zmian.

Szkice filmu mogą zawierać ścieżki plików, podpisy, tłumaczenia, grafikę i ustawienia głosu. Program zapisuje je w bazie projektu. Dodatkowe nagrania oraz wyniki przekazywane między montażem a napisami trafiają do folderu film-projects w profilu. W danych lokalnych możesz wyczyścić szkice i pliki robocze projektu. Uprzednio wyeksportuj film, bo projekty mogą korzystać z tych plików. Pliki zapisane samodzielnie poza profilem i osobne kopie zapasowe pozostają na dysku.

Zdjęcia, negatywy i RAW są przetwarzane lokalnie. Wycinanie sylwetki korzysta z modelu U²-NetP w plikach programu. Nie wymaga wysyłania fotografii ani pobierania modelu przy pierwszym użyciu.

## Blokada okna i pliki na dysku

Blokada okna wymaga hasła przy uruchomieniu programu. Nie szyfruje lokalnych dokumentów, wiadomości ani bazy projektów. Osoba, która może zmieniać pliki w folderze profilu, może też zmienić ustawienia blokady. Do ochrony danych służą osobno szyfrowane kopie i opcjonalne szyfrowanie EFS w obsługiwanych systemach.

Po włączeniu blokady lub pierwszym poprawnym odblokowaniu starszego profilu program zapisuje ustawienie w pliku start.required. Jeśli brakuje wtedy pliku start.lock albo ma on błędny format, program zatrzyma otwieranie profilu i odczyt przypomnień. Zachowaj kopię folderu profilu w bezpiecznym miejscu. W razie uszkodzenia najpierw sprawdź prawa dostępu i przywróć pasujący plik z własnej kopii. Blokadę wyłączaj w ustawieniach po podaniu hasła.
