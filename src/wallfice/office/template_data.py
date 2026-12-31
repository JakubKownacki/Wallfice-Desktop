"""Polish editorial copy for the offline gallery. Sample figures are editable."""
# Position, target, evidence, next step
LETTERS = [
    ("Sprzedawca", "pracę w Państwa sklepie", "W wakacyjnej pracy w restauracji nauczyłem się spokojnie rozmawiać z gośćmi nawet w godzinach szczytu.", "Chętnie opowiem, jak pomagam klientom znaleźć właściwy produkt."),
    ("Recepcja hotelowa", "stanowisko recepcjonistki", "Podczas praktyk przyjmowałam rezerwacje i przygotowywałam zestawienie przyjazdów dla kolejnej zmiany.", "Mogę przedstawić przykładowy plan przekazania dyżuru."),
    ("Wsparcie IT", "pracę w zespole pomocy technicznej", "W szkolnej pracowni prowadziłem rejestr usterek. Do każdego rozwiązania dopisywałem krótką instrukcję dla użytkownika.", "Na spotkaniu pokażę, jak diagnozuję typowe trudności z drukowaniem."),
    ("Staż w marketingu", "staż w dziale komunikacji", "Prowadziłam kalendarz publikacji koła naukowego i sprawdzałam, które zaproszenia przyciągały najwięcej osób.", "Dołączam dwa przykłady tekstów przygotowanych na wydarzenia."),
    ("Asystent biura", "stanowisko asystenta biura", "Uporządkowałem archiwum fundacji i wprowadziłem wspólny sposób nazywania dokumentów.", "Chętnie przedstawię propozycję prostego rejestru korespondencji."),
    ("Grafika użytkowa", "pracę w Państwa studiu projektowym", "Opracowałam identyfikację festiwalu, od plakatu po program na telefon. Współpracowałam bezpośrednio z drukarnią.", "W portfolio pokazuję projekt od pierwszego szkicu po gotowy wydruk."),
    ("Logistyka", "pracę w dziale wysyłek", "Na zmianie popołudniowej kompletowałem zamówienia i sprawdzałem zgłoszone różnice w stanach magazynowych.", "Chętnie omówię mój sposób kontroli przesyłki przed wydaniem."),
    ("Edukacja", "prowadzenie zajęć w świetlicy", "Raz w tygodniu prowadziłam warsztaty z prostych doświadczeń dla dzieci w różnym wieku.", "Mogę poprowadzić zajęcia pokazowe i omówić plan pierwszego miesiąca."),
    ("Młodszy analityk", "stanowisko w zespole analiz", "Na potrzeby projektu studenckiego połączyłem dane z trzech arkuszy i opracowałem raport o sezonowości sprzedaży.", "Chętnie przejdę przez obliczenia na przykładzie z mojego portfolio."),
    ("Gastronomia", "pracę w Państwa kawiarni", "Podczas wydarzeń plenerowych obsługiwałam gości i dbałam o uzupełnianie zapasów na stanowisku.", "Chętnie spotkam się, żeby omówić organizację zmian i moją dyspozycyjność."),
]

# Request, requested outcome, supporting information, enclosure
REQUESTS = [
    ("Przyjęcie na praktyki", "umożliwienie odbycia praktyk w dziale [dział] w terminie [daty]", "Program nauczania obejmuje [liczba] godzin zajęć praktycznych. Chcę rozwinąć umiejętności w zakresie [obszar].", "Program praktyk i skierowanie"),
    ("Zmiana grupy", "przeniesienie z grupy [numer] do [numer] od [data]", "Obecne godziny zajęć pokrywają się z [zajęcia]. Nowa grupa pozwoli mi uczestniczyć w obu przedmiotach.", "Plan zajęć"),
    ("Przedłużenie terminu", "przesunięcie terminu oddania [praca] do [data]", "Na dziś mam gotowe [etap]. Do zakończenia pozostało [zakres] z powodu [przyczyna].", "Harmonogram dokończenia pracy"),
    ("Duplikat legitymacji", "wydanie duplikatu legitymacji uczniowskiej", "Poprzedni dokument [okoliczności utraty lub uszkodzenia]. Uczę się w klasie [klasa].", "Zdjęcie i wymagane potwierdzenia"),
    ("Zaświadczenie o zatrudnieniu", "przygotowanie zaświadczenia o zatrudnieniu na dzień [data]", "Proszę o uwzględnienie stanowiska i wymiaru czasu pracy. Dokument odbiorę [sposób].", "Wzór odbiorcy, jeżeli jest wymagany"),
    ("Praca zdalna", "pracę zdalną w dniach [dni] pod adresem [adres]", "W tym czasie zajmę się [zadania]. Uzgodnienia z zespołem poprowadzę przez [kanał] w godzinach [godziny].", "Plan pracy"),
    ("Rozłożenie opłaty na raty", "rozłożenie należności [numer, kwota] na [liczba] rat", "Proponuję pierwszą wpłatę w dniu [data], a kolejne do [dzień] każdego miesiąca. Uzasadnienie wniosku obejmuje [powód].", "Proponowany plan spłaty"),
    ("Udostępnienie sali", "rezerwację sali [numer] na [wydarzenie] w dniu [data]", "Spodziewamy się [liczba] uczestników. Potrzebujemy [wyposażenie]. Za przekazanie sali odpowiada [osoba].", "Program wydarzenia"),
    ("Stypendium", "przyznanie stypendium [nazwa] w okresie [okres]", "W ostatnim semestrze udało mi się [osiągnięcie]. Środki zamierzam przeznaczyć na [cel].", "Wykaz osiągnięć i potwierdzenia"),
    ("Naprawa w budynku", "usunięcie usterki [opis] w budynku przy [adres]", "Problem zauważyliśmy [data]. Utrudnia [skutek]. Proszę o podanie terminu oględzin i sposobu zgłoszenia dostępu.", "Zdjęcia miejsca usterki"),
]

