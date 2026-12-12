"""F1.3: pull partner fields out of pasted quote / invoice / lease text, with the exact text each came from.

Claude returns {value, quote} per field. A quote that isn't found verbatim in the pasted text is
dropped, so every highlighted value is traceable to the source. Without a key, a regex fallback runs.
"""

from __future__ import annotations

import html
import re

import anthropic
from pydantic import BaseModel

MODEL = "claude-opus-5-5"

FIELDS = {
    "name": "Business name",
    "ubi": "UBI",
    "license_no": "License #",
    "address": "Address",
    "phone": "Phone",
    "email_domain": "Email domain",
}
COLORS = {
    "name": "#fde68a",
    "ubi": "#bbf7d0",
    "license_no": "#bfdbfe",
    "address": "#fbcfe8",
    "phone": "#ddd6fe",
    "email_domain": "#fed7aa",
}


class Found(BaseModel):
    value: str | None
    quote: str | None  # exact substring of the input the value was read from


class Extracted(BaseModel):
    name: Found
    ubi: Found
    license_no: Found
    address: Found
    phone: Found
    email_domain: Found


SYSTEM = """You extract the vendor's (the partner's) details from a quote, invoice or lease pasted by a small business owner.
Return the partner's business name, Washington UBI (9 digits), contractor or business license number, street address, phone, and email domain (the part after @).
Rules:
- Only the partner's details, never the customer's (the owner receiving the quote).
- `quote` must be copied character-for-character from the input, short (the line or phrase containing the value).
- If a field is not in the text, set both value and quote to null. Never guess."""


def extract_with_claude(text: str) -> dict:
    client = anthropic.Anthropic()
    response = client.beta.messages.parse(
        model=MODEL,
        max_tokens=4000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "low"},
        system=SYSTEM,
        messages=[{"role": "user", "content": text}],
        output_format=Extracted,
    )
    if response.stop_reason == "refusal" or response.parsed_output is None:
        raise RuntimeError("Claude could not extract fields from this text.")
    return response.parsed_output.model_dump()


def extract_with_regex(text: str) -> dict:
    """Demo fallback when no Claude credentials are set. Name and address are left for the owner."""
    out = {k: {"value": None, "quote": None} for k in FIELDS}
    patterns = {
        "ubi": r"\bUBI[:#\s]*(\d{3}[\s-]?\d{3}[\s-]?\d{3})\b",
        "license_no": r"\b(?:Lic(?:ense)?\.?\s*(?:No\.?|#)?:?\s*)([A-Z0-9*]{6,14})\b",
        "phone": r"(?<!\d)(\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4})(?!\d)",
        "email_domain": r"[\w.+-]+@([\w-]+\.[\w.-]+)",
    }
    for key, pat in patterns.items():
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            out[key] = {"value": m.group(1), "quote": m.group(0)}
    return out


def extract(text: str) -> tuple[dict, str, str | None]:
    """Returns (fields, method, error). Falls back to regex if Claude fails (no key, network, refusal),
    and reports why. Drops any quote that isn't verbatim in the text."""
    error = None
    try:
        fields, method = extract_with_claude(text), "claude"
    except Exception as e:  # demo app: never block the owner, show the reason instead
        fields, method, error = extract_with_regex(text), "regex", f"{type(e).__name__}: {e}"
    for f in fields.values():
        if f["quote"] and f["quote"].lower() not in text.lower():
            f["quote"] = None
    return fields, method, error


def normalize(fields: dict) -> dict:
    """Clean values before they're editable: UBI to 9 digits, domain lowercased."""
    out = {k: (v.get("value") or "") for k, v in fields.items()}
    if out["ubi"]:
        digits = re.sub(r"\D", "", out["ubi"])
        out["ubi"] = digits if len(digits) == 9 else out["ubi"]
    out["email_domain"] = out["email_domain"].lower()
    return out


def highlight(text: str, fields: dict) -> str:
    """HTML of the pasted text with each field's quote marked in its color (overlaps skipped)."""
    spans = []
    lower = text.lower()
    for key, f in fields.items():
        if f.get("quote"):
            start = lower.find(f["quote"].lower())
            if start >= 0:
                spans.append((start, start + len(f["quote"]), key))
    spans.sort()
    parts, pos = [], 0
    for start, end, key in spans:
        if start < pos:
            continue
        parts.append(html.escape(text[pos:start]))
        parts.append(
            f'<mark style="background:{COLORS[key]};padding:0 2px;border-radius:3px" '
            f'title="{FIELDS[key]}">{html.escape(text[start:end])}</mark>'
        )
        pos = end
    parts.append(html.escape(text[pos:]))
    return "".join(parts).replace("\n", "<br>")
