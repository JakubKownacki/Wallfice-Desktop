# Asystent i praca między modułami

> **Archiwum.** Ten materiał opisuje wcześniejsze prace. [Aktualne wydanie 3.0.0 RC2](../RELEASE.md) · [Instrukcja](../Instrukcja.md) · [Galeria](../Galeria.md)

Próby wykonano na fikcyjnych materiałach. Lokalny model to Qwen3-4B-Instruct-2507 GGUF, serwer llama.cpp b8075 na CPU. Podczas testu sterowania wykorzystano rzeczywiste wagi. W odrębnym teście kontrolowana odpowiedź modelu proponowała także niedozwolone czynności. Operator ma zamknięty zbiór działań. Wybór narzędzia przez model nie upoważnia do wysyłki ani otwarcia dowolnej ścieżki.

| Polecenie | Potwierdzony wynik | Ograniczenia |
| --- | --- | --- |
| Kosztorys remontu w Excelu | Przed naprawą zwracano summary. Po zmianie plan estimate. Dwie pozycje z dopuszczonej oferty dały 40 × 35 + 7 × 35 = 1645 PLN. Zachowano XLSX i odczytano komórkę F5. | Sam ogólny plik bez związku z tematem zakończył się odmową stworzenia kosztorysu. Brakujące ceny nie są uzupełniane przez model. |
| Dokumenty z folderu do raportu PDF | Test desk23 sprawdził wybór danych i raport projektu. Osobno sprawdzono generowanie PDF z treścią. | Brak kompletnej próby od wypowiedzi do raportu PDF o folderze. |
| Prezentacja z dokumentu | Model dobrał presentation. Test rc3 potwierdził obraz i notatki. Eksport tekstów napisów do prezentacji został odczytany przez LibreOffice. | Osobne próby. Nie mierzono jakości narracji modelu na wielu dokumentach. |
| Porównanie trzech ofert | Model wskazał compare. Ręczne reguły i testy danych porównań z arkuszem mają osobne asercje. | Dwie próby rzeczywistej analizy trzech PDF przeszły do trzeciej oferty, ale nie utworzyły kompletnego raportu w limitach 700 i 580 s. Druga próba ograniczała pulę CPU do dwóch wątków. Brak dowodu gotowego wyniku LLM. |
| Oferta DOCX, PDF i szkic poczty | Model wybrał bundle zamiast summary. Po jawnym podaniu odbiorcy, liczby 10 palet, ceny 45 PLN, transportu 100 PLN i marży 20 procent wykonano kalkulację 550 / 0,8 = 687,50 PLN netto. Odczytano DOCX, PDF i MIME ze szkicu z załącznikiem PDF. | Uzupełnienie danych w teście było programowe. Nie wysłano wiadomości. Użytkownik nadal musi potwierdzić kwoty i warunki. |
| Analiza umowy | Próby porównania klauzul, licencji, terminów, negacji oraz odwołań do cytatów. | Automatyczne wskazania wymagają porównania ze źródłem i oceny prawnika. Brak oceny zgodności ze wszystkimi przepisami lub poprawności porad LLM. |
| Faktura z obrazu do arkusza | test_candidate_flows sprawdził prawdziwy OCR PNG → projekt SQLite → kwota i termin → XLSX → odczyt sumy → PDF. | Scenariusz integracyjny w kodzie. Brak dowodu sterowania tym łańcuchem jednym poleceniem Qwen. |
| Montaż i napisy PL/EN | qa12/film.py i home.py przeszły przez interfejs. Powstały MP4, SRT, VTT oraz eksporty biurowe. Zweryfikowano strumienie i ponowny odczyt. | Model mowy i tłumaczenia są odrębne od Qwen. Słuchowy odbiór i precyzja tłumaczeń długich filmów niezweryfikowane. |
| Strona małej firmy | Lokalny generator utworzył HTML, CSS i JS z tekstu o kawiarni, projekt przeszedł zapis ZIP, wczytanie i 15 kontroli szerokości stron w Chromium. | Praca generatora lokalnego. Brak zdalnego formularza i publikacji. |
| Wiadomość do kalendarza | Qwen wybrał event. W próbach danych niezależnie zweryfikowano terminy, źródła, konflikty i przypomnienia. | Nie utworzono wydarzenia Qwen na podstawie rzeczywistej poczty Google. |

## Kontrola skutków działań

- scripts/review/model_check.py rozdziela decyzję modelu od narzędzia wykonawczego. Angażuje właściwy serwer i aplikację. Dane do wyceny są uzupełniane jawnie. Czasy zapisane w logu są narastające od początku sesji, przy równoległym obciążeniu maszyny.
- Test błędnej propozycji modelu obejmuje nieautoryzowaną wysyłkę, dodatkową akcję i usunięcie. Próby z odmową dostępu sprawdzają także już istniejące szkice. Testy odpowiedzi pocztowych sprawdzają podejrzane liczby i treść niezaufaną.
- Nie wykonano kompletnej oceny odporności na ukryte instrukcje w każdym formacie. Lokalny model nie stanowi mechanizmu nadawania uprawnień. Dopuszczone wejście użytkownika, zatwierdzenie i kontrola skutku pozostają oddzielnymi etapami.
