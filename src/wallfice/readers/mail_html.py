from html.parser import HTMLParser


class MailText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.chunks = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script", "head", "blockquote"):
            self.hidden += 1
        if tag in ("p", "div", "tr", "li", "br", "h1", "h2"):
            self.chunks.append("\n")
        if tag in ("td", "th"):
            self.chunks.append(" ")

    def handle_endtag(self, tag):
        if tag in ("style", "script", "head", "blockquote"):
            self.hidden = max(0, self.hidden - 1)
        if tag in ("p", "div", "li", "tr"):
            self.chunks.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.chunks.append(data)


def readable_html(markup):
    reader = MailText()
    reader.feed(markup)
    reader.close()
    return "\n".join(
        " ".join(line.split())
        for line in "".join(reader.chunks).splitlines()
        if line.strip()
    )
