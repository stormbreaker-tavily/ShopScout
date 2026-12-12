"""Shopfront Scout — demo app (PRD v3): F0 plan → F1 lookup → F2 confirm → F3/F4 checks → F5 card.

Run:  uv run streamlit run app/streamlit_app.py
No database: everything lives in st.session_state and is cleared on refresh.
"""

from __future__ import annotations

import re
from datetime import datetime

import streamlit as st
from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv())

import checks  # noqa: E402
from extract import COLORS, FIELDS, extract, highlight, normalize  # noqa: E402
from plan import build_plan, pick_tags  # noqa: E402
from samples import SAMPLES  # noqa: E402

st.set_page_config(page_title="Shopfront Scout", page_icon="🔎", layout="wide")

DEMO_DESCRIPTION = (
    "I'm opening a 60-seat Indian restaurant on Capitol Hill in Seattle with a tandoor oven. "
    "We'll serve beer and wine. It's a build-out of an empty retail space."
)
STATUS_STYLE = {
    checks.VERIFIED: ("#166534", "#dcfce7"),
    checks.FLAG: ("#9a3412", "#ffedd5"),
    checks.NO_RECORD: ("#374151", "#f3f4f6"),
    checks.COULD_NOT: ("#1e3a8a", "#dbeafe"),
    "To do": ("#6b21a8", "#f3e8ff"),
}

ss = st.session_state
ss.setdefault("view", "plan")
ss.setdefault("description", DEMO_DESCRIPTION)
ss.setdefault("doc", "")
ss.setdefault("ptype", "contractor")
ss.setdefault("cards", {})  # partner label -> card
for key in FIELDS:
    ss.setdefault(f"f_{key}", "")
# Streamlit deletes a widget's state when the widget isn't on screen; re-assigning keeps it across views.
for key in ["description", "doc", "ptype", *[f"f_{k}" for k in FIELDS]]:
    ss[key] = ss[key]


def badge(status: str) -> str:
    fg, bg = STATUS_STYLE.get(status, ("#111", "#eee"))
    return f'<span style="color:{fg};background:{bg};padding:2px 8px;border-radius:10px;font-size:0.8rem;font-weight:600;white-space:nowrap">{status}</span>'


def go(view: str) -> None:
    ss["view"] = view


# =====================================================================
# F0 · Opening plan
# =====================================================================

def run_plan() -> None:
    tags, method, error = pick_tags(ss["description"])
    ss.update(tags=tags, tag_method=method, tag_error=error, plan=build_plan([t["tag"] for t in tags]))


def start_partner_check(partner: dict) -> None:
    ss["ptype"] = partner["type"]
    ss["partner_label"] = partner["label"]
    ss["partner_preset_type"] = partner["type"]
    ss.pop("extracted", None)
    ss["doc"] = ""
    for key in FIELDS:
        ss[f"f_{key}"] = ""
    go("lookup")


def view_plan() -> None:
    st.title("🔎 Shopfront Scout")
    st.caption("Tell us what you're opening. We'll list the steps, the partners those steps need, and check each partner against Washington's official records.")
    st.text_area("What business are you opening?", key="description", height=90)
    st.button("Build my plan", type="primary", on_click=run_plan)

    if "tags" not in ss:
        return
    if ss["tag_method"] == "keywords":
        st.warning(f"Claude wasn't available, so keywords were used. Reason: {ss['tag_error']}")
    if ss["tags"]:
        st.markdown("**We read:** " + " · ".join(f"`{t['tag']}` ← “{t['evidence']}”" for t in ss["tags"]))

    plan = ss["plan"]
    if plan is None:
        st.info("We don't have opening rules for this business type yet. This demo covers Seattle restaurants, cafes and bars with food.")
        return

    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader(f"Your steps ({len(plan['steps'])})")
        for s in plan["steps"]:
            partner = f" · needs: **{s['partner']['label']}**" if s.get("partner") else ""
            st.markdown(
                f"{badge('To do')} **{s['title']}**<br>"
                f"<span style='font-size:0.85rem;color:#555'>{s['agency']} · <a href='{s['url']}' target='_blank'>official page</a>{partner}</span>",
                unsafe_allow_html=True,
            )
        st.caption(f"Links checked {plan['links_checked']}. Steps come from a hand-checked list; we never generate requirements.")
    with right:
        st.subheader(f"Partners you'll hire ({len(plan['partners'])})")
        for i, p in enumerate(plan["partners"]):
            with st.container(border=True):
                st.markdown(f"**{p['label']}** — {p['why']}" + (f"<br><span style='font-size:0.8rem;color:#555'>For: {p['step']}</span>" if p["step"] else ""), unsafe_allow_html=True)
                card = ss["cards"].get(p["label"])
                if card:
                    flags = sum(r.status == checks.FLAG for r in card["rows"])
                    st.markdown(f"Checked: **{card['name']}** · {flags} flag(s)")
                    if st.button("View card", key=f"view_{i}"):
                        ss["current_card"] = p["label"]
                        go("card")
                        st.rerun()
                if p["checkable"]:
                    st.button("Check this partner" if not card else "Check another", key=f"check_{i}", on_click=start_partner_check, args=(p,))
                else:
                    st.caption("Checks for this partner type aren't in the demo.")


