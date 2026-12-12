"""F0 Opening plan: description -> tags (Claude, from a fixed list) -> steps from plan_rules.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import anthropic
from pydantic import BaseModel

MODEL = "claude-opus-5-5"
RULES = json.loads((Path(__file__).parent / "plan_rules.json").read_text())

Tag = Literal["food_service", "cooking_hood", "beer_wine", "spirits", "electrical_work"]
assert set(Tag.__args__) == set(RULES["tags"]), "Tag literal must match plan_rules.json"


class TagPick(BaseModel):
    tag: Tag
    evidence: str  # the words in the owner's description that justify the tag


class PlanTags(BaseModel):
    tags: list[TagPick]


def _system() -> str:
    tag_lines = "\n".join(f"- {k}: {v}" for k, v in RULES["tags"].items())
    return (
        "A first-time business owner describes the business they want to open in Seattle. "
        "Pick every tag below that clearly applies. Only use these tags; if none apply, return an empty list. "
        "For each tag, `evidence` quotes the owner's words that support it.\n\n" + tag_lines
    )


KEYWORDS = {
    "food_service": ["restaurant", "cafe", "café", "bakery", "bistro", "diner", "eatery", "kitchen", "pizzeria", "coffee shop"],
    "cooking_hood": ["tandoor", "fryer", "grill", "wok", "range", "charbroil", "pizza oven", "hood"],
    "beer_wine": ["beer", "wine"],
    "spirits": ["cocktail", "spirits", "full bar", "liquor"],
    "electrical_work": ["build-out", "buildout", "build out", "renovat", "new equipment", "remodel"],
}


def tags_with_claude(description: str) -> list[dict]:
    client = anthropic.Anthropic()
    response = client.beta.messages.parse(
        model=MODEL,
        max_tokens=2000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "low"},
        system=_system(),
        messages=[{"role": "user", "content": description}],
        output_format=PlanTags,
    )
    if response.stop_reason == "refusal" or response.parsed_output is None:
        raise RuntimeError("Claude could not read this description.")
    return [t.model_dump() for t in response.parsed_output.tags]


def tags_with_keywords(description: str) -> list[dict]:
    text = description.lower()
    out = []
    for tag, words in KEYWORDS.items():
        hit = next((w for w in words if w in text), None)
        if hit:
            out.append({"tag": tag, "evidence": hit})
    return out


def pick_tags(description: str) -> tuple[list[dict], str, str | None]:
    """Returns (tags, method, error)."""
    try:
        return tags_with_claude(description), "claude", None
    except Exception as e:  # never block the demo; say why
        return tags_with_keywords(description), "keywords", f"{type(e).__name__}: {e}"


def build_plan(tags: list[str]) -> dict | None:
    """None means unsupported business type (F0.4). Never generates steps."""
    tagset = set(tags)
    if "food_service" not in tagset:
        return None
    steps = [
        s for s in RULES["steps"]
        if tagset & set(s["tags"]) and not tagset & set(s.get("skip_if", []))
    ]
    partners = [dict(s["partner"], step=s["title"], step_id=s["id"]) for s in steps if s.get("partner")]
    partners += [
        dict(p, step=None, step_id=None) for p in RULES["partners_without_step"] if tagset & set(p["tags"])
    ]
    for p in partners:
        p["checkable"] = p["type"] in RULES["checkable_partner_types"]
    return {"steps": steps, "partners": partners, "links_checked": RULES["links_checked"]}
