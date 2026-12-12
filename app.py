"""Shopfront Scout: from cafe idea to open doors.  Run: streamlit run app.py"""
import html
import os

import streamlit as st

import scout

st.set_page_config(page_title="Shopfront Scout", page_icon="☕", layout="wide")

# ---------------------------------------------------------------- styling
STATUS_COLORS = {
    # checklist / rules
    "Required": ("#FDE8E4", "#B23A24"), "Depends": ("#FFF4DC", "#9A6A00"),
    "Check": ("#E6EEF8", "#2F5D8F"), "Sources disagree": ("#C8553D", "#FFFFFF"),
    # money
    "Open": ("#E3F4EA", "#1F7A4D"), "Check deadline": ("#FFF4DC", "#9A6A00"),
    "Closed": ("#EEEEEE", "#555555"),
    "Competitor": ("#F3ECE6", "#6B4A35"),
    # vetting
    "Verified": ("#E3F4EA", "#1F7A4D"), "Check this": ("#FFF4DC", "#9A6A00"),
    "No record found": ("#EEEEEE", "#555555"),
    # costs
    "Cost": ("#F3ECE6", "#6B4A35"), "Margin": ("#E3F4EA", "#1F7A4D"), "Tip": ("#E6EEF8", "#2F5D8F"),
    # neighborhoods
    "Opportunity": ("#E3F4EA", "#1F7A4D"), "Competition": ("#FDE8E4", "#B23A24"),
    "Watch": ("#FFF4DC", "#9A6A00"),
    # partners
    "Before lease": ("#F3E8FA", "#6B3FA0"), "Before build-out": ("#E6EEF8", "#2F5D8F"),
    "Before opening": ("#FFF4DC", "#9A6A00"), "Ongoing": ("#EEEEEE", "#555555"),
    # vendors
    "Local": ("#E3F4EA", "#1F7A4D"), "Regional": ("#E6EEF8", "#2F5D8F"),
    "National": ("#EEEEEE", "#555555"),
}

st.markdown("""
<style>
  .stApp { background: #FBF7F2; }
  .block-container { padding-top: 1.5rem; max-width: 1200px; }
  .hero { background: linear-gradient(120deg, #3B2A20 0%, #6B4A35 60%, #C8553D 140%);
          color: #FFF; border-radius: 18px; padding: 28px 32px; margin-bottom: 18px; }
  .hero h1 { color: #FFF; font-size: 2.1rem; margin: 0 0 4px 0; }
  .hero p { color: #F3E7DC; font-size: 1.05rem; margin: 0; }
  .chips { margin-top: 14px; }
  .chip { display: inline-block; background: rgba(255,255,255,.15); color: #FFF;
          border: 1px solid rgba(255,255,255,.3); border-radius: 999px;
          padding: 3px 12px; font-size: .8rem; margin-right: 6px; }
  .sec { display: flex; gap: 12px; align-items: flex-start; margin: 18px 0 10px 0; }
  .sec-icon { font-size: 1.5rem; background: #FFF; border: 1px solid #EADFD4;
              border-radius: 12px; width: 44px; height: 44px; display: flex;
              align-items: center; justify-content: center; flex-shrink: 0; }
  .sec-title { font-weight: 700; font-size: 1.15rem; color: #3B2A20; }
  .sec-sum { color: #6B5B50; font-size: .92rem; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
  .card { background: #FFF; border: 1px solid #EADFD4; border-radius: 14px; padding: 14px 16px;
          box-shadow: 0 1px 2px rgba(59,42,32,.05); height: 100%; }
  .card-top { display: flex; justify-content: space-between; align-items: center;
              margin-bottom: 8px; }
  .pill { border-radius: 999px; padding: 2px 10px; font-size: .72rem; font-weight: 600; }
  .src { font-size: .75rem; color: #8A776A !important; text-decoration: none; }
  .src:hover { color: #C8553D !important; }
  .card-title { font-weight: 650; color: #3B2A20; font-size: .98rem; margin-bottom: 4px; }
  .card-detail { color: #4E4038; font-size: .88rem; line-height: 1.35; }
  .step { display: flex; gap: 14px; background: #FFF; border: 1px solid #EADFD4;
          border-radius: 14px; padding: 12px 16px; margin-bottom: 8px; align-items: flex-start; }
  .num { background: #3B2A20; color: #FFF; border-radius: 999px; min-width: 28px; height: 28px;
         display: flex; align-items: center; justify-content: center; font-weight: 700; }
  .hint { color: #8A776A; font-size: .85rem; }
  .stTabs [data-baseweb="tab"] { font-size: 1.05rem; font-weight: 600; }
  div.stButton > button[kind="primary"] { background: #C8553D; border: none; }
  div.stButton > button[kind="primary"]:hover { background: #A9442F; }
</style>
""", unsafe_allow_html=True)


