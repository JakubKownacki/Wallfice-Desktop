"""An original short story and contract workbook. No model or internet required."""
from wallfice.office import books
from wallfice.office.law_pl import ACTS
from pathlib import Path
import base64

TITLE='Próbny nakład'
SUB='Opowieść o jednym zdjęciu i umowie na tysiąc egzemplarzy'
# title, scene, notebook heading, question, practical exercise, references
CHAPTERS=[
('Sześć palców',
"""Ojciec miał na zdjęciu sześć palców. Nina zauważyła to dopiero na odbitce wielkości stołu, kiedy drukarz zgasił górne światło i zapalił lampę do sprawdzania koloru.
— Na tysiącu książek też tak będzie? — spytał.
Przyłożyła paznokieć do szóstego palca. Wyrastał spod mankietu, czysty, z krótkim paznokciem. Pozostałe były czarne od farby.
— Nie poprawiaj. Najpierw zobaczę negatyw.
Ojciec stał na drabinie przed zakładem w Lublińcu. Na szybie, pod jego dłonią, urywała się nóżka litery R w słowie LUSTRA. Nina podpisała już to zdjęcie do albumu. „Mój ojciec przy pracy. Lipiec 1986”.
W telefonie czekała wiadomość od Olka z wydawnictwa. „Załączam prostą umowę, tę od albumu o dworcach. Podpisz do piętnastej, utrzymam cenę papieru”.
Nina przewinęła dokument do kwoty. Osiem tysięcy czterysta złotych. Co do grosza tyle, ile brakowało jej do wykupu starego powiększalnika z likwidowanego zakładu.
Drukarz pochylił się nad zdjęciem.
— Wiesz, że on tego pędzla wcale nie trzyma?
Wróciła na pierwszą stronę umowy. Zgodnie z jej treścią miała do piątku dostarczyć sto dwadzieścia fotografii polskich dworców kolejowych.""",
'Co właściwie zamawiamy?',
'Gdyby ktoś dostał tylko pierwszą stronę umowy, co przyniósłby ci w piątek?',
"""Przeczytaj opis zamówienia bez tytułu dokumentu. Zaznacz każdy rzeczownik, liczbę i termin. Nina ma do przekazania 36 skanów rodzinnych negatywów oraz 12 własnych zdjęć współczesnych. To 48 plików. W umowie stoi 120. Sama zmiana tytułu albumu nie naprawi tej różnicy.
Zrób listę materiałów z nazwami plików, formatem, wymaganą jakością i osobą zatwierdzającą. Obok każdego wpisu dopisz, czy zlecenie obejmuje wykonanie, obróbkę, dostarczenie nośnika czy udzielenie prawa do publikacji. Jedna fotografia może wymagać kilku odrębnych ustaleń.
Porównaj swój wykaz z załącznikiem, który dostanie druga strona. Zanim wrócisz do ceny, poproś o pisemne potwierdzenie rozbieżności. Przy istotnym sporze o rodzaj umowy potrzebna jest ocena jej rzeczywistej treści.""",
'Kontrola redakcyjna • zakres, ilość i odbiór'),
('Na odwrocie',
"""Pudełko po butach stało w lodówce. Ojciec trzymał tam filmy, a po jego śmierci matka wyjęła wtyczkę z gniazdka i zaczęła wstawiać do lodówki wszystko, czego nie umiała wyrzucić.
Na kopercie z negatywem widniało „Łucja, lipiec 86”.
— To ona robiła zdjęcia? — spytała Nina.
— Ona też robiła zdjęcia.
— A kto jeszcze?
— Każdy, komu dała aparat.
Matka wyjęła z lodówki słoik pełen kluczy. Znalazła taki z zieloną nitką i otworzyła nim szufladę pod kasą. W środku leżał zeszyt wydatków. Co kilka stron ciotka Łucja wklejała małą odbitkę i wpisywała pod nią nazwiska.
Nina znalazła drabinę, ojca i szósty palec. Pod spodem ciotka napisała „Ja, samowyzwalacz, próba druga”.
— Gdzie ona tu jest?
Matka wzruszyła ramionami.
— W Katowicach. We wtorki ma basen.
Nina zadzwoniła. Od drugiego końca linii odbił się głos ratownika.
— Masz moje zdjęcia? — ucieszyła się Łucja. — To zobacz, czy na którymś widać, co było po mojej stronie szyby.
Nina otworzyła wiadomość, którą miała wysłać wydawcy. Zaznaczyła zdanie „Do wszystkich fotografii przysługują mi pełne prawa” i nacisnęła klawisz kasowania.""",
'Kto może powiedzieć „tak”?',
'Czyje zdjęcie masz w ręku, a czyjej zgody potrzebujesz, żeby trafiło na okładkę?',
"""Własność odbitki albo negatywu co do zasady nie przenosi autorskich praw majątkowych do utworu. Zacznij od autora i sprawdź, czy fotografia podlega ochronie. Potem odtwórz drogę praw od twórcy do osoby, która ma dziś podpisać umowę.
W wykazie zdjęć dodaj trzy rubryki. W pierwszej wpisz twórcę i dowód autorstwa. W drugiej podstawę uprawnienia oraz jej zakres. W trzeciej osoby widoczne na fotografii i podstawę rozpowszechniania ich wizerunku. To odrębne pytania. Prawo przewiduje wyjątki, więc nie oceniaj zgody na podstawie samego faktu pozowania.
Notatka w zeszycie jest tropem. Gdy brakuje potwierdzenia, oznacz fotografię jako wstrzymaną. Ustal egzemplarz zastępczy, żeby jedna fotografia nie zatrzymała całego nakładu.""",
'Prawo autorskie • art. 1, 16, 41, 52 i 81'),
('Tysiąc i jeden',
"""Olek przyszedł z kanapkami. Rozłożył je na czystej stronie próbnego arkusza i przycisnął rogi ogórkami, bo papier wracał do kształtu rolki.
— Z dworcami moja wina. Już zmienione. Co jeszcze?
— Ile książek wydajesz?
— Tysiąc.
— A jeśli zejdą?
— Zrobimy drugie tysiąc. Chyba o to nam chodzi?
Wskazała mu słowa „na wszystkich obecnych i przyszłych polach eksploatacji, bez ograniczeń nakładu”.
— Łucja pyta, czy ten zapis pozwoli ci wydrukować jej brata na skarpetkach.
Olek wytarł ręce.
— W zeszłym roku zrobiliśmy z dworców kalendarz. Cały zarobek z książki poszedł na zwroty z księgarń. Kalendarz nas uratował.
Nina była przygotowana na kłótnię. Na rachunek za zwroty mniej.
Odwrócili arkusz z powrotem. Olek zaznaczył ołówkiem zdjęcia, których potrzebował do promocji. Cztery. Przy kolejnych dwunastu zrobił małe kółka.
— Tych bym chciał do kalendarza. Jak będę wiedział, czy stać mnie na papier.
— To wrócisz z ceną. A jak wydrukujesz tysiąc pierwszą książkę?
— Wyślę ją twojej ciotce.
— Egzemplarz dla ciotki policzymy w pierwszym tysiącu.
Zjedli po kanapce. Na odwrocie zdjęcia ojca zostały cztery mokre kółka.""",
'Jak daleko sięga licencja?',
'Co nabywca może zrobić z plikiem jutro, a co dopiero po nowym uzgodnieniu?',
"""Rozdziel sposób korzystania od limitu. Tysiąc egzemplarzy to rozmiar nakładu. Drukowanie egzemplarzy, ich sprzedaż i udostępnienie zdjęcia w internecie to różne czynności. Ustal je konkretnie. Umowa obejmuje wyraźnie wymienione pola eksploatacji znane w chwili zawarcia.
Dla promocji zapisz numery czterech wybranych zdjęć, dozwolone strony i profile, czas, terytorium oraz dopuszczalne kadrowanie. Sprawdź, czy wydawca może przekazać uprawnienia kolejnym podmiotom i czego wymagają warunki platformy. Oddziel to od technicznego udziału drukarni.
Zadaj dwa pytania o dodruk. Kto zgłasza potrzebę i kiedy wolno uruchomić maszyny? Uzgodnij cenę, sposób potwierdzenia nakładu oraz los niewykorzystanych egzemplarzy. W przykładzie kalendarz pozostaje do osobnych negocjacji.""",
'Prawo autorskie • art. 41 ust. 2–4, art. 50 i 67'),
('Słowo z marginesu',
"""Ciotka przywiozła czepek jeszcze mokry. Rozpięła go na grzejniku i od progu zażądała ołówka.
— „Wyłączna”. Co ja potem zrobię z wystawą?
Nina nie widziała tego słowa. Olek dopisał je w nocy do pliku, który nazywał się tak samo jak wczorajszy. W telefonie otwierała się wczorajsza kopia.
— Mamy w maju całą ścianę na pływalni — powiedziała Łucja. — Od kasy po suszarki. Wiesz, ile to jest metrów?
— W jakim celu chcesz wyłączność? — spytała Nina przez głośnik.
— Nie chcę za pół roku zobaczyć identycznego albumu za pół ceny.
— A wystawa?
— Przecież to by mi pomogło.
— To zapiszmy, co by ci zaszkodziło.
Przez dwadzieścia minut trzymali na linii prawniczkę wydawnictwa. Olek dostał czasową wyłączność na uzgodniony sposób wydania albumu w Polsce. Łucja zachowała możliwość pokazania odbitek na wystawie. Do części zdjęć mieli zresztą wrócić po sprawdzeniu wcześniejszych umów.
— Podeślę skan z podpisem — powiedziała ciotka.
Prawniczka poprosiła, żeby spotkali się przy jednym stole z papierowymi egzemplarzami.
Łucja zakręciła ołówek w palcach.
— To dobrze. Ktoś wreszcie przywiezie mi lupę.""",
'Co zostało po drugiej stronie?',
'Jakiego działania chcesz sobie niechcący zabronić jednym słowem?',
"""Na osobnych kartkach wypisz czynności, które mają zostać u twórcy, oraz te, na które wydawca potrzebuje wyłączności. Zamień się kartkami z drugą stroną. W tym przykładzie wystawa odbitek ma pozostać możliwa. Trzeba to uzgodnić z zakresem wszystkich postanowień, także z ewentualnym zakazem konkurencji.
Licencja wyłączna oraz umowa przenosząca autorskie prawa majątkowe wymagają formy pisemnej pod rygorem nieważności. Równoważna forma elektroniczna wymaga kwalifikowanego podpisu elektronicznego. Sam skan przesłany e-mailem nie zapewnia tej formy.
Sprawdź, kto podpisuje za każdą stronę, czy może ją reprezentować i czy wszyscy mają tę samą wersję z kompletem załączników. Odróżnij egzemplarz do negocjacji od tego, na którym składacie podpisy.""",
'Prawo autorskie • art. 53 i 67 ust. 5   /   KC • art. 78 i 78¹'),
('Papier na kredyt',
"""We środę o ósmej rano sprzedawca powiększalnika zapytał Ninę, czy może go już wydać człowiekowi z Opola. Tamten miał samochód i gotówkę.
— Przecież mówiłam, że w piątek.
— Mówiła pani „po odbiorze”. Odbiór jest w piątek?
Włączyła komputer. Był w piątek. Potem czternaście dni na sprawdzenie plików. Potem faktura. Potem dziewięćdziesiąt dni na zapłatę.
Nina poszła do kuchni i nalała sobie kawy do zimnego garnka z ziemniakami. Dopiero kiedy zobaczyła, że kawa wraca po krawędzi na blat, zaczęła płakać.
— Nie mam teraz ośmiu tysięcy — powiedział Olek, kiedy już się dodzwoniła. — Mogę ci dać trzy za pierwszy etap. Na tyle mam zgodę.
— A reszta?
— Trzydzieści dni od doręczenia faktury po drugim odbiorze. Dam ci odpowiedź na piśmie przed południem.
Powiększalnik pojechał do Opola.
Zadzwoniła do Łucji, żeby nie pytała matki o pożyczkę. Matka miała pieniądze odłożone na okna.
— To przecież ty chciałaś go sprzedać — zdziwiła się ciotka.
— Zanim umarł tata.
Przez chwilę było słychać tylko terkot suszarki.
— Wiem — powiedziała Łucja. — Ja mam po nim trzy popsute radia. Żadnego nie oddam.""",
'Ile dni naprawdę czekasz?',
'Od którego zdarzenia liczysz pieniądze, a od którego druga strona liczy termin?',
"""Narysuj kalendarz od przekazania plików do wpływu pieniędzy. Uwzględnij czas badania świadczenia, termin na jedną turę poprawek, doręczenie faktury i płatność. Sprawdź, czy liczysz dni robocze, czy kalendarzowe. Nie dodawaj mechanicznie wszystkich liczb, jeżeli terminy biegną równolegle.
Przy transakcji handlowej objętej ustawą między prywatnymi firmami termin ponad 60 dni wymaga wyraźnego uzgodnienia i nie może być rażąco nieuczciwy dla wierzyciela. Jeżeli duży przedsiębiorca płaci mikrofirmie, małej lub średniej firmie, limit wynosi 60 dni. Dla dłużników publicznych sprawdź oddzielne reguły.
W historii strony uzgodniły 3000 zł za pierwszy etap i 5400 zł za drugi. Razem nadal 8400 zł. Czy kwoty są netto czy brutto? Jeżeli nie umiesz odpowiedzieć, właśnie znalazłeś pytanie do wydawcy.""",
'Opóźnienia w transakcjach handlowych • art. 2, 4 i 7–9'),
('Dwie czerwone kreski',
"""Olek przysłał nowy plik. Kwoty były już brutto, a termin na sprawdzenie plików wynosił trzy dni robocze. Za każdą dobę opóźnienia w przekazaniu zdjęć Nina miała zapłacić pięćset złotych.
Zadzwoniła do niego i po raz pierwszy od początku tygodnia poczuła przyjemność.
— Dobrze. A ty pięćset za każdy dzień spóźnienia z przelewem.
— Podoba mi się — odparł bez chwili namysłu.
Prawniczce wydawnictwa spodobało się mniej. Na wydruku przeciągnęła przez nowy ustęp dwie czerwone kreski.
— To ja mam płacić, a on może się spóźniać? — spytała Nina.
— Nie. Zostaw mi odsetki, a ty zobacz, kiedy właściwie zaczynasz się spóźniać.
Nina przeczytała zdanie jeszcze raz. Miała trzy dni na zeskanowanie negatywów z muzeum. Muzeum od miesiąca było zamknięte z powodu wymiany rur. Uzgodnili przecież, że zdjęcia z muzeum wypadły.
Znalazła je w drugim załączniku. Siedem pozycji zaznaczonych na szaro. Na wydruku z czarno-białej drukarki nie różniły się od reszty niczym.
Olek przysunął krzesło.
— To pewnie też skreślisz.
— Nie. Ty je wykreślisz. Ja idę umyć ten garnek, bo mi się w domu ziemniaki z kawą przykleiły do dna.""",
'Co uruchamia karę?',
'Opisz jedno zdarzenie, po którym druga strona może zażądać zapłaty. Czy masz na nie wpływ?',
"""Kara umowna z art. 483 KC służy zabezpieczaniu zobowiązań niepieniężnych. Przy opóźnieniu w zapłacie pieniędzy sprawdź odsetki, w tym właściwe reguły transakcji handlowych. Symetryczne kwoty po obu stronach nie gwarantują skuteczności zapisów.
Policz trzy scenariusze. Przy 500 zł za dobę otrzymasz 500 zł po jednej dobie, 3500 zł po siedmiu i 8500 zł po siedemnastu. Ostatnia kwota przekracza całe wynagrodzenie Niny. Ustal sposób liczenia, granicę odpowiedzialności, możliwość żądania dodatkowego odszkodowania i skutki opóźnienia drugiej strony.
Sprawdź, kto miał dostarczyć materiały i jak dokumentować przeszkody. Możliwość sądowego zmniejszenia kary w określonych ustawowo sytuacjach nie daje automatycznej obniżki.""",
'Kodeks cywilny • art. 471, 473 § 2, 481 oraz 483–484'),
('Dziewięćdziesiąt kopert',
"""W czwartek rano matka przyniosła karton kopert. Na każdej ktoś nakleił znaczek z ptakiem, choć od dawna nie wystarczał na list.
— Dziewięćdziesiąt osób. Ci, którzy dali zdjęcia do pierwszej wystawy. Olek wyśle im zaproszenia?
Nina wyjęła pierwszą kartkę. Przy nazwisku nauczycielki muzyki matka dopisała „nie dzwonić, mąż nie wie”.
— Mamo.
— O gitarze. Kupiła sobie gitarę na sześćdziesiątkę i trzymała u mnie. Zresztą on już wie.
Na kolejnych kartkach były pytania o zdrowie, nowe adresy dzieci i numery kluczy do klatek. Wydawnictwo poprosiło o arkusz.
Nina otworzyła pusty plik, wpisała „Imię i nazwisko” i zamknęła go.
— Nie wyślę im całego twojego życia. Zadzwonię, żeby nie czekali.
Ustaliły, że matka sama skontaktuje się ze znajomymi, z którymi nadal rozmawia. Pozostali mieli zobaczyć ogłoszenie na pływalni. Wydawnictwo zorganizuje własne zapisy.
Na dnie kartonu została jedna koperta. Bez znaczka. Adresatem był zakład ojca, nadawcą Łucja.
W środku znajdował się wąski jak bilet autobusowy pasek papieru. Niebieską farbą ktoś wypisał na nim cztery litery.
Nina odruchowo odwróciła kartkę.
— Nic nie widać — powiedziała.
— To weź lusterko — poradziła matka.""",
'Czy wykonawca potrzebuje tych danych?',
'Które kolumny możesz usunąć, zanim zaczniesz zastanawiać się nad umową powierzenia?',
"""Zapisz konkretny cel, podstawę przetwarzania i minimalny zakres danych. Nie zakładaj, że skoro lista już istnieje, wolno jej użyć do kolejnego celu. Osobno oceń obowiązki informacyjne, kanał kontaktu i uprawnienia odbiorcy.
Gdy firma wykonuje operacje na danych w imieniu administratora, sprawdź art. 28 RODO. Opisz przedmiot, czas, rodzaj czynności, cel, rodzaje danych, kategorie osób oraz prawa i obowiązki administratora. Doprecyzuj instrukcje, poufność, zabezpieczenia i dalsze powierzenie.
Przećwicz zakończenie usługi. Kto odpowie na żądanie osoby, pomoże przy naruszeniu, umożliwi audyt i po zakończeniu zwróci albo usunie dane oraz kopie? Sprawdź ustawowe obowiązki przechowywania. Sama nazwa „podwykonawca” nie przesądza roli. Firma ustalająca własne cele może być odrębnym administratorem.""",
'RODO • art. 4 pkt 7–8, art. 5–6, 13–14, 28 i 32–36'),
('Od środka',
"""W lusterku przeczytała IMIĘ.
Znała te litery. Takie samo I z dwiema cienkimi półkami ojciec malował na tabliczkach dla gabinetów lekarskich. Tak samo podwijał ogonek w Ę.
— O co ciotce chodziło?
— Zapytaj jej.
Łucja siedziała już w drukarni z lupą. Na widok paska roześmiała się, ale zaraz zasłoniła usta.
— Ile razy ja mu to wysyłałam. Chciałam, żeby na szyldzie dopisał moje imię.
— Bo zrobiłaś zdjęcie?
— Bo zrobiłam szyld.
Przyłożyła lupę do okna na fotografii. Nina zobaczyła, że to, co brała za biały mankiet ojca, było kawałkiem papieru przyklejonym do szyby od ulicy. Po drugiej stronie szkła kobiecy palec przytrzymywał cienki pędzel.
— Od środka, żeby deszcz nie zmył. Pisałam odwrotnie od prawej do lewej. Twój tata rysował na papierze, ja prowadziłam po nim farbę. On dostawał od ludzi pieniądze, a ja od niego pół. Czasem więcej, jak był zakochany.
— W kim?
— Przecież to miała być książka o szyldach.
Nina poprosiła drukarza o całą klatkę. Za prawą krawędzią dotychczasowego kadru, pod łokciem ojca, ukazała się butelka emalii. Obok, niewyraźny jak ślad po szklance, stał odwrócony napis ŁUCJA.
— Dopisał?
— Sama sobie dopisałam.""",
'Kto zniknął przy kadrowaniu?',
'Czy podpis pod fotografią opowiada, kto zrobił zdjęcie, czy też kto stworzył widoczny na nim projekt?',
"""Rozdziel warstwy materiału. Fotografia, projekt graficzny, tekst i widoczne na zdjęciu prace mogą mieć różnych twórców. Nie każda czynność techniczna daje status współtwórcy. Sprawdź, kto wniósł twórczy wkład i jakie zgody są potrzebne w tym konkretnym przypadku.
Autorskie prawa osobiste co do zasady nie podlegają zrzeczeniu ani zbyciu. Zamiast żądać od autora rezygnacji z autorstwa, zapytaj, jak chce być oznaczony. Ustal dopuszczalne zmiany, sposób zatwierdzania kadru i wersję do druku.
Dla każdego zdjęcia przygotuj jeden wiersz metryki. Wpisz autora fotografii, osoby odpowiedzialne za projekt, źródło pliku, ustalony podpis i informację o kadrowaniu. Poproś twórców o sprawdzenie próbnej strony. Taki opis dokumentuje ustalenia, ale sam nie zastępuje wymaganych uprawnień.""",
'Prawo autorskie • art. 1, 9, 16, 49 i 81'),
('Plik do podpisu',
"""W piątek o trzynastej czterdzieści Nina dostała plik o nazwie OSTATECZNY_OSTATECZNY2. Olek od razu zadzwonił.
— Otwórz i powiedz mi, jakie jest ostatnie słowo w paragrafie szóstym.
— Miesiąca.
— U mnie „roku”.
Przez dziesięć minut posłusznie odczytywali sobie końcówki akapitów. W końcu drukarz, który chciał już wracać do córki na urodziny, pożyczył im swój komputer. Posadzili Łucję między sobą.
Olek miał nowszą umowę. Nina nowszy wykaz fotografii. Łucja miała jeszcze inną rzecz. Odręcznie podpisaną zgodę na pokazanie prac na pływalni. Wystawę należało otworzyć w maju i zdjąć w ostatnią sobotę czerwca. Album miał trafić do sprzedaży tydzień później.
— Przez dwa miesiące ludzie będą znali okładkę — powiedział Olek.
— Będą chcieli kupić — odparła Łucja.
— A jak nie?
— To przynajmniej popływają.
O czternastej pięćdziesiąt dwie mieli wydruki. Nina miała już długopis nad ostatnią stroną, kiedy zobaczyła na ekranie telefonu wiadomość z drukarni.
„Cena papieru ważna do 15.00 w przyszły piątek”.
Położyła długopis na stole i po raz pierwszy od czterech dni bardzo spokojnie przeczytała całość.
Podpisali w poniedziałek.""",
'Jak sprawdzić wynik przetwarzania?',
'Który zapis zniknął, chociaż wszystkie pola formularza zostały wypełnione?',
"""Przygotuj trzy pliki. Zachowaj oryginał. W drugim zapisz swoje zmiany. Trzeci niech będzie egzemplarzem odczytanym po eksporcie. Porównaj ich treść w tej kolejności. Skontroluj kwoty, jednostki, terminy, słowo „nie”, odesłania oraz numery załączników. Otwórz też widok wydruku.
Spróbuj w Wallfice. Do pliku TXT wpisz w osobnych wierszach „Wynagrodzenie: 8400 zł brutto” oraz „Wystawa na pływalni pozostaje dozwolona.” Otwórz go w kreatorze licencji. Zmień cenę na 4800 zł. Wybierz Kontrola PL. Sprawdź różnicę w cenie oraz wiersz poza formularzem.
Po przywróceniu kwoty ostrzeżenie o cenie powinno zniknąć. Wystawa nadal wymaga decyzji. Żaden test zgodności pól nie dowiedzie, że przepisano wszystkie obietnice z negocjacji.""",
'Próba własna • Wallfice 1.3.3 • kontrola źródła i pól DOCX'),
('Egzemplarz pierwszy',
"""W maju na pływalni zapach chloru wszedł w papier tak głęboko, że po wystawie jeszcze w sierpniu było go czuć w bagażniku.
Pierwszą książkę Nina zaniosła ciotce do szatni. Łucja położyła ją na kolanach, obejrzała okładkę i od razu przeszła do strony z drobnym drukiem.
— Jestem — powiedziała.
Potem wróciła do początku.
Olek dopilnował, żeby do każdego egzemplarza trafiła srebrna zakładka. Miała lustrzaną powierzchnię. Przyłożona do prawej krawędzi okładki pozwalała przeczytać podpis na szybie.
— Dobre — przyznała Łucja. — Tylko ja ci teraz coś pokażę.
Wyjęła z torby reklamówkę z kawałkiem mokrego szkła. Przy likwidacji zakładu matka Niny kazała szklarzowi wyciąć róg witryny. Przez zimę szyba stała w piwnicy. Łucja właśnie umyła ją pod prysznicem.
Pod literami jej imienia widniał mały, krzywy rower. Dwa koła nie stykały się z ramą.
— Mój — szepnęła Nina.
Pamiętała, jak z wysokości stołeczka domalowała go ojcu na szyldzie. I jak następnego dnia roweru już nie było.
— Zakleiłam ci go ceną za metr kwadratowy lustra — powiedziała Łucja. — Przecież bym ci nie zmyła.
Nina odwróciła szkło. Po raz pierwszy zobaczyła swój rower jadący we właściwą stronę.""",
'Co zostaje po podpisie?',
'Czy za pół roku uda ci się ustalić, którą wersję zaakceptowano i co będzie trzeba zrobić przed dodrukiem?',
"""Zachowaj podpisane egzemplarze, komplet załączników, potwierdzenia odbioru i uzgodnioną wersję materiałów. Wyznacz odpowiedzialną osobę i termin przeglądu przed końcem licencji. Ustal, kto ma usunąć pliki robocze i co można zachować zgodnie z prawem.
Jeśli w umowie jest automatyczne odnowienie, policz ostatni dzień na skuteczne złożenie sprzeciwu i ustaw wcześniejsze przypomnienie. Zweryfikuj wymagany sposób doręczenia. W umowie konsumenckiej szczególnie uważaj na rażąco krótki czas na sprzeciw.
Przy zleceniu nie można z góry zrzec się wypowiedzenia z ważnych powodów. Przepisy o zleceniu stosuje się odpowiednio do usług bez odrębnej regulacji. Nie przenoś tej zasady automatycznie na umowę wydawniczą. Wątpliwość co do rodzaju umowy zaznacz przed rozmową z prawnikiem.""",
'KC • art. 385³ pkt 18, art. 746 § 3 i art. 750')
]
BACK=[
('Przed podpisem',"""Karta do rozmowy z drugą stroną
Wydrukuj tę stronę albo skopiuj pytania do notatek. Przy każdej odpowiedzi zapisz źródło i osobę, która ją potwierdziła. Brak odpowiedzi pozostaw widoczny.
01    Kto zawiera umowę? Kto i na jakiej podstawie ją podpisuje?
02    Co dokładnie oddajemy? Który wykaz jest ostateczny?
03    Kto podejmuje decyzję o odbiorze i w jakim terminie? Ile poprawek obejmuje cena?
04    Ile i w jakiej walucie płacimy? Netto czy brutto? Co rozpoczyna bieg terminu?
05    Czego każda strona może użyć, gdzie, jak długo i w jakim nakładzie? Jak dokumentujemy prawa?
06    Co się stanie po spóźnieniu, błędzie lub braku materiałów drugiej strony?
07    Czy musimy przekazać dane osobowe? Komu, w jakim celu, w jakiej roli i do kiedy?
08    Jak kończy się umowa? Jak, komu i do kiedy przekazać oświadczenie?
09    Co zmieniło się od poprzedniego pliku? Które postanowienia nie trafiły do nowej wersji?
10    Której odpowiedzi wciąż brakuje? Kto ją potwierdzi przed podpisaniem?
Wiadomość po spotkaniu
Dzień dobry, po spotkaniu przesyłam wykaz 48 zdjęć. W projekcie pozostało siedem pozycji muzealnych, które mieliśmy usunąć. Proszę o nową wersję załącznika oraz potwierdzenie, że wystawa na pływalni jest dozwolona. Po sprawdzeniu obu zapisów wrócę z odpowiedzią w sprawie podpisu."""),
('Po drugiej stronie lady',"""Kiedy zamiast sprzedawać album, kupujesz go przez internet, twoja rola się zmienia. Zanim zastosujesz poradę z rozdziału o firmach, ustal, w jakim charakterze działasz i w jaki sposób zawarto umowę.
Przy zakupie konsumenckim na odległość lub poza lokalem przedsiębiorstwa zasadą jest możliwość odstąpienia w ciągu 14 dni. W określonych ustawą przypadkach nieumówionej wizyty w miejscu zamieszkania lub zwykłego pobytu konsumenta albo wycieczki termin wynosi 30 dni. Dla towaru co do zasady zacznij od objęcia go w posiadanie. Przy usługach bieg terminu zwykle wiąże się z zawarciem umowy. Sprawdź szczegóły dostawy i skutki braku wymaganej informacji.
Nie zakładaj, że każdy album i każdy e-book podlegają tym samym zasadom. Sprawdź wyjątki dla rzeczy wykonanej według specyfikacji konsumenta i dla odpłatnej treści cyfrowej bez nośnika. Przy tej ostatniej oceń m.in. rozpoczęcie świadczenia, uprzednią wyraźną zgodę, poinformowanie, przyjęcie do wiadomości utraty prawa i przekazanie potwierdzenia. Zweryfikuj też ograniczenia wyjątków w art. 38 ust. 2.
Część ochrony może przysługiwać także osobie fizycznej przy zakupie związanym z działalnością, gdy umowa nie ma dla niej charakteru zawodowego. Sprawdź zakres każdego przepisu osobno.
Ustawa o prawach konsumenta • art. 7aa, 27–29 i 38. Kodeks cywilny • art. 385¹–385³ i 385⁵."""),
('Źródła i granice',"""Historia Niny, Łucji i Olka jest fikcją. Pytania pomagają przygotować rozmowę o projekcie. Przykładowe kwoty, terminy i wybory bohaterów nie wyznaczają wzorca dla twojej umowy.
Materiały sprawdzono 13 grudnia 2026 r. Przed decyzją sprawdź wersję przepisów właściwą dla swojej sprawy, późniejsze zmiany, wyjątki i odesłania. W razie wątpliwości poproś o indywidualną opinię prawną.
""" + '\n'.join(name+'\n'+url for name,url in ACTS.values())+'\nWydanie pierwsze • grudzień 2026.')
]

