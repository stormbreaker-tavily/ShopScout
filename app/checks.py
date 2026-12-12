"""F2 confirm the company, F3 contractor check, F4 supplier check.

Rules decide every status. Sentences come from fixed templates (no LLM), so banned words never appear.
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import sources as src

PARTNER_TYPES = ["contractor", "supplier"]

VERIFIED, FLAG, NO_RECORD, COULD_NOT = "Verified", "Flag", "No record found", "Could not check"

CHECK_LABELS = {
    "contractor": [
        "Match in L&I contractor data (data.wa.gov)",
        "L&I registration status and expiry",
        "Bond on file with L&I",
        "Liability insurance on file with L&I",
        "Quote vs. record (name, city)",
    ],
    "supplier": [
        "Match on WA Secretary of State site (via Tavily)",
        "FDA food recalls (openFDA)",
        "News, last 12 months (Tavily)",
    ],
}

DOCUMENTS = {
    "contractor": [
        "Certificate of insurance naming your business",
        "W-9",
        "Copy of their current L&I contractor registration",
        "Bond certificate",
        "Electrical contractor license (for electrical work)",
    ],
    "supplier": [
        "Certificate of insurance",
        "W-9",
        "Washington business license",
        "Most recent food safety audit or certification",
    ],
}


@dataclass
class Row:
    check: str
    status: str
    sentence: str
    source_name: str
    source_url: str
    retrieved_at: str = field(default_factory=lambda: datetime.now().strftime("%b %d, %Y %H:%M"))
    details: list[str] = field(default_factory=list)


# ---------- helpers ----------

SUFFIXES = r"\b(LLC|L\.L\.C|INC|INCORPORATED|CO|CORP|CORPORATION|COMPANY|LTD|THE|PLLC|LLP)\b"


def core_name(name: str) -> str:
    n = re.sub(r"[^A-Z0-9& ]", " ", name.upper())
    n = re.sub(SUFFIXES, " ", n)
    return re.sub(r"\s+", " ", n).strip()


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value[:10]).date()
    except ValueError:
        return None


def fda_date(value: str | None) -> date | None:
    """openFDA dates look like 20140912."""
    try:
        return datetime.strptime(value or "", "%Y%m%d").date()
    except ValueError:
        return None


def fmt_date(d: date | None) -> str:
    return d.strftime("%b %d, %Y") if d else "unknown date"


def money(value) -> str:
    try:
        return f"${float(value):,.0f}"
    except (TypeError, ValueError):
        return "an unlisted amount"


def today() -> date:
    return date.today()


# ---------- F2: candidates ----------

def find_contractors(ubi: str = "", license_no: str = "", name: str = "") -> tuple[list[dict], str]:
    """UBI first, then license number, then name (PRD F2.1). Returns (candidates, source_url)."""
    if ubi:
        where = f"ubi={src.soql_quote(ubi)}"
    elif license_no:
        where = f"upper(contractorlicensenumber)={src.soql_quote(license_no.upper())}"
    else:
        core = core_name(name)
        if not core:
            return [], src.dataset_page(src.LNI_GENERAL)
        where = f"upper(businessname) like {src.soql_quote('%' + core + '%')}"
    rows, url = src.socrata(src.LNI_GENERAL, where, order="licenseexpirationdate DESC", limit=5)
    cands = [
        {
            "name": r.get("businessname", ""),
            "ubi": r.get("ubi", ""),
            "license_no": r.get("contractorlicensenumber", ""),
            "city": r.get("city", ""),
            "status": r.get("contractorlicensestatus", ""),
            "specialty": r.get("specialtycode1desc", ""),
            "record": r,
        }
        for r in rows
    ]
    return cands, url


def find_suppliers(name: str = "", ubi: str = "") -> tuple[list[dict], str]:
    """Suppliers aren't in L&I data and WA has no registry API, so search the SOS site with Tavily (F2.2)."""
    query = ubi or f'"{name}"'
    results = src.tavily_search(query=query, include_domains=["ccfs.sos.wa.gov"], max_results=5)
    cands = []
    for r in results:
        text = f"{r.get('title', '')} {r.get('content', '')}"
        m = re.search(r"\b(\d{3}[\s-]?\d{3}[\s-]?\d{3})\b", text)
        cands.append(
            {
                "name": r.get("title", "").split("|")[0].strip() or name,
                "ubi": re.sub(r"\D", "", m.group(1)) if m else "",
                "city": "",
                "status": "",
                "url": r.get("url", src.CCFS_URL),
                "snippet": r.get("content", "")[:300],
            }
        )
    return cands, src.CCFS_URL


# ---------- F3: contractor checks ----------

