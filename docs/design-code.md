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

The app is Streamlit-only. There is no FastAPI server and no HTTP API layer.

```
Streamlit app (app.py): sidebar (idea + user's Anthropic key), tabs, cards
   │  [Research my idea] / [Check again]  ──►  scout.run_parallel(jobs), diffed against the last run
   ▼
scout.py (Python, called directly by Streamlit)
   ├── tavily_search / tavily_extract   Tavily REST (key from server env or Streamlit secrets)
   ├── gather() → ask() → section()     search + extract → Claude Sonnet → cited JSON items
   ├── citation guard in ask()          an item without a fetched source URL is dropped
   └── per-section functions            startup_costs, money_available, local_competition,
                                        legal_overview, compliance_checklist, vet_partner, ...
Keys: TAVILY_API_KEY = server secret · Anthropic key = pasted by each user, session only
Model: claude-sonnet-5-5 always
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

## 4. Section results

Each section returns `{summary, items: [{title, detail, status, url, new?}], sources, failed, errors, dropped}`. There are no SSE events: Streamlit re-renders from `st.session_state` when a run finishes.