# =====================================================================
# F1 · Partner lookup
# =====================================================================

def load_sample() -> None:
    if ss["sample"] in SAMPLES:
        ss["doc"] = SAMPLES[ss["sample"]]


def run_extract() -> None:
    text = ss["doc"].strip()
    if not text:
        return
    fields, method, error = extract(text)
    ss.update(extracted=fields, extracted_text=text, method=method, extract_error=error)
    for key, value in normalize(fields).items():
        ss[f"f_{key}"] = value


def view_lookup() -> None:
    st.button("← Back to plan", on_click=go, args=("plan",))
    st.title(f"Check your {ss.get('partner_label', 'partner').lower()}")
    left, right = st.columns(2, gap="large")

    with left:
        st.radio("Partner type", checks.PARTNER_TYPES, horizontal=True, key="ptype", format_func=str.title)
        st.markdown("**Checks that will run:**\n" + "\n".join(f"- {c}" for c in checks.CHECK_LABELS[ss["ptype"]]))
        st.subheader("Paste their quote, invoice or lease (optional)")
        st.selectbox("Load a sample", ["—"] + list(SAMPLES), key="sample", on_change=load_sample, help="Fictional documents for the demo.")
        st.text_area("Document text", key="doc", height=200)
        st.button("Extract details", on_click=run_extract, disabled=not ss["doc"].strip())

        if "extracted" in ss:
            if ss["method"] == "regex":
                st.warning(f"Claude wasn't available, so a basic pattern match was used (name and address left blank). Reason: {ss['extract_error']}")
            st.markdown(" ".join(f'<span style="background:{COLORS[k]};padding:1px 6px;border-radius:3px">{label}</span>' for k, label in FIELDS.items()), unsafe_allow_html=True)
            st.markdown(
                '<div style="border:1px solid #e5e7eb;border-radius:8px;padding:12px;font-family:monospace;font-size:0.85rem">'
                + highlight(ss["extracted_text"], ss["extracted"]) + "</div>",
                unsafe_allow_html=True,
            )
            missing = [FIELDS[k] for k, f in ss["extracted"].items() if not f.get("value")]
            if missing:
                st.caption("Not found in the text: " + ", ".join(missing))

    with right:
        st.subheader("Confirm details")
        st.caption("Name, UBI or license number — any one is enough. Edit anything we got wrong.")
        with st.form("lookup_form"):
            st.text_input("Business name", key="f_name")
            c1, c2 = st.columns(2)
            c1.text_input("UBI (9 digits)", key="f_ubi")
            c2.text_input("License #", key="f_license_no")
            st.text_input("Address", key="f_address")
            c3, c4 = st.columns(2)
            c3.text_input("Phone", key="f_phone")
            c4.text_input("Email domain", key="f_email_domain")
            submitted = st.form_submit_button("Find this company", type="primary")

        if submitted:
            fields = {k: ss[f"f_{k}"].strip() for k in FIELDS}
            ubi = re.sub(r"\D", "", fields["ubi"])
            if not (fields["name"] or fields["ubi"] or fields["license_no"]):
                st.error("Enter a business name, UBI or license number.")
            elif fields["ubi"] and len(ubi) != 9:
                st.error("A Washington UBI has 9 digits.")
            elif ss["ptype"] == "supplier" and not fields["name"]:
                st.error("For suppliers, enter the business name.")
            else:
                fields["ubi"] = ubi
                ss["lookup"] = fields
                with st.spinner("Searching official records…"):
                    try:
                        if ss["ptype"] == "contractor":
                            cands, url = checks.find_contractors(fields["ubi"], fields["license_no"], fields["name"])
                        else:
                            cands, url = checks.find_suppliers(fields["name"], fields["ubi"])
                        ss.update(candidates=cands, candidates_url=url, candidates_error=None)
                    except Exception as e:
                        ss.update(candidates=[], candidates_url=None, candidates_error=f"{type(e).__name__}: {e}")
                go("confirm")
                st.rerun()


# =====================================================================
# F2 · Confirm the company
# =====================================================================