def contractor_license(cand: dict, lookup: dict) -> Row:
    lic = cand["license_no"]
    rows, url = src.socrata(src.LNI_GENERAL, f"contractorlicensenumber={src.soql_quote(lic)}", limit=1)
    if not rows:
        return Row("L&I registration", NO_RECORD, f"No L&I record for license {lic} as of {fmt_date(today())}.", "L&I contractor data", url)
    r = rows[0]
    status = (r.get("contractorlicensestatus") or "").upper()
    expires = parse_date(r.get("licenseexpirationdate"))
    kind = (r.get("contractorlicensetypecodedesc") or "contractor").lower()
    specialty = r.get("specialtycode1desc")
    details = [f"Specialty: {specialty}"] if specialty else []
    if r.get("contractorlicensesuspenddate"):
        details.append(f"Suspend date: {fmt_date(parse_date(r['contractorlicensesuspenddate']))}")
    if status != "ACTIVE":
        return Row("L&I registration", FLAG, f"L&I lists this {kind} registration as {status.lower() or 'not active'}.", "L&I contractor data", url, details=details)
    if expires and expires < today():
        return Row("L&I registration", FLAG, f"The registration expired on {fmt_date(expires)}.", "L&I contractor data", url, details=details)
    if expires and expires <= today() + timedelta(days=30):
        return Row("L&I registration", FLAG, f"Registered as a {kind}, but it expires on {fmt_date(expires)}, within 30 days.", "L&I contractor data", url, details=details)
    return Row("L&I registration", VERIFIED, f"Registered with L&I as a {kind}, active until {fmt_date(expires)}.", "L&I contractor data", url, details=details)


def contractor_bond(cand: dict, lookup: dict) -> Row:
    lic = cand["license_no"]
    rows, url = src.socrata(src.LNI_BOND, f"contractorlicensenumber={src.soql_quote(lic)}", order="bondeffectivedate DESC")
    if not rows:
        return Row("Bond", NO_RECORD, f"No bond on file with L&I as of {fmt_date(today())}.", "L&I bond data", url)
    active = [b for b in rows if not b.get("bondcanceldate") or (parse_date(b["bondcanceldate"]) or today()) > today()]
    impaired = [b for b in active if (b.get("bondimpaired") or "").upper() in ("Y", "YES", "TRUE")]
    details = [
        f"{b.get('bondfirmname', '?')}: {money(b.get('bondamt'))}, from {fmt_date(parse_date(b.get('bondeffectivedate')))}"
        + (f", cancelled {fmt_date(parse_date(b['bondcanceldate']))}" if b.get("bondcanceldate") else "")
        for b in rows[:5]
    ]
    if impaired:
        b = impaired[0]
        return Row("Bond", FLAG, f"L&I lists the bond with {b.get('bondfirmname')} as impaired since {fmt_date(parse_date(b.get('bondimpaireddate')))}.", "L&I bond data", url, details=details)
    if not active:
        return Row("Bond", FLAG, "Every bond on file with L&I has been cancelled.", "L&I bond data", url, details=details)
    b = active[0]
    return Row("Bond", VERIFIED, f"Bond of {money(b.get('bondamt'))} with {b.get('bondfirmname')}, in effect since {fmt_date(parse_date(b.get('bondeffectivedate')))}.", "L&I bond data", url, details=details)


def contractor_insurance(cand: dict, lookup: dict) -> Row:
    lic = cand["license_no"]
    rows, url = src.socrata(src.LNI_INSURANCE, f"contractorlicensenumber={src.soql_quote(lic)}", order="expirationdate DESC")
    if not rows:
        return Row("Liability insurance", NO_RECORD, f"No liability insurance on file with L&I as of {fmt_date(today())}.", "L&I insurance data", url)
    r = rows[0]
    expires = parse_date(r.get("expirationdate"))
    sentence = f"Liability insurance of {money(r.get('insuranceamt'))} with {r.get('insurancecompany')}"
    if expires and expires < today():
        return Row("Liability insurance", FLAG, f"{sentence} expired on {fmt_date(expires)}.", "L&I insurance data", url)
    if expires and expires <= today() + timedelta(days=30):
        return Row("Liability insurance", FLAG, f"{sentence} expires on {fmt_date(expires)}, within 30 days.", "L&I insurance data", url)
    return Row("Liability insurance", VERIFIED, f"{sentence}, valid until {fmt_date(expires)}.", "L&I insurance data", url)


def contractor_mismatch(cand: dict, lookup: dict) -> Row | None:
    """F3.3: compare what the quote says with the L&I record. Skipped when there's nothing to compare."""
    rec = cand["record"]
    quote_name, quote_addr = lookup.get("name", ""), lookup.get("address", "")
    if not (quote_name or quote_addr):
        return None
    problems, details = [], []
    if quote_name:
        a, b = core_name(quote_name), core_name(rec.get("businessname", ""))
        if a and b and (a in b or b in a):
            details.append(f"Name matches: “{quote_name}” ↔ “{rec.get('businessname')}”")
        else:
            problems.append(f"the quote says “{quote_name}”, L&I lists “{rec.get('businessname')}”")
    if quote_addr and rec.get("city"):
        if rec["city"].upper() in quote_addr.upper():
            details.append(f"City matches: {rec['city'].title()}")
        else:
            problems.append(f"the quote address is “{quote_addr}”, L&I lists {rec['city'].title()}")
    url = src.socrata_url(src.LNI_GENERAL, f"contractorlicensenumber={src.soql_quote(cand['license_no'])}", limit=1)
    if problems:
        return Row("Quote vs. record", FLAG, "Mismatch: " + "; ".join(problems) + ".", "L&I contractor data", url, details=details)
    return Row("Quote vs. record", VERIFIED, "The quote matches the L&I record.", "L&I contractor data", url, details=details)


