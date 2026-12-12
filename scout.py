"""
Shopfront Scout engine: Tavily REST API (search + extract) -> Claude -> cited JSON items.

Keys: TAVILY_API_KEY comes from the server environment / Streamlit secrets.
The Anthropic key is supplied per user via set_api_key() (kept per session, never stored);
ANTHROPIC_API_KEY in the environment is only a local-development fallback.
"""
import contextvars
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor

import anthropic
import requests

TAVILY_URL = "https://api.tavily.com"
MODEL = "claude-sonnet-5-5"  # Sonnet always, no override

GOV = ["seattle.gov", "kingcounty.gov", "dor.wa.gov", "bls.wa.gov", "sos.wa.gov",
       "lni.wa.gov", "commerce.wa.gov", "sba.gov", "irs.gov", "wa.gov"]
VET_OFFICIAL = ["lni.wa.gov", "sos.wa.gov", "atg.wa.gov", "dor.wa.gov", "bbb.org"]

# Per-session Anthropic key. A ContextVar (not a global) so concurrent Streamlit
# sessions on one server never see each other's key.
_api_key = contextvars.ContextVar("anthropic_api_key", default=None)


def set_api_key(key):
    _api_key.set((key or "").strip() or None)


def has_api_key():
    return bool(_api_key.get() or os.environ.get("ANTHROPIC_API_KEY"))


def claude():
    return anthropic.Anthropic(api_key=_api_key.get() or os.environ.get("ANTHROPIC_API_KEY"))


# ---------------------------------------------------------------- Tavily REST
def _post(endpoint, payload, timeout=40):
    key = os.environ.get("TAVILY_API_KEY")
    if not key:
        raise RuntimeError("TAVILY_API_KEY is not set")
    r = requests.post(
        f"{TAVILY_URL}/{endpoint}",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json=payload,
        timeout=timeout,
    )
    if not r.ok:  # keep Tavily's own explanation (bad key, bad parameter, quota)
        raise RuntimeError(f"Tavily HTTP {r.status_code}: {r.text[:200]}")
    return r.json()


def tavily_search(query, domains=None, time_range=None, topic="general",
                  exact=False, n=5):
    payload = {"query": query, "max_results": n, "search_depth": "basic", "topic": topic}
    if topic == "general":
        payload["country"] = "united states"
    if domains:
        payload["include_domains"] = domains
    if time_range:
        payload["time_range"] = time_range
    if exact:
        payload["exact_match"] = True
    try:
        return _post("search", payload).get("results", [])
    except Exception as e:
        if exact:  # exact_match isn't in the SDK reference; fall back to a plain search
            payload.pop("exact_match", None)
            try:
                return _post("search", payload).get("results", [])
            except Exception as e2:
                e = e2
        return [{"_error": f"search failed for '{query}': {e}"}]


def tavily_extract(urls, query=None):
    if not urls:
        return {}, []
    payload = {"urls": urls[:5], "extract_depth": "basic", "format": "markdown"}
    if query:
        payload["query"] = query
        payload["chunks_per_source"] = 3
    try:
        res = _post("extract", payload, timeout=60)
        pages = {r["url"]: (r.get("raw_content") or "")[:3500] for r in res.get("results", [])}
        return pages, res.get("failed_results", [])
    except Exception as e:
        return {}, [{"url": u, "error": str(e)} for u in urls]


# ---------------------------------------------------------------- pipeline
def gather(plan, extract_query=None, extract_top=4, extra_urls=None):
    """plan = list of dicts: {q, domains?, time_range?, exact?, topic?}"""
    with ThreadPoolExecutor(max_workers=6) as ex:
        batches = list(ex.map(
            lambda p: tavily_search(p["q"], p.get("domains"), p.get("time_range"),
                                    p.get("topic", "general"), p.get("exact", False)),
            plan))
    errors, seen, results = [], set(), []
    for batch in batches:
        for r in batch:
            if "_error" in r:
                errors.append(r["_error"])
            elif r.get("url") and r["url"] not in seen:
                seen.add(r["url"])
                results.append(r)
    results.sort(key=lambda r: r.get("score", 0), reverse=True)
    to_extract = (extra_urls or []) + [r["url"] for r in results[:extract_top]]
    pages, failed = tavily_extract(to_extract, extract_query)

    sources = []
    for u in extra_urls or []:
        sources.append({"title": u, "url": u, "text": pages.get(u, "")})
    for r in results[:8]:
        sources.append({"title": r.get("title") or r["url"], "url": r["url"],
                        "text": pages.get(r["url"]) or r.get("content", "")})
    sources = [s for s in sources if s["text"]]
    return sources, failed, errors


