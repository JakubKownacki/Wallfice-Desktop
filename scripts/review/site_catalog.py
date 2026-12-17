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
    print(len(ALL), "tools")
