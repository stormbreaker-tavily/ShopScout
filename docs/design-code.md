# Shopfront Scout: code from the design doc

The code blocks from [design.md](design.md), collected in one place, word for word. The design doc explains each one.

## 1. Screen layout (design doc §3)

```
┌──────────────────────────────────────────────────────────────────────┐
│ Shopfront Scout                                     [Check again]    │
├──────────────┬───────────────────────────────────────────────────────┤
│ YOUR BUSINESS│  SUMMARY STRIP                                        │
│ type         │  ~$3,232 fees to open · 3–6 mo permits ·              │
│ cuisine      │  4 grants open · 2 supply alerts · 1 stale source     │
│ address      ├───────────────────────────┬───────────────────────────┤
│ competitors  │ 💰 Money available now     │ 📋 What the city requires │
│ supplies     │  program · amount ·        │  step · fee · time ·       │
│ stage        │  deadline · [source·date]  │  [.gov source] · ⚠ conflict│
│ [Build brief]├───────────────────────────┼───────────────────────────┤
│              │ 🍽 Competitor moves        │ 📦 Cost & supply alerts    │
│              │  name · items · prices ·   │  item · spike/recall ·     │
│              │  promos · ⟳ changed       │  severity · [source·date]  │
└──────────────┴───────────────────────────┴───────────────────────────┘
```

## 2. Architecture and file layout (design doc §4)

```
Browser (static HTML/JS, no build step)
   │  POST /api/brief {profile}        ──►  returns brief_id
   │  GET  /api/brief/{id}/events (SSE) ◄── section_started / finding / section_done / summary / done
   │  POST /api/brief/{id}/recheck      ──►  new run diffed against the saved snapshot
   ▼
FastAPI (Python 3.13, uvicorn)
   ├── orchestrator.py   runs the 4 section pipelines with asyncio.gather, streams events
   ├── sections/
   │    ├── money.py        Tavily search (.gov + SBA, last month) → extract → Claude → Program[]
   │    ├── compliance.py   verified rule registry + live extract of fee pages → Claude → Requirement[]
   │    ├── competitors.py  search/extract each competitor's menu → Claude → CompetitorSnapshot[]
   │    └── supply.py       news search per supply + FDA/USDA recall search → Claude → Alert[]
   ├── services/
   │    ├── tavily.py       AsyncTavilyClient wrapper, disk cache, credit counter
   │    ├── claude.py       Anthropic client wrapper: parse() into Pydantic, fallbacks, retries
   │    └── citations.py    citation guard: every finding's URL must be one we actually fetched
   ├── monitor.py         snapshot store + diff (from the tavily-monitor format already built)
   └── schemas.py         Pydantic models, shared by everything (the contract)
data/
   ├── registry/seattle_restaurant.json   verified requirements and fees (from our research)
   ├── fixtures/demo_indian_capitol_hill.json   a recorded full run, for offline demo mode
   ├── cache/      Tavily responses (git-ignored)
   └── snapshots/  saved briefs for change detection (git-ignored)
```

## 3. Data contract: `schemas.py` (design doc §6)

```python
class Profile(BaseModel):
    business_type: str            # "restaurant"
    cuisine: str | None           # "Indian (tandoor)"
    address: str                  # "Capitol Hill, Seattle, WA"
    seats: int | None             # 60
    serves_alcohol: Literal["none", "beer_wine", "full"]
    competitors: list[str]        # names or URLs, up to 5
    supplies: list[str]           # up to 8
    stage: Literal["exploring", "pre_lease", "building_out", "open"]

class Source(BaseModel):
    url: HttpUrl; title: str; published_or_checked: date; is_official: bool

class Finding(BaseModel):          # common base
    id: str; headline: str; detail: str; sources: list[Source]
    flags: list[Literal["conflict", "changed", "deadline_soon", "new"]] = []

class Program(Finding):    amount: str | None; deadline: date | None; status: Literal["open", "rolling", "upcoming"]
class Requirement(Finding): stage: str; agency: str; fee_usd: float | None; fee_note: str | None; time_estimate: str | None
class CompetitorSnapshot(Finding): name: str; price_range: str | None; items: list[str]; promos: list[str]
class Alert(Finding):      item: str; kind: Literal["price_spike", "shortage", "recall"]; severity: Literal["low", "medium", "high"]

class SectionResult(BaseModel):
    section: Literal["money", "compliance", "competitors", "supply"]
    findings: list[Finding]; queries_run: int; sources_read: int; errors: list[str]

class Summary(BaseModel):
    fees_to_open_usd: float; permit_timeline: str; open_programs: int; alerts: int; conflicts: int; first_step: str
```

## 4. Server-sent events (design doc §6)

Each event has a name and JSON data:

```
section_started {section}
progress {section, message}
finding {section, finding}
section_done {section, stats}
summary {summary}
error {section, message}
done {brief_id}
```
