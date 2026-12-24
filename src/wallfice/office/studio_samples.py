"""Fictional, locally editable starter projects. No user content or external images."""

from .atelier import SAMPLE_CV, SAMPLE_DECK

RESUMES = {
    'Projektowanie graficzne': ('Błękitny profil', SAMPLE_CV),
    'Pierwsza praca': ('Szałwia', {'name': 'Jan Nowak',
         'role': 'Asystent działu obsługi klienta',
         'bio': 'Lubię organizować pracę zespołu i prowadzić spotkania. Szukam pierwszej pracy, '
                'w której wykorzystam doświadczenie z wolontariatu.',
         'contact': 'jan@example.org\nGdańsk',
         'languages': 'Polski · ojczysty\nAngielski · B2',
         'skills': 'Arkusze kalkulacyjne\nPlanowanie dyżurów\nObsługa poczty',
         'jobs': '2025 – 2026 | Wolontariusz | Biblioteka osiedlowa\n'
                 'Przyjmowałem zapisy na warsztaty, odpowiadałem na pytania uczestników i '
                 'przypominałem o terminach.',
         'school': '2022 – 2026 | Liceum ogólnokształcące | Profil językowy',
         'projects': 'Kiermasz książek\n'
                     'Zebrałem zgłoszenia i ułożyłem grafik pracy dla ośmiu wolontariuszy.'}),
    'Programowanie': ('Neon', {'name': 'Iga Lis',
         'role': 'Programistka aplikacji desktopowych',
         'contact': 'iga@example.org\nWrocław',
         'bio': 'Projektuję narzędzia do pracy z plikami. Zależy mi na szybkim uruchamianiu '
                'aplikacji i zachowaniu danych po błędach.',
         'skills': 'Python i Qt\nSQL i SQLite\nGit i CI\nTesty integracyjne',
         'languages': 'Angielski · C1\nNiemiecki · B1',
         'jobs': '2024 – obecnie | Programistka | Pracownia Kod\n'
                 'Wdrożyłam odzyskiwanie dokumentów po awarii. Przygotowałam testy zapisu dla '
                 'systemu Windows.\n'
                 '\n'
                 '2022 – 2024 | Testerka | Studio Plik\n'
                 'Odtwarzałam błędy z raportów użytkowników i automatyzowałam testy interfejsu.',
         'school': '2019 – 2022 | Informatyka | Studia inżynierskie',
         'projects': 'Lokalny katalog zdjęć\nWyszukiwanie po metadanych i oznaczanie kopii.'}),
    'Administracja': ('Rubin', {'name': 'Ewa Wolska',
         'role': 'Koordynatorka biura',
         'contact': 'ewa@example.org\nŁódź',
         'bio': 'Pomagam zespołom uporządkować obieg dokumentów i kalendarz spotkań. Łączę pracę '
                'administracyjną z kontaktem z klientami.',
         'skills': 'Organizacja spotkań\nRozliczanie wydatków\nKorespondencja\nArchiwizacja',
         'languages': 'Angielski · B2',
         'jobs': '2021 – obecnie | Koordynatorka | Biuro Projektowe\n'
                 'Wprowadziłam tygodniowy przegląd spraw do załatwienia. Organizuję podróże '
                 'służbowe i przygotowuję dokumenty do rozliczeń.\n'
                 '\n'
                 '2018 – 2021 | Asystentka | Stowarzyszenie Kadr\n'
                 'Prowadziłam rejestr umów i terminarz szkoleń.',
         'school': '2015 – 2018 | Administracja | Studia licencjackie',
         'projects': 'Cyfrowe archiwum\n'
                     'Opisałam zasady nazywania dokumentów i przygotowałam rejestr plików.'}),
    'Kosztorysowanie': ('Atlas', {'name': 'Leon Mak',
         'role': 'Kosztorysant robót budowlanych',
         'contact': 'leon@example.org\nKatowice',
         'bio': 'Przygotowuję przedmiary i kosztorysy prac remontowych. W rozmowach z '
                'wykonawcami sprawdzam zakres każdej wyceny.',
         'skills': 'Przedmiary robót\nAnaliza cen\nCzytanie rysunków\nArkusze kalkulacyjne',
         'languages': 'Angielski · B2',
         'jobs': '2022 – obecnie | Kosztorysant | Zespół Inwestycji\n'
                 'Porównuję oferty wykonawców i opisuję rozbieżności w kosztach materiałów oraz '
                 'robocizny.\n'
                 '\n'
                 '2020 – 2022 | Asystent budowy | Dom i Plan\n'
                 'Dokumentowałem prace na budowie i prowadziłem ewidencję dostaw.',
         'school': '2016 – 2020 | Budownictwo | Studia inżynierskie',
         'projects': 'Remont biblioteki\n'
                     'Przygotowałem dwa warianty zakresu prac i rozkład wydatków na etapy.'}),
    'Marketing': ('Koral', {'name': 'Alicja Zając',
         'role': 'Specjalistka ds. marketingu',
         'contact': 'alicja@example.org\nLublin',
         'bio': 'Łączę analizę wyników z redakcją treści. Pomagam małym firmom zrozumieć, jak '
                'klienci korzystają z ich stron.',
         'skills': 'Redakcja tekstów\nBadania odbiorców\nAnaliza ruchu\nPlanowanie kampanii',
         'languages': 'Angielski · C1\nHiszpański · B1',
         'jobs': '2023 – obecnie | Specjalistka ds. treści | Studio Most\n'
                 'Planuję tematy poradników na podstawie pytań klientów. Po publikacji '
                 'sprawdzam, które treści ułatwiają wybór produktu.',
         'school': '2020 – 2023 | Zarządzanie | Specjalizacja marketing',
         'projects': 'Poradnik zakupowy\n'
                     'Opracowałam cykl odpowiedzi na pytania o dobór rozmiaru i pielęgnację '
                     'produktu.\n'
                     '\n'
                     'Biuletyn\n'
                     'Ułożyłam serię wiadomości dla nowych klientów.'}),
}