SYSTEM = """You are Shopfront Scout, helping a first-time Seattle small business founder.
Use ONLY the numbered sources. Never invent names, numbers, dates, rules or records.
If a source does not state something, write "Not stated".
Write for a busy founder: plain words, no jargon.
- summary: ONE sentence, max 20 words.
- title: max 6 words.
- detail: max 18 words, one sentence.
Every item must cite one source number. Return ONLY valid JSON, no prose:
{"summary": "...", "items": [{"title": "...", "detail": "...",
 "status": "<one of the allowed statuses>", "source": <number>}]}"""


def _parse_json(text):
    """Find the first JSON object in Claude's reply, tolerating code fences and extra prose."""
    text = re.sub(r"```(?:json)?", "", text)
    dec = json.JSONDecoder()
    for m in re.finditer(r"\{", text):
        try:
            obj, _ = dec.raw_decode(text[m.start():])
            if isinstance(obj, dict) and ("items" in obj or "summary" in obj):
                return obj
        except json.JSONDecodeError:
            continue
    # last resort: drop trailing commas and retry
    try:
        cleaned = re.sub(r",\s*([}\]])", r"\1", text[text.index("{"):text.rindex("}") + 1])
        return json.loads(cleaned)
    except Exception:
        return {}


def ask(task, statuses, sources, max_items=6):
    if not sources:
        return {"summary": "No usable sources found.", "items": []}
    numbered = "\n\n".join(
        f"[{i+1}] {s['title']} ({s['url']})\n{s['text'][:2500]}" for i, s in enumerate(sources))
    msg = (f"Task: {task}\nAllowed statuses: {', '.join(statuses)}\n"
           f"Max {max_items} items.\n\nSources:\n{numbered}")
    data = {}
    for attempt in range(2):
        note = "" if attempt == 0 else (
            "\n\nYour last reply was not valid JSON. Reply with ONLY the JSON object. "
            "Use straight double quotes, escape any quote inside text, no trailing commas.")
        resp = claude().messages.create(model=MODEL, max_tokens=3000, system=SYSTEM,
                                        messages=[{"role": "user", "content": msg + note}])
        text = "".join(b.text for b in resp.content if b.type == "text")
        data = _parse_json(text)
        if data.get("items") or data.get("summary"):
            break
    data.setdefault("summary", "")
    data.setdefault("items", [])
    # Citation guard: an item must cite a source we actually fetched. The only item
    # allowed without a link is an explicit "No record found".
    kept = []
    for it in data["items"]:
        n = it.get("source")
        if isinstance(n, int) and 1 <= n <= len(sources):
            it["url"] = sources[n - 1]["url"]
            kept.append(it)
        elif it.get("status") == "No record found":
            kept.append(it)
    data["dropped"] = len(data["items"]) - len(kept)
    data["items"] = kept
    return data


def section(task, statuses, plan, extract_query=None, extra_urls=None, max_items=6):
    sources, failed, errors = gather(plan, extract_query, extra_urls=extra_urls)
    data = ask(task, statuses, sources, max_items)
    data["sources"] = [{"title": s["title"], "url": s["url"]} for s in sources]
    data["failed"] = failed
    data["errors"] = errors
    return data


# ---------------------------------------------------------------- Step 1: Explore
def startup_costs(biz):
    return section(
        f"List the main startup costs and typical profit margin for opening a {biz}, "
        "only as ranges the sources state. Title = cost item, detail = range and context.",
        ["Cost", "Margin", "Tip"],
        [{"q": f"cost to open a {biz} startup costs breakdown"},
         {"q": f"{biz} profit margin typical"},
         {"q": f"how to start a {biz} costs", "domains": ["sba.gov"]}],
        extract_query=f"{biz} startup costs profit margin")


