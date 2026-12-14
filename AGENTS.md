# Rozwijanie projektu Wallfice

Kod aplikacji znajduje się w src/wallfice. README.md opisuje funkcje aktualnej wersji, a docs/PLAN.md opisuje granice modułów. Plik tools/prepare.py odtwarza środowisko Windows ze sprawdzanych paczek. Edytuj źródła pod src.

Przed zmianą reguł sprawdź examples i testy istniejących scenariuszy. Zadbaj o oddzielenie projektów, trwałość ręcznych korekt i możliwość sprawdzenia źródła danych. Używaj WALLFICE_HOME wskazującego na katalog testowy przy ręcznym sprawdzaniu zmian.

Użyj najpierw python tools/prepare.py --models-only oraz python scripts/windows/demo_data.py. Uruchom aplikację poleceniem python -m wallfice. Zasady testów są w README.md. Testy interfejsu mogą pracować z QT_QPA_PLATFORM=offscreen.