def run_card(cand: dict) -> None:
    with st.status("Checking official records…", expanded=True) as status:
        for label in checks.CHECK_LABELS[ss["ptype"]][1:]:
            st.write(f"• {label}")
        rows = checks.run_checks(ss["ptype"], cand, ss["lookup"])
        status.update(label="Done", state="complete")
    preset_ok = ss.get("partner_preset_type") == ss["ptype"]
    label = ss["partner_label"] if preset_ok and ss.get("partner_label") else ss["ptype"].title()
    ss["cards"][label] = {
        "label": label, "type": ss["ptype"], "name": cand["name"], "ubi": cand.get("ubi", ""),
        "license_no": cand.get("license_no", ""), "checked": datetime.now().strftime("%b %d, %Y %H:%M"), "rows": rows,
    }
    ss["current_card"] = label
    go("card")
    st.rerun()


def view_confirm() -> None:
    st.button("← Edit details", on_click=go, args=("lookup",))
    st.title("Is this the company?")
    cands, err = ss.get("candidates", []), ss.get("candidates_error")
    source = "L&I contractor data (data.wa.gov)" if ss["ptype"] == "contractor" else "WA Secretary of State site (found with Tavily)"

    if err:
        st.warning(f"Could not check — we couldn't search {source}. {err}")
    elif not cands:
        st.info(f"No registered Washington business found in {source} as of {datetime.now():%b %d, %Y}.")
        if ss.get("candidates_url"):
            st.markdown(f"[Source]({ss['candidates_url']})")

    if cands:
        st.caption(f"From {source}. Pick the right one — no checks run until you confirm.")
        labels = [
            f"{c['name']} · UBI {c.get('ubi') or '—'}"
            + (f" · License {c['license_no']}" if c.get("license_no") else "")
            + (f" · {c['city'].title()}" if c.get("city") else "")
            + (f" · {c['status']}" if c.get("status") else "")
            for c in cands
        ]
        idx = st.radio("Matches", range(len(cands)), format_func=lambda i: labels[i])
        if ss.get("candidates_url"):
            st.markdown(f"[See the source]({ss['candidates_url']})")
        if st.button("Yes, check this company", type="primary"):
            run_card(cands[idx])

    if ss["ptype"] == "supplier":
        if st.button("Not listed — check using the name I entered"):
            run_card({"name": ss["lookup"]["name"], "ubi": ss["lookup"]["ubi"], "url": None})


# =====================================================================
# F5 · Partner card
# =====================================================================

def view_card() -> None:
    card = ss["cards"][ss["current_card"]]
    st.button("← Back to plan", on_click=go, args=("plan",))
    st.title(card["name"])
    meta = [card["label"], f"UBI {card['ubi'] or '—'}"]
    if card["license_no"]:
        meta.append(f"L&I license {card['license_no']}")
    meta.append(f"checked {card['checked']}")
    st.caption(" · ".join(meta))

    counts = {s: sum(r.status == s for r in card["rows"]) for s in STATUS_STYLE if s != "To do"}
    st.markdown(" ".join(f"{badge(s)} {n}" for s, n in counts.items() if n), unsafe_allow_html=True)
    st.write("")

    for r in card["rows"]:
        with st.container(border=True):
            c1, c2 = st.columns([1, 5])
            c1.markdown(badge(r.status), unsafe_allow_html=True)
            c2.markdown(f"**{r.check}** — {r.sentence}")
            c2.markdown(
                f"<span style='font-size:0.8rem;color:#555'>Source: <a href='{r.source_url}' target='_blank'>{r.source_name}</a> · retrieved {r.retrieved_at}</span>",
                unsafe_allow_html=True,
            )
            if r.details:
                with c2.expander("Details"):
                    for d in r.details:
                        st.markdown(f"- {d}")

    st.subheader("Documents to ask for")
    st.markdown("\n".join(f"- {d}" for d in checks.DOCUMENTS[card["type"]]))
    st.divider()
    st.caption("Public records, not a background check or a recommendation. Statuses come from fixed rules; check the linked source before you act.")


# =====================================================================

with st.sidebar:
    st.markdown("### Shopfront Scout")
    steps = {"plan": "1 · Opening plan", "lookup": "2 · Partner lookup", "confirm": "3 · Confirm company", "card": "4 · Partner card"}
    for k, label in steps.items():
        st.markdown(f"**→ {label}**" if ss["view"] == k else label)
    st.divider()
    st.caption("Demo: nothing is saved. Refreshing the page clears it.")

{"plan": view_plan, "lookup": view_lookup, "confirm": view_confirm, "card": view_card}[ss["view"]]()
