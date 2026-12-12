"""Snapshot store + diff for 'Check again'. Snapshots live in data/snapshots/{profile_hash}.json."""
from __future__ import annotations

import hashlib
import json
import pathlib

SNAP_DIR = pathlib.Path(__file__).resolve().parents[1] / "data" / "snapshots"
SNAP_DIR.mkdir(parents=True, exist_ok=True)


def profile_hash(profile) -> str:
    data = profile.model_dump() if hasattr(profile, "model_dump") else profile
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:16]


def _key(section: str, finding: dict) -> str:
    return f"{section}:{finding.get('id', '')}"


def load_snapshot(profile) -> dict | None:
    path = SNAP_DIR / f"{profile_hash(profile)}.json"
    if path.exists():
        try:
            return json.loads(path.read_text())
        except Exception:
            return None
    return None


FACT_FIELDS = ("fee_usd", "amount", "deadline", "status", "price_range", "kind", "severity")


def _facts(f: dict) -> dict:
    """Only the facts that matter; Claude's wording can vary run to run without a real change."""
    return {k: f.get(k) for k in FACT_FIELDS if f.get(k) not in (None, "", [])}


def save_snapshot(profile, findings: list[tuple[str, dict]]) -> None:
    snap = {_key(sec, f): {"facts": _facts(f), "headline": f.get("headline", "")} for sec, f in findings}
    (SNAP_DIR / f"{profile_hash(profile)}.json").write_text(json.dumps(snap, indent=1))


def apply_flags(section: str, finding: dict, prior: dict | None) -> dict:
    """Add 'new' / 'changed' flags vs the prior snapshot (only when a prior snapshot exists)."""
    if not prior:
        return finding
    flags = list(finding.get("flags") or [])
    old = prior.get(_key(section, finding))
    if old is None:
        if "new" not in flags:
            flags.append("new")
    elif old.get("facts") != _facts(finding):
        if "changed" not in flags:
            flags.append("changed")
    finding["flags"] = flags
    return finding
