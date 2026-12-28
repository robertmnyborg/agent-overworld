// Shared by the three galaxy prototypes: loads tasks + asks, and owns the side panel with the four verbs.
// A task = an open work item (dormant ones are left off the map), or a waiting session that is on no item.
// An ask = a session that needs Robert. Age = time since its last reply (turn_at), not cmux's relaunch time.
"use strict";
const OW = (() => {
  const DAY = 86400e3, OW_DAY = DAY;
  const BLOCK_WORDS = /\b(review|grade|edit|read|look (it )?over|draft|write|record|walk through|go through|judge|rank|answer (the|their) open|fill|rewrite|audit|check the)\b/i;
  const DIY_TEXT = "Finish this yourself without waiting on me: make the call you would recommend, take the next step, then report what you did in 3 lines. If it truly needs me (approval to post or spend, or access only I have), say exactly what and why in one line.";
  let data = null, triage = {}, sent = JSON.parse(sessionStorage.getItem("ow.proto.sent") || "{}");
  let renderFn = null, openId = null, typing = false, cleared = Number(sessionStorage.getItem("ow.proto.cleared") || 0);
  // asks hidden at once when a verb is pressed, before the server answers (key = ask text, so a new reply shows again)
  const pending = {}, drafts = {};
  // "done since you looked": when the page was last hidden; sessions that finished a turn after that get marked
  let seenAt = Number(localStorage.getItem("ow.seenAt")) || Date.now();
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");

  const ts = x => x == null ? null : typeof x === "number" ? (x > 1e11 ? x : x * 1000) : Date.parse(x);
  const askKey = s => (s.full || s.ask || "").slice(-400);
  const effortOf = s => {
    const a = s.action || {};
    if (a.options && a.options.length) return "quick";
    return BLOCK_WORDS.test(a.action || s.ask || "") ? "block" : "quick";
  };
  const ago = ms => {
    const d = (Date.now() - ms) / DAY;
    if (d < 1 / 24) return Math.max(1, Math.round(d * 1440)) + "m";
    if (d < 1) return Math.round(d * 24) + "h";
    return (d < 10 ? d.toFixed(1).replace(/\.0$/, "") : Math.round(d)) + "d";
  };
  const hidden = s => {
    const t = triage[s.id];
    if (pending[s.id] && pending[s.id] === askKey(s)) return "pending";
    if (sent[s.id] && sent[s.id] === askKey(s)) return "sent";
    if (!t || t.ask !== askKey(s)) return null;
    if (t.verb === "dismiss") return "dismissed";
    if (t.verb === "block" && t.until && t.until > Date.now()) return "blocked";
    return null;
  };

  async function load() {
    const [st, gx, tr, hist] = await Promise.all(["/api/state", "/api/galaxy", "/api/triage", "/api/asks-history"].map(u => fetch(u).then(r => r.json())));
    triage = tr;
    const sessions = st.regions.flatMap(r => r.sessions);
    const workById = Object.fromEntries(((st.work && st.work.items) || []).map(i => [i.id, i]));
    const bySurface = Object.fromEntries(sessions.map(s => [s.id, s]));
    const goals = new Map(gx.systems.map(g => [g.id, { id: g.id, title: g.title, tasks: [] }]));
    const unfiled = { id: "_unfiled", title: "Not on a work item", tasks: [] };
    const placed = new Set();
    let dormant = 0, parked = 0;
    const autoDone = [];
    const mkAsk = (s, task) => ({
      id: s.id, session: s, task, title: s.title, at: ts(s.turn_at) || ts(s.since) || ts(s.updated),
      text: (s.action && s.action.action) || s.ask || s.recap || "", kind: (s.action && s.action.kind) || "action",
      options: (s.action && s.action.options) || [], effort: effortOf(s), exited: !!s.exited, hide: hidden(s),
    });
    for (const p of gx.planets) {
      if (p.state === "done" && p.auto_done && Date.now() / 1000 - p.done_at < 7 * 86400) autoDone.push(p);
      if (p.state !== "active") { parked++; continue; }
      const live = (p.tabs || []).map(id => bySurface[id]).filter(Boolean);
      live.forEach(s => placed.add(s.id));
      const asks = live.filter(s => s.needs);
      if (p.dormant && !asks.length) { dormant++; continue; }
      const task = { id: p.id, title: p.title, goal: p.goal, next: p.next, waits_on: p.waits_on, people: p.people,
        status: asks.length ? "needs" : live.some(s => s.status === "working") ? "working" : "open",
        lastActive: ts(p.last_active), live, sessions: p.sessions, asks: [],
        askedBy: ((workById[p.id] || {}).asked_by || []).map(x => x.person), people: p.people || [], prs: (workById[p.id] || {}).prs || [] };
      task.asks = asks.map(s => mkAsk(s, task));
      (goals.get(p.group) || unfiled).tasks.push(task);
    }
    for (const s of sessions) {
      if (!s.needs || placed.has(s.id)) continue;
      const task = { id: "s:" + s.id, title: s.title, goal: "", status: "needs", lastActive: ts(s.turn_at), live: [s], sessions: 1, asks: [] };
      task.asks = [mkAsk(s, task)];
      unfiled.tasks.push(task);
    }
    if (unfiled.tasks.length) goals.set(unfiled.id, unfiled);
    const all = [...goals.values()].filter(g => g.tasks.length);
    for (const g of all) for (const t of g.tasks) t.goalTitle = g.title;
    const set = all.flatMap(g => g.tasks.flatMap(t => t.asks));
    data = { page: st.page, groups: st.groups, regions: st.regions, edges: st.edges, docked: st.docked, family: familyOf(st.edges, bySurface, all), steps: st.steps, stepsClosed: st.steps_closed, history: hist.rows, goals: all, autoDone: autoDone.sort((a, b) => b.done_at - a.done_at), dormant, parked, deadShells: sessions.filter(s => s.status === "shell").length,
      hiddenCount: { dismissed: set.filter(a => a.hide === "dismissed").length, blocked: set.filter(a => a.hide === "blocked").length, sent: set.filter(a => a.hide === "sent").length } };
    recount();
    return data;
  }
  // spin-off links per session: { up: [...], down: [...] }, each { title, task } (task = null once the tab is closed)
  function familyOf(edges, bySurface, goals) {
    const taskOf = {}, titles = {}, fam = {};
    for (const g of goals) for (const t of g.tasks) for (const s of t.live) taskOf[s.id] = t.id;
    for (const e of edges) titles[e.child] = e.title;
    const end = id => ({ title: (bySurface[id] || {}).title || titles[id] || "a closed tab", live: !!bySurface[id], task: taskOf[id] || null });
    for (const e of edges) {
      if (!bySurface[e.child] && !bySurface[e.parent]) continue;
      (fam[e.child] = fam[e.child] || { up: [], down: [] }).up.push(end(e.parent));
      (fam[e.parent] = fam[e.parent] || { up: [], down: [] }).down.push(end(e.child));
    }
    return fam;
  }
  function family(task) {
    const out = { up: [], down: [] };
    for (const s of task.live) for (const k of ["up", "down"]) for (const r of ((data.family[s.id] || {})[k] || [])) if (r.task !== task.id) out[k].push(r);
    return out;
  }
  // open asks, oldest ask, the queue and the stale count, from each ask's hide flag
  function recount() {
    for (const g of data.goals) for (const t of g.tasks) {
      t.openAsks = t.asks.filter(a => !a.hide);
      t.oldest = t.openAsks.length ? Math.min(...t.openAsks.map(a => a.at || Date.now())) : null;
      t.doneNew = !t.openAsks.length && t.status !== "working" && !!t.lastActive && t.lastActive > seenAt;
    }
    data.asks = data.goals.flatMap(g => g.tasks.flatMap(t => t.openAsks)).sort((a, b) => (a.at || 0) - (b.at || 0));
    data.stale = data.asks.filter(a => a.at && Date.now() - a.at > DAY).length;
    data.doneNew = data.goals.reduce((n, g) => n + g.tasks.filter(t => t.doneNew).length, 0);
  }

  function log(event, detail) {
    fetch("/api/log", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ event, detail: detail || "" }) })
      .then(r => { if (!r.ok) console.warn("usage log failed", r.status); }, e => console.warn("usage log failed", e));
  }
  async function post(path, body) {
    const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || r.status);
    return j;
  }


  const css = document.createElement("style");
  css.textContent = `
  [hidden]{display:none!important}
  .ow-head{position:fixed;top:0;left:0;right:0;height:44px;display:flex;align-items:center;gap:14px;padding:0 16px;z-index:5;
    background:var(--head);border-bottom:1px solid var(--line);font:13px/1.2 var(--ui);color:var(--fg)}
  .ow-head>*{white-space:nowrap;flex-shrink:0} .ow-head .ow-sub{flex-shrink:1;min-width:0}
  .ow-title{font-weight:650;letter-spacing:.02em}
  .ow-metric{font-weight:650;color:var(--hot);border-radius:5px;padding:2px 4px;margin:0 -4px} .ow-metric.ok{color:var(--good)}
  .ow-metric.tick{animation:owtick .6s ease-out} @keyframes owtick{from{background:var(--chip)}to{background:transparent}}
  .ow-trend{display:flex;align-items:center;gap:6px;color:var(--mut);font-size:12px}
  .ow-spark-line{fill:none;stroke:var(--hot);stroke-width:1.5} .ow-spark-dot{fill:var(--hot)} .ow-spark-goal{stroke:var(--good);stroke-dasharray:2 2;stroke-width:1}
  .ow-delta.down{color:var(--good)} .ow-delta.up{color:var(--hot)}
  .ow-sub{color:var(--mut);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .ow-flex{flex:1} .ow-nav{display:flex;gap:4px}
  .ow-nav a{color:var(--mut);text-decoration:none;padding:5px 9px;border-radius:6px} .ow-nav a:hover{color:var(--fg)}
  .ow-nav a.on{color:var(--fg);background:var(--chip)}
  .ow-panel{position:fixed;top:44px;right:0;bottom:0;width:440px;overflow:auto;padding:18px 20px 40px;z-index:4;
    background:var(--panel);border-left:1px solid var(--line);color:var(--fg);font:14px/1.5 var(--ui);box-shadow:-12px 0 40px var(--shadow,rgba(0,0,0,.18))} /* design-gate: allow */
  .ow-p-top{position:relative;padding-right:28px} .ow-p-goal{color:var(--mut);font-size:12px;text-transform:uppercase;letter-spacing:.06em}
  .ow-p-title{margin:2px 0 6px;font-size:19px;line-height:1.25} .ow-p-meta{color:var(--mut);margin:4px 0 12px}
  .ow-x{position:absolute;top:0;right:0;background:none;border:0;color:var(--mut);font-size:22px;cursor:pointer}
  .ow-ask{border-top:1px solid var(--line);padding:14px 0 6px}
  .ow-ask-head{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
  .ow-tag{font-size:11px;padding:2px 7px;border-radius:99px;background:var(--chip);color:var(--fg)}
  .ow-tag.decision{background:var(--hot);color:var(--onhot)} .ow-tag.block{outline:1px solid var(--hot)}
  .ow-age{color:var(--hot);font-size:12px;font-weight:600;margin-left:auto} .ow-sess{color:var(--mut);font-size:12px;width:100%}
  .ow-ask-text{font-size:15px;margin:8px 0 10px}
  .ow-warn{color:var(--hot);font-size:12px} .ow-status{font-size:12px;color:var(--good);min-height:1em;margin:6px 0} .ow-status.err{color:var(--hot)}
  .ow-chips{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px}
  .ow-chip{border:1px solid var(--line);background:var(--chip);color:var(--fg);border-radius:8px;padding:5px 9px;cursor:pointer;font:13px var(--ui);text-align:left}
  .ow-chip[data-armed]{border-color:var(--hot)}
  .ow-reply{width:100%;box-sizing:border-box;background:var(--input);color:var(--fg);border:1px solid var(--line);border-radius:8px;padding:8px;font:14px var(--ui);resize:vertical}
  .ow-verbs,.ow-menu{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
  .ow-btn{border:1px solid var(--line);background:var(--chip);color:var(--fg);border-radius:7px;padding:6px 10px;cursor:pointer;font:13px var(--ui)}
  .ow-btn:disabled,.ow-chip:disabled,.ow-reply:disabled{opacity:.35;cursor:not-allowed}
  .ow-btn:hover{border-color:var(--fg)} .ow-btn.primary{background:var(--acc);color:var(--onacc);border-color:var(--acc)} .ow-btn.ghost{background:none}
  .ow-full summary{color:var(--mut);font-size:12px;cursor:pointer;margin-top:6px}
  .ow-full pre{white-space:pre-wrap;font:12px/1.5 var(--mono);color:var(--mut);max-height:320px;overflow:auto}
  .ow-prs{border-top:1px solid var(--line);margin-top:14px;padding:12px 0 14px} .ow-prs h3{margin:0 0 8px;font-size:13px;font-weight:600}
  .ow-prs ul{list-style:none;margin:0;padding:0} .ow-prs li{position:relative;padding:3px 0} .ow-prs li ul{padding-left:22px}
  .ow-prs li li::before{content:"";position:absolute;left:-14px;top:-4px;width:10px;height:19px;border:solid var(--mut);border-width:0 0 1.5px 1.5px}
  .ow-prs li li:not(:last-child)::after{content:"";position:absolute;left:-14px;top:12px;bottom:0;border-left:1.5px solid var(--mut)}
  .ow-prs li li.from::before{border-style:dashed} .ow-prs li li:has(+ .from)::after{border-left-style:dashed}
  .ow-prs a{color:var(--fg);text-decoration:none;font-size:13px;line-height:1.4} .ow-prs a:hover,.ow-prs a:focus-visible{text-decoration:underline}
  .ow-fam{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;margin-bottom:8px} .ow-fam h3{margin:0;width:76px}
  .ow-pr-meta{color:var(--mut);font-size:12px}
  .ow-stuck{position:fixed;top:52px;left:50%;transform:translateX(-50%);z-index:5;display:grid;gap:6px;max-width:min(680px,calc(100vw - 32px))}
  .ow-stuck[hidden]{display:none}
  .ow-stuck>div{display:flex;gap:10px;align-items:center;padding:8px 10px 8px 14px;border-radius:10px;background:var(--panel);color:var(--fg);border:1px solid var(--hot);font:13px/1.4 var(--ui)}
  .ow-stuck span{flex:1} .ow-stuck button{flex-shrink:0}
  .ow-toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%);z-index:7;display:flex;gap:12px;align-items:center;padding:9px 12px 9px 16px;border-radius:10px;background:var(--panel);color:var(--fg);border:1px solid var(--line);font:13px var(--ui)}
  .ow-tip{position:fixed;pointer-events:none;z-index:6;max-width:320px;padding:8px 10px;border-radius:8px;background:var(--panel);color:var(--fg);
    border:1px solid var(--line);font:12px/1.4 var(--ui);box-shadow:0 6px 24px var(--shadow,rgba(0,0,0,.25))} /* design-gate: allow */
  .ow-tip b{display:block;font-size:13px}
  @media (prefers-reduced-motion: reduce){*{animation:none!important;transition:none!important}}
  `;
  document.head.append(css);
  // ---------- header ----------
  function header(title, viewName) {
    const h = document.createElement("header");
    h.className = "ow-head";
    h.innerHTML = `<b class="ow-title"></b><span class="ow-metric"></span><span class="ow-trend"><svg class="ow-spark" width="84" height="20"></svg><span class="ow-delta"></span></span><span class="ow-sub"></span><span class="ow-flex"></span><nav class="ow-nav"></nav>`;
    h.querySelector(".ow-title").textContent = title;
    const nav = h.querySelector(".ow-nav");
    const live = document.createElement("a"); live.href = "/classic"; live.textContent = "Map"; nav.appendChild(live);
    if (viewName !== "list") { const li = document.createElement("a"); li.href = "/"; li.textContent = "List"; nav.prepend(li); }
    if (viewName !== "branches") { const br = document.createElement("a"); br.href = "/proto/branches.html"; br.textContent = "Branches"; nav.append(br); }
    document.body.prepend(h);
  }
  let shownStale = null;
  function paintHeader() {
    const m = document.querySelector(".ow-metric"), sub = document.querySelector(".ow-sub");
    m.textContent = `${data.stale} asks waiting over 24h`;
    // the count ticks when it changes, so a cleared ask shows where it went
    if (shownStale != null && shownStale !== data.stale && !reduced.matches) { m.classList.remove("tick"); void m.offsetWidth; m.classList.add("tick"); }
    shownStale = data.stale;
    m.classList.toggle("ok", data.stale < 5);
    // trend: change against the reading closest to 24h ago, and a 7-day line of the same number
    const rows = data.history || [], delta = document.querySelector(".ow-delta"), sp = document.querySelector(".ow-spark");
    const dayAgo = rows.filter(r => r.at * 1000 <= Date.now() - 20 * 3600e3).pop();
    if (dayAgo) { const d = data.stale - dayAgo.stale; delta.textContent = d === 0 ? "same as yesterday" : `${d < 0 ? "▼" : "▲"}${Math.abs(d)} since yesterday`; delta.className = "ow-delta " + (d < 0 ? "down" : d > 0 ? "up" : ""); }
    else delta.textContent = rows.length ? `tracking since ${new Date(rows[0].at * 1000).toLocaleString([], { weekday: "short", hour: "numeric", minute: "2-digit" })}` : "first reading now";
    const pts = [...rows.map(r => [r.at * 1000, r.stale]), [Date.now(), data.stale]];
    const t0 = Date.now() - 7 * OW_DAY, max = Math.max(5, ...pts.map(p => p[1]));
    sp.innerHTML = "";
    const NSs = "http://www.w3.org/2000/svg", line = document.createElementNS(NSs, "polyline");
    line.setAttribute("points", pts.map(([t, v]) => `${(Math.max(0, t - t0) / (7 * OW_DAY) * 82 + 1).toFixed(1)},${(19 - v / max * 17).toFixed(1)}`).join(" "));
    line.setAttribute("class", "ow-spark-line"); sp.append(line);
    const [lt, lv] = pts[pts.length - 1], dot = document.createElementNS(NSs, "circle");
    Object.entries({ cx: (Math.max(0, lt - t0) / (7 * OW_DAY) * 82 + 1).toFixed(1), cy: (19 - lv / max * 17).toFixed(1), r: 2.5, class: "ow-spark-dot" }).forEach(([k, v]) => dot.setAttribute(k, v)); sp.append(dot);
    const goal = document.createElementNS(NSs, "line"); const gy = (19 - 5 / max * 17).toFixed(1);
    Object.entries({ x1: 0, x2: 84, y1: gy, y2: gy, class: "ow-spark-goal" }).forEach(([k, v]) => goal.setAttribute(k, v)); sp.append(goal);
    sp.setAttribute("aria-label", `Asks waiting over 24h, last 7 days; goal under 5`);
    const hc = data.hiddenCount;
    sub.textContent = `${data.asks.length} open asks · ${data.doneNew} finished since you looked · cleared this visit ${cleared} · blocked ${hc.blocked} · dismissed ${hc.dismissed} · ${data.dormant} dormant items off the map · ${data.deadShells} dead shells`;
  }

  // ---------- steps whose tab was closed before they finished ----------
  const stuck = document.createElement("div"); stuck.className = "ow-stuck"; stuck.setAttribute("role", "status"); stuck.hidden = true;
  let stuckShown = "";
  function paintStuck() {
    const now = JSON.stringify(data.stepsClosed);
    if (now === stuckShown) return; // an armed or busy button survives the 5s refresh
    stuckShown = now;
    if (!stuck.isConnected) document.body.append(stuck);
    stuck.hidden = !data.stepsClosed.length;
    stuck.replaceChildren(...data.stepsClosed.map(s => {
      const row = el("div"), re = el("button", "ow-btn primary", "Reopen"), stop = el("button", "ow-btn", "Stop plan");
      const run = (path, label) => { re.disabled = stop.disabled = true;
        post(path, { plan: s.plan, id: s.id }).then(() => { log("step", path.split("/").pop()); toast(label); refresh(); },
          e => { re.disabled = stop.disabled = false; toast("Did not work: " + e.message); }); };
      re.onclick = () => run("/api/steps/reopen", `Reopened ${s.title} in a background tab`);
      stop.onclick = () => { if (stop.dataset.armed) return run("/api/steps/stop", `Stopped the plan ${s.plan}`);
        stop.dataset.armed = 1; stop.textContent = s.blocks.length ? `Confirm: cancel ${s.blocks.length} waiting` : "Confirm stop"; };
      row.append(el("span", null, `${s.title} was closed before it finished.` + (s.blocks.length ? ` Waiting on it: ${s.blocks.join(", ")}.` : "")), re, stop);
      return row;
    }));
  }

  // ---------- panel ----------
  const panel = document.createElement("aside");
  panel.className = "ow-panel";
  panel.hidden = true;
  function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

  function findTask(id) { for (const g of data.goals) for (const t of g.tasks) if (t.id === id) return t; return null; }

  function open(taskId) {
    const moved = taskId !== openId;
    if (moved) { log("panel", taskId); typing = false; }
    openId = taskId;
    paintPanel();
    if (renderFn) renderFn(data, { selected: openId });
    // open ready to type: the reply box of the first ask has focus (Esc leaves it, then the letter keys work)
    if (moved) { const ta = panel.querySelector(".ow-reply:not(:disabled)"); if (ta) ta.focus(); }
  }
  function close() { openId = null; panel.hidden = true; if (renderFn) renderFn(data, { selected: null }); }

  function paintPanel() {
    const t = openId && findTask(openId);
    if (!t) { panel.hidden = true; return; }
    if (typing) return; // never rebuild under the cursor
    panel.hidden = false;
    panel.replaceChildren();
    const top = el("div", "ow-p-top");
    top.append(el("div", "ow-p-goal", t.goalTitle), el("h2", "ow-p-title", t.title));
    const x = el("button", "ow-x", "×"); x.title = "Close (Esc)"; x.onclick = close; top.append(x);
    panel.append(top);
    if (t.goal) panel.append(el("p", "ow-p-meta", t.goal));
    if (!t.openAsks.length) {
      panel.append(el("p", "ow-p-meta", t.status === "working" ? "Working. Nothing needs you." : `Nothing needs you. Last active ${t.lastActive ? ago(t.lastActive) + " ago" : "unknown"}.`));
      if (t.next) panel.append(el("p", "ow-p-meta", "Next: " + t.next));
    }
    for (const a of t.openAsks) panel.append(askBlock(a));
    if (t.prs && t.prs.length > 1) panel.append(prTree(t.prs));
    const fam = family(t);
    if (fam.up.length || fam.down.length) panel.append(familyBox(fam));
    const tabs = t.live.filter(s => s.agent);
    if (tabs.length && !t.openAsks.length) {
      const b = el("button", "ow-btn", "Open tab");
      b.onclick = () => post("/api/focus", { workspace: tabs[0].workspace, surface: tabs[0].id });
      panel.append(b);
    }
  }

  // The job's pull requests. Solid line: built on the one above, which merges first. Dashed: came out of it (read from its description).
  function prTree(rows) {
    const box = el("section", "ow-prs"), root = el("ul"), lists = [root], repos = [];
    const mixed = rows.some(r => r.repo !== rows[0].repo);
    box.append(el("h3", null, "Pull requests"), root);
    for (const r of rows) {
      const li = el("li", r.link === "built on" ? "on" : r.link ? "from" : ""), a = el("a", null, `#${r.number} ${r.title}`);
      a.href = r.url; a.target = "_blank"; a.rel = "noreferrer";
      const why = r.waits ? `merges after #${r.parent}` : r.link ? `${r.link} #${r.parent}` : "";
      li.append(a, el("div", "ow-pr-meta", [r.status, why, mixed && r.repo !== repos[r.depth - 1] ? r.repo : ""].filter(Boolean).join(" · ")));
      const kids = el("ul"); li.append(kids);
      lists[r.depth].append(li); lists[r.depth + 1] = kids; repos[r.depth] = r.repo;
    }
    return box;
  }

  function familyBox(fam) {
    const box = el("section", "ow-prs");
    for (const [label, rows] of [["Came from", fam.up], ["Spun off", fam.down]]) {
      if (!rows.length) continue;
      const line = el("div", "ow-fam"); line.append(el("h3", null, label));
      for (const r of rows) {
        if (r.task) { const b = el("button", "ow-btn", r.title); b.onclick = () => open(r.task); line.append(b); }
        else line.append(el("span", "ow-pr-meta", r.title + (r.live || r.title === "a closed tab" ? "" : " (closed)")));
      }
      box.append(line);
    }
    return box;
  }

  function askBlock(a) {
    const box = el("section", "ow-ask");
    const head = el("div", "ow-ask-head");
    head.append(el("span", "ow-tag " + a.kind, a.kind === "decision" ? "Decision" : "Action"),
      el("span", "ow-tag " + a.effort, a.effort === "block" ? "Needs a work block" : "Quick"),
      el("span", "ow-age", a.at ? `waiting ${ago(a.at)}` : ""));
    head.append(el("span", "ow-sess", "Session: " + a.title));
    box.append(head, el("p", "ow-ask-text", a.text));
    if (a.exited) box.append(el("p", "ow-warn", "This session's agent has exited. Open the tab and resume it before replying."));
    const key = askKey(a.session);
    const undo = () => post("/api/triage", { id: a.id, verb: "undo" }).then(() => {
      delete sent[a.id]; sessionStorage.setItem("ow.proto.sent", JSON.stringify(sent));
      cleared = Math.max(0, cleared - 1); sessionStorage.setItem("ow.proto.cleared", cleared); refresh();
    });
    // a verb hides the ask at once; the server call runs behind it and brings the ask back with a message if it fails
    const setHide = (x, v) => { for (const y of [x, ...data.goals.flatMap(g => g.tasks.flatMap(t => t.asks))]) if (y.id === x.id) y.hide = v; }; // the panel can hold an ask from before the last refresh
    const act = (verb, label, undoable, call) => {
      pending[a.id] = key; setHide(a, "pending"); typing = false;
      const t = findTask(a.task.id), last = !t || t.openAsks.length <= 1;
      animateOut(last ? a.task.id : null).then(() => {
        recount(); paintHeader(); if (renderFn) renderFn(data, { selected: openId }); paintPanel();
        const now = findTask(a.task.id); if (!now || !now.openAsks.length) nextAsk();
      });
      call().then(() => {
        log("verb", verb);
        sent[a.id] = key; sessionStorage.setItem("ow.proto.sent", JSON.stringify(sent));
        cleared++; sessionStorage.setItem("ow.proto.cleared", cleared);
        delete pending[a.id]; delete drafts[a.id];
        toast(label, undoable ? undo : null);
        refresh();
      }, e => {
        delete pending[a.id]; setHide(a, null);
        recount(); paintHeader(); if (renderFn) renderFn(data, { selected: openId }); paintPanel();
        toast(`Not sent (${a.title}): ${e.message}`);
      });
    };
    const send = text => () => post("/api/send", { workspace: a.session.workspace, surface: a.id, text });
    const reply = () => { const text = ta.value.trim(); if (text) act("reply", "Reply sent", false, send(ta.value)); else ta.focus(); };

    if (a.options.length) {
      const chips = el("div", "ow-chips");
      a.options.forEach(o => {
        const c = el("button", "ow-chip", o);
        c.onclick = () => { if (c.dataset.armed) act("option", "Sent: " + o, false, send(o)); else { c.dataset.armed = 1; c.textContent = "Send: " + o; } };
        chips.append(c);
      });
      box.append(chips);
    }
    const ta = el("textarea", "ow-reply"); ta.rows = 2; ta.placeholder = "Reply (Enter sends, Shift+Enter new line, Esc leaves the box)";
    ta.value = drafts[a.id] || "";
    ta.oninput = () => { drafts[a.id] = ta.value; };
    ta.onfocus = () => typing = true; ta.onblur = () => typing = !!ta.value;
    ta.onkeydown = e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); reply(); } };
    box.append(ta);

    const verbs = el("div", "ow-verbs");
    const v = (label, k, fn, cls = "") => { const b = el("button", "ow-btn " + cls, label); b.title = `${label.replace(" ▾", "")} (${k})`; b.dataset.key = k; b.onclick = fn; verbs.append(b); return b; };
    v("Reply", "r", reply, "primary");
    v("Do it yourself", "d", () => act("do-it-yourself", "Handed back: the agent will finish and report", false, send(DIY_TEXT)));
    const blk = v("Block time ▾", "b", () => { menu.hidden = !menu.hidden; if (!menu.hidden) menu.firstChild.focus(); });
    v("Dismiss", "x", () => act("dismiss", "Dismissed until a new reply", true, () => post("/api/triage", { id: a.id, ask: key, verb: "dismiss" })));
    const fo = v(a.exited ? "Open tab to resume" : "Open tab", "o", () => post("/api/focus", { workspace: a.session.workspace, surface: a.id }).catch(e => toast("Could not open the tab: " + e.message)), a.exited ? "primary" : "ghost"); fo.dataset.walk = "open-need";
    if (a.exited) { verbs.querySelectorAll("button").forEach(b => { if (b !== fo && b !== blk && b.dataset.key !== "x") b.disabled = true; }); ta.disabled = true; box.querySelectorAll(".ow-chip").forEach(c => c.disabled = true); verbs.firstChild.classList.remove("primary"); }
    const menu = el("div", "ow-menu"); menu.hidden = true;
    menu.onkeydown = e => { const bs = [...menu.children], i = bs.indexOf(document.activeElement);
      if (e.key === "ArrowRight" || e.key === "ArrowDown") { e.preventDefault(); bs[(i + 1) % bs.length].focus(); }
      else if (e.key === "ArrowLeft" || e.key === "ArrowUp") { e.preventDefault(); bs[(i - 1 + bs.length) % bs.length].focus(); }
      else if (e.key === "Escape") { e.stopPropagation(); menu.hidden = true; blk.focus(); } };
    const at9 = (addDays, weekday) => { const d = new Date(); d.setHours(9, 0, 0, 0); if (weekday != null) { do d.setDate(d.getDate() + 1); while (d.getDay() !== weekday); } else d.setDate(d.getDate() + addDays); return d.getTime(); };
    [["In 3 hours", Date.now() + 3 * 3600e3], ["Tomorrow 9am", at9(1)], ["Monday 9am", at9(0, 1)], ["Next week", at9(7)]].forEach(([l, until]) => {
      const b = el("button", "ow-btn", l);
      b.onclick = () => act("block", `Blocked until ${new Date(until).toLocaleString([], { weekday: "short", hour: "numeric", minute: "2-digit" })}`, true, () => post("/api/triage", { id: a.id, ask: key, verb: "block", until }));
      menu.append(b);
    });
    box.append(verbs, menu);
    const more = el("details", "ow-full"); more.append(el("summary", null, "Full last reply"), el("pre", null, (a.session.full || "").slice(-4000)));
    box.append(more);
    return box;
  }

  // shrink the task's marker before the map redraws without it (skipped under reduced motion)
  function animateOut(taskId) {
    const b = taskId && document.querySelector(`.blip[data-id="${CSS.escape(taskId)}"] .bi`);
    if (!b || reduced.matches) return Promise.resolve();
    b.classList.add("out");
    return new Promise(r => setTimeout(r, 180));
  }

  async function refresh() {
    try { await load(); } catch (e) { document.querySelector(".ow-sub").textContent = "Server unreachable: " + e.message; return; }
    paintHeader();
    paintStuck();
    if (renderFn) renderFn(data, { selected: openId });
    paintPanel();
  }

  function nextAsk() {
    if (!data.asks.length) { close(); return; }
    const ids = [...new Set(data.asks.map(a => a.task.id))];
    const i = ids.indexOf(openId);
    open(ids[i < 0 ? 0 : (i + 1) % ids.length]);
  }

  function start(title, viewName, render) {
    renderFn = render;
    log("open", viewName);
    header(title, viewName);
    document.body.append(panel);
    document.addEventListener("keydown", e => {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.target.closest && e.target.closest("textarea,input")) { if (e.key === "Escape") e.target.blur(); return; }
      if (e.key === "Escape") close();
      else if (e.key === "n") { e.preventDefault(); nextAsk(); } // preventDefault: the n must not land in the reply box that gets focus
      else if (!panel.hidden && "rdbxo".includes(e.key) && e.key.length === 1) {
        // the letter shown in each verb's tooltip, for the first ask in the panel
        const b = panel.querySelector(`.ow-ask [data-key="${e.key}"]:not(:disabled)`);
        if (b) { e.preventDefault(); b.click(); }
      }
    });
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) localStorage.setItem("ow.seenAt", Date.now());
      else { seenAt = Number(localStorage.getItem("ow.seenAt")) || seenAt; if (data) { recount(); paintHeader(); if (renderFn) renderFn(data, { selected: openId }); } }
    });
    refresh();
    setInterval(refresh, 5000);
  }

  const toastEl = el("div", "ow-toast"); toastEl.hidden = true; let toastTimer = null;
  function toast(label, undo) {
    if (!toastEl.isConnected) document.body.append(toastEl);
    toastEl.replaceChildren(el("span", null, label));
    if (undo) { const u = el("button", "ow-btn", "Undo"); u.onclick = () => { toastEl.hidden = true; undo(); }; toastEl.append(u); }
    toastEl.hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => toastEl.hidden = true, 8000);
  }
  const tip = el("div", "ow-tip"); tip.hidden = true;
  function showTip(e, title, line) { if (!tip.isConnected) document.body.append(tip); tip.hidden = false; tip.replaceChildren(el("b", null, title), el("span", null, line || "")); tip.style.left = Math.min(innerWidth - 340, e.clientX + 14) + "px"; tip.style.top = (e.clientY + 14) + "px"; }
  function hideTip() { tip.hidden = true; }

  return { family, refresh, post, get drafting() { return Object.values(drafts).some(Boolean); }, log, showTip, hideTip, start, open, close, ago, DAY, get data() { return data; }, get selected() { return openId; } };
})();