SLIDES = {
    'Adam Mickiewicz': ('Romantyzm', SAMPLE_DECK),
    'Aplikacja Wallfice': ('Orbita', {'name': 'Wallfice',
         'role': 'Od kosztorysu do oferty',
         'tag': 'Prezentacja produktu',
         'quote': 'Jeden projekt, kilka okien',
         'pages': 'Kosztorys w osobnym oknie | Otwórz arkusz i kliknij dwukrotnie jego kartę. '
                  'Ustaw okno arkusza obok oferty.\n'
                  'Ustalenia w PDF | Zakreśl ceny, które wymagają potwierdzenia. Przy każdej '
                  'wątpliwości przypnij krótką notatkę.\n'
                  'Oferta dla klienta | Wstaw sprawdzone wartości do dokumentu. Porównaj eksport '
                  'z kosztorysem przed wysłaniem.'}),
    'Oferta projektowa': ('Przystań', {'name': 'Ogród na dachu',
         'role': 'Propozycja zagospodarowania tarasu',
         'tag': 'Koncepcja / architektura',
         'quote': 'Co można zrobić z pustym tarasem?',
         'pages': 'Punkt wyjścia | Taras przez większość dnia jest nasłoneczniony. Brakuje '
                  'osłony przed wiatrem i miejsca do siedzenia.\n'
                  'Dwa warianty | Pierwszy przewiduje mobilne donice i ławki. Drugi dodaje '
                  'osłony i podział na strefy.\n'
                  'Decyzja | Przed wyceną wybierzmy wariant i zlećmy sprawdzenie nośności dachu.'}),
    'Raport ze sprzedaży': ('Atrament', {'name': 'Ruch w sklepie',
         'role': 'Przykład analizy miesięcznej',
         'tag': 'Dane demonstracyjne',
         'quote': 'Dlaczego mniej osób kończy zakupy?',
         'pages': 'Co pokazują dane | Na 100 rozpoczętych zamówień 60 kończy się zakupem. W '
                  'ubiegłym miesiącu było ich 68.\n'
                  'Co sprawdzamy | Największy spadek widać po wyborze metody dostawy. Sam wykres '
                  'nie wyjaśnia przyczyny.\n'
                  'Następny krok | Pokażmy koszty dostawy wcześniej i porównajmy odsetek '
                  'ukończonych zakupów w obu wersjach.'}),
    'Warsztaty z typografii': ('Pracownia', {'name': 'Dobry plakat',
         'role': 'Ćwiczenie z hierarchii informacji',
         'tag': 'Warsztaty / typografia',
         'quote': 'Co czytelnik widzi najpierw?',
         'pages': 'Próba z daleka | Spójrz na plakat z drugiego końca sali. Zapisz pierwsze trzy '
                  'słowa, które udało Ci się przeczytać.\n'
                  'Zmiana układu | Wyróżnij nazwę wydarzenia. Datę i miejsce ustaw blisko '
                  'siebie. Ogranicz liczbę krojów pisma.\n'
                  'Porównanie | Pokaż obie wersje drugiej osobie. Zapytaj, gdzie i kiedy ma się '
                  'pojawić.'}),
    'Woda w mieście': ('Oliwka', {'name': 'Woda w mieście',
         'role': 'Jak deszcz trafia do rzeki?',
         'tag': 'Geografia / środowisko',
         'quote': 'Dokąd płynie deszcz po ulewie?',
         'pages': 'Ulica | Uszczelniona nawierzchnia ogranicza wsiąkanie. Woda szybko spływa do '
                  'wpustów ulicznych.\n'
                  'Park | Gleba i roślinność zatrzymują część opadu. Część wody wsiąka, a część '
                  'wraca do atmosfery.\n'
                  'Zadanie | Znajdź na planie szkoły miejsce na ogród deszczowy. Zaznacz '
                  'kierunek spływu wody i uzasadnij swój wybór.'}),
}
