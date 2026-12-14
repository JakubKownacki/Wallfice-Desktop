"""An original editable short story supplied for a first offline session."""
from . import books
def sample():
    b=books.new('Kryminał o braku czterech minut w ostatnim seansie kina „Syrena”.',n=4)
    b.update(title='Cztery minuty ciszy',bible='Ada prowadzi ostatni seans w starym kinie. Jej ojciec Leon był operatorem. Róża jest właścicielką domu przy kinie. Opowieść z perspektywy Ady, jedna noc.',ending='Leon usunął fragment kroniki, żeby ukryć, kto podrobił podpis. Róża odzyskuje nie pieniądze, tylko dowód.')
    for c,(name,plan,memo,body) in zip(b['chapters'],[
        ('Ostatni seans','Pokaż cztery brakujące minuty i widza, który wiedział o nich przed seansem.','Róża czeka na brakujący fragment. Na pudełku podano dłuższy czas.',"""W ostatnią sobotę działalności kina Syrena Ada sprzedała jeden bilet. Starsza kobieta poprosiła o siódmy rząd, miejsce dziewiąte, i koniecznie o paragon.

— Kontrola? — spytała Ada.

— Pamiątka. Zawsze tu siedziałam z mężem.

Obok dziewiątki położyła mokry parasol.

Ada zgasiła światło. Za szybą kabiny ojciec uniósł kciuk, ruszył mechanizm i na ekranie ukazał się maj roku osiemdziesiątego szóstego. Przed rozebraniem rynku ktoś z domu kultury sfilmował każde okno, każdy szyld, nawet psa, który spał pod maglem. Pies dostawał brawa. Dziś także.

O dwudziestej siedemnaście na ekranie rozbłysła biel. Kobieta nie wstała.

— A teraz poproszę jeszcze te cztery minuty.

Ada spojrzała na zegarek. Na pudełku z taśmą ojciec wypisał swoim równym, szkolnym pismem „21 minut”. Na afiszu, który wydrukowała sama, było siedemnaście.

— Skąd pani wie?

— Bo od trzydziestu lat kończy się zawsze tuż przed moim oknem."""),
        ('Puste miejsce','Podważ wersję o zerwaniu taśmy. Pokaż, o co Róża się upomina.','Wycinek usunięto celowo. Na ekranie powinno być widać podpisanie protokołu.',"""Leon zdjął szpulę i wystukał palcami w jej metalowy brzeg kilka taktów walczyka. Kiedy Ada była mała, w ten sposób odmierzał czas, jaki dawał jej na przyznanie się do winy.

— Taśma pękła — powiedział.

— Cztery minuty naraz?

Przestał grać.

Z sali dobiegło trzaśnięcie fotela. Kobieta weszła do kabiny bez pukania, z parasolem pod pachą. Ada rozpoznała wreszcie głos. Pani Róża z zakładu przy rynku. W dzieciństwie co miesiąc chodziła do niej po za krótką grzywkę.

— Pamięta pan, Leonie, jak mnie wtedy uczesali? — zapytała. — Na własnym ślubie nie miałam tylu spinek.

Z torebki wyjęła cienki formularz. Na górze widniało godło, poniżej kilka nazwisk i kwota odszkodowania za rozbiórkę domu. Przy nazwisku Róży szedł przez papier zamaszysty podpis.

— Mąż zmarł w środę. Do środy czekałam, aż sam mi powie, co zrobił z pieniędzmi.

Leon otworzył okno. Z parapetu sfrunęły dwa stare bilety.

— A jeśli to nie mąż? — zapytała Ada.

Róża wygładziła formularz.

— Dlatego tu jestem."""),
        ('Dźwięk','Znajdź drugie pudełko dzięki nawykowi Leona.','Ada odnajduje wycięty materiał w pudełku opisanym jako próba dźwięku.',"""Do północy musieli oddać klucze. Ada zaczęła zdejmować z półek pudełka. Leon pakował je od rana, starannie oddzielając filmy od materiałów technicznych. Kiedy sięgnęła po ostatnie, przycisnął wieczko dłonią.

— To do wyrzucenia. Próby dźwięku.

— Tato, od kiedy masz dźwięk na ósemce?

Przez lata powtarzał jej, że niemy projektor jest najlepszym wynalazkiem na świecie. Można było przez cały seans opowiadać ludziom, co widzą, i nikt z ekranu nie mógł zaprotestować.

Leon cofnął rękę. Na wewnętrznej stronie wieczka ołówkiem zapisano numer miejsca. Siódmy rząd, dziewiątka.

— Miałem jej to dać po premierze — powiedział. — Potem za każdym razem myślałem, że przyjdzie sama.

W sali, pod fotelem obok dziewiątki, powoli rosła kałuża."""),
        ('Podpis','Pokaż dowód i pozwól Róży wybrać, co z nim zrobi.','Ojciec podpisał za Różę. Ada zabezpiecza oryginał. Róża zabiera taśmę i paragon.',"""Najpierw widać było okno. W oknie, z głową obwieszoną spinkami, Róża śmiała się do kogoś na dole. Kamera zjechała po rynnie, minęła szyld i zatrzymała się na stoliku, przy którym wypłacano odszkodowania.

Ada nigdy nie widziała ojca tak młodego. Miał na sobie białą koszulę, której mankiety spinały dwie różne spinki. Jedną z nich wciąż trzymał w domu w szklance z drobnymi.

Na ekranie urzędnik odwrócił kwit. Leon podpisał, schował kopertę do kieszeni i dopiero wtedy zauważył kamerę.

— Na dach — odezwał się za plecami Ady. — Przeciekało nad całą widownią. Do jesieni miałem oddać.

Róża poprosiła, żeby puścić jeszcze raz.

Za drugim razem nie patrzyła na stolik. Odwróciła się w fotelu i obserwowała kabinę. Kiedy światło zgasło, Ada przewinęła taśmę, wsunęła ją do pudełka i zeszła na dół.

— Mogę zrobić dla pani kopię.

— Oryginał wezmę. A kopię niech pani zostawi ojcu.

Na odwrocie paragonu Róża zapisała datę i godzinę odbioru. Podała Adzie długopis.

— Tu pani podpisze. Swoim nazwiskiem.""")
    ]):
        c.update(name=name,plan=plan,memo=memo,body=body)
    return b

