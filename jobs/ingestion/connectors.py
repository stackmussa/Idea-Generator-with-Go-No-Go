"""Three official API adapters. No upstream HTTP client exists in this module."""

import hashlib
import asyncio
import json
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode

import httpx
from pydantic import HttpUrl

from shared.evidence import IdeaCard
from shared.tool_contracts import FetchResponse


class Tools:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client
        self.fetched_at = datetime.now(UTC)

    async def get(self, url: str) -> Any:
        for attempt in range(6):
            response = await self.client.post("/fetch", json={"url": url})
            if response.status_code not in {429, 503, 504}:
                break
            if attempt < 5:
                await asyncio.sleep(15)
        response.raise_for_status()
        fetched = FetchResponse.model_validate(response.json())
        if fetched.mock:
            raise ValueError("Live ingestion refuses mock tool responses")
        self.fetched_at = fetched.fetched_at
        return json.loads(fetched.text)


def card(
    source: str,
    key: str,
    title: str,
    text: str,
    url: str,
    timestamp: int,
    tags: list[str],
    attribution: str,
    fetched_at: datetime,
) -> IdeaCard:
    title = title.strip()[:500]
    text = (title + "\n" + text.strip() + "\nAttribution: " + attribution)[:20000]
    return IdeaCard(
        id=source + "_" + hashlib.sha256(key.encode()).hexdigest()[:24],
        name=title,
        summary=text[:500],
        problem="Not independently verified; see source text.",
        customer="Not independently verified",
        niche_tags=list(dict.fromkeys(tags))[:20],
        source=source,
        url=HttpUrl(url),
        published_at=datetime.fromtimestamp(timestamp, UTC).date(),
        fetched_at=fetched_at,
        text=text,
    )


class Connector:
    def __init__(self, tools: Tools) -> None:
        self.tools = tools

    async def hackernews(self, limit: int) -> list[IdeaCard]:
        ids = await self.tools.get("https://hacker-news.firebaseio.com/v0/showstories.json")
        if not isinstance(ids, list):
            raise ValueError("Invalid HN item list")
        result = []
        for key in ids[:limit]:
            row = await self.tools.get(
                f"https://hacker-news.firebaseio.com/v0/item/{int(key)}.json"
            )
            if not row or row.get("deleted") or row.get("dead") or row.get("type") != "story":
                continue
            result.append(
                card(
                    "hackernews",
                    str(key),
                    row["title"],
                    row.get("text", ""),
                    f"https://news.ycombinator.com/item?id={key}",
                    int(row["time"]),
                    [],
                    f"Hacker News item {key}; public submission. External links are not fetched.",
                    self.tools.fetched_at,
                )
            )
        return result

    async def github(self, limit: int) -> list[IdeaCard]:
        result = []
        # Limit 1000 is GitHub search's result cap. No tokens/private data used.
        for page in range(1, (min(limit, 1000) + 4) // 5 + 1):
            query = urlencode(
                {
                    "q": "stars:>100 archived:false fork:false",
                    "sort": "stars",
                    "per_page": 5,
                    "page": page,
                }
            )
            data = await self.tools.get("https://api.github.com/search/repositories?" + query)
            if data.get("incomplete_results"):
                raise ValueError("GitHub returned incomplete results; retry a smaller query")
            for row in data["items"]:
                if row.get("private"):
                    continue
                license_name = (row.get("license") or {}).get("spdx_id", "unspecified")
                result.append(
                    card(
                        "github",
                        str(row["id"]),
                        row["full_name"],
                        row.get("description") or row["full_name"],
                        row["html_url"],
                        int(
                            datetime.fromisoformat(
                                row["created_at"].replace("Z", "+00:00")
                            ).timestamp()
                        ),
                        row.get("topics", []),
                        f"GitHub {row['full_name']}; license {license_name}. "
                        "Metadata only; repository code is not collected.",
                        self.tools.fetched_at,
                    )
                )
            if not data["items"] or len(result) >= limit:
                break
        return result[:limit]

    async def stackexchange(self, limit: int) -> list[IdeaCard]:
        result = []
        for page in range(1, min(25, (limit + 49) // 50) + 1):
            query = urlencode(
                {
                    "site": "stackoverflow",
                    "sort": "votes",
                    "order": "desc",
                    "pagesize": 50,
                    "page": page,
                }
            )
            data = await self.tools.get("https://api.stackexchange.com/2.3/questions?" + query)
            if data.get("error_id"):
                raise ValueError("Stack Exchange refused the request")
            for row in data["items"]:
                owner = row.get("owner", {})
                credit = (
                    f"Stack Overflow / Stack Exchange; {owner.get('display_name', 'deleted user')}"
                )
                credit += f" {owner.get('link', '')}; {row.get('content_license', 'CC BY-SA')}"
                result.append(
                    card(
                        "stackexchange",
                        str(row["question_id"]),
                        row["title"],
                        "Public question title and tags: " + ", ".join(row.get("tags", [])),
                        row["link"],
                        int(row["creation_date"]),
                        row.get("tags", []),
                        credit,
                        self.tools.fetched_at,
                    )
                )
            if (
                not data.get("has_more")
                or len(result) >= limit
                or data.get("quota_remaining", 1) == 0
            ):
                break
        return result[:limit]
