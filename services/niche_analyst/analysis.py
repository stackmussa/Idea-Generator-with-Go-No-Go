"""Deterministic, explainable grouping and conservative sampled-data analysis."""

import hashlib
import json
import re
from collections import Counter
from datetime import UTC, date, datetime
from typing import Literal

from shared.text import chunks
from shared.evidence import EvidenceItem, IdeaCard
from shared.niches import (
    RULES_VERSION,
    GapCandidate,
    MonthCount,
    NicheAnalysis,
    NicheGroup,
    NicheID,
    NicheRequest,
    NicheTrend,
)

# Versioned multi-label taxonomy, not fabricated probabilistic confidence.
TAXONOMY: dict[NicheID, tuple[str, tuple[str, ...]]] = {
    "education": (
        "Education and learning",
        ("education", "student", "learning", "curriculum", "tutorial", "study", "teaching"),
    ),
    "developer_tools": (
        "Developer tools",
        (
            "developer",
            "programming",
            "debug",
            "code editor",
            "compiler",
            "sdk",
            "api",
            "software",
            "python",
            "javascript",
            "typescript",
            "java",
            "c#",
            "c++",
            "git",
            "css",
            "html",
            "framework",
            "library",
            "libraries",
            "kubernetes",
            "rust",
            "golang",
            "node.js",
            "php",
            "ruby",
            "linux",
        ),
    ),
    "automation": (
        "Workflow automation",
        ("automation", "automate", "workflow", "scheduled", "pipeline", "deployment"),
    ),
    "privacy_security": (
        "Privacy and security",
        ("privacy", "security", "encryption", "password", "authentication", "vulnerability"),
    ),
    "data_analytics": (
        "Data and analytics",
        ("analytics", "database", "visualization", "data analysis", "sql", "dashboard"),
    ),
    "productivity": (
        "Personal and team productivity",
        ("productivity", "calendar", "notes", "tasks", "planning", "collaboration"),
    ),
    "accessibility": (
        "Accessibility and inclusion",
        ("accessibility", "accessible", "screen reader", "keyboard navigation", "disability"),
    ),
    "commerce": (
        "Commerce and operations",
        ("ecommerce", "inventory", "payment", "billing", "invoice", "shopping", "retail"),
    ),
    "unclassified": ("Unclassified", ()),
}
TERM_PATTERNS = {
    key: [(term, re.compile(r"(?<!\w)" + re.escape(term) + r"s?(?!\w)")) for term in terms]
    for key, (_, terms) in TAXONOMY.items()
    if terms
}
NEEDS = {
    "performance": r"\b(too slow|slow performance|performance problem|latency problem)\b",
    "cost": r"\b(too expensive|cannot afford|high cost|costly)\b",
    "offline access": r"\b(no offline|lack(?:s|ing)? offline|missing offline|offline support missing)\b",
    "integration": r"\b(no integration|missing integration|lack(?:s|ing)? integration)\b",
    "accessibility": r"\b(not accessible|inaccessible|accessibility problem|no keyboard support)\b",
    "privacy": r"\b(privacy concern|privacy problem|leaks? personal|unnecessary tracking)\b",
}


def classify(card: IdeaCard) -> list[NicheID]:
    text = " ".join(
        [card.name, card.summary, *card.niche_tags, card.text.split("\nAttribution:")[0]]
    ).casefold()
    scores = [
        (
            sum(term in text and pattern.search(text) is not None for term, pattern in terms),
            key,
        )
        for key, terms in TERM_PATTERNS.items()
    ]
    ordered = sorted(
        ((score, key) for score, key in scores if score), key=lambda pair: (-pair[0], pair[1])
    )
    return [key for _, key in ordered[:3]] or ["unclassified"]


