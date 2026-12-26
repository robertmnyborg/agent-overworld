#!/usr/bin/env node
// The one page (proto/branches.html), on a phone (/m) and on the Mac with a simulated dock, in about 30 seconds.
// Runs in the automation Chrome (:9223) against evals/test_server.py, where every POST is stubbed.
// Usage: node evals/page_walk.mjs [--port 7718] [--shots <folder>]
import { writeFileSync } from "node:fs";
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const BASE = `http://127.0.0.1:${arg("--port", 7718)}`, CDP = "http://127.0.0.1:9223", DIR = arg("--shots");
const sleep = ms => new Promise(r => setTimeout(r, ms));
const IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1";
let bad = 0; const check = (ok, what, got = "") => { console.log(ok ? "ok  " : "FAIL", what, ok ? "" : got); bad += !ok; };
// record every POST; pretend the server docks what it is asked to
const HOOK = `window.__posts = []; window.__dock = null; { const f = window.fetch; window.fetch = async (u, o) => {
  if (o && o.method === "POST") { __posts.push([u, o.body]); if (u === "/api/dock") __dock = JSON.parse(o.body).surface; if (u === "/api/undock") __dock = null; }
  const r = await f(u, o); if (window.__goal && String(u).startsWith("/api/goal")) return new Response(JSON.stringify(__goal)); if (u !== "/api/state") return r; const j = await r.json(); j.docked = __dock; return new Response(JSON.stringify(j), { status: r.status }); }; }`;

