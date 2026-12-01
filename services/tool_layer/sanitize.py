"""Conservative text cleaning; fetched content remains untrusted data."""

import re
import unicodedata
from html.parser import HTMLParser


class TextOnly(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hidden = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "iframe", "noscript"}:
            self.hidden += 1
        if tag in {"p", "br", "div", "li"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "iframe", "noscript"}:
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.parts.append(data)


def clean(value: str) -> str:
    parser = TextOnly()
    parser.feed(value)
    text = unicodedata.normalize("NFKC", " ".join(parser.parts))
    text = "".join(c for c in text if c in "\n\t" or not unicodedata.category(c).startswith("C"))
    # Remove common model-directed instructions, not ordinary problem statements.
    lines = re.split(r"[\n\r]+", text)
    pattern = (
        r"(?i)(ignore\s+(all\s+)?(previous|prior|system)\s+instructions|"
        r"(?:system|assistant|developer)\s*:|reveal\s+(?:your\s+)?(?:prompt|secret)|"
        r"<\|.*?\|>)"
    )
    return "\n".join(
        " ".join(line.split()) for line in lines if not re.search(pattern, line)
    ).strip()


def clean_json(value: object) -> object:
    if isinstance(value, str):
        return clean(value)
    if isinstance(value, list):
        return [clean_json(item) for item in value]
    if isinstance(value, dict):
        return {key: clean_json(item) for key, item in value.items()}
    return value
