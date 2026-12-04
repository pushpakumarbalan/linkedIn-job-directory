/* Open Job Directory: client-side search over data/jobs.json. No build step, no tracking. */
(() => {
  "use strict";

  const PAGE = 50;
  const LEVELS = { intern: "Internship", "new-grad": "New grad", mid: "Mid", senior: "Senior", "staff+": "Staff+", management: "Management" };
  const FEED_FOR_ROLE = { ai: "ai", inference: "inference", "kernels-compilers": "kernels-compilers", "ml-infra": "ml-infra", research: "research" };
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmt = (n) => Number(n).toLocaleString("en-US");
  const regionName = (() => {
    try { const dn = new Intl.DisplayNames(["en"], { type: "region" }); return (cc) => dn.of(cc) || cc; }
    catch { return (cc) => cc; }
  })();

  const store = {
    get(k) { try { return localStorage.getItem(k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch { /* storage unavailable */ } },
  };

  let META, COMPANIES, JOBS = [], AI_FAMILIES = new Set();
  let shown = PAGE, current = [];
  const now = Date.now() / 1000;
  const lastVisit = Number(store.get("ojd:lastVisit")) || 0;
  store.set("ojd:lastVisit", String(Math.floor(now)));

  const state = { q: "", role: "", level: "", country: "", posted: "", sponsor: "", ctype: "", remote: false, salary: false, company: "" };

  function readUrl() {
    const p = new URLSearchParams(location.search);
    for (const k of Object.keys(state)) {
      if (!p.has(k)) continue;
      state[k] = typeof state[k] === "boolean" ? p.get(k) === "1" : p.get(k);
    }
  }

  function writeUrl() {
    const p = new URLSearchParams();
    for (const [k, v] of Object.entries(state)) {
      if (v === true) p.set(k, "1");
      else if (v) p.set(k, v);
    }
    const qs = p.toString();
    history.replaceState(null, "", qs ? `?${qs}${location.hash}` : location.pathname + location.hash);
  }

  function age(ts) {
    const m = Math.max(0, (now - ts) / 60);
    if (m < 60) return `${Math.max(1, Math.round(m))}m ago`;
    if (m < 1440) return `${Math.round(m / 60)}h ago`;
    if (m < 10080) return `${Math.round(m / 1440)}d ago`;
    return new Date(ts * 1000).toLocaleDateString("en-US", { month: "short", day: "numeric" });
  }

  function clock(ts) {
    const d = new Date(ts * 1000);
    const today = new Date().toDateString() === d.toDateString();
    return today ? d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })
                 : d.toLocaleDateString("en-US", { month: "short", day: "numeric" });
  }

  function lcaText(lca) {
    const years = Object.keys(lca.by_fy).sort();
    const span = years.length ? `FY${years[0]}${years.length > 1 ? `–${years[years.length - 1]}` : ""}` : "";
    return `${fmt(lca.total)} certified H-1B LCAs ${span} (US Dept. of Labor). ` +
      "A filing history, not a visa approval or a promise that this role sponsors.";
  }

  // ---------- filtering ----------
  function matches(j) {
    const c = COMPANIES[j.c];
    if (state.company && c.name !== state.company) return false;
    if (state.ctype && !(c.tags || []).includes(state.ctype)) return false;
    if (state.role === "ai") { if (!j.g.some((t) => AI_FAMILIES.has(t))) return false; }
    else if (state.role && !j.g.includes(state.role)) return false;
    if (state.level && j.v !== state.level) return false;
    if (state.country && !j.cc.includes(state.country)) return false;
    if (state.remote && j.w !== "r") return false;
    if (state.salary && !j.s) return false;
    if (state.sponsor && (!c.lca || c.lca.total < Number(state.sponsor))) return false;
    if (state.posted) {
      const since = state.posted === "visit" ? (lastVisit || 0) : now - Number(state.posted) * 3600;
      if (j.d < since) return false;
      if (state.posted === "visit" && j.b) return false;
    }
    if (state.q) {
      for (const tok of state.q.toLowerCase().split(/\s+/).filter(Boolean)) {
        if (!j._h.includes(tok)) return false;
      }
    }
    return true;
  }

  function apply() {
    current = JOBS.filter(matches);
    shown = PAGE;
    renderResults();
    renderChipCounts();
    writeUrl();
    updateFeedLink();
  }

  // ---------- rendering ----------
  function jobRow(j) {
    const c = COMPANIES[j.c];
    const fresh = !j.b && now - j.d < 86400;
    const fam = META.families.find((f) => f.id === j.r);
    const tags = [];
    if (fam) tags.push(`<span class="tag">${esc(fam.label)}</span>`);
    if (j.v && j.v !== "mid") tags.push(`<span class="tag">${esc(LEVELS[j.v] || j.v)}</span>`);
    if (j.s) tags.push(`<span class="tag money">${esc(j.s)}</span>`);
    if (c.lca) tags.push(`<span class="tag h1b" title="${esc(lcaText(c.lca))}">H-1B history: ${fmt(c.lca.total)}</span>`);
    for (const k of (j.k || []).slice(0, 5)) tags.push(`<span class="tag skill">${esc(k)}</span>`);
    const where = j.l || (j.w === "r" ? "Remote" : "Location not listed");
    const wp = j.w === "r" && !/remote/i.test(where) ? " (remote)" : j.w === "h" ? " (hybrid)" : "";
    return `<li class="job">
      <h3 class="job-title"><a href="${esc(j.u)}" target="_blank" rel="noopener">${esc(j.t)}</a></h3>
      <span class="job-age${fresh ? " fresh" : ""}">${age(j.d)}</span>
      <p class="job-meta"><span class="company">${esc(c.name)}</span><span>${esc(where)}${wp}</span></p>
      <div class="tags">${tags.join("")}</div>
    </li>`;
  }

  function renderResults() {
    const list = $("results");
    if (!current.length) {
      list.innerHTML = `<li class="empty">No open jobs match these filters. <button type="button" data-reset>Clear the filters</button> or search for a broader term.</li>`;
    } else {
      list.innerHTML = current.slice(0, shown).map(jobRow).join("");
    }
    $("more").hidden = shown >= current.length;
    const companyNote = state.company ? ` at ${state.company}` : "";
    $("count").textContent = `${fmt(current.length)} ${current.length === 1 ? "job" : "jobs"}${companyNote}`;
  }

  function renderArrivals() {
    const fresh = JOBS.filter((j) => !j.b).slice(0, 7);
    const rows = (fresh.length >= 3 ? fresh : JOBS.slice(0, 7));
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    $("arrivals").innerHTML = rows.length ? rows.map((j, i) => `
      <li class="${reduce ? "" : "flip"}" style="animation-delay:${i * 70}ms">
        <span class="t">${clock(j.d)}</span>
        <span class="co">${esc(COMPANIES[j.c].name)}</span>
        <a href="${esc(j.u)}" target="_blank" rel="noopener">${esc(j.t)}</a>
        <span class="where">${esc(j.l || (j.w === "r" ? "Remote" : ""))}</span>
      </li>`).join("") : `<li class="arrival-empty">No jobs yet. The first update fills the board.</li>`;
  }

  function renderChips() {
    const opts = [["", "All roles"], ["ai", "All AI / ML"], ...META.families.map((f) => [f.id, f.label])];
    $("role-chips").innerHTML = opts.map(([id, label]) =>
      `<button type="button" data-role="${id}" aria-pressed="${state.role === id}">${esc(label)}<span class="n"></span></button>`).join("");
  }

  function renderChipCounts() {
    // Counts reflect every filter except the role itself, so chips show where results are.
    const saved = state.role;
    state.role = "";
    const base = JOBS.filter(matches);
    state.role = saved;
    const counts = { "": base.length, ai: 0 };
    for (const j of base) {
      if (j.g.some((t) => AI_FAMILIES.has(t))) counts.ai++;
      for (const t of j.g) counts[t] = (counts[t] || 0) + 1;
    }
    for (const b of $("role-chips").querySelectorAll("button")) {
      const id = b.dataset.role;
      b.setAttribute("aria-pressed", String(state.role === id));
      b.querySelector(".n").textContent = fmt(counts[id] || 0);
      b.classList.toggle("zero", !counts[id]);
    }
  }

  function renderCountries() {
    const counts = {};
    for (const j of JOBS) for (const cc of j.cc) counts[cc] = (counts[cc] || 0) + 1;
    const sel = $("f-country");
    const entries = Object.entries(counts).sort((a, b) => b[1] - a[1]);
    sel.innerHTML = `<option value="">Anywhere</option>` +
      entries.map(([cc, n]) => `<option value="${cc}">${esc(regionName(cc))} (${fmt(n)})</option>`).join("");
    sel.value = state.country;
  }

  function syncControls() {
    $("q").value = state.q;
    $("f-level").value = state.level;
    $("f-posted").value = state.posted;
    $("f-sponsor").value = state.sponsor;
    $("f-ctype").value = state.ctype;
    $("f-country").value = state.country;
    $("f-remote").checked = state.remote;
    $("f-salary").checked = state.salary;
  }

  function updateFeedLink() {
    let slug = FEED_FOR_ROLE[state.role];
    if (!slug && state.level === "intern") slug = "intern";
    if (!slug && state.level === "new-grad") slug = "new-grad";
    if (state.sponsor) slug = state.role ? "sponsors-ai" : "sponsors";
    if (!slug && state.remote) slug = "remote";
    slug = slug || "all";
    const a = $("feed-link");
    a.href = `feeds/${slug}.xml`;
    a.textContent = slug === "all" ? "RSS for all new jobs" : "RSS for jobs like these";
  }

  // ---------- companies tab ----------
  function renderDirectory() {
    const q = $("dir-q").value.trim().toLowerCase();
    const liveOnly = $("dir-live").checked;
    const rows = COMPANIES.filter((c) => (!q || c.name.toLowerCase().includes(q)) && (!liveOnly || c.open > 0));
    $("dir-body").innerHTML = rows.map((c) => {
      const links = [];
      if (c.board) links.push(`<a href="${esc(c.board)}" target="_blank" rel="noopener">Career board</a>`);
      else if (c.careers) links.push(`<a href="${esc(c.careers)}" target="_blank" rel="noopener">Careers page</a>`);
      if (c.linkedin) links.push(`<a href="${esc(c.linkedin)}" target="_blank" rel="noopener">LinkedIn jobs</a>`);
      const open = c.open ? `<button type="button" class="linkish" data-company="${esc(c.name)}">${fmt(c.open)}</button>` : "–";
      const lca = c.lca ? `<span title="${esc(lcaText(c.lca) + " Matched filings: " + c.lca.entities.join("; "))}">${fmt(c.lca.total)}</span>` : "–";
      return `<tr><td>${esc(c.name)}</td><td class="num">${open}</td><td class="num">${lca}</td><td class="links">${links.join("")}</td></tr>`;
    }).join("");
  }

  function renderUniversities(unis) {
    const by = {};
    for (const u of unis) (by[u.country] = by[u.country] || []).push(u);
    $("uni").innerHTML = Object.entries(by).map(([country, list]) => `
      <h3>${esc(country)}</h3>
      <ul>${list.map((u) => `<li><a href="${esc(u.linkedin)}" target="_blank" rel="noopener">${esc(u.name)}</a></li>`).join("")}</ul>`).join("");
  }

  function renderFeeds() {
    const base = new URL("feeds/", location.href).href;
    const names = { all: "All new jobs", ai: "AI / ML", inference: "Inference & serving", "kernels-compilers": "GPU kernels & ML compilers",
      "ml-infra": "ML infrastructure", research: "AI research", "new-grad": "New grad & entry level", intern: "Internships",
      remote: "Remote", sponsors: "Companies with H-1B history", "sponsors-ai": "AI / ML at companies with H-1B history" };
    $("feeds").innerHTML = Object.entries(names).map(([slug, label]) =>
      `<li>${esc(label)}: <a href="${base}${slug}.xml">${base}${slug}.xml</a></li>`).join("");
  }

  // ---------- tabs ----------
  function showTab(name) {
    for (const b of document.querySelectorAll("[role=tab]")) {
      const on = b.dataset.tab === name;
      b.setAttribute("aria-selected", String(on));
      $(`panel-${b.dataset.tab}`).hidden = !on;
    }
    if (name === "companies" && !$("dir-body").children.length) renderDirectory();
  }

  // ---------- events ----------
  function bind() {
    let timer;
    $("q").addEventListener("input", (e) => {
      clearTimeout(timer);
      timer = setTimeout(() => { state.q = e.target.value.trim(); showTab("jobs"); apply(); }, 120);
    });
    $("role-chips").addEventListener("click", (e) => {
      const b = e.target.closest("button[data-role]");
      if (!b) return;
      state.role = b.dataset.role;
      apply();
    });
    for (const [id, key] of [["f-level", "level"], ["f-country", "country"], ["f-posted", "posted"], ["f-sponsor", "sponsor"], ["f-ctype", "ctype"]]) {
      $(id).addEventListener("change", (e) => { state[key] = e.target.value; apply(); });
    }
    $("f-remote").addEventListener("change", (e) => { state.remote = e.target.checked; apply(); });
    $("f-salary").addEventListener("change", (e) => { state.salary = e.target.checked; apply(); });
    const reset = () => {
      Object.assign(state, { q: "", role: "", level: "", country: "", posted: "", sponsor: "", ctype: "", remote: false, salary: false, company: "" });
      syncControls();
      apply();
    };
    $("reset").addEventListener("click", reset);
    $("results").addEventListener("click", (e) => { if (e.target.closest("[data-reset]")) reset(); });
    $("more").addEventListener("click", () => {
      const from = shown;
      shown += PAGE;
      renderResults();
      $("results").children[from]?.querySelector("a")?.focus();
    });
    $("copy-link").addEventListener("click", async (e) => {
      try { await navigator.clipboard.writeText(location.href); e.target.textContent = "Link copied"; }
      catch { e.target.textContent = "Copy the address bar to share"; }
      setTimeout(() => { e.target.textContent = "Copy link to this search"; }, 2500);
    });
    for (const b of document.querySelectorAll("[role=tab]")) {
      b.addEventListener("click", () => { showTab(b.dataset.tab); history.replaceState(null, "", location.search + (b.dataset.tab === "jobs" ? "" : `#${b.dataset.tab}`)); });
    }
    document.querySelector("[data-tab-link=data]").addEventListener("click", (e) => { e.preventDefault(); showTab("data"); });
    $("dir-q").addEventListener("input", renderDirectory);
    $("dir-live").addEventListener("change", renderDirectory);
    $("dir-body").addEventListener("click", (e) => {
      const b = e.target.closest("button[data-company]");
      if (!b) return;
      Object.assign(state, { company: b.dataset.company, role: "", q: "" });
      syncControls();
      showTab("jobs");
      apply();
      $("results").focus();
    });
  }

  // ---------- boot ----------
  async function boot() {
    readUrl();
    const get = (p) => fetch(p, { cache: "no-cache" }).then((r) => { if (!r.ok) throw new Error(`${p}: ${r.status}`); return r.json(); });
    try {
      [META, COMPANIES, JOBS] = await Promise.all([get("data/meta.json"), get("data/companies.json"), get("data/jobs.json")]);
    } catch (err) {
      $("count").textContent = "The job data didn't load. Refresh the page; if it keeps failing, the next update will fix it.";
      $("arrivals").innerHTML = `<li class="arrival-empty">Board unavailable</li>`;
      console.error(err);
      return;
    }
    AI_FAMILIES = new Set(META.families.filter((f) => f.ai).map((f) => f.id));
    const labels = Object.fromEntries(META.families.map((f) => [f.id, f.label]));
    for (const j of JOBS) {
      const c = COMPANIES[j.c];
      j._h = `${j.t} ${c.name} ${(j.k || []).join(" ")} ${j.l} ${j.g.map((t) => labels[t]).join(" ")} ${LEVELS[j.v] || ""}`.toLowerCase();
    }

    const site = META.site;
    document.title = `${site.name}: live AI, inference and software jobs with H-1B history`;
    $("brand").textContent = site.name;
    const repo = `https://github.com/${site.repo}`;
    $("star-link").href = repo;
    $("repo-link").href = repo;
    $("add-company").href = `${repo}/issues/new?template=add-company.yml`;
    const newSince = lastVisit ? JOBS.filter((j) => !j.b && j.d > lastVisit).length : 0;
    $("lede").textContent =
      `${fmt(META.open_jobs)} open jobs from ${fmt(META.companies_live)} company career boards, refreshed every 30 minutes. ` +
      (newSince ? `${fmt(newSince)} new since your last visit.` : `${fmt(META.new_24h)} new in the last 24 hours.`) +
      (META.demo ? " Sample data for local preview: links and H-1B numbers are not real." : "");
    const mins = Math.round((now - Date.parse(META.updated_at) / 1000) / 60);
    $("updated").textContent = `Data updated ${mins < 1 ? "just now" : mins < 120 ? `${mins} minutes ago` : `on ${new Date(META.updated_at).toLocaleString()}`}.`;
    if (site.goatcounter) {
      const s = document.createElement("script");
      s.async = true; s.dataset.goatcounter = `https://${site.goatcounter}.goatcounter.com/count`;
      s.src = "https://gc.zgo.at/count.js";
      document.body.appendChild(s);
    }

    renderChips();
    renderCountries();
    syncControls();
    renderArrivals();
    renderFeeds();
    bind();
    apply();
    const tab = location.hash.replace("#", "");
    if (["companies", "data"].includes(tab)) showTab(tab);
    get("data/universities.json").then(renderUniversities).catch(() => {});
  }

  boot();
})();
