"""Compliance section: verified registry + live check of each official page + conflict detection."""
from __future__ import annotations

import json
import pathlib
import re

from pydantic import BaseModel, Field

from app.schemas import Profile, Requirement, SectionResult, Source
from app.services.claude import format_sources
from app.sections.base import SectionContext

REGISTRY = pathlib.Path(__file__).resolve().parents[2] / "data" / "registry" / "seattle_restaurant.json"
STAGE_ORDER = ["before_lease", "register", "health", "build_out", "alcohol", "hiring"]


def _norm(text: str) -> str:
    """Normalize dashes/spaces so '$444-$888' matches '$444–$888' and extra spaces."""
    text = text.replace("–", "-").replace("—", "-").replace(" ", " ")
    return re.sub(r"\s+", " ", text).lower()


def _found(phrase: str, text: str) -> bool:
    return bool(phrase) and _norm(phrase) in _norm(text)


def _load(profile: Profile) -> list[dict]:
    items = json.loads(REGISTRY.read_text())
    out = []
    for it in items:
        if it.get("applies_if") == "serves_alcohol" and profile.serves_alcohol == "none":
            continue
        it = dict(it)
        if it.get("fee_by_seats"):
            seats = profile.seats or 60
            for limit, fee, band in it["fee_by_seats"]:
                if seats <= limit:
                    it["fee_usd"] = fee
                    it["watch"] = f"${fee:,}"
                    it["headline"] = it["headline"].format(fee=f"${fee:,}", band=band)
                    break
        out.append(it)
    out.sort(key=lambda x: STAGE_ORDER.index(x["stage"]))
    return out


class _Extra(BaseModel):
    headline: str
    detail: str
    agency: str = ""
    source_urls: list[str] = Field(default_factory=list)


class _Extras(BaseModel):
    items: list[_Extra] = Field(default_factory=list)


async def _fetch(ctx: SectionContext, urls: list[str]) -> dict[str, str]:
    pages: dict[str, str] = {}
    try:
        res = await ctx.tavily.extract(urls, depth="basic")
    except Exception as e:  # noqa: BLE001
        res = []
        ctx_err = str(e)
    for p in res:
        pages[p["url"]] = p.get("raw_content") or ""
    missing = [u for u in urls if u not in pages or not pages[u]]
    if missing:
        try:
            for p in await ctx.tavily.extract(missing, depth="advanced"):
                if p.get("raw_content"):
                    pages[p["url"]] = p["raw_content"]
        except Exception:  # noqa: BLE001
            pass
    # Tavily may return a normalized URL; map back to the requested ones
    for u in urls:
        if u not in pages:
            for k, v in list(pages.items()):
                if k.rstrip("/") == u.rstrip("/"):
                    pages[u] = v
    ctx.remember([{"url": u} for u in pages])
    return pages


async def run(profile: Profile, ctx: SectionContext) -> SectionResult:
    result = SectionResult(section="compliance")
    items = _load(profile)
    urls = sorted({it["url"] for it in items} | {it["conflict_url"] for it in items if it.get("conflict_url")})
    await ctx.progress(f"Checking {len(urls)} official pages for {len(items)} requirements…")

    pages = await _fetch(ctx, urls)
    result.sources_read = len(pages)
    result.queries_run += 2

    # Cuisine-specific extras (run alongside emitting the registry items)
    extras: list[Requirement] = []
    if profile.cuisine:
        await ctx.progress(f"Looking for rules specific to {profile.cuisine}…")
        try:
            found = await ctx.tavily.search(
                f"{profile.cuisine} restaurant Seattle permit requirements tandoor solid fuel exhaust",
                include_domains=["seattle.gov", "kingcounty.gov"], max_results=5)
            result.queries_run += 1
            ctx.remember(found)
            if found:
                task = (f"The owner is opening a {profile.cuisine} {profile.business_type} in {profile.address}. "
                        "From the sources, give up to 2 permit or code requirements specific to this cuisine's equipment "
                        "(e.g. tandoor, charcoal or solid-fuel cooking, exhaust, open flame) that a first-time owner must know. "
                        "Return an empty list if the sources say nothing specific. Each item cites source_urls from the sources.")
                parsed = await ctx.claude.parse(task, format_sources(found, 4000), _Extras, effort="low")
                for i, x in enumerate((parsed.items if parsed else [])[:2]):
                    extras.append(Requirement(
                        id=f"cuisine-{i}", stage="build_out", headline=x.headline, detail=x.detail, agency=x.agency,
                        sources=[Source(url=u) for u in x.source_urls]))
        except Exception as e:  # noqa: BLE001
            result.errors.append(f"cuisine search: {e}")

    for it in items:
        text = pages.get(it["url"], "")
        detail = it["detail"]
        flags = []
        if not text:
            detail += " Couldn't read the official page today; check the source."
        elif _found(it.get("watch", ""), text):
            detail += " Confirmed on the official page today."
        else:
            detail += " Fee not found on page today; check the source."
        sources = [Source(url=it["url"], title=it["agency"], is_official=True)]
        if it.get("conflict_url"):
            ctext = pages.get(it["conflict_url"], "")
            if _found(it.get("conflict_watch", ""), ctext):
                flags.append("conflict")
                detail += (f" Official sources disagree: the City of Seattle's permit guide still lists "
                           f"{it['conflict_watch'].replace('-', '–')}, but King County's 2026 fee schedule charges "
                           f"$756 (remodel) or $1,008 (new build) plus $252/hr. Budget from the county figure.")
                sources.append(Source(url=it["conflict_url"], title="Seattle OED permits guide", is_official=True))
        req = Requirement(id=it["id"], headline=it["headline"], detail=detail, sources=sources, flags=flags,
                          stage=it["stage"], agency=it["agency"], fee_usd=it.get("fee_usd"),
                          fee_note=it.get("fee_note"), time_estimate=it.get("time_estimate"))
        if await ctx.emit_finding(req):
            result.findings.append(req.model_dump())
        # Emit cuisine extras right after the build_out block
        if it["stage"] == "build_out" and extras and (items.index(it) == len(items) - 1
                                                     or items[items.index(it) + 1]["stage"] != "build_out"):
            for x in extras:
                if await ctx.emit_finding(x):
                    result.findings.append(x.model_dump())
            extras = []
    for x in extras:  # no build_out block matched
        if await ctx.emit_finding(x):
            result.findings.append(x.model_dump())
    return result


def fee_total(findings: list[dict]) -> float:
    return round(sum(f.get("fee_usd") or 0 for f in findings), 2)


if __name__ == "__main__":
    from app.sections.base import run_cli
    run_cli(run)