def neighborhood(biz, hood):
    return section(
        f"Assess {hood}, Seattle for opening a {biz}: similar businesses already there, "
        "recent openings/closures, development or foot-traffic news. Title = finding.",
        ["Opportunity", "Competition", "Watch"],
        [{"q": f"{biz} {hood} Seattle"},
         {"q": f"{hood} Seattle new businesses openings closures", "time_range": "year"},
         {"q": f"{hood} Seattle development news", "topic": "news", "time_range": "year"}],
        extract_query=f"{biz} {hood}")


def legal_overview(biz):
    return section(
        f"Give a short overview of what's legally involved in opening a {biz} in Seattle. "
        "Title = requirement name.",
        ["Required", "Depends", "Check"],
        [{"q": f"open a {biz} in Seattle license permits", "domains": GOV}],
        extract_query=f"{biz} license permit Seattle")


def money_available(biz):
    return section(
        f"List grants, loans and city/state programs a new {biz} in Seattle could apply for. "
        "Title = program name. Detail = who qualifies and the deadline if stated. "
        "Status: Open only if the source says applications are open now; Closed if it says "
        "closed; otherwise Check deadline.",
        ["Open", "Check deadline", "Closed"],
        [{"q": "Seattle small business grant loan program 2026",
          "domains": ["seattle.gov", "kingcounty.gov", "commerce.wa.gov", "sba.gov", "wa.gov"]},
         {"q": f"Seattle {biz} small business grant applications open", "time_range": "year"},
         {"q": "Seattle Office of Economic Development small business funding",
          "domains": ["seattle.gov"]}],
        extract_query="grant loan eligibility deadline apply small business")


def local_competition(biz, hood):
    return section(
        f"Profile existing {biz}s in or near {hood}, Seattle. Title = business name exactly "
        "as in the source. Detail = what they're known for and prices if stated. "
        "Add one final item titled 'Gap you could fill' with status Opportunity, based only "
        "on what the sources show is missing.",
        ["Competitor", "Opportunity"],
        [{"q": f"best {biz} {hood} Seattle"},
         {"q": f"{biz} {hood} Seattle menu prices"},
         {"q": f"new {biz} opening {hood} Seattle", "time_range": "year"}],
        extract_query=f"{biz} {hood} menu prices known for",
        max_items=6)


DEFAULT_PARTNERS = {
    "cafe": ["Coffee roaster", "Espresso machine & equipment supplier", "Build-out contractor",
             "Commercial real estate broker", "Bakery / pastry wholesaler", "Dairy & milk supplier",
             "POS system", "Business insurance", "Accountant / bookkeeper"],
}


def partners_needed(biz):
    return section(
        f"List the kinds of vendors, suppliers and professionals a founder must line up to open "
        f"a {biz}. Title = partner type (e.g. 'Coffee roaster'), detail = what they provide and "
        "why it matters. Status = when you need them.",
        ["Before lease", "Before build-out", "Before opening", "Ongoing"],
        [{"q": f"vendors and suppliers needed to open a {biz}"},
         {"q": f"{biz} startup equipment and supplier checklist"},
         {"q": f"professionals to hire when opening a {biz} contractor insurance accountant"}],
        extract_query=f"{biz} suppliers vendors equipment contractor insurance",
        max_items=8)


def find_vendors(biz, partner_type, query="", city="Seattle"):
    q = query.strip() or f"{partner_type} {city}"
    data = section(
        f"Find specific, real businesses that serve as '{partner_type}' for a new {biz} in "
        f"{city}. Title = the business name exactly as written in the source. Detail = what "
        "they offer a new cafe. Only include businesses named in the sources; skip directories, "
        "listicles' own brand, and generic advice. Status: Local = based in the Seattle area.",
        ["Local", "Regional", "National"],
        [{"q": f"wholesale {q} for {biz}s"},
         {"q": f"{q} for {biz} businesses"},
         {"q": f"best {partner_type} {city} {biz}"}],
        extract_query=f"{partner_type} {city} wholesale",
        max_items=6)
    return data


