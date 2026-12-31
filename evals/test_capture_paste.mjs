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
  return run(`(()=>{document.open();document.write(${JSON.stringify(`<!doctype html><body>`)}+"<iframe id=f style='width:600px;height:300px'></iframe>");document.close();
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
  "indent before a bold word": [`<div style="white-space: pre;"><div><b>if</b> x:</div><div>    <b>return</b> y</div></div>`, "**if** x:\n    **return** y"],
  "other block tags": [`<details><summary><b>More</b></summary>text</details><b>a</b><hr>b`, "**More**\ntext\n**a**\nb"],
  "span shown as a block": [`<span style="display: block;"><b>a</b></span><span>b</span>`, "**a**\nb"],
  "line break in an item": [`<ul><li>a<br>b</li></ul>`, "- a\n   b"],
};
let bad = 0;
const check = (name, fn) => { try { fn(); console.log("ok  ", name); } catch (e) { bad++; console.log("FAIL", name, "\n", e.message); } };
for (const [name, [html, want]] of Object.entries(cases)) { const r = await paste(html); check(name, () => assert.equal(r.note, want)); }
const plain = await paste(`<div style="color:#fff"><span>const a = 1;</span></div>`);
check("no formatting: the normal paste runs", () => assert.equal(plain.taken, false));
const linked = await paste(ul(0, "a", "b"), "https://x.slack.com/archives/C1/p1");
check("list after a link starts on its own line", () => assert.equal(linked.sent, "https://x.slack.com/archives/C1/p1\n- a\n- b"));
// Random pages: apart from the ** marks, the note must have the same lines, words and indents as the browser's own plain text.
const differ = await run(`(()=>{let seed=7;const rnd=n=>{seed=seed+0x6D2B79F5|0;let r=Math.imul(seed^seed>>>15,1|seed);r=r+Math.imul(r^r>>>7,61|r)^r;return ((r^r>>>14)>>>0)%n},pick=a=>a[rnd(a.length)];
  const toMarkdown=f.contentWindow.toMarkdown,box=document.body.appendChild(document.createElement('div'));box.style.width='5000px';
  const words=['a','b c',' d','e ','\\u00a0\\u00a0f','g\\n  h','<br>','<div><br></div>','<b>k</b>','<b> l </b>'],tags=['div','div','span','section','footer','figure','b','table','span style="display: block;"','div style="white-space: pre-wrap;"','div style="white-space: pre;"'];
  const make=d=>Array.from({length:1+rnd(3)},()=>{if(!d||rnd(3)===0)return pick(words);const t=pick(tags),x=make(d-1);return t==='table'?'<table><tr><td>'+x+'</td></tr></table>':'<'+t+'>'+x+'</'+t.split(' ')[0]+'>'}).join('');
  const lines=s=>s.replace(/\\*\\*/g,'').replace(/\\u00a0/g,' ').split('\\n').map(l=>l.trimEnd()).join('\\n').replace(/\\n{2,}/g,'\\n').trim();
  const out=[];for(let i=0;i<3000;i++){const h='<b>x</b><br>'+make(3);box.innerHTML=h;const want=lines(box.innerText),got=lines(toMarkdown(h));if(want!==got)out.push({h,want,got})}
  box.remove();out.sort((a,b)=>a.h.length-b.h.length);return {n:out.length,first:out.slice(0,6)}})()`);
check("3000 random pages match the browser's plain text", () => assert.equal(differ.n, 0, JSON.stringify(differ, null, 1)));
await fetch(`http://127.0.0.1:9223/json/close/${target.id}`);
process.exit(bad ? 1 : 0);
