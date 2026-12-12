"""Section interface + citation guard. Each section module exposes:

    async def run(profile: Profile, ctx: SectionContext) -> SectionResult

and streams findings as it goes with `await ctx.emit_finding(finding)` and
`await ctx.progress("Reading 5 pages…")`. Test one section alone with:

    python -m app.sections.<name>          (see run_cli below)
"""
from __future__ import annotations

import asyncio
import datetime as dt
import json
import pathlib
import sys
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from app.schemas import Finding, Profile, SectionResult, Source
from app.services.claude import Claude
from app.services.tavily import Tavily, is_official

Emit = Callable[[str, dict], Awaitable[None]]


async def _print_emit(event: str, data: dict) -> None:
    print(event, json.dumps(data)[:300])


@dataclass
class SectionContext:
    section: str
    tavily: Tavily
    claude: Claude
    emit: Emit = _print_emit
    fetched_urls: set[str] = field(default_factory=set)
    count: int = 0

    def remember(self, pages: list[dict]) -> None:
        """Register every URL we actually fetched; only these may be cited."""
        for p in pages:
            if p.get("url"):
                self.fetched_urls.add(p["url"].rstrip("/"))

    async def progress(self, message: str) -> None:
        await self.emit("progress", {"section": self.section, "message": message})

    async def emit_finding(self, finding: Finding) -> bool:
        """Citation guard: keep only sources we fetched; drop the finding if none remain."""
        good: list[Source] = []
        for s in finding.sources:
            if s.url.rstrip("/") in self.fetched_urls:
                s.is_official = s.is_official or is_official(s.url)
                s.date = s.date or dt.date.today().isoformat()
                good.append(s)
        if not good:
            return False
        finding.sources = good
        self.count += 1
        await self.emit("finding", {"section": self.section, "finding": finding.model_dump()})
        return True


def run_cli(run_fn) -> None:
    """Shared CLI for testing a section alone: python -m app.sections.money [profile.json]"""
    from dotenv import load_dotenv
    root = pathlib.Path(__file__).resolve().parents[3]
    load_dotenv(pathlib.Path(__file__).resolve().parents[2] / ".env")
    load_dotenv(root / ".env")  # parent folder fallback
    prof_path = sys.argv[1] if len(sys.argv) > 1 else str(pathlib.Path(__file__).resolve().parents[2] / "data/profiles/demo.json")
    profile = Profile(**json.loads(pathlib.Path(prof_path).read_text()))

    async def main():
        ctx = SectionContext(section=run_fn.__module__.split(".")[-1], tavily=Tavily(), claude=Claude())
        res: SectionResult = await run_fn(profile, ctx)
        print("RESULT", res.model_dump_json(indent=1)[:4000])
        print(f"tavily calls (uncached)={ctx.tavily.calls} claude calls={ctx.claude.calls} findings={ctx.count}")

    asyncio.run(main())
