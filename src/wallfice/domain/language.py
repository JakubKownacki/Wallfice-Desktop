"""Conservative interpretation of authored Polish business correspondence."""

import re
import unicodedata


def fold(value):
    return "".join(
        c
        for c in unicodedata.normalize("NFKD", value.casefold().replace("ł", "l"))
        if not unicodedata.combining(c)
    )


def authored(text):
    lines = []
    for line in text.splitlines():
        if re.match(
            r"^(?:>|W dniu .+|On .+ wrote:|Od:\s|From:\s|--\s*$|_{4,}|-{3,}\s*(?:Original|Wiadomość))",
            line.strip(),
            re.I,
        ):
            break
        lines.append(line)
    return "\n".join(lines).strip()


PROPOSAL = re.compile(
    r"\?|\b(?:czy|jesli|jezeli|gdyby|mozemy|mozna|moze|propon\w*|propozycj\w*|prosimy|prosze|chcielibysmy|ewentualn\w*|niepotwierdzon\w*|do potwierdzenia)\b"
)
CONFIRMED = re.compile(
    r"\b(?:potwierdzam(?:y)?|potwierdzamy|potwierdzono|ustalono|uzgodniono|zatwierdzono|obowiazuje|akceptuj[eę]|zaakceptowano)\b"
)


def modality(line):
    normalized = fold(line)
    if PROPOSAL.search(normalized) or re.search(
        r"\bnie (?:potwierdz|akcept|zatwierdz|obowiaz)", normalized
    ):
        return "Propozycja"
    return "Potwierdzenie" if CONFIRMED.search(normalized) else "Zapis w źródle"
