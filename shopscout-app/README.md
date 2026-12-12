# Shopfront Scout

One cited brief for a first-time small business owner in Seattle: money available now, what the city requires, competitor moves, and supply alerts. Tavily gathers live sources; Claude (`claude-opus-5-5`) turns them into structured, cited findings.

## Run

Put `TAVILY_API_KEY` and `ANTHROPIC_API_KEY` in a `.env` file in this folder (or its parent). Never commit it.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # once
./run.sh                                                             # http://localhost:8000
```

`run.sh` uses `.venv` here or in the parent folder, and `.env` here or in the parent folder.

## Demo and record modes

- `SCOUT_RECORD=1 ./run.sh` then run a brief in the browser: the live event stream is saved to `data/fixtures/demo_run.json`.
- `SCOUT_DEMO=1 ./run.sh`: every brief replays that recording (gaps capped at 0.6 s). Works with Wi-Fi off.

## API

- `POST /api/brief` (Profile JSON) → `{brief_id}`
- `GET /api/brief/{id}/events` → SSE: `section_started`, `progress`, `finding`, `section_done`, `summary`, `error`, `done`
- `POST /api/brief/{id}/recheck` → new `brief_id`; findings are flagged `new` / `changed` against the last snapshot
- `GET /api/demo-profile` → the Capitol Hill Indian restaurant demo profile

## Layout

`app/orchestrator.py` runs the four sections in parallel (75 s limit each) · `app/sections/*.py` one module per section · `app/monitor.py` snapshots and diffs · `app/services/` cached Tavily + Claude wrappers · `web/` the one-page UI. See ../docs/design.md.

Test one section alone: `.venv/bin/python -c "from app.sections.base import run_cli; from app.sections.money import run; run_cli(run)"`