def esc(x):
    return html.escape(str(x or ""))


def domain(url):
    try:
        return url.split("/")[2].replace("www.", "")
    except Exception:
        return ""


def pill(status):
    bg, fg = STATUS_COLORS.get(status, ("#EEEEEE", "#555555"))
    return f'<span class="pill" style="background:{bg};color:{fg}">{esc(status)}</span>'


def card_html(it):
    url = it.get("url", "")
    new = ' <span class="pill" style="background:#C8553D;color:#FFF">New</span>' if it.get("new") else ""
    src = f'<a class="src" href="{esc(url)}" target="_blank">{esc(domain(url))} ↗</a>' if url else ""
    return (f'<div class="card"><div class="card-top"><span>{pill(it.get("status", ""))}{new}</span>{src}</div>'
            f'<div class="card-title">{esc(it.get("title"))}</div>'
            f'<div class="card-detail">{esc(it.get("detail"))}</div></div>')


def header(icon, title, summary=""):
    st.markdown(f'<div class="sec"><div class="sec-icon">{icon}</div><div>'
                f'<div class="sec-title">{esc(title)}</div>'
                f'<div class="sec-sum">{esc(summary)}</div></div></div>', unsafe_allow_html=True)


def sources_note(data):
    srcs, failed = data.get("sources", []), data.get("failed") or []
    label = f"{len(srcs)} sources" + (f" · couldn't read {len(failed)}" if failed else "")
    errs = list(dict.fromkeys(data.get("errors") or []))
    if errs and not srcs:
        st.warning("Search failed: " + errs[0][:300])
    with st.expander(label):
        for e in errs[:3]:
            st.markdown(f"⚠️ {e[:300]}")
        for i, s in enumerate(srcs, 1):
            st.markdown(f"{i}. [{s['title']}]({s['url']})")
        for f in failed:
            st.markdown(f"⚠️ Couldn't read {f.get('url')}")


def cards(icon, title, data):
    header(icon, title, data.get("summary", ""))
    items = data.get("items", [])
    if not items:
        st.markdown('<div class="hint">Nothing solid found in the sources.</div>',
                    unsafe_allow_html=True)
    else:
        st.markdown('<div class="grid">' + "".join(card_html(i) for i in items) + "</div>",
                    unsafe_allow_html=True)
    sources_note(data)


def steps(icon, title, data):
    header(icon, title, data.get("summary", ""))
    for n, it in enumerate(data.get("items", []), 1):
        url = it.get("url", "")
        src = f'<a class="src" href="{esc(url)}" target="_blank">{esc(domain(url))} ↗</a>' if url else ""
        st.markdown(
            f'<div class="step"><div class="num">{n}</div><div style="flex:1">'
            f'<div class="card-top"><div class="card-title">{esc(it.get("title"))}</div>'
            f'<div>{pill(it.get("status", ""))} &nbsp;{src}</div></div>'
            f'<div class="card-detail">{esc(it.get("detail"))}</div></div></div>',
            unsafe_allow_html=True)
    sources_note(data)


