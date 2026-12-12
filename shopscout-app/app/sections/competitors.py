"""Competitor moves: find each competitor's menu, extract items, prices and promos."""
from __future__ import annotations

import asyncio
import re
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas import CompetitorSnapshot, Profile, SectionResult, Source
from app.services.claude import format_sources

AGGREGATORS = ("yelp.", "tripadvisor.", "doordash.", "ubereats.", "grubhub.", "opentable.", "facebook.",
               "instagram.", "google.", "zomato.", "seamless.", "postmates.", "restaurantji.", "menupages.",
               "allmenus.", "menuweb.", "sirved.", "wanderlog.", "thrillist.", "eater.", "seattletimes.",
               "theinfatuation.", "reddit.", "tiktok.", "youtube.", "wikipedia.")
OK_HOSTS = ("toasttab.", "square.site", "squareup.", "clover.", "popmenu.", "chownow.")

TASK = (
    "Extract a competitor snapshot for ONE restaurant from its menu pages and search results. "
    "name: the restaurant name. price_range: entrée price range like '$14–$24 entrées' (null if no prices). "
    "items: 5-8 signature dishes, with price when the source shows it, e.g. 'Chicken tikka masala $18'. "
    "promos: lunch specials, buffets, happy hour, deals, catering offers (empty if none stated). "
    "headline: under 90 characters, e.g. 'Annapurna Cafe: entrées $15–$22, lunch buffet'. "
    "detail: one sentence on what stands out (price position, specials). "
    "source_urls: the URLs (exactly as given) that support the prices/items. "
    "menu_readable: false if the sources show no actual dishes for this restaurant."
)


class _Snap(BaseModel):
    name: str
    headline: str
    detail: str = ""
    price_range: Optional[str] = None
    items: list[str] = Field(default_factory=list)
    promos: list[str] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)
    menu_readable: bool = True


def _slug(s: str) -> str:
    return "comp-" + re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def _host(url: str) -> str:
    return url.split("//")[-1].split("/")[0].lower()


def _is_aggregator(url: str) -> bool:
    h = _host(url)
    return any(a in h for a in AGGREGATORS)


async def _one(name: str, profile: Profile, ctx) -> tuple[int, int, list[str]]:
    errors: list[str] = []
    queries = 0
    city = "Seattle" if "seattle" in profile.address.lower() or "seattle" not in name.lower() else ""
    query = f"{name} {city} menu prices".replace("  ", " ") if "seattle" not in name.lower() else f"{name} menu prices"
    try:
        results = await ctx.tavily.search(query, max_results=5)
        queries += 1
    except Exception as e:  # noqa: BLE001
        return queries, 0, [f"{name}: search failed ({e})"]
    ctx.remember(results)

    own = [r for r in results if not _is_aggregator(r["url"])]
    menu_urls: list[str] = [r["url"] for r in own if "menu" in r["url"].lower()][:2]
    site = None
    if own:
        site = "https://" + _host(own[0]["url"])
    if site and len(menu_urls) < 2 and not any(h in site for h in OK_HOSTS):
        try:
            mapped = await asyncio.wait_for(ctx.tavily.map(site, instructions="menu pages", limit=20), 15)
            queries += 1
            for u in mapped:
                if "menu" in u.lower() and u not in menu_urls and not u.lower().endswith((".jpg", ".png", ".pdf")):
                    menu_urls.append(u)
                if len(menu_urls) >= 2:
                    break
        except Exception as e:  # noqa: BLE001
            errors.append(f"{name}: map failed ({type(e).__name__})")
    if not menu_urls and own:
        menu_urls = [own[0]["url"]]

    pages: list[dict] = []
    if menu_urls:
        try:
            pages = await asyncio.wait_for(ctx.tavily.extract(menu_urls[:2]), 25)
            queries += 1
            ctx.remember(pages)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{name}: extract failed ({type(e).__name__})")

    await ctx.progress(f"Reading {name}'s menu…")
    titled = {r["url"]: r.get("title", "") for r in results}
    src_pages = [{"url": p["url"], "title": titled.get(p["url"], "menu page"), "raw_content": p.get("raw_content", "")}
                 for p in pages if p.get("raw_content")]
    src_pages += [r for r in results if r["url"] not in {p["url"] for p in src_pages}]
    block = f"RESTAURANT: {name}\nAREA: {profile.address}\n\n" + format_sources(src_pages, max_chars=7000)

    snap = None
    try:
        snap = await ctx.claude.parse(TASK, block, _Snap, effort="low")
    except Exception as e:  # noqa: BLE001
        errors.append(f"{name}: claude failed ({type(e).__name__})")

    best = (pages[0]["url"] if pages else (own[0]["url"] if own else results[0]["url"] if results else None))
    if snap and snap.menu_readable and snap.items:
        urls = [u for u in snap.source_urls if u] or ([best] if best else [])
        f = CompetitorSnapshot(
            id=_slug(name), name=snap.name or name, headline=snap.headline, detail=snap.detail,
            price_range=snap.price_range, items=snap.items[:8], promos=snap.promos,
            sources=[Source(url=u, title=titled.get(u, _host(u))) for u in urls],
        )
        if await ctx.emit_finding(f):
            return queries, len(src_pages), errors
        errors.append(f"{name}: citations not in fetched set, fell back")
    if best:
        await ctx.emit_finding(CompetitorSnapshot(
            id=_slug(name), name=name, headline=f"{name}: menu not readable online",
            detail="No dish list or prices could be read from the pages found.",
            sources=[Source(url=best, title=titled.get(best, _host(best)))],
        ))
    return queries, len(src_pages), errors


async def run(profile: Profile, ctx) -> SectionResult:
    names = [c for c in profile.competitors if c.strip()][:4]
    if not names:
        return SectionResult(section="competitors", errors=["no competitors given"])
    await ctx.progress(f"Looking up {len(names)} competitors…")
    outs = await asyncio.gather(*[_one(n, profile, ctx) for n in names], return_exceptions=True)
    res = SectionResult(section="competitors")
    for o in outs:
        if isinstance(o, Exception):
            res.errors.append(f"{type(o).__name__}: {o}")
            continue
        q, s, errs = o
        res.queries_run += q
        res.sources_read += s
        res.errors += errs
    return res


if __name__ == "__main__":
    from app.sections.base import run_cli
    run_cli(run)
