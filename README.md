<img src="src/wallfice/resources/wallfice-logo.png" alt="Wallfice" width="148">

# Wallfice 3.0.0 · kandydat do testów

**Twoje biuro. Wszystko, czego potrzebujesz do pracy.**

Edytuj dokumenty, układaj kosztorysy i wracaj do materiałów projektu w jednym polskim programie. Edytory działają bez konta, modelu językowego i pakietu Microsoft Office.

<a href="https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49836982469/artifacts/17018628703"><img src="docs/site/pobierz.svg" width="276" height="48" alt="Instaluj Wallfice 3.0 na Windows x64"></a>

**Wersja testowa bez podpisu.** GitHub wymaga zalogowania, aby pobrać tymczasowe archiwum. Sam Wallfice działa bez konta. [Przebieg kompilacji](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49836982469)

1. Rozpakuj ZIP i otwórz **Wallfice-3.0.0-Windows-x64.exe**.
2. Kliknij **Instaluj**. Przy domyślnych ustawieniach program pobierze około 3,06 GB, sprawdzi sumy plików i otworzy pulpit. Zostaw 5 GB wolnego miejsca.
3. Jeżeli nie potrzebujesz lokalnego AI, odznacz model Qwen3 przed instalacją. Wtedy pobierzesz około 562 MB. Synchronizacja Gmail wymaga osobnego połączenia i zgody.

[Wszystkie 119 narzędzi](docs/rc3/KATALOG.md) · [Instrukcja](Start-tutaj-3.0.txt) · [English](docs/README.en.md) · [Testy kompilacji c1eb460](docs/rc3/QA-c1eb460.md)

![Pulpit Wallfice na testowym profilu Qt](docs/site/desk.webp)

## Najważniejsze możliwości

| Projekty i automatyzacja | Dokumenty i arkusze |
| --- | --- |
| ![Projekty](docs/site/projects.webp) | ![Arkusz](docs/site/xlsx.webp) |
| Twórz zestawy dokumentów, kosztorysów, prezentacji i stron WWW. | Edytuj DOCX, XLSX, PPTX i PDF bez pakietu Microsoft Office. |
| ![Studio filmu](docs/site/film.webp) | ![Porównanie ofert](docs/site/compare-work.webp) |
| Montuj filmy, rozpoznawaj mowę i przygotowuj napisy PL/EN. | Porównuj oferty i sprawdzaj źródła danych. |

## Odzyskiwanie plików i bezpieczeństwo

Wallfice oferuje odzyskiwanie danych z obrazu dysku, odzyskiwanie tekstu z dokumentów, historię wersji oraz kopie i przywracanie projektów. Zapisuj odzyskane pliki na innym fizycznym nośniku. Odzyskanie wszystkich danych nie jest gwarantowane, szczególnie po nadpisaniu lub awarii sprzętowej.

[Instrukcja odzyskiwania](docs/rc3/Projekty.md#odzyskiwanie-plików) · [Prywatność](PRIVACY.md)

## Wszystkie funkcje

119 narzędzi w siedmiu kategoriach: dokumenty i biuro, PDF i OCR, multimedia, AI i nauka, poczta i sprawy, finanse oraz pliki i bezpieczeństwo. [Pełna lista funkcji](docs/rc3/KATALOG.md) · [Galeria i strona produktu](docs/index.html).

Użytkownik nie musi pobierać kodu źródłowego ani testów. Są one przeznaczone dla twórców; do instalacji służą pakiety EXE oraz wymagane części modelu w wariancie Full Offline. Publiczne stabilne wydanie 3.0 nie jest jeszcze dostępne.

## Jeden projekt, kilka plików

Wybierz **Utwórz projekt** albo wpisz w pasku pulpitu „Utwórz kosztorys, prezentację i stronę dla pracowni”. Wpisz opis i sprawdź ceny. Wybierz pliki oraz miejsce zapisu. Projekt może zawierać też dokument DOCX i PDF. Ceny na stronie wymagają osobnego zaznaczenia. Lokalny model może zaproponować plan. [Projekty, książki i odzyskiwanie danych](docs/rc3/Projekty.md)

## Pierwsze kroki

Wybierz **Otwórz plik** lub zacznij od pustego dokumentu, arkusza, prezentacji albo PDF. W sekcji **Pliki** odróżnisz szkice projektu od plików zapisanych na dysku. Wpisz nazwę narzędzia lub dokumentu po naciśnięciu **Ctrl+K**. Użyj strzałek i Enter, aby otworzyć wynik.

- W projektach porównasz dokumenty i sprawdzisz, z którego źródła pochodzi dana kwota.
- W kalendarzu zapiszesz termin. Powiadomienia po zamknięciu wymagają odpowiednich ustawień harmonogramu.
- W studiu filmu zmontujesz klipy i poprawisz napisy po polsku i angielsku.
- W ustawieniach zmienisz motyw, ograniczysz ruch i wyłączysz krajobraz na pulpicie.

## Instalacja na komputerze testowym

Docelowe systemy to Windows 10 i 11 x64. Na Windows Server 2022 przetestowano Online, Offline i Full Offline z lokalnym modelem. Testy na systemach docelowych pozostają otwarte. Pliki nie mają podpisu wydawcy. Nie wyłączaj zabezpieczeń. Zachowaj kopię profilu i materiałów, szczególnie przy przenoszeniu między wersjami. Testuj na kopiach dokumentów. Wallfice nie gwarantuje zachowania wszystkich elementów obcych formatów.

| Zestaw | Co zawiera |
| --- | --- |
| Online | Pobiera składniki, w tym domyślnie zaznaczony model Qwen3. |
| Offline | Zawiera środowisko Windows, biblioteki, OCR, mowę i tłumaczenia. Przeznacz 2 GB wolnego miejsca. |
| Full Offline | Wymaga również wskazanego modelu Qwen w całości lub pięciu częściach. Zarezerwuj 5 GB. |

W archiwum z GitHuba znajdziesz również instalator Offline. Części modelu do instalacji z pendrive’a przygotowuje się osobno. Połączenie z telefonem wymaga sieci lokalnej. Odpowiedzi AI i wyniki OCR wymagają sprawdzenia.

## Code signing policy

Wersja testowa nie ma podpisu cyfrowego. Publikacja stabilna wymaga podpisania plików, weryfikacji wydawcy oraz ponownych testów podpisanego zestawu. [Procedura wydania](docs/BUILD.md)

[Przygotowanie pendrive’a](docs/USB.md) · [Raport testów](docs/rc3/README.md) · [Budowanie](docs/BUILD.md) · [Prywatność](PRIVACY.md) · [Bezpieczeństwo](SECURITY.md) · [Licencja](LICENSE) · [Składniki](THIRD-PARTY-NOTICES.md) · [Zgłoś błąd](https://github.com/JakubKownacki/Wallfice-Desktop/issues)
