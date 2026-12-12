{
  const SECTIONS = ["money", "compliance", "competitors", "supply"];
  const TITLES = {money: "Money available now", compliance: "What the city requires", competitors: "Competitor moves", supply: "Cost and supply alerts"};
  const STAGES = {before_lease: "Before the lease", register: "Register the business", health: "Health permit", build_out: "Build-out, hood and fire", alcohol: "Beer and wine", hiring: "Hiring"};
  const STAGE_ORDER = Object.keys(STAGES);
  const DEMO = {
    business_type: "restaurant", cuisine: "Indian (tandoor)", address: "Capitol Hill, Seattle, WA", seats: 60,
    serves_alcohol: "beer_wine", competitors: ["Annapurna Cafe Seattle", "Nirmal's Seattle", "Taste of India Seattle"],
    supplies: ["basmati rice", "ghee", "paneer", "chicken", "cooking oil"], stage: "pre_lease",
  };

  const $ = (id) => document.getElementById(id);
  let briefId = null, es = null, state = null;

  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = String(text);
    return n;
  };

  function fillForm(p) {
    $("business_type").value = p.business_type || "";
    $("cuisine").value = p.cuisine || "";
    $("address").value = p.address || "";
    $("seats").value = p.seats ?? "";
    $("serves_alcohol").value = p.serves_alcohol || "none";
    $("competitors").value = (p.competitors || []).join("\n");
    $("supplies").value = (p.supplies || []).join(", ");
    $("stage").value = p.stage || "pre_lease";
  }

  function readForm() {
    const seats = parseInt($("seats").value, 10);
    return {
      business_type: $("business_type").value.trim() || "restaurant",
      cuisine: $("cuisine").value.trim() || null,
      address: $("address").value.trim() || "Seattle, WA",
      seats: Number.isFinite(seats) ? seats : null,
      serves_alcohol: $("serves_alcohol").value,
      competitors: $("competitors").value.split("\n").map(s => s.trim()).filter(Boolean).slice(0, 5),
      supplies: $("supplies").value.split(",").map(s => s.trim()).filter(Boolean).slice(0, 8),
      stage: $("stage").value,
    };
  }

  function reset() {
    state = {findings: {money: [], compliance: [], competitors: [], supply: []}, summary: null, errors: {}};
    for (const s of SECTIONS) {
      const card = $("card-" + s);
      card.classList.remove("busy", "err");
      card.querySelector(".state").textContent = "Waiting";
      const rows = card.querySelector(".rows");
      rows.replaceChildren(el("p", "empty", "Starting…"));
    }
    for (const id of ["s-fees", "s-time", "s-prog", "s-alerts", "s-conf"]) $(id).textContent = "—";
    $("s-conf-wrap").classList.remove("hot");
    $("s-first").textContent = "";
  }

  const money = (n) => (n == null || isNaN(n)) ? "—" : "$" + Math.round(Number(n)).toLocaleString("en-US");
  const domain = (u) => { try { return new URL(u).hostname.replace(/^www\./, ""); } catch { return "source"; } };

  function sourceChips(sources) {
    const box = el("div", "chips");
    for (const s of sources || []) {
      const a = el("a", "chip" + (s.is_official ? " off" : ""), domain(s.url) + (s.date ? " · " + s.date : "") + (s.is_official ? " · official" : ""));
      if (/^https?:\/\//i.test(s.url || "")) { a.href = s.url; a.target = "_blank"; a.rel = "noopener"; }
      if (s.title) a.title = s.title;
      box.append(a);
    }
    return box;
  }

  function metaLine(section, f) {
    const m = el("div", "meta");
    const add = (label, v) => { if (v == null || v === "" || (Array.isArray(v) && !v.length)) return; const s = el("span"); s.append(el("b", null, label + ": "), document.createTextNode(Array.isArray(v) ? v.join(", ") : String(v))); m.append(s); };
    if (section === "money") { add("Amount", f.amount); add("Deadline", f.deadline); add("Status", f.status); add("Who", f.who); }
    if (section === "compliance") { add("Fee", f.fee_usd != null ? money(f.fee_usd) + (f.fee_note ? " " + f.fee_note : "") : f.fee_note); add("Time", f.time_estimate); add("Agency", f.agency); }
    if (section === "competitors") { add("Prices", f.price_range); add("Items", (f.items || []).slice(0, 5)); add("Promos", f.promos); }
    return m.childNodes.length ? m : null;
  }

  function row(section, f) {
    const r = el("div", "row");
    const h = el("div", "hl", f.headline || "(untitled)");
    for (const fl of f.flags || []) h.append(el("span", "badge " + fl, fl.replace("_", " ")));
    if (section === "supply" && f.kind) h.append(el("span", "badge " + (f.severity || "low"), f.kind.replace("_", " ") + " · " + (f.severity || "low")));
    r.append(h);
    if (f.detail) r.append(el("p", "detail", f.detail));
    const m = metaLine(section, f); if (m) r.append(m);
    r.append(sourceChips(f.sources));
    return r;
  }

  function render(section) {
    const rows = $("card-" + section).querySelector(".rows");
    const list = state.findings[section];
    const out = [];
    if (state.errors[section]) out.push(el("p", "errmsg", state.errors[section]));
    if (section === "compliance") {
      const groups = {};
      for (const f of list) (groups[f.stage] ||= []).push(f);
      const keys = Object.keys(groups).sort((a, b) => (STAGE_ORDER.indexOf(a) + 99 * (STAGE_ORDER.indexOf(a) < 0)) - (STAGE_ORDER.indexOf(b) + 99 * (STAGE_ORDER.indexOf(b) < 0)));
      for (const k of keys) { out.push(el("p", "stage", STAGES[k] || k)); for (const f of groups[k]) out.push(row(section, f)); }
    } else for (const f of list) out.push(row(section, f));
    if (!out.length) out.push(el("p", "empty", $("card-" + section).classList.contains("busy") ? "Searching…" : "Nothing found from live sources."));
    rows.replaceChildren(...out);
  }

  function setState(section, text, cls) {
    const card = $("card-" + section);
    card.classList.remove("busy", "err");
    if (cls) card.classList.add(cls);
    card.querySelector(".state").textContent = text;
  }

  function onSummary(s) {
    state.summary = s;
    $("s-fees").textContent = money(s.fees_to_open_usd);
    $("s-time").textContent = s.permit_timeline || "—";
    $("s-prog").textContent = s.open_programs ?? 0;
    $("s-alerts").textContent = s.alerts ?? 0;
    $("s-conf").textContent = s.conflicts ?? 0;
    $("s-conf-wrap").classList.toggle("hot", (s.conflicts || 0) > 0);
    $("s-first").textContent = s.first_step ? "First step: " + s.first_step : "";
  }

  function handle(event, d) {
    const s = d && d.section;
    if (["section_started", "progress", "finding", "section_done"].includes(event) && !SECTIONS.includes(s)) return;
    switch (event) {
      case "section_started": setState(s, "Searching…", "busy"); render(s); break;
      case "progress": setState(s, d.message || "Working…", "busy"); break;
      case "finding": state.findings[s].push(d.finding); render(s); break;
      case "section_done": {
        const st = d.stats || {}; const n = state.findings[s].length;
        setState(s, `${n} finding${n === 1 ? "" : "s"} · ${st.sources_read ?? 0} sources read${st.partial ? " · partial" : ""}`);
        render(s); break;
      }
      case "summary": onSummary(d.summary || d); break;
      case "error":
        if (s && SECTIONS.includes(s)) { state.errors[s] = d.message || "Something went wrong."; setState(s, "Error", "err"); render(s); }
        else $("status").textContent = d.message || "Something went wrong.";
        break;
      case "done":
        $("status").textContent = "Brief ready.";
        $("go").disabled = false; $("recheck").disabled = !briefId; $("copy").disabled = false;
        if (es) { es.close(); es = null; }
        break;
    }
  }

  function stream(id) {
    briefId = id;
    if (es) es.close();
    es = new EventSource(`/api/brief/${encodeURIComponent(id)}/events`);
    for (const ev of ["section_started", "progress", "finding", "section_done", "summary", "error", "done"]) {
      es.addEventListener(ev, (e) => { let d = {}; try { d = JSON.parse(e.data); } catch {} handle(ev, d); });
    }
    es.onerror = () => {
      if (!es) return;
      if (es.readyState === EventSource.CLOSED) { $("status").textContent = "Connection closed."; $("go").disabled = false; }
    };
  }

  async function start(path, body) {
    reset();
    $("go").disabled = true; $("recheck").disabled = true; $("copy").disabled = true;
    $("status").textContent = "Starting live search…";
    try {
      const r = await fetch(path, {method: "POST", headers: {"Content-Type": "application/json"}, body: body ? JSON.stringify(body) : "{}"});
      if (!r.ok) throw new Error("Server said " + r.status);
      const j = await r.json();
      stream(j.brief_id);
    } catch (err) {
      $("status").textContent = "Couldn't start the brief: " + err.message;
      $("go").disabled = false;
    }
  }

  async function replaySample() {
    reset();
    $("status").textContent = "Replaying sample brief (no backend)…";
    $("go").disabled = true;
    try {
      const events = await (await fetch("sample_events.json")).json();
      let prev = 0;
      for (const e of events) {
        await new Promise(res => setTimeout(res, Math.max(0, (e.t || 0) - prev)));
        prev = e.t || prev;
        handle(e.event, e.data);
      }
    } catch (err) { $("status").textContent = "Couldn't load sample: " + err.message; }
    $("go").disabled = false;
  }

  function toMarkdown() {
    const s = state.summary || {};
    const lines = ["# Shopfront Scout brief", ""];
    const p = readForm();
    lines.push(`${p.business_type}${p.cuisine ? " · " + p.cuisine : ""} · ${p.address}`, "");
    if (state.summary) lines.push(`**Fees to open:** ${money(s.fees_to_open_usd)} · **Permits:** ${s.permit_timeline || "—"} · **Programs open:** ${s.open_programs ?? 0} · **Supply alerts:** ${s.alerts ?? 0} · **Sources disagree:** ${s.conflicts ?? 0}`, "");
    if (s.first_step) lines.push(`**First step:** ${s.first_step}`, "");
    for (const sec of SECTIONS) {
      lines.push(`## ${TITLES[sec]}`, "");
      const list = state.findings[sec];
      if (!list.length) lines.push("- Nothing found from live sources.");
      for (const f of list) {
        const src = (f.sources || []).map(x => `[${domain(x.url)}](${x.url})`).join(", ");
        const flags = (f.flags || []).length ? ` _(${f.flags.join(", ")})_` : "";
        lines.push(`- **${f.headline}**${flags}${f.detail ? " — " + f.detail : ""}${src ? " · " + src : ""}`);
      }
      lines.push("");
    }
    return lines.join("\n");
  }

  $("profile").addEventListener("submit", (e) => {
    e.preventDefault();
    if (new URLSearchParams(location.search).has("sample")) return replaySample();
    start("/api/brief", readForm());
  });
  $("recheck").addEventListener("click", () => { if (briefId) start(`/api/brief/${encodeURIComponent(briefId)}/recheck`); });
  $("copy").addEventListener("click", async () => {
    const b = $("copy");
    try { await navigator.clipboard.writeText(toMarkdown()); b.textContent = "Copied"; }
    catch { b.textContent = "Copy failed"; }
    setTimeout(() => { b.textContent = "Copy brief"; }, 1800);
  });

  reset();
  fillForm(DEMO);
  fetch("/api/demo-profile").then(r => r.ok ? r.json() : null).then(p => { if (p) fillForm(p); }).catch(() => {});
  if (new URLSearchParams(location.search).has("sample")) replaySample();
}
