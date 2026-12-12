"""Runs the four section pipelines in parallel and streams events."""
from __future__ import annotations

import asyncio
import importlib
import traceback

from app.monitor import apply_flags
from app.schemas import Summary
from app.sections.base import SectionContext
from app.services.claude import Claude
from app.services.tavily import Tavily

SECTIONS = ["compliance", "money", "competitors", "supply"]
SECTION_TIMEOUT = 75


async def run_brief(profile, emit, prior_snapshot: dict | None = None) -> dict:
    """emit(event, data) is awaited for every event. Returns {"findings": [(section, finding_dict)], "summary": {...}}."""
    tavily, claude = Tavily(), Claude()
    collected: list[tuple[str, dict]] = []

    async def run_one(name: str) -> None:
        await emit("section_started", {"section": name})

        async def section_emit(event: str, data: dict) -> None:
            if event == "finding":
                data["finding"] = apply_flags(name, data["finding"], prior_snapshot)
                collected.append((name, data["finding"]))
            await emit(event, data)

        ctx = SectionContext(section=name, tavily=tavily, claude=claude, emit=section_emit)
        stats = {"queries_run": 0, "sources_read": 0, "errors": [], "partial": False, "count": 0}
        try:
            mod = importlib.import_module(f"app.sections.{name}")
            run = getattr(mod, "run", None)
            if run is None:
                raise RuntimeError(f"app.sections.{name} has no run()")
            res = await asyncio.wait_for(run(profile, ctx), timeout=SECTION_TIMEOUT)
            if res is not None:
                stats.update(queries_run=res.queries_run, sources_read=res.sources_read,
                             errors=res.errors, partial=res.partial)
        except asyncio.TimeoutError:
            stats["partial"] = True
            stats["errors"].append(f"timed out after {SECTION_TIMEOUT}s")
            await emit("error", {"section": name, "message": f"Timed out after {SECTION_TIMEOUT}s; showing what was found."})
        except Exception as e:  # one section failing never stops the brief
            traceback.print_exc()
            stats["errors"].append(str(e)[:300])
            await emit("error", {"section": name, "message": f"{type(e).__name__}: {str(e)[:200]}"})
        stats["count"] = ctx.count
        await emit("section_done", {"section": name, "stats": stats})

    await asyncio.gather(*(run_one(n) for n in SECTIONS))

    summary = compute_summary(collected)
    await emit("summary", {"summary": summary.model_dump()})
    return {"findings": collected, "summary": summary.model_dump()}


def compute_summary(collected: list[tuple[str, dict]]) -> Summary:
    comp = [f for s, f in collected if s == "compliance"]
    money = [f for s, f in collected if s == "money"]
    supply = [f for s, f in collected if s == "supply"]
    fees = [f.get("fee_usd") for f in comp if f.get("stage") != "hiring" and isinstance(f.get("fee_usd"), (int, float))]
    first = next((f for f in comp if f.get("stage") == "before_lease"), comp[0] if comp else None)
    return Summary(
        fees_to_open_usd=round(sum(fees), 2) if fees else None,
        open_programs=len(money),
        alerts=sum(1 for f in supply if f.get("kind") != "no_change"),
        conflicts=sum(1 for _, f in collected if "conflict" in (f.get("flags") or [])),
        first_step=first.get("headline", "") if first else "",
    )
