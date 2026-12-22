// Interaction checks for the Rings view (rules in ~/.claude/interaction-quality.md), in the automation Chrome (CDP :9223)
// against the read-only test server. Usage: node evals/interaction_quality.mjs [--base http://127.0.0.1:7719] [--shots .shots]
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const BASE = arg("--base", "http://127.0.0.1:7719"), CDP = "http://127.0.0.1:9223", SHOTS = arg("--shots", ".shots");
if (BASE.includes(":7717")) { console.error("runs against the test server, never the live one"); process.exit(2); }
import { writeFileSync } from "node:fs";
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const target=await (await fetch(`${CDP}/json/new?about:blank`,{method:"PUT"})).json();
const ws=new WebSocket(target.webSocketDebuggerUrl); await new Promise(o=>ws.onopen=o);
let seq=0; const w=new Map(); ws.onmessage=m=>{const d=JSON.parse(m.data); if(d.id&&w.has(d.id)){w.get(d.id)(d);w.delete(d.id);}};
const send=(method,params={})=>new Promise(r=>{const id=++seq;w.set(id,r);ws.send(JSON.stringify({id,method,params}));});
const run=async e=>{const r=await send("Runtime.evaluate",{expression:e,awaitPromise:true,returnByValue:true}); if(r.result.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description||JSON.stringify(r.result.exceptionDetails)); return r.result.result.value;};
const shot=async n=>{const r=await send("Page.captureScreenshot",{format:"png"}); writeFileSync(`${SHOTS}/${n}.png`,Buffer.from(r.result.data,"base64"));};
const key=async (k,code)=>{await send("Input.dispatchKeyEvent",{type:"keyDown",key:k,code,text:k.length===1?k:undefined,windowsVirtualKeyCode:k==="Escape"?27:k.toUpperCase().charCodeAt(0)}); await send("Input.dispatchKeyEvent",{type:"keyUp",key:k,windowsVirtualKeyCode:k==="Escape"?27:0});};
const errs=[]; 
const out={};
const layout=`(()=>{const v=document.querySelector('#map').getBoundingClientRect(), btn=document.querySelector('.view summary').getBoundingClientRect();
 const els=[...document.querySelectorAll('.sector,.tag,.rlbl')].filter(t=>t.getAttribute('display')!=='none'); const vis=els.map(t=>Object.assign(t.getBoundingClientRect().toJSON(),{o:t.closest('.blip')||t})).filter(r=>r.width>0);
 const hit=(a,b)=>a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top;
 let ov=0; for(let i=0;i<vis.length;i++)for(let j=i+1;j<vis.length;j++) if(vis[i].o!==vis[j].o&&hit(vis[i],vis[j])) ov++;
 const sectors=[...document.querySelectorAll('.sector')].map(t=>t.getBoundingClientRect());
 const R=document.querySelector('#scope circle.ring:last-of-type');
 return {labelOverlaps:ov, sectorOffscreen:sectors.filter(r=>r.left<v.left||r.right>v.right).length, sectorUnderView:sectors.filter(r=>hit(r,btn)).length,
  scopeDiameter:Math.round([...document.querySelectorAll('#scope > circle.ring')].pop()?.getBoundingClientRect().width||0),
  navLinks:[...document.querySelectorAll('.ow-nav a')].map(a=>a.textContent), headerOverflow:document.querySelector('.ow-head').scrollWidth>document.querySelector('.ow-head').clientWidth,
  askBlips:document.querySelectorAll('.blip .bi > .b').length, doneBlips:document.querySelectorAll('.blip .done').length}})()`;
