"""Money available now: grants, loans and city/state programs that are open, rolling or upcoming."""
from __future__ import annotations

import asyncio
import datetime as dt
import re

from typing import Literal, Optional

from pydantic import BaseModel

from app.schemas import Profile, Program, SectionResult, Source
from app.sections.base import SectionContext
from app.services.claude import format_sources

OFFICIAL = ["seattle.gov", "kingcounty.gov", "commerce.wa.gov", "startup.wa.gov", "sba.gov", "wa.gov"]

TASK = (
    "Section: MONEY AVAILABLE NOW. From the sources, list grants, loans, microloans and city/county/state "
    "programs a first-time owner opening the business described could apply for. Keep ONLY programs the "
    "sources describe as currently open, accepting applications on a rolling basis, or opening soon "
    "(status: open | rolling | upcoming). Drop programs that are closed, past their deadline, or only for "
    "other industries or places. Maximum 6, most useful first.\n"
    "Keep every string short and on one line; never pad with spaces.\n"
    "Fields per program: headline (program name + what it gives, e.g. "
    "'Seattle Small Business Stabilization Fund: up to $10,000 grants'), detail (1-2 sentences: what it is "
    "and how to apply), amount (e.g. 'up to $50,000' or null), deadline (ISO YYYY-MM-DD or null), "
    "status, who (eligibility in a few words or null), source_urls (1-2 URLs copied exactly from the "
    "sources that support it)."
)


class Item(BaseModel):
    """Flat schema for Claude (simpler than Program; mapped to Program below)."""
    headline: str
    detail: str
    amount: Optional[str] = None
    deadline: Optional[str] = None
    status: Literal["open", "rolling", "upcoming"]
    who: Optional[str] = None
    source_urls: list[str]


class Out(BaseModel):
    items: list[Item]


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
    res = SectionResult(section="money")
    biz = profile.business_type or "small business"
    queries = [
        (f"Seattle small business grant 2026 open application {biz}", {"include_domains": OFFICIAL}),
        ("King County small business loan grant program 2026", {"include_domains": OFFICIAL}),
        (f"Washington state small business grant {biz} 2026 apply", {}),
        ("SBA microloan Seattle small business lender", {}),
    ]
    await ctx.progress(f"Searching {len(queries)} grant and loan sources…")
    batches = await asyncio.gather(
        *[ctx.tavily.search(q, max_results=5, time_range="year", **kw) for q, kw in queries],
        return_exceptions=True,
    )
    pages, seen = [], set()
    for b in batches:
        res.queries_run += 1
        if isinstance(b, Exception):
            res.errors.append(f"search failed: {b}")
            continue
        for p in b:
            if p.get("url") and p["url"] not in seen:
                seen.add(p["url"])
                pages.append(p)
    ctx.remember(pages)
    res.sources_read = len(pages)
    if not pages:
        res.errors.append("no sources found")
        return res

    await ctx.progress(f"Reading {len(pages)} pages for open programs…")
    profile_line = (f"Business: {biz}, cuisine {profile.cuisine or 'n/a'}, at {profile.address}, "
                    f"stage {profile.stage}. Today is {dt.date.today().isoformat()}.\n\n")
    try:
        out = await _parse_hedged(ctx, TASK, profile_line + format_sources(_clean(pages), max_chars=700), Out)
    except Exception as e:  # invalid/truncated JSON from the model
        res.errors.append(f"Claude parse failed: {type(e).__name__}")
        return res
    if out is None:
        res.errors.append("Claude returned no result")
        return res

    today = dt.date.today()
    by_url = {p["url"]: p for p in pages}
    for it in out.items[:6]:
        item = Program(
            id="money-" + _slug(it.headline), headline=it.headline, detail=it.detail,
            amount=it.amount, deadline=it.deadline, status=it.status, who=it.who,
            sources=[Source(url=u, title=(by_url.get(u) or {}).get("title", ""),
                            date=(by_url.get(u) or {}).get("published_date"))
                     for u in it.source_urls],
        )
        if item.deadline:
            try:
                d = dt.date.fromisoformat(item.deadline[:10])
                if d < today:
                    continue  # past deadline: not open
                if (d - today).days <= 30:
                    item.flags.append("deadline_soon")
            except ValueError:
                pass
        if await ctx.emit_finding(item):
            res.findings.append(item.model_dump())
    return res


if __name__ == "__main__":
    from app.sections.base import run_cli
    run_cli(run)
