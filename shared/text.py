"""Exact source chunking shared by indexing and downstream citation producers."""

import re
import hashlib
from shared.evidence import IdeaCard


def card_content_hash(card: IdeaCard) -> str:
    return hashlib.sha256(card.model_dump_json(exclude={"fetched_at"}).encode()).hexdigest()


def chunks(text: str, size: int = 180, overlap: int = 30) -> list[str]:
    if not 0 <= overlap < size:
        raise ValueError("Chunk overlap must be smaller than size")
    offsets = list(re.finditer(r"\S+", text))
    return [
        text[offsets[i].start() : offsets[min(i + size, len(offsets)) - 1].end()]
        for i in range(0, len(offsets), size - overlap)
    ]
