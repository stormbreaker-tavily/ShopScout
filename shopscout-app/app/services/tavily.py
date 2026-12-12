"""Async Tavily wrapper with a disk cache keyed by request hash. Rehearsals don't spend credits."""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
from typing import Any

from tavily import AsyncTavilyClient

CACHE = pathlib.Path(__file__).resolve().parents[2] / "data" / "cache"
CACHE.mkdir(parents=True, exist_ok=True)
OFFICIAL_SUFFIXES = (".gov", ".wa.gov", "seattle.gov", "kingcounty.gov")


def is_official(url: str) -> bool:
    host = url.split("//")[-1].split("/")[0].lower()
    return host.endswith(".gov") or host.endswith(".gov.") or host in ("sba.gov",)


class Tavily:
    def __init__(self) -> None:
        self.client = AsyncTavilyClient(os.environ["TAVILY_API_KEY"])
        self.calls = 0

    async def _cached(self, kind: str, payload: dict, fn) -> dict:
        key = hashlib.sha256(json.dumps([kind, payload], sort_keys=True).encode()).hexdigest()[:24]
        path = CACHE / f"{kind}-{key}.json"
        if path.exists():
            return json.loads(path.read_text())
        self.calls += 1
        result = await fn()
        path.write_text(json.dumps(result))
        return result

    async def search(self, query: str, *, max_results: int = 8, include_domains: list[str] | None = None,
                     time_range: str | None = None, topic: str | None = None, depth: str = "advanced") -> list[dict]:
        """Returns a list of {url, title, content, published_date?}."""
        kw: dict[str, Any] = {"search_depth": depth, "max_results": max_results}
        if include_domains:
            kw["include_domains"] = include_domains
        if time_range:
            kw["time_range"] = time_range
        if topic:
            kw["topic"] = topic
        r = await self._cached("search", {"q": query, **kw}, lambda: self.client.search(query, **kw))
        return r.get("results", [])

    async def extract(self, urls: list[str], *, query: str | None = None, depth: str = "advanced") -> list[dict]:
        """Returns a list of {url, raw_content}. Failed URLs are skipped."""
        if not urls:
            return []
        kw: dict[str, Any] = {"extract_depth": depth}
        if query:
            kw["query"] = query
        r = await self._cached("extract", {"u": urls, **kw}, lambda: self.client.extract(urls, **kw))
        return r.get("results", [])

    async def map(self, url: str, *, instructions: str | None = None, limit: int = 30) -> list[str]:
        kw: dict[str, Any] = {"limit": limit}
        if instructions:
            kw["instructions"] = instructions
        r = await self._cached("map", {"u": url, **kw}, lambda: self.client.map(url, **kw))
        return r.get("results", [])
