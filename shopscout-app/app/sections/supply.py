"""Cost and supply alerts: price spikes, shortages and recalls for the owner's key supplies."""
from __future__ import annotations

import asyncio
import datetime as dt
import re

from pydantic import BaseModel

from app.schemas import Alert, Profile, SectionResult
from app.sections.base import SectionContext
from app.services.claude import format_sources

TASK = (
    "Section: COST AND SUPPLY ALERTS. For EACH supply listed in the user message, return exactly one alert, "
    "in the same order. Use the news and recall sources to decide kind: price_spike (sources report rising "
    "wholesale/retail prices), shortage (supply problems, tariffs cutting supply, crop failure), recall "
    "(an FDA/USDA recall of that product type), or no_change (nothing relevant). Severity: high for active "
    "recalls or big price jumps (>15%), medium for notable moves, low otherwise. Only use reports from the "
    "last few months; ignore sources that are not about that supply.\n"
    "Keep every string short and on one line; never pad with spaces.\n"
    "Fields: id (short slug), item (the supply name as given), kind, severity, headline (plain English, e.g. "
    "'Basmati rice: export prices up ~12% this month'), detail (1-2 sentences with the number and where), "
    "sources (url exactly as given, title, date if stated), flags (empty). If nothing relevant, kind "
    "no_change, severity low, headline '<supply>: no major price or recall news this month', and cite the "
    "most relevant source you looked at for that supply."
)


class Out(BaseModel):
    items: list[Alert]


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60] or "item"


def _clean(pages: list[dict]) -> list[dict]:
    """Normalize whitespace (non-breaking spaces made Claude loop on escapes)."""
    out = []
    for p in pages:
        q = dict(p)
        for k in ("content", "raw_content", "title"):
            if q.get(k):
                q[k] = re.sub(r"\s+", " ", q[k].replace("\u00a0", " ")).strip()
        out.append(q)
    return out


async def _parse_hedged(ctx: SectionContext, task: str, user: str, model, attempts: int = 2):
    """Run two parse calls at once and take the first valid one. The model occasionally
    degenerates into repeated whitespace inside a string (invalid JSON); a parallel try hides it."""
    async def one():
        return await ctx.claude.parse(task, user, model, max_tokens=6000)
    tasks = [asyncio.create_task(one()) for _ in range(attempts)]
    err = None
    try:
        for fut in asyncio.as_completed(tasks):
            try:
                out = await fut
                if out is not None:
                    return out
            except Exception as e:  # invalid/truncated JSON
                err = e
    finally:
        for t in tasks:
            t.cancel()
    if err:
        raise err
    return None


async def run(profile: Profile, ctx: SectionContext) -> SectionResult:
    res = SectionResult(section="supply")
    supplies = [s.strip() for s in profile.supplies if s.strip()][:5]
    if not supplies:
        res.errors.append("no supplies given")
        return res

    month = dt.date.today().strftime("%B %Y")
    jobs = [ctx.tavily.search(f"{s} price increase shortage {month}", topic="news", time_range="month",
                              max_results=4) for s in supplies]
    jobs.append(ctx.tavily.search(f"recall {' '.join(supplies)}", include_domains=["fda.gov", "fsis.usda.gov"],
                                  time_range="month", max_results=6))
    await ctx.progress(f"Checking prices and recalls for {len(supplies)} supplies…")
    batches = await asyncio.gather(*jobs, return_exceptions=True)

    blocks, all_pages, seen = [], [], set()
    for label, b in zip(supplies + ["RECALLS (FDA / USDA)"], batches):
        res.queries_run += 1
        if isinstance(b, Exception):
            res.errors.append(f"search failed for {label}: {b}")
            continue
        fresh = [p for p in b if p.get("url") and p["url"] not in seen]
        seen.update(p["url"] for p in fresh)
        all_pages += fresh
        if fresh:
            blocks.append(f"### Sources for: {label}\n" + format_sources(_clean(fresh), max_chars=900))
    ctx.remember(all_pages)
    res.sources_read = len(all_pages)
    if not all_pages:
        res.errors.append("no sources found")
        return res

    await ctx.progress(f"Reading {len(all_pages)} news and recall items…")
    user = (f"Today is {dt.date.today().isoformat()}. Business: {profile.business_type}, "
            f"{profile.cuisine or ''}, {profile.address}.\nSupplies: {', '.join(supplies)}\n\n" + "\n\n".join(blocks))
    try:
        out = await _parse_hedged(ctx, TASK, user, Out)
    except Exception as e:  # invalid/truncated JSON from the model
        res.errors.append(f"Claude parse failed: {type(e).__name__}")
        return res
    if out is None:
        res.errors.append("Claude returned no result")
        return res

    for item in out.items[: len(supplies)]:
        item.id = "supply-" + _slug(item.item or item.headline)
        item.flags = []
        if await ctx.emit_finding(item):
            res.findings.append(item.model_dump())
    return res


if __name__ == "__main__":
    from app.sections.base import run_cli
    run_cli(run)