# Working outlines, not legal advice
CONTRACTS = [
    ("Wykonanie strony WWW", "liczbę podstron, wymagania mobilne i hosting", "adres testowy, termin zgłoszenia uwag i kryteria odbioru", "przekazanie kodu, domeny i zasad korzystania z grafik"),
    ("Sesja zdjęciowa", "termin, miejsce oraz listę ujęć", "liczbę zdjęć, sposób wyboru i termin obróbki", "zakres publikacji, zgodę na portfolio i okres dostępności galerii"),
    ("Wypożyczenie sprzętu", "model, numer seryjny, akcesoria i stan sprzętu", "miejsce wydania, termin zwrotu i protokół oględzin", "kaucję, zgłoszenie uszkodzeń i zasady transportu"),
    ("Montaż mebli", "wymiary, rysunki wykonawcze i rodzaj materiałów", "etapy dostawy, montażu i usunięcia usterek", "dostęp do lokalu i odbiór opakowań"),
    ("Prowadzenie warsztatów", "program zajęć, liczbę osób i materiały", "godziny spotkań, obecność i ankietę końcową", "termin odwołania, zastępstwo i wykorzystanie nagrań"),
    ("Obsługa informatyczna", "wykaz urządzeń i godziny wsparcia", "kanał zgłoszeń, czas odpowiedzi i raport miesięczny", "uprawnienia, kopie danych i wycofanie dostępu"),
    ("Projekt logo", "brief, warianty i liczbę rund zmian", "akceptację projektu oraz zestaw plików do druku i sieci", "sposób korzystania ze znaku, licencje i pliki źródłowe"),
    ("Organizacja przyjęcia", "menu, alergeny, obsługę i wyposażenie", "termin potwierdzenia liczby gości i harmonogram podania dań", "zaliczkę, rezygnację i procedurę zmian"),
]
INVITES = [
    ("Ślub", "Razem od dziś", "Prosimy, bądźcie z nami, gdy powiemy sobie tak. Po ceremonii zapraszamy na kolację i wspólny taniec.", "Dajcie znać, czy potrzebujecie noclegu."),
    ("Urodziny", "Jeszcze jeden obrót wokół słońca", "Na stole pojawi się domowy tort, a na tarasie zagramy w ulubione gry. Przyjdź świętować ze mną!", "Przynieś tytuł piosenki na naszą playlistę."),
    ("Pierwsza Komunia", "Blisko najważniejszych osób", "Zapraszamy na uroczystość Pierwszej Komunii Świętej [imię dziecka] i rodzinny obiad po mszy.", "Prosimy o potwierdzenie liczby gości."),
    ("Otwarcie pracowni", "Za kulisami pracowni", "Po raz pierwszy otwieramy drzwi. Zobacz, jak powstają nasze projekty i spróbuj swoich sił przy wspólnym stole.", "Na pokaz obowiązują zapisy."),
    ("Spotkanie klasowe", "Wracamy do jednej ławki", "Po [liczba] latach spotykamy się znów. Zaczniemy od zdjęcia przed szkołą i spaceru po dawnych korytarzach.", "Zabierz jedno zdjęcie z klasowego albumu."),
    ("Wernisaż", "Światło między domami", "Zapraszamy na otwarcie wystawy [autor]. Po krótkim oprowadzaniu porozmawiamy o fotografowaniu miasta o świcie.", "Wstęp wolny. Liczba miejsc na oprowadzanie jest ograniczona."),
    ("Piknik sąsiedzki", "Poznajmy się na trawie", "Rozkładamy koce na wspólnym podwórku. Będą zabawy dla dzieci, wymiana sadzonek i kawa z termosu.", "W razie deszczu spotkamy się w świetlicy."),
    ("Wieczór firmowy", "Świętujemy wspólny rok", "Zapraszamy cały zespół na kolację. Zaczniemy od krótkich podziękowań i pokazu zdjęć z ostatnich projektów.", "Przy zgłoszeniu podaj preferencje żywieniowe."),
]