def sample():
    b=books.new(SUB,g='Obyczajowa',n=len(CHAPTERS)+len(BACK))
    b.update(title=TITLE,author='Redakcja Wallfice',words=360,
             bible='Lubliniec. Nina opracowuje album o zakładzie ojca. Fotografka Łucja jest jej ciotką. Olek odpowiada za wydanie. Prowadź czytelnika od fotografii do kontroli dokumentów.',
             ending='Namalowany w dzieciństwie rower Niny ocalał pod ceną lustra.')
    for c,(name,scene,head,question,note,ref) in zip(b['chapters'],CHAPTERS):
        c.update(name=name,plan=question,body='\n\n'.join((scene,'* * *',head,question,note,ref+'.')),memo=head+'. '+scene.splitlines()[-1])
    for c,(name,body) in zip(b['chapters'][len(CHAPTERS):],BACK):
        c.update(name=name,body=body,plan='Praktyczny dodatek.',memo=name)
    b['cards']={'Tropy':[['Szósty palec','1','8','Wada negatywu','Za szybą pracuje Łucja.'],['Pasek papieru','7','8','Próba liter','Prośba o podpis.']],
                'Wiedza':[['Nina','Łucja malowała szyld','8','10','Bo zrobiłam szyld.','podpis na szybie']]}
    path=Path(books.__file__).parents[1]/'resources'/'probny-naklad.jpg'
    if path.exists():b['cover']=base64.b64encode(path.read_bytes()).decode('ascii')
    return b