# ---------------------------------------------------------------- Step 2: Launch
def compliance_checklist(biz, hood=""):
    return section(
        f"Build an ordered step-by-step compliance checklist to legally open a {biz} "
        f"in Seattle{(' (' + hood + ')') if hood else ''}. Each item: title = step, "
        "detail = what to do, who issues it, fee or timeline only if stated. "
        "If two sources state DIFFERENT fees or timelines for the same step, add that step "
        "with status 'Sources disagree' and name both figures and which source is newer.",
        ["Required", "Depends", "Check", "Sources disagree"],
        [{"q": "Seattle business license tax certificate how to apply", "domains": GOV},
         {"q": f"King County food business permit plan review {biz}", "domains": GOV},
         {"q": "Washington state business license registration new business", "domains": GOV},
         {"q": f"{biz} permit requirements Seattle", "domains": GOV},
         {"q": f"King County public health permit {biz}", "domains": GOV}],
        extract_query=f"steps license permit requirements fee {biz}",
        max_items=8,
        extra_urls=[FOOD_HANDBOOK] if any(w in biz.lower() for w in FOOD_WORDS) else None)


FOOD_HANDBOOK = ("https://seattle.gov/economic-development/start-a-business/"
                 "food-business-handbook/permits")
FOOD_WORDS = ["cafe", "café", "coffee", "bakery", "restaurant", "food", "deli", "bar", "tea"]


OFFICIAL_LOOKUPS = [
    {"title": "WA Secretary of State business search (registration status)",
     "url": "https://ccfs.sos.wa.gov/#/BusinessSearch"},
    {"title": "WA Dept. of Revenue business lookup (license / UBI)",
     "url": "https://secure.dor.wa.gov/gteunauth/_/#1"},
    {"title": "WA L&I contractor verify (license, bond, insurance)",
     "url": "https://secure.lni.wa.gov/verify/"},
]


def vet_partner(name, role, website="", city="Seattle"):
    plan = [
        {"q": f'"{name}" {city}', "exact": True},
        {"q": f'"{name}" {city} complaint OR lawsuit OR settlement', "exact": True},
        {"q": f'"{name}" license registration', "domains": VET_OFFICIAL, "exact": True},
        {"q": f'"{name}" {city}', "topic": "news", "exact": True},
    ]
    who = f"'{name}' ({role}, {city}{', website ' + website if website else ''})"
    data = section(
        f"Due-diligence check on {who}, which a new Seattle cafe is about to sign with.\n"
        "STEP 1 IDENTITY: Several businesses may share this name. Decide which sources are about "
        f"THIS business (match name AND {city} area, address, or website). Ignore every source "
        "about a different business, a transit system, or an unrelated product. In 'summary', "
        "say how many different businesses share the name and which one you checked.\n"
        "STEP 2 CHECKS, using only same-business sources: identity/how long operating, "
        "license or registration records, complaints, lawsuits or AG actions, and whether "
        "website claims (licensed, insured, bonded) are backed by records. State facts only "
        "('record found: ...'); never call them a scam. If a check has no same-business "
        "source, add an item with status 'No record found'.",
        ["Verified", "Check this", "No record found"],
        plan,
        extract_query=f"{name} {city} license insured complaint",
        extra_urls=[website] if website else None)
    data["lookups"] = OFFICIAL_LOOKUPS
    return data


def run_parallel(jobs):
    """jobs = {label: (fn, args)} -> {label: result}"""
    with ThreadPoolExecutor(max_workers=len(jobs) or 1) as ex:
        # each worker runs in a copy of this session's context so it sees the user's key
        futs = {k: ex.submit(contextvars.copy_context().run, fn, *args)
                for k, (fn, args) in jobs.items()}
        out = {}
        for k, f in futs.items():
            try:
                out[k] = f.result()
            except Exception as e:
                out[k] = {"summary": f"This section failed: {e}", "items": [],
                          "sources": [], "failed": [], "errors": [str(e)]}
        return out


if __name__ == "__main__":
    import sys
    biz = sys.argv[1] if len(sys.argv) > 1 else "cafe"
    print(json.dumps(compliance_checklist(biz), indent=2)[:3000])
