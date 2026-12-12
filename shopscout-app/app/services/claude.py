"""Claude wrapper: structured output into a Pydantic model, grounded on provided sources."""
from __future__ import annotations

import re
from typing import TypeVar

import anthropic
from pydantic import BaseModel, ValidationError

MODEL = "claude-opus-5-5"
T = TypeVar("T", bound=BaseModel)

GROUNDING = (
    "You turn web sources into findings for a first-time small business owner in Seattle. "
    "Use only the sources provided in the user message. Every finding must cite one or more of the "
    "source URLs exactly as given. If the sources don't support a field, leave it null. "
    "Never invent programs, prices, dates or URLs. Write headlines in plain English, under 90 characters."
)


class Claude:
    def __init__(self) -> None:
        self.client = anthropic.AsyncAnthropic()
        self.calls = 0

    async def parse(self, task: str, sources_block: str, model_cls: type[T], *, effort: str = "low",
                    max_tokens: int = 16000) -> T | None:
        """task: what to extract (stable per section). sources_block: formatted sources.
        Returns the parsed model, or None on refusal / truncation."""
        sources_block = re.sub(r"[ \t]{3,}", "  ", sources_block)
        for attempt in range(2):  # retry once on invalid JSON / truncation
            self.calls += 1
            try:
                resp = await self.client.beta.messages.parse(
                    model=MODEL,
                    max_tokens=min(max_tokens, 8000),
                    system=[{"type": "text", "text": GROUNDING + "\n\n" + task, "cache_control": {"type": "ephemeral"}}],
                    messages=[{"role": "user", "content": sources_block}],
                    output_format=model_cls,
                    output_config={"effort": effort},
                    betas=["server-side-fallback-2026-07-01"],
                    fallbacks="default",
                )
            except (ValidationError, ValueError) as e:  # malformed JSON from the model
                last = e
                continue
            if resp.stop_reason == "refusal":
                return None
            if resp.stop_reason == "max_tokens" or resp.parsed_output is None:
                continue
            return resp.parsed_output
        return None


def format_sources(pages: list[dict], max_chars: int = 6000) -> str:
    """pages: [{url, title?, content? or raw_content?, published_date?}] -> numbered text block."""
    out = []
    for i, p in enumerate(pages, 1):
        text = (p.get("raw_content") or p.get("content") or "")[:max_chars]
        out.append(f"[{i}] URL: {p['url']}\nTITLE: {p.get('title','')}\nDATE: {p.get('published_date') or 'unknown'}\n{text}")
    return "\n\n---\n\n".join(out)