# ---------- F4: supplier checks ----------

def supplier_registration(cand: dict, lookup: dict) -> Row:
    if cand.get("url") and cand["url"] != src.CCFS_URL:
        return Row("WA registration", VERIFIED, f"Listed on the WA Secretary of State site as “{cand['name']}”" + (f", UBI {cand['ubi']}." if cand.get("ubi") else "."), "WA Secretary of State", cand["url"], details=[cand.get("snippet", "")] if cand.get("snippet") else [])
    return Row("WA registration", COULD_NOT, "We couldn't confirm the registration automatically. Search the name on the Secretary of State site.", "WA Secretary of State", src.CCFS_URL)


def supplier_recalls(cand: dict, lookup: dict) -> Row:
    core = core_name(cand["name"])
    results, url = src.openfda_recalls(core)
    mine = [r for r in results if core_name(r.get("recalling_firm", "")).startswith(core)]
    if not mine:
        return Row("FDA food recalls", NO_RECORD, f"No FDA food recalls naming this company as of {fmt_date(today())}.", "openFDA food enforcement", url)
    details = [
        f"{fmt_date(fda_date(r.get('recall_initiation_date')))} · "
        f"{r.get('classification')} · {r.get('status')} · {r.get('reason_for_recall', '')[:160]}"
        for r in mine[:5]
    ]
    return Row("FDA food recalls", FLAG, f"{len(mine)} FDA food recall record(s) name “{mine[0].get('recalling_firm')}”.", "openFDA food enforcement", url, details=details)


def supplier_news(cand: dict, lookup: dict) -> Row:
    core = core_name(cand["name"])
    results = src.tavily_search(
        query=f'"{cand["name"]}" Seattle recall OR lawsuit OR closure OR violation',
        topic="news", time_range="year", max_results=8,
    )
    hits = [
        r for r in results
        if core in core_name(f"{r.get('title', '')} {r.get('content', '')}")
        and re.search(r"\b(SEATTLE|WASHINGTON|WA)\b", f"{r.get('title', '')} {r.get('content', '')}".upper())
    ]
    search_url = "https://tavily.com"
    if not hits:
        return Row("News (12 months)", NO_RECORD, f"No news in the last 12 months mentions a company with this name in Seattle/WA, as of {fmt_date(today())}.", "Tavily news search", search_url)
    details = [f"[{h.get('title', h['url'])}]({h['url']})" for h in hits[:5]]
    return Row("News (12 months)", FLAG, f"{len(hits)} news article(s) mention a company with this name in Seattle/WA. Read them to see if it's the same company.", "News articles (links below)", hits[0]["url"], details=details)


# ---------- runner ----------

CHECKS = {
    "contractor": [contractor_license, contractor_bond, contractor_insurance, contractor_mismatch],
    "supplier": [supplier_registration, supplier_recalls, supplier_news],
}

SOURCE_LINKS = {
    contractor_license: ("L&I contractor data", src.dataset_page(src.LNI_GENERAL)),
    contractor_bond: ("L&I bond data", src.dataset_page(src.LNI_BOND)),
    contractor_insurance: ("L&I insurance data", src.dataset_page(src.LNI_INSURANCE)),
    contractor_mismatch: ("L&I contractor data", src.dataset_page(src.LNI_GENERAL)),
    supplier_registration: ("WA Secretary of State", src.CCFS_URL),
    supplier_recalls: ("openFDA food enforcement", "https://open.fda.gov/apis/food/enforcement/"),
    supplier_news: ("Tavily news search", "https://tavily.com"),
}


def run_checks(partner_type: str, cand: dict, lookup: dict) -> list[Row]:
    """Runs every check in parallel. A source that errors or takes over 15 s becomes Could not check (F5.4)."""
    fns = CHECKS[partner_type]
    rows: list[Row] = []
    with ThreadPoolExecutor(max_workers=len(fns)) as pool:
        futures = [(fn, pool.submit(fn, cand, lookup)) for fn in fns]
        for fn, fut in futures:
            name, link = SOURCE_LINKS[fn]
            label = fn.__name__.split("_", 1)[1].replace("_", " ").capitalize()
            try:
                row = fut.result(timeout=src.TIMEOUT)
            except FutureTimeout:
                row = Row(label, COULD_NOT, "The source didn't answer within 15 seconds. Open it to check yourself.", name, link)
            except Exception as e:
                row = Row(label, COULD_NOT, f"We couldn't read this source ({type(e).__name__}). Open it to check yourself.", name, link)
            if row:
                rows.append(row)
    return rows
