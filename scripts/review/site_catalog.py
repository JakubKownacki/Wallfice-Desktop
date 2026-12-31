"""Generate static searchable HTML from the shipping dispatcher."""

import sys
from html import escape
from pathlib import Path

from wallfice.ui.launchpad import ALL, tool_matches
from wallfice.ui.tool_catalog import groups_for, metadata, requirements
from wallfice.ui.design.guides import GUIDES


# Pracownia uses its own dispatcher in the desktop release.
# Keep the website and GitHub catalogue in the same order as the gallery.
WORKSHOP = (
    ('Studio marki', 'Logo, które wraca w każdym projekcie', 'logo identyfikacja firmy svg png wizytówka'),
    ('Studio reklamy', 'Jedna grafika, siedem rozmiarów', 'facebook instagram youtube baner ulotka post'),
    ('Kalkulator wyceny', 'Ile będzie kosztować zlecenie?', 'cena usługi stawka cennik vat kosztorys'),
    ('Centrum firmy', 'Od wyceny do rozliczenia', 'klienci CRM koszt zaliczka terminy'),
    ('Aplikacje WWW', 'Zbuduj własny rejestr', 'magazyn aplikacja rezerwacje wydatki zamówienia'),
    ('Studio produktu', 'Zobacz logo na swoim produkcie', 'nadruk mockup kubek koszulka pudełko'),
    ('Studio druku', 'Wykorzystaj cały arkusz', 'naklejki etykiety wizytówki QR katalog opakowanie'),
    ('Montaż reklamy', 'Z kilku ujęć do krótkiego filmu', 'rolka tiktok spot wideo montowanie'),
    ('Lektor polski', 'Przed nagraniem sprawdź wymowę', 'synteza głos tts czytanie wav srt'),
    ('Naprawa strony', 'Sprawdź stronę przed publikacją', 'audyt seo HTML telefon mobilna'),
)


def workshop_id(index):
    return f"pracownia-{index}" if index else "pracownia"


def markup():
    pieces = ['<section class="group"><h3>Pracownia · Dla firmy</h3><ul>']
    for i, (name, heading, aliases) in enumerate(WORKSHOP):
        pieces.append(
            f'<li data-key="studio{i}" data-alias="{escape(aliases)}"><b>{escape(name)}</b>'
            f'<span><a href="#{workshop_id(i)}">{escape(heading)}</a></span><small>Na komputerze</small></li>'
        )
    pieces.append("</ul></section>")
    for category, keys in groups_for(ALL):
        pieces.append(f'<section class="group"><h3>{escape(category)}</h3><ul>')
        for key in keys:
            name, _, desc = metadata(key)
            aliases = " ".join(
                k
                for k in ("skan", "porównaj ceny", "zmniejsz film", "zapisz kopię")
                if tool_matches(key, k)
            )
            info = f"<span>{escape(GUIDES[key])}</span>"
            pieces.append(
                f'<li data-key="{escape(key)}" data-alias="{aliases}"><b>{escape(name)}</b>{info}<small>{escape(requirements(key))}</small></li>'
            )
        pieces.append("</ul></section>")
    return "\n".join(pieces)


def github_list():
    lines = [f"# Wallfice 1.3.2 · {len(ALL)} narzędzi i {len(WORKSHOP)} nowości w Pracowni", "",
             "[Wyszukaj narzędzie](https://jakubkownacki.github.io/Wallfice-Desktop/#katalog) · [Pobierz program](../README.md) · [Instrukcja](Instrukcja.md)", "",
             "Wciśnij **Ctrl+K** i wpisz polecenie z ostatniej kolumny albo **AI: narzędzia**. [Przykłady z argumentami](Instrukcja.md#jedno-polecenie). Niektóre operacje wymagają plików lub potwierdzenia. Kliknij gwiazdkę, aby dodać ulubione. Prawy przycisk przypisuje skrót na pulpicie. [Skróty](Instrukcja.md#skróty-pliki-i-terminy)"]
    lines += ["", "## Pracownia · Dla firmy", "",
              "Na pulpicie wybierz **Dla firmy** lub naciśnij **Ctrl+K** i wpisz nazwę narzędzia. Kliknij nazwę poniżej, aby zobaczyć jego ekran.", "",
              "| Narzędzie | Co możesz zrobić |", "| --- | --- |"]
    for i, (name, heading, _) in enumerate(WORKSHOP):
        url = f"https://jakubkownacki.github.io/Wallfice-Desktop/#{workshop_id(i)}"
        lines.append(f"| [{name}]({url}) | {heading} |")
    for category, keys in groups_for(ALL):
        lines += ["", f"## {category}", "", "| Narzędzie | Co możesz zrobić | Wymagania | Polecenie |", "| --- | --- | --- | --- |"]
        for key in keys:
            cells = (metadata(key)[0], GUIDES[key], requirements(key), f"`AI: {ALL[key]}`")
            lines.append("| " + " | ".join(x.replace("|","&#124;") for x in cells) + " |")
    return "\n".join(lines)+"\n"


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[2] / "docs/index.html"
    text = path.read_text("utf8")
    top, tail = text.split("<!--catalog:start-->")
    _, bottom = tail.split("<!--catalog:end-->")
    actual = top + "<!--catalog:start-->\n" + markup() + "\n<!--catalog:end-->" + bottom
    if "--check" in sys.argv:
        if actual != text:
            raise SystemExit("Odśwież katalog strony")
    else:
        path.write_text(actual, "utf8")
    listing = path.with_name("Funkcje.md")
    if "--check" in sys.argv:
        if listing.read_text("utf8") != github_list():
            raise SystemExit("Odśwież katalog GitHub")
    else:
        listing.write_text(github_list(), "utf8")
    print(len(ALL), "tools and", len(WORKSHOP), "workshop modules")
