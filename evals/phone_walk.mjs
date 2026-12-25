#!/usr/bin/env node
// Phone page: list -> tap a session -> its conversation shows in the page -> reply -> back to the same place in the list.
// Runs in the automation Chrome (:9223) against evals/test_server.py, where every POST is stubbed.
// Usage: node evals/phone_walk.mjs [--shots <folder>]
import { writeFileSync } from "node:fs";
const BASE = "http://127.0.0.1:7718", CDP = "http://127.0.0.1:9223", i = process.argv.indexOf("--shots"), DIR = i > 0 ? process.argv[i + 1] : null;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const target = await (await fetch(`${CDP}/json/new?about:blank`, { method: "PUT" })).json();
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((ok, bad) => { ws.onopen = ok; ws.onerror = bad; });
let seq = 0; const waiting = new Map(), errors = [];
ws.onmessage = m => { const d = JSON.parse(m.data); if (d.method === "Runtime.exceptionThrown") errors.push(d.params.exceptionDetails.exception?.description);
  if (waiting.has(d.id)) { waiting.get(d.id)(d); waiting.delete(d.id); } };
const send = (method, params = {}) => new Promise(r => { const id = ++seq; waiting.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
const run = async e => { const r = await send("Runtime.evaluate", { expression: e, awaitPromise: true, returnByValue: true });
  if (r.result.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description); return r.result.result.value; };
const until = async (e, what) => { for (let n = 0; n < 60; n++) { if (await run(e)) return; await sleep(200); } throw new Error("never: " + what); };
const shot = async name => { if (DIR) writeFileSync(`${DIR}/${name}.png`, Buffer.from((await send("Page.captureScreenshot")).result.data, "base64")); };
const tap = async sel => {
  const p = await run(`(() => { const r = (${sel}).getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; })()`);
  for (const type of ["mousePressed", "mouseReleased"]) await send("Input.dispatchMouseEvent", { type, ...p, button: "left", clickCount: 1 });
};
const wide = `Math.max(document.documentElement.scrollWidth, document.getElementById("page").scrollWidth)`;
let bad = 0; const check = (ok, what, got = "") => { console.log(ok ? "ok  " : "FAIL", what, ok ? "" : got); bad += !ok; };
try {
  await send("Runtime.enable"); await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
  await send("Page.navigate", { url: BASE + "/m" });
  await until(`document.querySelectorAll("a.s").length`, "the list");
  const all = (await (await fetch(BASE + "/api/rail")).json()).tree.flatMap(e => e.workspaces || [e]).flatMap(w => w.sessions);
  const codes = [], queue = [...all];  // four at a time: the server's queue is short
  await Promise.all([1, 2, 3, 4].map(async () => { while (queue.length) codes.push((await fetch(BASE + "/api/thread?surface=" + queue.pop().terminal)).status); }));
  check(codes.every(c => c === 200), `every session's conversation loads (${codes.length})`, codes.join());
  check((await fetch(BASE + "/api/thread?surface=--help")).status === 400, "a bad session id is refused");
  check(await run(`[...document.querySelectorAll("#rail a.s")].every(a => /^#s=term_[0-9a-f]{32}$/.test(a.getAttribute("href")))`), "every row opens inside the page");
  await run(`document.getElementById("page").scrollTop = 260`); await sleep(100);
  const row = `[...document.querySelectorAll("#rail a.s")].find(a => { const y = a.getBoundingClientRect().y; return y > 200 && y < 700 && a.querySelector('img[alt="Claude"]'); })`;
  const at = await run(`document.getElementById("page").scrollTop`), name = await run(`${row}.querySelector(".name").textContent`);
  await tap(row);
  await until(`document.querySelectorAll(".msg, .screen").length`, "the conversation"); await sleep(300);
  check(await run(`document.querySelector("#shead h1").textContent`) === name, "the header names the tapped session");
  check(await run(`document.getElementById("rail").hidden && !document.getElementById("compose").hidden`), "the list gives way to the session");
  check(await run(`(p => p.clientHeight + p.scrollTop > p.scrollHeight - 4)(document.getElementById("page"))`), "it opens at the newest message");
  check(await run(wide) === 390, "nothing runs off the side", await run(wide));
  await shot("session");
  check(await run(`!document.querySelector('#session a[href^="cmux:"]') && !!document.querySelector(".sinfo button")`), "Open on the Mac is a button, not a link");
  await run(`window.__back = document.querySelector("a.back")`); await sleep(6500);
  check(await run(`document.querySelector("a.back") === window.__back`), "the back link stays put while the page refreshes");
  check(await run(`inline(document.createElement("p"), "**open and half").textContent`) === "**open and half", "an unclosed mark loses no text");
  if (await run(`!document.getElementById("ctext").disabled`)) {
    await tap(`document.getElementById("ctext")`); await send("Input.insertText", { text: "walk test reply" });
    await tap(`document.querySelector("#compose button")`); await sleep(300);
    check(await run(`[...document.querySelectorAll(".msg.you.sending")].some(m => m.textContent === "walk test reply")`), "a sent reply shows at once");
    await shot("reply");
  }
  await tap(`document.querySelector("a.back")`); await sleep(300);
  check(await run(`!document.getElementById("rail").hidden && document.getElementById("session").hidden`), "Sessions goes back to the list");
  check(Math.abs(await run(`document.getElementById("page").scrollTop`) - at) < 3, "at the same place", await run(`document.getElementById("page").scrollTop`) + " vs " + at);
  await shot("list");
  await run(`document.getElementById("v-branches").click()`); await sleep(200);
  check(await run(`document.querySelectorAll("#trees a").length`) === await run(`document.querySelectorAll("#tree a.s").length`), "Branches shows every session the list shows");
  check(await run(`new Set([...document.querySelectorAll("#trees a")].map(a => a.getAttribute("href"))).size === document.querySelectorAll("#trees a").length`), "each once");
  check(await run(wide) === 390 && await run(`[...document.querySelectorAll("#trees a")].every(a => a.offsetHeight >= 44)`), "Branches fits the screen, rows tall enough to tap");
  await shot("branches");
  await run(`document.getElementById("page").scrollTop = 500`); await sleep(100);
  const limb = `[...document.querySelectorAll("#trees a")].find(a => a.getBoundingClientRect().y > 300)`, limbName = await run(`${limb}.textContent`), was = await run(`document.getElementById("page").scrollTop`);
  await tap(limb); await until(`document.querySelector("#shead h1")?.textContent === ${JSON.stringify(limbName)}`, "a session from Branches"); await sleep(500);
  check(await run(`document.querySelector("a.back").textContent`) === "Branches", "its way back says Branches");
  await tap(`document.querySelector("a.back")`); await sleep(300);
  check(await run(`!document.getElementById("branches").hidden`) && Math.abs(await run(`document.getElementById("page").scrollTop`) - was) < 3, "back in Branches at the same place");
  await run(`document.getElementById("page").scrollTop = 1100`); await sleep(100); await shot("branches2");
  await run(`document.getElementById("v-answer").click()`); await run(`document.getElementById("page").scrollTop = 0`); await sleep(200);
  if (await run(`document.querySelectorAll(".ask a.t").length`)) {
    await tap(`document.querySelector(".ask a.t")`); await until(`document.querySelectorAll(".msg, .screen").length`, "a session from Answer");
    await run("history.back()"); await sleep(300);
    check(await run(`!document.getElementById("answer").hidden`), "back from an Answer card returns to Answer");
  }
  await run(`location.hash = "#s=term_" + "0".repeat(32)`); await sleep(800);
  check(await run(`document.getElementById("session").textContent.includes("This tab is closed.")`), "a closed session says so");
  check(await run(`!document.querySelector('a[href^="cmux:"]')`), "no cmux:// link in a page the Mac's browser draws");
  check(!errors.length, "no page errors", errors.join("\n"));
} finally { await fetch(`${CDP}/json/close/${target.id}`); ws.close(); }
process.exit(bad ? 1 : 0);
