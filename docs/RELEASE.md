# Wallfice 3.0.0 · kandydat do testów

[Wyniki i sumy](rc3/README.md) · [Instalacja z USB](USB.md) · [Katalog](rc3/KATALOG.md) · [Zakres prób](rc3/macierz.csv)

Trzy warianty sprawdzono na Windows Server 2022. Brakuje m.in. prób na Windows 10 i 11, potwierdzenia instalacji bez łączności, pełnego przeglądu licencji i podpisu wydawcy. Wydanie stabilne pozostaje zablokowane. Poniżej znajduje się zapis historyczny.

# Wallfice 1.2.1 · informacje techniczne

[Instalator x64](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.2.1/Wallfice-1.2.1-Windows-x64.exe) · [Suma SHA-256](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.2.1/SHA256SUMS.txt) · [Manifest pobrań](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.2.1/components.json) · [Kod aplikacji](https://github.com/JakubKownacki/Wallfice-Desktop/tree/02e550268aab924435b36e14c7ee9956dabae398) · [Kompilacja](BUILD.md)

Suma SHA-256 instalatora z [przebiegu Windows](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49542478041) wynosi `80f1445e316a275d2904f01cb2c3cefabccab30ac4c3c9eeae38cad4651b9cb5`. Identyfikator artefaktu to 16880447869. Publikowany plik pochodzi z tej próby bez ponownej kompilacji.

Na Windows Server 2022 sprawdzono instalację, 177 sum zasobów, 105 masek ikon, otwarcie okna głównego, pracę czterech edytorów, 43 testy po instalacji, zamknięcie i odinstalowanie z zachowaniem danych testowych. [Kontrola kodu](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49542478035) objęła 45 modułów oraz 120 osobnych prób zapisu i odczytu plików. Wyniki na serwerze nie potwierdzają wszystkich działań na Windows 10 i 11.

## Zakres i ograniczenia

- [Katalog 119 narzędzi i zakres prób](audit/macierz.csv) oraz [scenariusze asystenta](audit/AI.md).
- [Raport lokalny sprzed próby Windows](audit/README.md) dotyczy tego samego kodu aplikacji. Suma lokalnej kompilacji w tym raporcie różni się od sumy publikowanego pliku.
- [Zależności](Zaleznosci.md), [prawa do składników](../THIRD-PARTY-NOTICES.md), [prywatność](../PRIVACY.md) i [polityka podpisu](../README.md#code-signing-policy).
- Właściciel projektu potwierdził prawa do dystrybucji logo, grafik, okładek i nagrań. Pełny przegląd licencji bibliotek natywnych pozostaje otwarty. Instalator nie jest podpisany. Nie potwierdzono zaakceptowania projektu przez SignPath.
- Wcześniejsza instalacja w tym samym katalogu 1.2.1 wymaga ostrożności. Zrób kopię profilu przed zmianą programu. Używaj kopii dokumentów.
