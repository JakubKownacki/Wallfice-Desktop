"""Generate static searchable HTML from the shipping dispatcher."""

import sys
from html import escape
from pathlib import Path

from wallfice.ui.launchpad import ALL, tool_matches
from wallfice.ui.tool_catalog import groups_for, metadata, requirements
from wallfice.ui.design.guides import GUIDES


def markup():
    pieces = []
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
    lines = [f"# Wallfice 1.0 · 3.0.0.11 · {len(ALL)} narzędzi", "",
             "[Wyszukaj narzędzie](https://jakubkownacki.github.io/Wallfice-Desktop/#katalog) · [Pobierz program](https://jakubkownacki.github.io/Wallfice-Desktop/#pobierz) · [Instrukcja](Instrukcja.md)", "",
             "W polu na pulpicie wpisz polecenie z ostatniej kolumny albo **AI: narzędzia**. [Przykłady z argumentami](Instrukcja.md#jedno-polecenie). Niektóre operacje wymagają plików lub potwierdzenia. Kliknij gwiazdkę, aby dodać ulubione. Prawy przycisk przypisuje skrót na pulpicie. [Skróty](Instrukcja.md#skróty-pliki-i-terminy)"]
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
    print(len(ALL), "tools")
