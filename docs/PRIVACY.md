# Prywatność w Wallfice 3.0.0 RC7

W kompilacji 3.0.0.11 lokalny import EML jest dostępny bez konta. Brakuje konfiguracji Google wydawcy. Domyślne ustawienie nie zachowuje hasła aplikacji. Odłączenie nie usuwa już pobranych kopii. [Szczegóły](Poczta.md).

Generator przetwarza polecenie i treść wybranych załączników lokalnie. Wyniki trafiają do Dokumentów w podfolderze Wallfice. System może synchronizować ten folder z chmurą.

[Informacja dołączona do paczki](../PRIVACY.md) · [Wydanie RC7](RELEASE.md) · [Instalacja offline](USB.md)

[English privacy notice](https://github.com/JakubKownacki/Wallfice-Desktop/blob/main/docs/PRIVACY.en.md) · [Bezpieczeństwo](https://github.com/JakubKownacki/Wallfice-Desktop/blob/main/SECURITY.md)

## Pobieranie przy instalacji

Domyślnie zaznaczone pobieranie modelu Qwen3 z Hugging Face zajmuje 2,50 GB. Możesz je wyłączyć przed kliknięciem „Instaluj”. Wraz z modelem instalator pobierze około 3,06 GB. Bez modelu instalator internetowy pobiera około 562 MB z serwerów PyPI (files.pythonhosted.org), GitHub, Hugging Face i Argos Translate oraz ich sieci dostarczania plików. Operatorzy otrzymują m.in. adres IP, nazwę żądanego pakietu i identyfikator instalatora. Instalator nie wysyła dokumentów ani profilu użytkownika. Pobieranie jest konieczne do instalacji. Aby z niego zrezygnować, zamknij kreator przed kliknięciem „Instaluj”. Po instalacji edytory i tworzenie napisów działają lokalnie.

Zasady dostawców można sprawdzić w serwisach [PyPI](https://policies.python.org/pypi.org/Privacy-Notice/), [GitHub](https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement), [Hugging Face](https://huggingface.co/privacy) i [Argos Translate](https://argosopentech.com/).

## Na tym komputerze

Projekty .wcv oraz .wslides zawierają dane formularza i materiał przekazany lokalnemu modelowi, także po ukryciu panelu AI. Projekt CV może zawierać zdjęcie. Do udostępniania przygotuj PDF lub PPTX i sprawdź jego treść. Galeria wyświetla zapisane metadane, w tym dostępne współrzędne GPS. Kopie eksportowane przez serię rozmiarów pomijają EXIF.

Program przetwarza otwarte dokumenty, obrazy, nagrania i treści dodane do projektów. Rozpoznawanie tekstu, tworzenie napisów PL i EN oraz analiza za pomocą zainstalowanego modelu lokalnego odbywają się na komputerze. Program może zapisywać kopie danych, treść wiadomości, załączniki, wyniki analizy, ścieżki do plików, indeks wyszukiwania i ustawienia. Automatyczny import może dalej działać po włączeniu go przez użytkownika.

Domyślny katalog danych w Windows to `%LOCALAPPDATA%\Wallfice`. Zmienna WALLFICE_HOME pozwala użyć innej lokalizacji. Eksporty, kopie zapasowe i pliki w folderach synchronizowanych mogą pozostawać poza tym katalogiem. Kto ma dostęp do odblokowanego konta systemowego, może mieć też dostęp do danych programu.

## Kiedy dane mogą trafić poza komputer

- **Gmail.** Po podłączeniu skrzynki program komunikuje się z Google za pomocą interfejsu Gmail lub IMAP przez TLS. Pobiera wiadomości do analizy na komputerze. Połączenie OAuth korzysta z uprawnienia odczytu. Opcjonalne rozszerzenie przeglądarki łączy się z usługą Wallfice na tym samym komputerze. Wyłączenie synchronizacji nie kasuje zaimportowanych kopii. Uprawnieniami można zarządzać na [koncie Google](https://myaccount.google.com/connections).
- **Naturalny lektor.** Po osobnej zgodzie, także w trybie offline, program pobiera pliki z PyPI i Hugging Face oraz ich serwerów dystrybucyjnych. Dostawcy widzą adres IP i nazwę pakietu. Tekst i nagrania pozostają na komputerze. Po pobraniu synteza działa bez sieci. Aby usunąć pakiety, zamknij aplikację i usuń podfolder `models/piper` z katalogu danych.
- **Pobieranie AI.** Wybranie pobierania dodatkowego modelu tekstowego łączy program z Hugging Face i jego dostawcami plików. Dostawca może otrzymać adres IP i informacje o pobieranym pliku. Zamiast pobierania można wybrać lokalny model lub pominąć tę funkcję.
- **Przeglądarka.** Wybranie wyszukiwania w Google przekazuje wpisaną frazę do Google. Otwarcie linku lub podglądu strony może połączyć przeglądarkę z serwerami wskazanymi w treści. Nie umieszczaj poufnych danych w wyszukiwanej frazie.
- **Urządzenia w tej samej sieci.** Skaner, odbiór dostawy i przesyłanie plików mogą uruchomić tymczasową usługę sieciową. Skaner, formularz dostawy i przesyłanie plików korzystają z HTTPS z tymczasowym certyfikatem sesji. Porównaj odcisk SHA-256 na komputerze i telefonie. Jeśli nie możesz potwierdzić zgodności, przerwij połączenie. Używaj ich w zaufanej sieci. Udostępniaj kody QR i odnośniki sesji wyłącznie właściwemu odbiorcy. Zamknij sesję po zakończeniu.
- **Usługi zewnętrzne.** Obowiązują zasady [Google](https://policies.google.com/privacy), [Hugging Face](https://huggingface.co/privacy) i operatorów odwiedzanych stron. Pobieranie kodu lub zgłoszenie problemu na GitHubie podlega [zasadom GitHuba](https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement).

## Zmiany w systemie

Instalator zapisuje program w katalogu użytkownika, dodaje skróty w menu Start i rejestruje deinstalator. Integracja z Eksploratorem, skrót na pulpicie i pobieranie modelu tekstowego są opcjonalne. Włączenie przypomnień poza otwartym programem wymaga osobnego potwierdzenia. [Zadanie w Harmonogramie Windows](../src/wallfice/ui/alarm_task.py) może wtedy sprawdzać terminy co pięć minut po zalogowaniu. Możesz je usunąć za pomocą tego samego ustawienia.

## Kontrola nad danymi

Aby przerwać import, wyłącz powiązane źródła i synchronizację w programie. Unieważnij zbędne uprawnienia lub hasła aplikacji u dostawcy. Usunięcie programu nie usuwa automatycznie profilu i wszystkich kopii. Przed usunięciem danych zamknij program, ustal lokalizację właściwego profilu i zachowaj potrzebne pliki. Na współdzielonym komputerze używaj tylko własnego konta i danych, do których masz uprawnienia.

Nie umieszczaj dokumentów, wiadomości, profili, tokenów ani danych osobowych w publicznych zgłoszeniach. Do opisania problemu użyj sztucznych danych.

## Zestaw USB i wersja przenośna RC7

Kreator USB łączy się z GitHub Releases. Pobiera instalator RC7, cztery części pakietów mowy oraz pięć części modelu Qwen. GitHub i dostawcy dystrybucji plików otrzymują m.in. adres IP oraz nazwy pobieranych plików. Kreator zapisuje komplet w wybranym folderze i sprawdza jego sumy. W przypadku ponownego użycia poprawnego pliku może pominąć pobieranie tej części.

Na komputer docelowy przenieś wszystkie 10 plików. Wallfice-Instaluj.exe sprawdza je lokalnie. Wersja ZIP jest oddzielną paczką. Uruchomienie jej z folderu nadal pozwala aplikacji zapisać ustawienia i historię w lokalnym profilu. Usunięcie rozpakowanego folderu nie usuwa automatycznie profilu.

## Pozostałe warianty kompilacji 3.0.0

Wariant Offline ma własny weryfikator i kompletny lokalny zestaw zależności. Full wymaga ponadto pliku GGUF lub jego pięciu części obok instalatora. Weryfikator nie pobiera brakujących danych. Ochrona operacji Pythona nie zastępuje zapory systemowej i nie izoluje wszystkich bibliotek natywnych ani procesów potomnych.

## Sejf i transkrypcja

Sejf jest narzędziem do szyfrowania osobnych kopii. Nie dodaje ścieżek do historii Wallfice. Do indeksu nie trafia odszyfrowana treść z sejfu. Jawne kopie umieszczone przez użytkownika w monitorowanym folderze mogą być indeksowane. Oryginał pozostaje na miejscu. Program nie kontroluje historii okien systemowych, kopii systemowych, pamięci wirtualnej ani cudzych aplikacji. Hasło jest usuwane z pól po operacji, zamknięciu lub po 90 sekundach od ostatniej edycji. Nie zapewniamy fizycznego wymazania pamięci.

Pliki transkrypcji zawierają jawny tekst. JSON obejmuje nazwę i SHA-256 źródła, czasy, języki i teksty. Pracuj tylko na nagraniach, do których masz uprawnienia. Aplikacja nie uruchamia mikrofonu przy przepisywaniu pliku. Zestaw firmowy ZIP zawiera również poufne kwoty, nawet jeśli pominięto je na stronie.
