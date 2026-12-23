# Wallfice 3.0.0 na pendrivie

> **Archiwum.** Ten materiał opisuje wcześniejsze prace. [Aktualne wydanie 3.0.0 RC2](../RELEASE.md) · [Instrukcja](../Instrukcja.md) · [Galeria](../Galeria.md)

To instrukcja dla niepodpisanego kandydata do testów Windows x64. Zachowaj kopię danych i pracuj na osobnym profilu testowym. W razie ostrzeżenia systemowego wstrzymaj instalację. Nie wyłączaj zabezpieczeń.

1. Przygotuj pendrive z co najmniej 4 GB wolnego miejsca. Do zwykłej instalacji bez sieci skopiuj Wallfice-3.0.0-Offline-x64.exe. Wariant Online o końcówce Windows-x64.exe wymaga internetu.
2. Do instalacji z AI skopiuj zawartość zestawu Full do jednego katalogu. Muszą tam być Wallfice-3.0.0-Full-Offline-x64.exe i wszystkie części Wallfice-Qwen.001 do .005. Nie zmieniaj nazw. Zamiast części można użyć dokładnie jednego pliku Qwen3-4B-Instruct-2507-Q4_K_M.gguf. Nie mieszaj tych wariantów. Na dysku docelowym zostaw 5 GB wolnego miejsca.
3. Porównaj wyniki polecenia PowerShell `Get-FileHash -Algorithm SHA256 .\*` z wykazem SHA256SUMS.txt z zaufanego źródła. Nie uruchamiaj uszkodzonej lub obcej kopii. Suma kontrolna nie potwierdza tożsamości wydawcy.
4. Odłącz sieć komputera testowego. Zamknij Wallfice. Uruchom odpowiedni EXE z nośnika. Poczekaj na zakończenie sprawdzania plików. Nie wyjmuj nośnika w trakcie instalacji. Przy błędzie sprawdź wolne miejsce, komplet i nazwy plików.
5. Otwórz dokument i zapisz jego kopię. W zestawie Full wyszukaj „Lokalne AI” i sprawdź model. Złożony plik ma 2 497 281 120 bajtów i SHA-256 `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597`. Przypisanie własnego modelu w profilu ma pierwszeństwo.
6. Przy cofnięciu zmiany zachowaj kopię profilu sprzed aktualizacji i osobne kopie materiałów zewnętrznych. Odinstaluj wersję testową z ustawień Windows. Nie otwieraj zmienionej bazy starszą wersją. Przywracaj do oddzielnego profilu.

Instalacja offline nie zapewnia synchronizacji Gmail ani pobierania aktualizacji. Instrukcja wymaga jeszcze potwierdzenia na czystych Windows 10 i 11.