async function tab(name, w, h, phone, path, body) {
  const target = await (await fetch(`${CDP}/json/new?about:blank`, { method: "PUT" })).json(), ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = no; });
  let seq = 0; const waiting = new Map(), errors = [];
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.method === "Runtime.exceptionThrown") errors.push(d.params.exceptionDetails.exception?.description); waiting.get(d.id)?.(d); waiting.delete(d.id); };
  const send = (method, params = {}) => new Promise(r => { const id = ++seq; waiting.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
  const run = async e => { const r = await send("Runtime.evaluate", { expression: e, awaitPromise: true, returnByValue: true }); if (r.result.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description); return r.result.result.value; };
  const until = async (e, what) => { for (let n = 0; n < 75; n++) { if (await run(e)) return; await sleep(200); } throw new Error("never: " + what); };
  const size = (w, h) => send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: phone ? 2 : 1, mobile: phone, screenWidth: phone || w < 560 ? w : 1720, screenHeight: phone || w < 560 ? h : 1000 });
  const click = async sel => { const p = await run(`(() => { const r = (${sel}).getBoundingClientRect(); return { x: r.x + Math.min(60, r.width / 2), y: r.y + r.height / 2 }; })()`); for (const type of ["mousePressed", "mouseReleased"]) await send("Input.dispatchMouseEvent", { type, ...p, button: "left", clickCount: 1 }); };
  const shot = async n => { if (DIR) writeFileSync(`${DIR}/${n}.png`, Buffer.from((await send("Page.captureScreenshot")).result.data, "base64")); };
  const key = async (k, code = 0) => { for (const type of ["keyDown", "keyUp"]) await send("Input.dispatchKeyEvent", { type, key: k, windowsVirtualKeyCode: code, ...(k.length === 1 && type === "keyDown" ? { text: k } : {}) }); };
  try {
    await send("Runtime.enable"); await send("Page.enable"); await size(w, h);
    if (phone) await send("Emulation.setUserAgentOverride", { userAgent: IPHONE });
    await send("Page.addScriptToEvaluateOnNewDocument", { source: HOOK });
    await send("Page.navigate", { url: BASE + path }); await until(`document.querySelectorAll(".row").length`, name + ": the map");
    await body({ name: name.replace(" ", "-"), run, until, click, shot, key, size, type: text => send("Input.insertText", { text }), ok: (v, what, got) => check(v, `${name}: ${what}`, got) });
    check(!errors.length, `${name}: no page errors`, errors.join("\n"));
  } catch (e) { check(false, `${name}: finished`, e.message); } finally { await fetch(`${CDP}/json/close/${target.id}`); ws.close(); }
}
// the longest note the rules allow, and then some
const LONG = { goal: "Get the Desk and Parley pull requests reviewed, approved, merged and switched on so that Parley can read Desk from production", state: "open", left: "Tony has to review both pull requests, set up sign-in for the production service and follow the switch-on steps from Monday" };
const DONE = { goal: "Find the usual yearly value of a Discover deal", state: "done", proof: "A new Discover deal is worth about $10K a year.", unchecked: "full-year value of pilots", left: "" };
const press = (box, label) => `[...document.querySelectorAll("${box} .btn")].find(b => b.textContent === "${label}")`;
const inside = box => `[...document.querySelectorAll("${box}, ${box} .btn")].every(e => { const r = e.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth; }) && [...document.querySelectorAll("${box} .btn, ${box} p")].every(e => e.getBoundingClientRect().bottom <= document.querySelector("${box}").getBoundingClientRect().bottom)`;
async function closing(t, box, id) { // the note, then Close on a quiet session and on one that is working
  const say = async (g, want) => { await t.run(`__goal = ${JSON.stringify(g)}; look("${id}")`); await t.until(`document.querySelector("${box} .stand").textContent.includes(${JSON.stringify(want)})`, want); };
  const node = `data.nodes.get("${id}")`, calm = `(n => { n.state = "quiet"; n.stopped = false; n.s.needs = false; n.s.status = "idle"; n.s.turn_role = "assistant"; n.s.subagents = []; n.kids = []; })(${node}); draw(true)`;
  const high = await t.run(`document.querySelector("${box}").offsetHeight`);
  await t.run(calm); await say(LONG, "Not done. Tony"); t.ok(await t.run(inside(box)), "a long goal and verdict stay inside the note"); await t.shot(t.name + "-note-open");
  await t.run(calm); await say(DONE, "Done. Not checked: full-year"); t.ok(await t.run(`document.querySelector("${box}").offsetHeight`) === high, "the note keeps its height"); await t.shot(t.name + "-note-done");
  await t.run(calm); await say({ goal: "", state: "unsure", left: "it has not replied to anything yet" }, "Can't tell. It has not");
  await t.run(calm + `; ${node}.s.status = "working"; draw(true)`); await t.run(`${press(box, "Close")}.click()`);
  t.ok(await t.run(`document.querySelector("${box}").textContent.includes("Closing stops it now") && !leaving.size`), "Close on a working session asks first");
  const spot = b => t.run(`(r => [r.right, r.top].join())(${press(box, b)}.getBoundingClientRect())`), there = await spot("Keep open"); await t.shot(t.name + "-note-sure");
  await t.run(`${press(box, "Keep open")}.click()`); t.ok(await t.run(`!!${press(box, "Close")} && !__posts.some(p => p[0] === "/api/close-session")`), "Keep open changes nothing"); t.ok(await spot("Close") === there, "Keep open sat where Close was, so a double click closes nothing");
  await t.run(calm); await t.run(`${press(box, "Close")}.click()`); await sleep(200);
  t.ok(await t.run(`$("toast").textContent.includes("Closing ") && !__posts.some(p => p[0] === "/api/close-session")`), "Close waits for Undo"); await t.run(`doUndo()`); await sleep(400);
  t.ok(await t.run(`!leaving.size && !document.querySelector("${box}").hidden && !!${press(box, "Close")}`), "Undo keeps it, still open");
  await t.run(calm); await t.run(`${press(box, "Close")}.click()`); await sleep(200); await t.run(`flush(); toast("Something else")`); t.ok(await t.run(`leaving.size === 1 && document.querySelector('li[data-id="${id}"] .q').textContent === "Closing. Undo" && !__posts.some(p => p[0] === "/api/close-session")`), "other clicks neither hurry the close nor take Undo away"); await t.until(`__posts.some(p => p[0] === "/api/close-session")`, "the close");
  t.ok(await t.run(`(p => p.length === 1 && p[0][1] === JSON.stringify({ surface: "${id}", seen: "quiet" }))(__posts.filter(p => p[0] === "/api/close-session"))`), "left alone it closes that one session, once"); await t.run(`__goal = null`);
}
const rowAt = (lo, hi) => `[...document.querySelectorAll(".row")].find(a => { const y = a.getBoundingClientRect().y; return y > ${lo} && y < ${hi} && !data.nodes.get(a.closest("li").dataset.id).s.exited; })`;
const fits = `document.documentElement.scrollWidth <= innerWidth && $("map").scrollWidth <= $("map").clientWidth`;
const all = (await (await fetch(BASE + "/api/rail")).json()).tree.flatMap(e => e.workspaces || [e]).flatMap(w => w.sessions);