# Different units, quantities and pricing for each trade
TRADES = [
    ("Malowanie mieszkania", [("Zabezpieczenie podłóg · m²",45,5),("Gruntowanie · m²",125,8),("Malowanie dwukrotne · m²",125,24),("Farba · l",28,32)]),
    ("Serwis komputera", [("Diagnostyka · h",1,95),("Dysk SSD · szt.",1,260),("Kopia danych · h",2,80),("Czyszczenie · szt.",1,60)]),
    ("Produkcja filmu", [("Scenariusz · h",4,90),("Zdjęcia · dzień",2,950),("Montaż · h",12,120),("Napisy · min",8,15)]),
    ("Tłumaczenie", [("Tekst źródłowy · str.",18,65),("Korekta · str.",18,19),("Skład · h",3,85)]),
    ("Ogród", [("Projekt · h",6,110),("Ziemia · m³",3,180),("Rośliny · szt.",38,25),("Sadzenie · h",8,60)]),
    ("Catering", [("Lunch · porcje",42,45),("Napoje · zestaw",42,9),("Obsługa · h",6,80),("Dostawa · km",24,3)]),
    ("Strona firmowa", [("Makiety · ekran",5,160),("Wdrożenie · h",16,130),("Testy · h",5,95),("Szkolenie · h",2,100)]),
    ("Druk materiałów", [("Przygotowanie · h",2,90),("Plakat A2 · szt.",45,7),("Ulotka · szt.",500,0.65),("Pakowanie · paczka",3,12)]),
    ("Przeprowadzka", [("Kartony · szt.",24,6),("Załadunek · h",3,120),("Transport · km",56,3.5),("Rozładunek · h",2,120)]),
    ("Szkolenie zespołu", [("Sala · dzień",2,450),("Materiały · zestaw",16,24),("Trener · h",12,170),("Konsultacje · h",3,125)]),
]
SCHEDULES = [
    ("Klasy 1–3","08:00",55,"Edukacja polonistyczna|Matematyka|Plastyka|Muzyka|WF|Przyroda|Angielski|Zajęcia ruchowe"),
    ("Klasy 4–6","08:10",55,"Polski|Angielski|Matematyka|Historia|Technika|WF|Geografia|Informatyka|Muzyka"),
    ("Przed egzaminem","15:30",40,"Czytanie|Geometria|Słuchanie|Rozprawka|Zadania otwarte|Gramatyka|Rachunki|Próbny arkusz"),
    ("Liceum humanistyczne","07:45",55,"Polski|Historia|WOS|Angielski|Matematyka|Filozofia|WF|Francuski|Biologia"),
    ("Technikum IT","08:00",50,"Sieci|Bazy danych|Matematyka|Programowanie|Polski|Angielski|Systemy|WF|Fizyka"),
    ("Zajęcia na uczelni","08:15",105,"Analiza|Laboratorium|Seminarium|Statystyka|Projekt|Lektorat|Konsultacje|Wykład"),
    ("Nauka domowa","09:00",45,"Czytanie|Matematyka|Rysunek|Spacer|Eksperyment|Pisanie|Język obcy|Projekt"),
]
BUDGETS = [
    ("Miesiąc rodziny",8100,"Mieszkanie 2800|Żywność 1900|Transport 600|Dzieci 700|Zdrowie 300|Rezerwa 900"),
    ("Student",2800,"Pokój 1200|Zakupy 680|Bilet 80|Materiały 150|Sport 120|Wyjazdy 200"),
    ("Wspólne mieszkanie",5200,"Najem 3100|Media 420|Internet 80|Chemia 95|Żywność 1100"),
    ("Wakacje nad morzem",4500,"Dojazd 540|Noclegi 1950|Wyżywienie 1100|Atrakcje 380|Ubezpieczenie 130"),
    ("Pierwsze dziecko",6000,"Wózek 1800|Łóżeczko 850|Fotelik 1100|Ubrania 350|Higiena 420|Apteczka 160"),
    ("Remont kuchni",24000,"Meble 10800|AGD 6200|Płytki 1450|Instalacje 1800|Montaż 2400|Transport 500"),
    ("Utrzymanie auta",9800,"Paliwo 4800|Polisa 1450|Opony 1200|Przeglądy 780|Parkowanie 600"),
    ("Wesele",45000,"Sala 25000|Muzyka 4800|Fotografia 4100|Stroje 4500|Kwiaty 1800|Zaproszenia 700"),
    ("Rok szkolny",3200,"Podręczniki 450|Plecak 180|Przybory 280|Obiady 1300|Wycieczki 440|Strój sportowy 200"),
]