def month_start(value: date, delta: int = 0) -> date:
    index = value.year * 12 + value.month - 1 + delta
    return date(index // 12, index % 12 + 1, 1)


def evidence(card: IdeaCard, number: int = 0) -> EvidenceItem:
    return EvidenceItem(
        evidence_id=f"{card.id}#c{number}",
        card_id=card.id,
        quote=chunks(card.text)[number],
        source=card.source,
        url=card.url,
        retrieved_at=datetime.now(UTC),
        synthetic=card.synthetic,
    )


def trend(cards: list[IdeaCard], as_of: date, months: int) -> NicheTrend:
    # Only complete calendar months are compared. Counts are publications in the
    # sampled corpus, not launches or independently measured market demand.
    starts = [month_start(as_of, shift) for shift in range(-months, 0)]
    series = []
    for start in starts:
        members = [c for c in cards if month_start(c.published_at) == start]
        series.append(
            MonthCount(
                month=start.strftime("%Y-%m"),
                count=len(members),
                sources=dict(Counter(c.source for c in members)),
            )
        )
    values = [point.count for point in series]
    middle = (len(values) - 1) / 2
    mean = sum(values) / len(values)
    slope = sum((i - middle) * (n - mean) for i, n in enumerate(values)) / sum(
        (i - middle) ** 2 for i in range(len(values))
    )
    previous, recent = sum(values[-6:-3]), sum(values[-3:])
    growth = (recent - previous) / previous if previous else None
    occupied = sum(n > 0 for n in values[-6:])
    label: Literal["rising", "flat", "saturated", "insufficient_data"] = "insufficient_data"
    reason = "Need >=3 records in each three-month window and >=3 occupied months; zero means unobserved, not absent."
    if previous >= 3 and recent >= 3 and occupied >= 3:
        if growth is not None and growth >= 0.25:
            label, reason = (
                "rising",
                "Sampled publications grew at least 25% across equal three-month windows.",
            )
        elif recent >= 30 and growth is not None and growth <= 0.10:
            label, reason = (
                "saturated",
                "High sampled publication density (>=30) with <=10% growth; a supply-density proxy only.",
            )
        else:
            label, reason = (
                "flat",
                "No rising/high-density signal under the versioned thresholds; includes decline.",
            )
    contributing = sorted(
        (c for c in cards if starts[-6] <= c.published_at < month_start(as_of)),
        key=lambda c: (c.published_at, c.id),
        reverse=True,
    )[:5]
    return NicheTrend(
        label=label,
        monthly=series,
        slope=round(slope, 6),
        recent_count=recent,
        previous_count=previous,
        growth=growth,
        reason=reason,
        evidence=[evidence(c) for c in contributing],
    )


def gaps(cards: list[IdeaCard], niche: NicheID) -> list[GapCandidate]:
    found: dict[str, dict[str, EvidenceItem]] = {}
    for card in sorted(cards, key=lambda c: c.id):
        for number, quote in enumerate(chunks(card.text)):
            # Attribution is not problem evidence. A need cue must occur in the
            # source's text itself; low supply alone never creates a gap.
            text = quote.split("Attribution:")[0].casefold()
            for need, pattern in NEEDS.items():
                if re.search(pattern, text) and not re.search(
                    r"\bnot (too slow|too expensive|inaccessible)\b", text
                ):
                    found.setdefault(need, {}).setdefault(card.id, evidence(card, number))
    result = []
    for need, citations in sorted(found.items()):
        key = hashlib.sha256(f"{niche}:{need}".encode()).hexdigest()[:16]
        result.append(
            GapCandidate(
                id=f"gap_{key}",
                need=need,
                opportunity=f"Investigate reported {need} needs in {TAXONOMY[niche][0]}; verify the linked claims before proposing a solution.",
                status="recurring_observation" if len(citations) >= 2 else "single_observation",
                evidence=list(citations.values())[:5],
            )
        )
    return result


def analyze(cards: list[IdeaCard], request: NicheRequest, revision: str) -> NicheAnalysis:
    as_of = request.as_of or datetime.now(UTC).date()
    live = [
        c
        for c in cards
        if not c.synthetic
        and c.published_at <= as_of
        and (not request.source or c.source == request.source)
    ]
    groups: dict[NicheID, list[IdeaCard]] = {}
    classified_count = 0
    for card in live:
        niches = classify(card)
        if niches != ["unclassified"]:
            classified_count += 1
        for niche in niches:
            groups.setdefault(niche, []).append(card)
    result = [
        NicheGroup(
            id=niche,
            name=TAXONOMY[niche][0],
            count=len(members),
            card_ids=sorted(c.id for c in members),
            trend=trend(members, as_of, request.months),
            gaps=gaps(members, niche),
        )
        for niche, members in sorted(groups.items())
        if not request.niche or niche == request.niche
    ]
    identity = json.dumps(
        {
            "version": RULES_VERSION,
            "revision": revision,
            "as_of": as_of.isoformat(),
            "months": request.months,
            "source": request.source,
            "niche": request.niche,
        },
        sort_keys=True,
    )
    return NicheAnalysis(
        analysis_id="analysis_" + hashlib.sha256(identity.encode()).hexdigest(),
        corpus_revision=revision,
        as_of=as_of,
        months=request.months,
        total_cards=len(live),
        classified_cards=classified_count,
        excluded_synthetic=sum(c.synthetic for c in cards),
        excluded_future=sum(not c.synthetic and c.published_at > as_of for c in cards),
        sources=dict(Counter(c.source for c in live)),
        niches=result,
        limitations=[
            "Multi-label rule taxonomy; counts overlap across niches and are not confidence probabilities.",
            "One-time, source-biased sample. Publication dates mix repository creation, question dates and HN submissions, not verified launches.",
            "Current incomplete month is excluded. Zero observations do not prove zero activity; trends are corpus proxies, not market forecasts.",
            "Saturated is a density/plateau proxy, not proof of market saturation. Gaps are quoted need candidates, not validated opportunities or generated ideas.",
        ],
    )