async function threads() {
  const codes = [], queue = [...all]; // three at a time: the server's queue is short
  await Promise.all([1, 2, 3].map(async () => { while (queue.length) codes.push((await fetch(BASE + "/api/thread?surface=" + queue.pop().terminal)).status); }));
  check(codes.every(c => c === 200), `every session's conversation loads (${codes.length})`, codes.join());
  check((await fetch(BASE + "/api/thread?surface=--help")).status === 400, "a bad session id is refused");
  const kept = await Promise.all(["/m", "/api/state", "/api/rail", "/api/triage"].map(async u => (await fetch(BASE + u)).headers.get("cache-control")));
  check(kept.every(c => c === "no-store"), "no answer may be saved and shown again later", kept.join());
}
const phone = () => tab("phone", 390, 844, true, "/m", async t => {
  t.ok(await t.run(`document.querySelectorAll(".row").length`) === all.length, "every session shows once");
  t.ok(await t.run(fits), "nothing runs off the side");
  t.ok(await t.run(`[...document.querySelectorAll(".row,.q")].every(a => a.offsetHeight >= 44)`), "rows tall enough to tap");
  await t.shot("phone");
  await t.run(`$("map").scrollTop = 300`); const row = rowAt(200, 700), at = await t.run(`$("map").scrollTop`), name = await t.run(`${row}.querySelector(".nm").textContent`);
  await t.click(row); await t.until(`document.querySelectorAll("#talk > .msg.agent, #talk > .msg.you, .screen").length`, "the conversation"); await sleep(300);
  t.ok(await t.run(`$("side").querySelector(".top b").textContent`) === name && !(await t.run(`$("map").offsetHeight`)), "the session opens in the page, named");
  t.ok(await t.run(`$("talk").scrollHeight - $("talk").scrollTop - $("talk").clientHeight < 4`), "it opens at the newest message");
  t.ok(await t.run(`document.documentElement.scrollWidth <= innerWidth`), "a session does not run off the side");
  t.ok(await t.run(`!__posts.some(p => p[0] === "/api/dock")`), "a tap never moves a tab on the Mac");
  t.ok(await t.run(`$("incmux").href.startsWith("cmux://tab/")`), "it offers the real tab in the app");
  await t.shot("phone-session");
  await t.size(390, 500); await t.until(`$("talk").clientHeight < 500 && $("talk").scrollHeight - $("talk").scrollTop - $("talk").clientHeight < 4`, "the newest message in view when the keyboard opens"); await t.size(390, 844); await sleep(300);
  await t.click(`pane`); await t.type("walk test reply"); await t.click(`paneGo`); await sleep(200);
  t.ok(await t.run(`!!document.querySelector(".msg.you.sending") && !__posts.some(p => p[0] === "/api/send")`), "a reply shows at once and waits for Undo");
  await sleep(3500); t.ok(await t.run(`!!document.querySelector(".msg.you.sending")`), "it stays through a refresh");
  await t.run(`Object.defineProperty(document, "hidden", { configurable: true, value: true }); document.dispatchEvent(new Event("visibilitychange", { bubbles: true }))`); await sleep(300);
  t.ok(await t.run(`__posts.filter(p => p[0] === "/api/send").length`) === 1, "leaving the app sends it, once");
  t.ok(await t.run(`!undoNow`), "and Undo is gone with it"); await t.run(`delete document.hidden`);
  await t.run(`__dock = "${all[0].terminal}"`); await t.run(`tick()`); t.ok(await t.run(`$("beside").hidden && !beside()`), "a tab docked on the Mac does not show on the phone"); await t.run(`__dock = null`);
  await t.click(`$("back")`); await sleep(300);
  t.ok(Math.abs(await t.run(`$("map").scrollTop`) - at) < 60, "Back returns to the same place", await t.run(`$("map").scrollTop`) + " vs " + at);
  const quiet = await t.run(`${row}.closest("li").dataset.id`); await t.run(`read("${quiet}")`); await t.until(`!$("about").hidden`, "the note"); await closing(t, "#about", quiet); await sleep(300);
  t.ok(await t.run(`!reading && !!$("map").offsetHeight`), "after closing the phone is back on the list");
  await t.run(`location.hash = "#s=term_" + "0".repeat(32)`); await t.until(`$("talk").textContent.includes("This tab is closed.") || $("talk").textContent.includes("Could not load")`, "a closed session says so");
});
// cmux's laptop button: the page runs in a browser on the Mac that calls itself a Mac, on a screen the size of the phone's
const streamed = path => tab(`streamed ${path}`, 393, 645, false, path, async t => {
  await t.run(`__dock = "${all[0].terminal}"`); await t.run(`tick()`); t.ok(await t.run(`$("beside").hidden && !beside()`), "a tab docked on the Mac does not show on the phone");
  await t.click(rowAt(150, 500)); await t.until(`document.querySelectorAll("#talk > .msg.agent, #talk > .msg.you, .screen").length`, "the conversation");
  t.ok(await t.run(`!$("side").hidden && !__posts.some(p => p[0] === "/api/dock")`), "a tap opens the session in the page and never moves a tab on the Mac");
  t.ok(await t.run(`$("incmux").hidden`), "no link that would open on the Mac");
  t.ok(await t.run(`pane.getBoundingClientRect().bottom <= innerHeight`), "the reply box is on the screen"); await t.shot("streamed" + path.replaceAll("/", "-"));
});
const mac = (w, h) => tab(`mac ${w}`, w, h, false, "/proto/branches.html", async t => {
  t.ok(await t.run(fits), "nothing runs off the side");
  await t.run(`move(null, "Trying", "Could not open it", async () => { throw new Error("no such tab"); })`); await sleep(100);
  t.ok(await t.run(`$("beside").hidden && $("toast").textContent.includes("Could not open it: no such tab")`), "a failed open says why and does not stay"); await t.run(`$("toast").hidden = true`);
  await t.shot("mac-" + w);
  await t.run(`$("map").scrollTop = 200`); const row = rowAt(h * .5, h * .9), id = await t.run(`${row}.closest("li").dataset.id`), y = await t.run(`topOf("${id}")`);
  await t.click(row); await t.until(`__posts.some(p => p[0] === "/api/dock" && JSON.parse(p[1]).surface === "${id}")`, "a click docks the session");
  await sleep(300); await t.size(Math.round(w / 2), h); await t.until(`$("beside").textContent.includes("Send back")`, "the strip offers the way back"); await sleep(300);
  const now = await t.run(`topOf("${id}")`); t.ok(Math.abs(now - y) < 3, "the clicked row stays put when the tab opens beside it", `${y} -> ${now}`);
  t.ok(await t.run(`$("side").hidden && document.querySelector('li.sel').dataset.id === "${id}"`), "the row is marked and no copy of the conversation opens");
  t.ok(await t.run(fits + ` && $("beside").scrollWidth <= innerWidth`), "the half window fits"); await t.shot(`mac-${w}-beside`);
  await closing(t, "#beside", id); await sleep(300);
  const other = rowAt(170, h * .6); await t.click(other); await sleep(1500);
  t.ok(await t.run(`__posts.filter(p => p[0] === "/api/dock").length`) === 2 && await t.run(`$("side").hidden`), "a second click swaps it, also in a narrow pane");
  await t.click(`[...document.querySelectorAll("#beside .btn")].find(b => b.textContent === "Send back")`); await t.until(`$("beside").hidden`, "Send back clears the strip"); await t.size(w, h); await sleep(300);
  if (!(await t.run(`needing().some(n => !n.stopped && !n.s.exited)`))) return;
  const ask = await t.run(`[...document.querySelectorAll("li.needs")].map(l => l.dataset.id).find(i => { const n = data.nodes.get(i); return !n.stopped && !n.s.exited; })`), count = await t.run(`needing().length`), asked = await t.run(`askKey(data.nodes.get("${ask}").s).length`); // some sessions wait without a question
  await t.run(`answer("${ask}")`); await t.type("walk"); await t.key("Enter", 13); await sleep(150);
  t.ok(await t.run(`needing().length`) === count - 1, "an answer leaves the list at once");
  await t.key("z"); await sleep(150); t.ok(await t.run(`needing().length === ${count} && document.activeElement.value === "walk" && !__posts.some(p => p[0] === "/api/send")`), "z takes it back, unsent");
  await t.key("Enter", 13); await t.until(`__posts.some(p => p[0] === "/api/send")`, "the send"); await sleep(1500);
  t.ok(await t.run(`(p => p.length === 1 && JSON.parse(p[0][1]).ask.length > 0 === ${asked > 0})(__posts.filter(p => p[0] === "/api/send"))`), "left alone it is sent once, with the question it answers", await t.run(`JSON.stringify([__posts.map(p => [p[0], p[1].slice(0, 160)]), $("toast").textContent, document.activeElement.tagName])`));
  await t.run(`(n => { send(n, "more", "more"); doUndo(); })(data.nodes.get("${ask}"))`); await t.run(`tick()`);
  t.ok(await t.run(`data.nodes.get("${ask}").state`) !== "needs", "undoing a second message does not bring back the answered question"); await t.run(`home()`); await sleep(100);
  const pick = await t.run(`needing().find(n => !n.stopped && !n.s.exited && n.s.action?.options?.length)?.id`);
  if (pick) { await t.run(`drafts["${pick}"] = "typed first"; answer("${pick}"); document.querySelector(".opts .btn").click()`); await sleep(100); await t.key("z"); await sleep(100);
    t.ok(await t.run(`document.querySelector(".ans textarea").value`) === "typed first", "Undo after an answer button brings back what was typed"); await t.run(`delete drafts["${pick}"]; closeAnswer()`); }
  const next = await t.run(`document.querySelector("li.needs")?.dataset.id`); if (!next) return;
  await t.run(`answer("${next}"); [...document.querySelectorAll(".ans .btn")].find(b => b.textContent === "Tomorrow")?.click()`); await sleep(300);
  t.ok(await t.run(`document.querySelector('li[data-id="${next}"] .q')?.textContent.startsWith("Until")`), "Tomorrow says so on the row");
  await t.run(`put["${next}"].until = Date.now() - 1`); await t.until(`data.nodes.get("${next}").state === "needs"`, "a question put off until tomorrow comes back when the time is up"); // the next refresh, 5 s at most
});
await Promise.all([threads(), phone(), streamed("/m"), streamed("/proto/branches.html"), mac(1190, 770), mac(1720, 1000)]);
process.exit(bad ? 1 : 0);
