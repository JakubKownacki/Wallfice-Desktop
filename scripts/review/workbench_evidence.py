"""Generate the working ledger without reclassifying the historical audit."""

import csv
import sys
import tempfile
from collections import Counter
from pathlib import Path

import matrix as m

from wallfice.ui.tool_catalog import requirements

DEST = Path("docs/rc3")
EXTRA = {
    "project_update": (
        "update_missing_reference",
        "Brak instalatora referencyjnego zatrzymuje automatyczną aktualizację.",
        "Nie wykonano aktualizacji do nowszej podpisanej wersji.",
    ),
    "service": (
        "service",
        "DOCX umowy usługowej z kontrolą wszystkich wartości po otwarciu",
        "Ocena prawna poza zakresem.",
    ),
    "project_help": (
        "team_and_help",
        "Odnalezienie dowodów LT-4 i brak wyników w innym projekcie",
        "Pozostaje próba pełnego okna pomocy.",
    ),
    "project_team": (
        "team_and_help",
        "Board zapisuje zmianę właściciela, stanu i historii.",
        "Lokalny katalog, bez testu równoczesnej pracy w sieci.",
    ),
    "trace": (
        "trace",
        "Odczyt wyróżnionej wersji i utworzenie osobnej kopii DOCX.",
        "Pozostają inne formaty i dysk sieciowy.",
    ),
    "devices": (
        "warranty",
        "Utworzenie i przesunięcie terminu gwarancji.",
        "Pozostaje pełny formularz i harmonogram Windows.",
    ),
    "offline_kit": (
        "offline_parts",
        "Kontrola braku, uszkodzenia i złożenia części. Pełne wagi sprawdzono oddzielnie.",
        "Brak pełnej instalacji na Windows bez sieci.",
    ),
    "appearance": (
        "project_search_keyboard_and_themes",
        "Cztery tryby motywu oraz kontrola pulpitu.",
        "Kontrola kolorów wszystkich dialogów otwarta.",
    ),
}
MANUAL = {
    "translate": ("EN → PL dwóch zdań, bez błędów w obu tłumaczeniach.", "compare.log"),
    "project_result": (
        "Ponownie otwarty raport dla trzech PDF. C-17 bez okresu blokuje ranking.",
        "compare.log",
    ),
    "record": (
        "Rozpoznano nagranie wzorcowe. Brak wejścia z rzeczywistego mikrofonu.",
        "film-retest.log",
    ),
    "local_ai": (
        "Proces Qwen, model zweryfikowany. Ograniczenia analizy wielu PDF w raporcie.",
        "three-last.json",
    ),
}
CHANGES = {
    "project_estimate": "Przy braku pasujących źródeł otwiera pusty kosztorys.",
    "offline_kit": "Lokalne kompletne zależności, kontrola sum i modelu, czyszczenie nieukończonej kopii.",
    "project_compare": "Sprawdzenie krótkich ofert ze stawką za pakiet. Wartości wymagają cytatu.",
    "local_ai": "Odczyt modelu dołączonego do instalacji przy braku ustawionej ścieżki.",
    "project_library": "Osobne filtry plików i szkiców, przypinanie i zmiany na dysku.",
    "docx": "Spójne ikony, skrót hiperłącza, historia plików.",
    "tools": "Kategorie, ostatnie, ulubione, aliasy i warunki uruchomienia.",
    "appearance": "Wspólne palety, możliwość wyłączenia tła i ruchu.",
    "sheet": "Wspólny motyw, ikony i zapis w bibliotece.",
}


