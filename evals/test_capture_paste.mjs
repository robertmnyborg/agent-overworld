// Pastes copied HTML into the capture box from hammerspoon/init.lua and checks the note and what Send posts.
// Runs in the automation Chrome (CDP :9223). Usage: node evals/test_capture_paste.mjs
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
const lua = readFileSync(new URL("../hammerspoon/init.lua", import.meta.url), "utf8");
const page = lua.split("CAPTURE_HTML = [[")[1].split("]]")[0];
assert(page.trimEnd().endsWith("</script>"), "a ]] inside the page ends the Lua string early");
const target = await (await fetch("http://127.0.0.1:9223/json/new?about:blank", { method: "PUT" })).json();
const ws = new WebSocket(target.webSocketDebuggerUrl); await new Promise(o => ws.onopen = o);
let seq = 0; const waiting = new Map(); ws.onmessage = m => { const d = JSON.parse(m.data); waiting.get(d.id)?.(d); };
const run = expression => new Promise((ok, bad) => { const id = ++seq;
  waiting.set(id, d => d.result.exceptionDetails ? bad(new Error(JSON.stringify(d.result.exceptionDetails))) : ok(d.result.result.value));
  ws.send(JSON.stringify({ id, method: "Runtime.evaluate", params: { expression, returnByValue: true, userGesture: true } })); });
async function paste(html, link = "") {
  const init = JSON.stringify({ link, note: "", shot: "", hint: "" });
  const doc = page.replace("<script>", "<script>window.sent=[];window.webkit={messageHandlers:{capture:{postMessage:m=>sent.push(m)}}};").replace("__INIT__", () => init);
  return run(`(()=>{document.open();document.write(${JSON.stringify(`<body>`)}+"<iframe id=f style='width:600px;height:300px'></iframe>");document.close();
    const w=f.contentWindow;w.document.open();w.document.write(${JSON.stringify(doc)});w.document.close();
    const d=new w.DataTransfer();d.setData('text/html',${JSON.stringify(html)});d.setData('text/plain','plain');
    const t=w.document.getElementById('t');t.focus();const e=new w.ClipboardEvent('paste',{clipboardData:d,bubbles:true,cancelable:true});t.dispatchEvent(e);
    w.document.getElementById('s').click();return {taken:e.defaultPrevented,note:t.value,sent:w.sent.at(-1).text}})()`);
}
const ul = (indent, ...items) => `<ul data-stringify-type="unordered-list" data-indent="${indent}">${items.map(i => `<li data-stringify-indent="${indent}">${i}</li>`).join("")}</ul>`;
const cases = {
  "Slack nested bullets": [`<meta charset='utf-8'><div class="p-rich_text_section">Goals:</div>${ul(0, "one", "two")}${ul(1, "two a")}${ul(0, "<b>three</b> x")}`, "Goals:\n- one\n- two\n   - two a\n- **three** x"],
  "Slack numbered list split by a nested one": [`<ol data-indent="0" start="1"><li>a</li><li>b</li></ol>${ul(1, "b1")}<ol data-indent="0" start="3"><li>c</li></ol>`, "1. a\n2. b\n   - b1\n3. c"],
  "Slack checklist": [`<ul data-stringify-type="check-list" data-indent="0"><li data-checked="true">a</li><li data-checked="false">b</li></ul>`, "- [x] a\n- [ ] b"],
  "only nested items": [ul(1, "a", "b"), "- a\n- b"],
  "Slack paragraph break, code, quote": [`<div>a <i>b</i><span data-stringify-type="paragraph-break"></span>c <code>d</code></div><pre>x\n  y</pre><blockquote>q<br>r</blockquote>`, "a _b_\n\nc `d`\n\n```\nx\n  y\n```\n\n> q\n> r"],
  "web page nested list": [`<ul>\n <li>a\n  <ul>\n   <li>b</li>\n  </ul>\n </li>\n <li><p>c</p></li>\n</ul>`, "- a\n   - b\n- c"],
  "Google Docs": [`<b style="font-weight:normal;"><p><span>t</span></p><ul><li><p>a</p></li><ul><li><p>b</p></li></ul></ul></b>`, "t\n\n- a\n   - b"],
  "code block with a div per line": [`<pre><div>if (a) {</div><div>  b();</div><div><br></div><div>}</div></pre>`, "```\nif (a) {\n  b();\n\n}\n```"],
  "line breaks kept by pre-wrap": [`<span style="white-space: pre-wrap;">line1 <b>x</b>\nline2\n- line3</span>`, "line1 **x**\nline2\n- line3"],
  "source line breaks without pre-wrap": [`<div style="white-space: normal;">a\n <b>b</b></div>`, "a **b**"],
  "definition list": [`<dl><dt><b>Name</b></dt><dd>Ann</dd><dt><b>Age</b></dt><dd>5</dd></dl>`, "**Name**\nAnn\n**Age**\n5"],
  "blank line as an empty div": [`<div><b>Hi</b></div><div><br></div><div>second para</div>`, "**Hi**\n\nsecond para"],
  "line break that ends a div": [`<div><b>a</b><br></div><div>b</div>`, "**a**\nb"],
  "indent kept by white-space: pre": [`<div style="white-space: pre;"><div><b>if</b> x:</div><div>    y()</div><div>\tz()</div></div>`, "**if** x:\n    y()\n\tz()"],
  "indent by non-breaking spaces": [`<div><b>a</b></div><div>&nbsp;&nbsp;b</div>`, "**a**\n  b"],
  "quote with an indent": [`<blockquote><div>a</div><div>&nbsp;&nbsp;b</div></blockquote>`, "> a\n>   b"],
  "line break in an item": [`<ul><li>a<br>b</li></ul>`, "- a\n   b"],
};
let bad = 0;
const check = (name, fn) => { try { fn(); console.log("ok  ", name); } catch (e) { bad++; console.log("FAIL", name, "\n", e.message); } };
for (const [name, [html, want]] of Object.entries(cases)) { const r = await paste(html); check(name, () => assert.equal(r.note, want)); }
const plain = await paste(`<div style="color:#fff"><span>const a = 1;</span></div>`);
check("no formatting: the normal paste runs", () => assert.equal(plain.taken, false));
const linked = await paste(ul(0, "a", "b"), "https://x.slack.com/archives/C1/p1");
check("list after a link starts on its own line", () => assert.equal(linked.sent, "https://x.slack.com/archives/C1/p1\n- a\n- b"));
await fetch(`http://127.0.0.1:9223/json/close/${target.id}`);
process.exit(bad ? 1 : 0);
