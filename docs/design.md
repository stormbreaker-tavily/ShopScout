# Shopfront Scout: design doc

**Status:** draft for review · **Date:** 2026-12-12 · **Event:** Claude Community × Tavily Build Day, Seattle (track: Main Street)

---

## 1. Big picture

**One sentence:** a first-time owner types their business, address, competitors and key supplies, and within about a minute gets one cited brief: the money they can apply for now, what the city requires and what it costs, what nearby competitors charge, and which supply costs and recalls to watch. Every line links to its source and date.

**Why it wins the room**
- **The problem is documented by the city:** 63 steps and 16 forms to open a restaurant, about a year from permit to final inspection, and 1.5% restaurant margins ([Seattle Innovation & Performance](https://innovation-hub.seattle.gov/2025/12/20/small-business-support-demystifying-and-improving-small-business-permitting)).
- **It's different from the competitors:** Homebase and ApronPrep answer one question (which permits). We answer four, in one brief, from live sources.
- **The demo moment:** the brief flags that the City of Seattle's own permit page lists a stale fee, and shows the King County page with the current one. Neither a static database nor a model's training data can do that.
- **It uses Claude and Tavily properly:** Tavily Search, Extract, Research and a monitor do the live gathering; Claude turns the results into structured, cited findings and the plain-English summary.

**The demo, in 3 minutes**
1. Fill in the form for "Authentic Indian restaurant, Capitol Hill, Seattle", with 3 competitors and supplies (basmati, ghee, paneer, chicken, cooking oil).
2. The four cards fill in live, one at a time, each line with a source chip.
3. The top strip shows the totals: about $3,200 in fees to open, 3–6 months of permits, N grants open now, N supply alerts.
4. Point at the "Official sources disagree" flag on the plan review fee.
5. Click **Check again**: the monitor re-runs and marks what changed since the last run.

---

## 2. Users and scope

**Primary user:** someone opening their first business in Greater Seattle, before or just after signing a lease. Demo persona: a first-time owner opening an Indian restaurant with a tandoor and beer and wine.

**In scope (hackathon)**
- Food businesses (restaurant, café, food truck) in Seattle, with depth for the restaurant case
- The four brief sections, a summary strip and change detection on re-run
- One local web app, run on a laptop for the demo

**Out of scope:** user accounts, payments, filing forms, cities other than Seattle (other King County cities get a "check your city's license" note), native mobile apps.

---

## 3. What the user sees

**Screen layout (one page, big picture first)**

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
(The icons are only for this sketch; the real UI uses drawn marks, not emoji.)

- Cards fill in as their own pipeline finishes. A card shows "Searching 6 sources…", then its findings.
- Every finding has a source chip (site name and date). Clicking it opens the page.
- Flags: **Conflict** when two official sources disagree, **Changed** after a re-run, **Deadline soon** when a deadline is within 30 days.
- A "Copy brief" button copies the brief as Markdown.

---

## 4. Architecture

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

**Why this shape**
- **The keys stay on the server.** The Tavily and Anthropic keys never reach the browser.
- **Four independent pipelines** run in parallel and each streams its own card, so the first card appears in about 15 seconds instead of waiting a minute for everything.
- **Each section is a module with one function,** `async def run(profile, ctx) -> SectionResult`, so a separate agent can build each one against the shared schemas without touching the others.

---

## 5. How each section works

Each section follows the same pattern: **gather with Tavily → extract with Claude into a schema → guard the citations → stream the findings.**

| Section | Tavily calls | Claude's job | Output |
|---|---|---|---|
| **Money available now** | Search, limited to seattle.gov, kingcounty.gov, commerce.wa.gov, sba.gov and startup.wa.gov, last month; Extract the top 5 pages | Pull out programs that are open: name, amount, deadline, eligibility, how to apply; drop closed ones | `Program[]` |
| **What the city requires** | Extract the official fee pages in the registry (KC fees, WSLCB, SDCI, OLS); Research (mini) for cuisine-specific items, such as a tandoor | Merge the registry with live page text; confirm each fee; raise a **Conflict** when two official sources differ; order by stage | `Requirement[]` |
| **Competitor moves** | For each competitor: Search for its site and menu; Map to find the menu page; Extract it. Optional discovery: "Indian restaurants near {neighborhood}" | Pull out signature items, price range, specials and promos; compare with the snapshot | `CompetitorSnapshot[]` |
| **Cost and supply alerts** | Search news per supply (last week or month); Search recalls on fda.gov and fsis.usda.gov | Keep only items with a dated source; label each a price spike, shortage or recall, with severity | `Alert[]` |
| **Summary strip** | none | Add up fees and timelines from the registry; count open grants and alerts; write one plain-English "what to do first" line | `Summary` |

**The registry is the backbone of compliance.** `seattle_restaurant.json` holds the requirements we've already checked against .gov pages: step, agency, fee, time, official URL, and the exact phrase to watch on the page. Live Extract confirms each value on every run. That keeps the section fast, accurate and demo-safe, while still showing live checking.

**Citation guard.** Claude may only cite URLs that are in that section's fetched source set. A finding whose URL isn't in the set, or that has no URL, is dropped and logged. This is the main defense against made-up sources.

---

## 6. Data contract (`schemas.py`)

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

**SSE events** (`event:` name, JSON `data:`)
`section_started {section}` · `progress {section, message}` · `finding {section, finding}` · `section_done {section, stats}` · `summary {summary}` · `error {section, message}` · `done {brief_id}`

---

## 7. Claude usage

- **Model:** `claude-opus-5-5` for every call (the current default model).
- **Structured output:** `client.messages.parse(..., output_format=<PydanticModel>)` returns a validated object, so no JSON parsing by hand.
- **Effort:** `low` for the per-section extraction calls, which are fast and bounded; `medium` for the summary and conflict reasoning. This is the main latency lever, to tune once it runs.
- **Async:** `AsyncAnthropic` so the four sections run in parallel. Default `max_tokens` is 16000 for non-streaming calls.
- **Refusal handling:** server-side fallbacks (`betas=["server-side-fallback-2026-07-01"]`, `fallbacks="default"`), and a check of `stop_reason` before reading the output.
- **Prompt caching:** one stable system prompt per section, with the profile and the gathered sources placed after it, so repeat runs reuse the cached prefix.
- **Grounding rule in every prompt:** "Use only the sources provided. Every finding cites one or more of their URLs. If the sources don't support a field, leave it null."
- **Credentials:** `ANTHROPIC_API_KEY` in `Hackathon1212/.env`, or `ant auth login`. **This is not set up yet and blocks the Claude steps.**

## 8. Tavily usage

| Skill | Where |
|---|---|
| Search | All four sections (with `include_domains` and `time_range`) |
| Extract | Fee pages, program pages, competitor menus |
| Map | Finding a competitor's menu page |
| Research (mini) | Cuisine-specific compliance items |
| Monitor | Snapshot and diff on **Check again** (reuses `monitors/run_monitor.py`) |
| List / Entity patterns | Competitor discovery and profiles |

**Budget:** one full brief is about 15–25 searches plus 10–20 extracts. Every Tavily response is cached on disk by request hash, so rehearsals don't burn credits.

## 9. Reliability for a live demo

- **Demo mode** (`SCOUT_DEMO=1`): replays a recorded run from `data/fixtures/` with realistic timing, so the demo survives venue Wi-Fi.
- **Time limits:** 45 s per section; a section that times out shows the findings it has, plus "partial".
- **A failed section doesn't stop the brief;** it shows an error card.

## 10. Risks

| Risk | Mitigation |
|---|---|
| No Anthropic key at the venue | Get the key first. Demo mode works without network or keys |
| A full run is slow | Parallel sections, `low` effort, cache, streaming cards |
| Competitor menus are images or PDFs | Extract with `advanced` depth; when there's no menu text, show "menu not readable" |
| Made-up sources | Citation guard plus an `is_official` badge |
| Grant pages are stale or closed | Require a deadline or a stated "open/rolling" in the source; otherwise drop it |
| Tavily credit use | Disk cache; the demo runs on fixtures |

## 11. Open questions for the team
1. Anthropic API key: who provides it?
2. Should the demo persona be named, and where is the restaurant? (Capitol Hill is the placeholder.)
3. Should the app also make the brief as a shareable page, like the claude.ai page, or is in-app enough?