def run(baseline, after):
    DEST.mkdir(exist_ok=True)
    with Path("docs/audit/macierz.csv").open(encoding="utf-8-sig") as source:
        old = {x["Klucz"]: x["Status"] for x in csv.DictReader(source)}
    before = m.tests(baseline)
    data = m.tests(after)
    if not set(before) <= set(data) or not all(v == "OK" for v in data.values()):
        raise ValueError("Niepełny lub nieudany przebieg.")
    with tempfile.TemporaryDirectory() as t:
        m.OUT = Path(t)
        m.matrix(data)
        with (m.OUT / "macierz.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
    m.OUT = DEST
    m.write(
        "testy.csv",
        [["Test", "1.2.1", "3.0.0"]]
        + [[k, before.get(k, "nowy"), data[k]] for k in sorted(data)],
    )
    catalog = [
        "# Katalog narzędzi 3.0.0",
        "",
        "Zestawienie pochodzi z rejestru programu. Wyszukaj nazwę przez Ctrl+K.",
    ]
    ledger = [
        [
            "Identyfikator",
            "Nazwa",
            "Kategoria",
            "Kod",
            "Uruchomienie",
            "Warunki",
            "Przed zmianą (audyt 1.2.1)",
            "Zmiany w 3.0.0",
            "Po zmianie (zakres dowodu)",
            "Test funkcji",
            "Test interfejsu",
            "Offline",
            "Błąd lub ograniczenie",
            "Dowód",
        ]
    ]
    current = ""
    for row in rows:
        k = row["Klucz"]
        name = row["Nazwa"]
        cat = row["Kategoria"]
        if cat != current:
            catalog.extend(["", "## " + cat, ""])
            current = cat
        catalog.append("- **" + name + "** · " + requirements(k))
        result = row["Oczekiwany wynik"]
        status = (
            "Sprawdzony opisany zakres"
            if row["Status"] in (m.OK, m.FIX)
            else "Częściowy"
            if row["Status"] == m.PART
            else "Brak testu wyniku"
        )
        note = row["Problemy i granice"]
        proof = row["Dowody"]
        if k in EXTRA:
            test, result, note = EXTRA[k]
            proof = next(
                key for key in data if key.endswith("test_workbench3.test_" + test)
            )
            status = "Częściowy"
        if k in MANUAL:
            result, proof = MANUAL[k]
            note = "Zakres próby wskazano w raporcie, brak pełnego testu docelowego."
            status = "Częściowy"
        if status == "Brak testu wyniku":
            result = "Nie wykonano próby do wyniku."
        if k in {"merge", "pdf", "zip", "unzip", "jpg", "png", "webp"}:
            proof += " | " + next(
                name
                for name in data
                if name.endswith("test_workbench3.test_real_file_jobs")
            )
            if k == "merge":
                result = "Połączenie dwóch plików TXT i potwierdzenie kolejności polskich akapitów w ponownie otwartym DOCX."
                note = "Tekst bez oryginalnego układu."
                status = "Sprawdzony opisany zakres"
            elif k == "pdf":
                result = "Dwa PDF, miniatury, zmiana kolejności w panelu, zapis i odczyt treści obu stron. Oryginały bez zmian."
            elif k in {"jpg", "png", "webp"}:
                result += (
                    " Odczyt formatu i wymiarów wyjścia po konwersji z panelu plików."
                )
        if k == "project_library":
            proof += " | " + next(
                name
                for name in data
                if name.endswith("test_workbench3.test_library_sizes_and_sorting")
            )
        if k == "project_question":
            note = "Próba trzech PDF dotyczy porównania ofert. Nie pokrywa dowolnych pytań o projekt."
        if k == "project_compare":
            note = "Tryb regułowy i kontrola danych. Analiza LLM osobno w raporcie."
        offline = (
            "Gmail wymaga sieci. Lokalne dane dostępne oddzielnie."
            if k
            in ("mail", "project_mail", "project_connect_mail", "project_connections")
            else "Wymaga sieci lokalnej."
            if k == "phone"
            else "Bez odrębnej próby na odłączonym Windows."
        )
        ledger.append(
            [
                k,
                name,
                cat,
                row["Kod"],
                "Katalog → " + name,
                requirements(k),
                old.get(k, "Nowa"),
                CHANGES.get(k, "Wspólny katalog i motywy."),
                status,
                result,
                "Przekazanie klucza OK. W panelu plików uruchomiono rzeczywistą operację i otwarto wynik."
                if k in {"merge", "pdf", "zip", "unzip", "jpg", "png", "webp"}
                else "Przekazanie klucza OK. Dalsza obsługa tylko w zakresie dowodu.",
                offline,
                note,
                proof,
            ]
        )
    assert len(rows) == len(m.ALL) == len(old) == 119
    m.write("macierz.csv", ledger)
    (DEST / "KATALOG.md").write_text("\n".join(catalog) + "\n", "utf8")
    print(Counter(r[8] for r in ledger[1:]))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