try{
await send("Page.enable"); await send("Runtime.enable");
ws.addEventListener("message",m=>{const d=JSON.parse(m.data); if(d.method==="Runtime.exceptionThrown") errs.push(d.params.exceptionDetails.exception?.description); if(d.method==="Runtime.consoleAPICalled"&&d.params.type==="error") errs.push(JSON.stringify(d.params.args.map(a=>a.value)));});
for (const W of [1440,900]) {
 await send("Emulation.setDeviceMetricsOverride",{width:W,height:900,deviceScaleFactor:1,mobile:false});
 await send("Page.navigate",{url:BASE+"/rings"}); await sleep(3500);
 await run(`localStorage.setItem('ow.rings.mode','one');localStorage.setItem('ow.rings.dist2','lanes')`);
 await send("Page.navigate",{url:BASE+"/rings"}); await sleep(3500);
 out["layout_"+W]=await run(layout); await shot(`iq2-rings-${W}`);
}
await send("Emulation.setDeviceMetricsOverride",{width:1440,height:900,deviceScaleFactor:1,mobile:false});
await send("Page.navigate",{url:BASE+"/rings"}); await sleep(3500);
// open the oldest ask with n
await key("n"); await sleep(100);
out.afterN=await run(`({panel:!document.querySelector('.ow-panel').hidden, focus:document.activeElement.className, titles:[...document.querySelectorAll('.ow-ask')[0].querySelectorAll('.ow-verbs .ow-btn')].map(b=>b.title)})`);
await shot("iq2-panel");
await key("Escape"); await sleep(50);
out.escBlurs=await run(`document.activeElement===document.body && !document.querySelector('.ow-panel').hidden`);
await key("b"); await sleep(50);
out.bOpensMenu=await run(`({menu:!document.querySelector('.ow-ask .ow-menu').hidden, focus:document.activeElement.textContent})`);
await key("ArrowRight"); await sleep(30); out.arrowMoves=await run(`document.activeElement.textContent`);
await key("Escape"); await sleep(50);
out.menuEsc=await run(`({menu:!document.querySelector('.ow-ask .ow-menu').hidden, focus:document.activeElement.textContent, panel:!document.querySelector('.ow-panel').hidden})`);
// dismiss with x, time until the ask leaves the map (POST stubbed ok)
out.dismiss=await run(`(async()=>{const id=OW.selected, n0=OW.data.asks.length, mine=OW.data.asks.filter(a=>a.task.id===id), askId=mine[0].id, only=mine.length===1; const s=performance.now();
  document.dispatchEvent(new KeyboardEvent('keydown',{key:'x',bubbles:true}));
  let gone=null, toast=null; for(let i=0;i<80;i++){ await new Promise(r=>setTimeout(r,10));
    const t=document.querySelector('.blip[data-id="'+CSS.escape(id)+'"] .bi > .b'); if(gone==null&&!t) gone=performance.now()-s;
    const to=document.querySelector('.ow-toast'); if(toast==null&&to&&!to.hidden) toast=performance.now()-s; }
  return {only, askGone:!OW.data.asks.some(a=>a.id===askId), goneMs:gone&&Math.round(gone), toastMs:toast&&Math.round(toast), asksBefore:n0, asksAfter:OW.data.asks.length, nowOpen:OW.selected, toastText:document.querySelector('.ow-toast').textContent, tick:document.querySelector('.ow-metric').className}})()`);
// failure path: triage POST rejects
out.fail=await run(`(async()=>{const f=window.fetch; window.fetch=(u,o)=>String(u).includes('/api/triage')?Promise.resolve(new Response(JSON.stringify({error:'boom'}),{status:500})):f(u,o);
  const id=OW.selected, n0=OW.data.asks.length; document.dispatchEvent(new KeyboardEvent('keydown',{key:'x',bubbles:true}));
  await new Promise(r=>setTimeout(r,400)); window.fetch=f; return {asksBefore:n0, asksAfter:OW.data.asks.length, toast:document.querySelector('.ow-toast').textContent}})()`);
// view menu
out.view=await run(`(async()=>{const d=document.querySelector('.view'); d.querySelector('summary').click(); await new Promise(r=>setTimeout(r,50)); const open1=d.open;
  d.querySelector('button[data-m=split]').click(); await new Promise(r=>setTimeout(r,100)); const r={open1, closedAfter:!d.open, split:localStorage.getItem('ow.rings.mode')};
  d.querySelector('summary').click(); d.querySelector('button[data-m=one]').click(); return r})()`);
// done since you looked
await send("Page.navigate",{url:BASE+"/rings"}); await sleep(3500); await run(`localStorage.setItem('ow.seenAt', Date.now()-6*3600e3); document.dispatchEvent(new Event('visibilitychange'))`); await sleep(300);
out.done=await run(`({doneBlips:document.querySelectorAll('.blip .done').length, sub:document.querySelector('.ow-sub').textContent})`);
await shot("iq2-done");
}catch(e){out.err=String(e)}
out.pageErrors=errs;
const checks = {
  "no label overlaps (1440, 900)": out.layout_1440?.labelOverlaps === 0 && out.layout_900?.labelOverlaps === 0,
  "goal names on screen and off the View button": [out.layout_1440, out.layout_900].every(l => l && !l.sectorOffscreen && !l.sectorUnderView),
  "n opens an ask with the reply box focused": out.afterN?.panel && out.afterN.focus === "ow-reply",
  "verb tooltips name their key": (out.afterN?.titles || []).join() === "Reply (r),Do it yourself (d),Block time (b),Dismiss (x),Open tab (o)",
  "Esc leaves the reply box, panel stays": out.escBlurs === true,
  "b opens Block time with focus, arrows move, Esc closes": out.bOpensMenu?.menu && out.arrowMoves !== out.bOpensMenu.focus && out.menuEsc?.menu === false,
  "x clears the ask (marker gone in under 300ms)": out.dismiss?.askGone && (!out.dismiss.only || (out.dismiss.goneMs != null && out.dismiss.goneMs < 300)),
  "a failed verb brings the ask back": out.fail?.asksAfter === out.fail?.asksBefore && /Not sent/.test(out.fail?.toast || ""),
  "View menu switches layout and closes": out.view?.open1 && out.view.closedAfter && out.view.split === "split",
  "no page errors": !out.err && errs.length === 0,
};
for (const [k, ok] of Object.entries(checks)) console.log(`${ok ? "ok  " : "FAIL"} ${k}`);
console.log(JSON.stringify(out));
await fetch(`${CDP}/json/close/${target.id}`); process.exit(Object.values(checks).every(Boolean) ? 0 : 1);