def vet_block(name, role, site):
    cache = st.session_state.setdefault("vet_cache", {})
    key = (name, role, site)
    if key not in cache:
        with st.spinner(f"Checking public records for {name}..."):
            cache[key] = scout.vet_partner(name, role, site)
    data = cache[key]
    cards("🔎", f"Background check: {name}", data)
    links = " · ".join(f"[{l['title'].split(' (')[0]}]({l['url']})" for l in data.get("lookups", []))
    st.markdown(f'<div class="hint">Confirm on the official registries: </div>',
                unsafe_allow_html=True)
    st.markdown(links)


# ---------------------------------------------------------------- layout
st.markdown("""
<div class="hero">
  <h1>☕ Shopfront Scout</h1>
  <p>From café idea to open doors — live, cited research for Seattle founders.</p>
  <div class="chips"><span class="chip">Live web research</span>
  <span class="chip">Official sources first</span><span class="chip">Every line cited</span>
  <span class="chip">Claude + Tavily</span></div>
</div>""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("### Your idea")
    biz = st.text_input("What are you opening?", "cafe")
    hoods = st.text_input("Neighborhoods you're considering", "Ballard, Fremont")
    st.markdown("### Your Anthropic API key")
    st.text_input("Anthropic API key", type="password", key="anthropic_key",
                  placeholder="sk-ant-...", label_visibility="collapsed",
                  help="Used only for your session to call Claude (Sonnet). "
                       "Never stored or logged.")
    st.markdown('<div class="hint">Get a key at console.anthropic.com. '
                'Information from public sources, not legal or financial advice. '
                'Vendors shown are search results, not endorsements.</div>',
                unsafe_allow_html=True)

# Keys: the user's Anthropic key is per session; the Tavily key is a server secret.
scout.set_api_key(st.session_state.get("anthropic_key"))
if not os.environ.get("TAVILY_API_KEY"):
    try:
        os.environ["TAVILY_API_KEY"] = st.secrets["TAVILY_API_KEY"]
    except Exception:
        pass
if not os.environ.get("TAVILY_API_KEY"):
    st.error("The server has no TAVILY_API_KEY. Add it to Streamlit secrets or .env.")
    st.stop()
if not scout.has_api_key():
    st.info("Paste your Anthropic API key in the sidebar to start. "
            "It stays in your browser session and is never stored.")
    st.stop()

plan_tab, open_tab = st.tabs(["① Plan it — is this a good idea?",
                              "② Open it — who to hire and what to file"])

# ---------------- Plan
with plan_tab:
    st.markdown('<div class="hint">Costs, the right neighborhood, and who you will need '
                'to work with — before you sign anything.</div>', unsafe_allow_html=True)
    if st.button("Research my idea", type="primary"):
        hood_list = [h.strip() for h in hoods.split(",") if h.strip()][:3]
        jobs = {"costs": (scout.startup_costs, (biz,)),
                "money": (scout.money_available, (biz,)),
                "partners": (scout.partners_needed, (biz,)),
                "legal": (scout.legal_overview, (biz,))}
        if hood_list:
            jobs["competition"] = (scout.local_competition, (biz, hood_list[0]))
        for h in hood_list:
            jobs[f"hood:{h}"] = (scout.neighborhood, (biz, h))
        with st.spinner("Searching the live web with Tavily..."):
            new_res = scout.run_parallel(jobs)
        old = st.session_state.get("plan")
        if old:  # re-run: mark what wasn't in the previous run
            for k, d in new_res.items():
                seen = {i.get("title") for i in (old.get(k) or {}).get("items", [])}
                for it in d.get("items", []):
                    it["new"] = it.get("title") not in seen
        st.session_state["plan"] = new_res
    res = st.session_state.get("plan")
    if res:
        allitems = [i for d in res.values() for i in d.get("items", [])]
        stats = [("sources read", sum(len(d.get("sources", [])) for d in res.values())),
                 ("programs open now", len([i for i in res.get("money", {}).get("items", [])
                                            if i.get("status") == "Open"])),
                 ("competitors found", len([i for i in res.get("competition", {}).get("items", [])
                                            if i.get("status") == "Competitor"])),
                 ("new since last run", len([i for i in allitems if i.get("new")]))]
        st.markdown('<div class="chips">' + "".join(
            f'<span class="chip" style="background:#3B2A20"><b>{n}</b> {esc(l)}</span>'
            for l, n in stats) + "</div>", unsafe_allow_html=True)
        cards("💵", "What it costs & what you can earn", res["costs"])
        hood_keys = [k for k in res if k.startswith("hood:")]
        if hood_keys:
            header("📍", "Where to open", "Side-by-side, from recent local sources.")
            cols = st.columns(len(hood_keys))
            for col, k in zip(cols, hood_keys):
                with col:
                    d = res[k]
                    st.markdown(f"**{k.split(':', 1)[1]}**  \n"
                                f'<span class="hint">{esc(d.get("summary"))}</span>',
                                unsafe_allow_html=True)
                    st.markdown('<div class="grid">'
                                + "".join(card_html(i) for i in d.get("items", [])[:4])
                                + "</div>", unsafe_allow_html=True)
                    sources_note(d)
        if "competition" in res:
            first = [h.strip() for h in hoods.split(",") if h.strip()][0]
            cards("🏪", f"Who you're up against in {first}", res["competition"])
        cards("💰", "Money available now", res["money"])
        cards("🤝", "Who you'll work with", res["partners"])
        cards("⚖️", "Rules at a glance", res["legal"])

# ---------------- Open
with open_tab:
    # A. Find vendors
    header("🛒", "Find vendors", "Pick what you need, or search for something specific.")
    plan_partners = [i["title"] for i in
                     (st.session_state.get("plan") or {}).get("partners", {}).get("items", [])]
    options = plan_partners or scout.DEFAULT_PARTNERS.get(biz.lower(), scout.DEFAULT_PARTNERS["cafe"])
    c1, c2, c3 = st.columns([2, 3, 1])
    ptype = c1.selectbox("I need a…", options)
    query = c2.text_input("Or search", placeholder="e.g. organic oat milk distributor")
    c3.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    if c3.button("Find", type="primary", use_container_width=True):
        with st.spinner(f"Finding {query or ptype} options in Seattle..."):
            st.session_state["vendors"] = (ptype, scout.find_vendors(biz, ptype, query))
            st.session_state.pop("vet_target", None)
    if st.session_state.get("vendors"):
        vtype, vdata = st.session_state["vendors"]
        st.markdown(f'<div class="sec-sum">{esc(vdata.get("summary"))}</div>',
                    unsafe_allow_html=True)
        items = vdata.get("items", [])
        cols = st.columns(3)
        for i, it in enumerate(items):
            with cols[i % 3]:
                st.markdown(card_html(it), unsafe_allow_html=True)
                if st.button(f"Run background check", key=f"vet_{i}", use_container_width=True):
                    st.session_state["vet_target"] = (it.get("title"), vtype, "")
        if not items:
            st.markdown('<div class="hint">No specific businesses found — try the search box.</div>',
                        unsafe_allow_html=True)
        sources_note(vdata)

    # B. Vet a partner
    header("🔎", "Background check", "Before you sign: registration, complaints, lawsuits, "
           "and whether their claims hold up.")
    c1, c2, c3, c4 = st.columns([2, 1.3, 2, 1])
    name = c1.text_input("Business name", placeholder="e.g. Monorail Espresso")
    role = c2.selectbox("Role", ["coffee roaster", "build-out contractor", "equipment supplier",
                                 "landlord", "supplier", "vendor"])
    site = c3.text_input("Their website (optional)")
    c4.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    if c4.button("Check", type="primary", use_container_width=True) and name:
        st.session_state["vet_target"] = (name, role, site)
    if st.session_state.get("vet_target"):
        vet_block(*st.session_state["vet_target"])

    # C. Checklist
    header("✅", "Your opening checklist", "Every step from official city, county and state pages.")
    hood = st.text_input("Your neighborhood", (hoods.split(",")[0] or "Ballard").strip())
    if st.button("Build my checklist", type="primary"):
        with st.spinner("Reading official .gov pages..."):
            st.session_state["checklist"] = scout.compliance_checklist(biz, hood)
    if st.session_state.get("checklist"):
        steps("📋", "Steps to open legally", st.session_state["checklist"])
