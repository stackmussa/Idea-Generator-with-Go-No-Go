"""Bounded, deterministic document identity and citation verification."""

import re
from difflib import SequenceMatcher
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from shared.evidence import EvidenceItem, IdeaCard


def source_identity(card: IdeaCard) -> str:
    url = urlsplit(str(card.url))
    query = urlencode(
        sorted(
            (key, value)
            for key, value in parse_qsl(url.query)
            if not key.lower().startswith("utm_") and key.lower() not in {"ref", "source"}
        )
    )
    return urlunsplit((url.scheme.lower(), url.netloc.lower(), url.path.rstrip("/"), query, ""))


def independent_cards(cards: list[IdeaCard]) -> list[IdeaCard]:
    kept: list[IdeaCard] = []
    texts: list[list[str]] = []
    urls: set[str] = set()
    for card in sorted(cards, key=lambda c: c.id):
        # Compare word sequences, not character sequences. Canonical documents
        # can be 20,000 characters long and this validator runs at each service
        # boundary; character matching can exhaust the HTTP request deadline.
        text = re.findall(r"\w+", card.text.casefold())
        url = source_identity(card)
        if url in urls or any(
            SequenceMatcher(None, text, old, autojunk=False).ratio() >= 0.90 for old in texts
        ):
            continue
        kept.append(card)
        texts.append(text)
        urls.add(url)
    return kept


def select_evidence(
    items: list[EvidenceItem], cards: list[IdeaCard], limit: int = 3,
    *, prefer_diversity: bool = True,
) -> list[EvidenceItem]:
    """Whole quotations from independent documents in retrieved order.

    Discovery can prefer platform diversity. Scoring preserves retrieval rank so
    a weak match from a new platform does not displace direct evidence.
    """
    independent = {card.id for card in independent_cards(cards)}
    candidates = [item for item in items if item.card_id in independent and not item.synthetic]
    selected: list[EvidenceItem] = []
    seen_cards: set[str] = set()
    seen_sources: set[str] = set()
    passes = (True, False) if prefer_diversity else (False,)
    for prefer_new_source in passes:
        for item in candidates:
            if item.card_id in seen_cards or (prefer_new_source and item.source in seen_sources):
                continue
            selected.append(item)
            seen_cards.add(item.card_id)
            seen_sources.add(item.source)
            if len(selected) == limit:
                return selected
    return selected
