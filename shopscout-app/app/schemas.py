"""Shared data contract. Every module codes against these models. Do not edit without telling the integrator."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

SectionName = Literal["money", "compliance", "competitors", "supply"]
Flag = Literal["conflict", "changed", "deadline_soon", "new", "partial"]


class Profile(BaseModel):
    business_type: str = "restaurant"
    cuisine: Optional[str] = None
    address: str = "Seattle, WA"
    seats: Optional[int] = None
    serves_alcohol: Literal["none", "beer_wine", "full"] = "none"
    competitors: list[str] = Field(default_factory=list)  # names or URLs, up to 5
    supplies: list[str] = Field(default_factory=list)     # up to 8
    stage: Literal["exploring", "pre_lease", "building_out", "open"] = "pre_lease"


class Source(BaseModel):
    url: str
    title: str = ""
    date: Optional[str] = None      # ISO date the page states, or the date we checked it
    is_official: bool = False       # .gov / official agency domain


class Finding(BaseModel):
    """Base for every card line. Subclasses add section-specific fields."""
    id: str
    headline: str                   # short, plain English, e.g. "Health plan review: $756 base"
    detail: str = ""                # one or two sentences
    sources: list[Source] = Field(default_factory=list)
    flags: list[Flag] = Field(default_factory=list)


class Program(Finding):            # money
    amount: Optional[str] = None
    deadline: Optional[str] = None  # ISO date or None
    status: Literal["open", "rolling", "upcoming"] = "open"
    who: Optional[str] = None       # eligibility in a few words


class Requirement(Finding):        # compliance
    stage: str = "register"         # before_lease | register | health | build_out | alcohol | hiring
    agency: str = ""
    fee_usd: Optional[float] = None
    fee_note: Optional[str] = None
    time_estimate: Optional[str] = None


class CompetitorSnapshot(Finding):  # competitors
    name: str = ""
    price_range: Optional[str] = None
    items: list[str] = Field(default_factory=list)
    promos: list[str] = Field(default_factory=list)


class Alert(Finding):              # supply
    item: str = ""
    kind: Literal["price_spike", "shortage", "recall", "no_change"] = "no_change"
    severity: Literal["low", "medium", "high"] = "low"


class SectionResult(BaseModel):
    section: SectionName
    findings: list[dict] = Field(default_factory=list)  # model_dump() of Finding subclasses
    queries_run: int = 0
    sources_read: int = 0
    errors: list[str] = Field(default_factory=list)
    partial: bool = False


class Summary(BaseModel):
    fees_to_open_usd: Optional[float] = None
    permit_timeline: str = "3–6 months"
    open_programs: int = 0
    alerts: int = 0
    conflicts: int = 0
    first_step: str = ""


# SSE events (event name -> data JSON):
#   section_started {section}
#   progress        {section, message}
#   finding         {section, finding}
#   section_done    {section, stats: {queries_run, sources_read, errors, partial, count}}
#   summary         {summary}
#   error           {section, message}
#   done            {brief_id}
