// Capture les écrans de Lumen via Edge headless (protocole DevTools). Usage : node capture.mjs
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { tmpdir } from "node:os";

const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const URL_APP = "http://localhost:8000/";
const OUT = join(import.meta.dirname, "img");
const PORT = 9333;
mkdirSync(OUT, { recursive: true });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const edge = spawn(EDGE, [
  "--headless=new", `--remote-debugging-port=${PORT}`, `--user-data-dir=${join(tmpdir(), "lumen-capture")}`,
  "--no-first-run", "--hide-scrollbars", "--window-size=1600,1000", "about:blank",
], { stdio: "ignore" });

let targets;
for (let i = 0; i < 40; i++) {
  try { targets = await (await fetch(`http://127.0.0.1:${PORT}/json`)).json(); break; } catch { await sleep(250); }
}
const page = targets.find((t) => t.type === "page");
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener("open", r));
let id = 0;
const pending = new Map();
ws.addEventListener("message", (e) => {
  const m = JSON.parse(e.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
});
const send = (method, params = {}) => new Promise((res) => { const i = ++id; pending.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });
const js = async (expr) => {
  const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.result?.exceptionDetails) console.error("JS:", expr.slice(0, 80), r.result.exceptionDetails.text);
  return r.result?.result?.value;
};

const HELPERS = `
window.__find = (txt, tag='*') => { const els=[...document.querySelectorAll(tag)].filter(e=>e.offsetParent!==null && e.textContent.trim().startsWith(txt)); els.sort((a,b)=>a.textContent.length-b.textContent.length); return els[0]; };
window.__click = (txt, tag='button') => { const e=__find(txt,tag); if(e) e.click(); return !!e; };
window.__scroller = () => [...document.querySelectorAll('section .overflow-y-auto')].pop();
`;

async function shot(name, clip) {
  await sleep(1800);
  const params = { format: "png", captureBeyondViewport: false };
  if (clip) params.clip = { ...clip, scale: 1 };
  const r = await send("Page.captureScreenshot", params);
  writeFileSync(join(OUT, `${name}.png`), Buffer.from(r.result.data, "base64"));
  console.log("✓", name);
}
const click = async (txt, tag = "button") => { const ok = await js(`__click(${JSON.stringify(txt)}, ${JSON.stringify(tag)})`); if (!ok) console.warn("introuvable :", txt); await sleep(500); await js("(()=>{const s=__scroller(); if(s) s.scrollTop=0})()"); await sleep(200); };
const scrollResults = (frac) => js(`(()=>{const s=__scroller(); s.scrollTop = s.scrollHeight*${frac}; return s.scrollHeight})()`);
const scrollTo = (txt) => js(`(()=>{const e=__find(${JSON.stringify(txt)}); if(e){e.scrollIntoView({block:'start'}); __scroller().scrollTop -= 12;} return !!e})()`);
const rectOf = (expr) => js(`(()=>{const e=${expr}; if(!e) return null; const r=e.getBoundingClientRect(); return {x:r.left,y:r.top,width:r.width,height:r.height}})()`);

await send("Page.enable");
await send("Runtime.enable");
await send("Emulation.setDeviceMetricsOverride", { width: 1600, height: 1000, deviceScaleFactor: 1.5, mobile: false });
await send("Page.navigate", { url: URL_APP });
await sleep(3500);
await js(HELPERS);
await js("localStorage.clear()");
await send("Page.reload");
await sleep(3500);
await js(HELPERS);

// 1. Accueil
await shot("01-accueil");
// 2. Menu des exemples
await click("Exemples");
await shot("02-exemples");
await js("document.querySelector('.fixed.inset-0.z-40')?.click()");
await sleep(400);
// 3. Sélecteur de moteur
await click("Automatique");
await shot("03-moteurs");
await js("document.querySelector('.fixed.inset-0.z-40')?.click()");
await sleep(400);
// 4. Onglet tests de l'éditeur
await click("tests");
await shot("04-tests");
await click("programme.py");

// 5. Lancement de l'analyse (moteur automatique = statique + Qwen)
await click("Débutant");
await click("Analyser l'exemple fil rouge");
await sleep(1200);
await shot("05-provisoire");
// pendant que le modèle travaille : animations en pause pour lui laisser le processeur
const PAUSE = "(()=>{let st=document.getElementById('__pause'); if(!st){st=document.createElement('style');st.id='__pause';document.head.appendChild(st);} st.textContent='*{animation-play-state:paused!important;transition:none!important} .-z-10{display:none!important}'})()";
const RESUME = "document.getElementById('__pause')?.remove()";
await js(PAUSE);
for (let i = 0; i < 300; i++) {
  const n = await js("(()=>{const m=document.body.innerText.match(/([0-9]+) fragments/); return m?+m[1]:0})()");
  if (n >= 40) break;
  await sleep(1000);
}
await js(RESUME);
const pipe = await rectOf("__find('Pipeline d','div').closest('.glass')");
await shot("06-pipeline-direct");
if (pipe) await shot("06b-pipeline-zoom", { x: pipe.x - 6, y: pipe.y - 6, width: pipe.width + 12, height: pipe.height + 12 });
await js(PAUSE);
// attendre le rapport final
let final = false;
for (let i = 0; i < 900; i++) {
  if (!(await js("document.body.innerText.includes('Rapport provisoire')"))) { final = true; break; }
  await sleep(1000);
}
await js(RESUME);
await sleep(1500);
console.log(final ? "rapport final reçu" : "ATTENTION : rapport encore provisoire");

// 7. Vue d'ensemble
await click("Vue d'ensemble");
await shot("07-apercu");
await scrollResults(0.42); await shot("08-apercu-criteres");
await scrollResults(1); await shot("09-apercu-bas");

// 10. Explication
await click("Explication");
await shot("10-explication");
await scrollTo("Déroulé pas à pas");
// faire avancer le lecteur de trace de deux étapes
await js("(()=>{const b=[...document.querySelectorAll('button[title]')].find(x=>x.title==='Suivant'); if(b){b.click(); b.click(); b.click();} return !!b})()");
await shot("11-explication-trace");
await scrollResults(0.62); await shot("12-explication-detail");
await scrollResults(1); await shot("13-explication-notions");

// 14. Constats
await click("Constats");
await shot("14-constats");
await js("(()=>{const c=[...document.querySelectorAll('section button')].find(b=>/E741|Nom de variable|ambigu/.test(b.textContent)); c?.click(); return !!c})()");
await shot("15-constats-focus");

// 16. Recommandations
await click("Recommandations");
await shot("16-recommandations");
await scrollResults(0.5); await shot("17-recommandations-suite");

// 18. Code amélioré
await click("Code amélioré");
await sleep(1500);
await shot("18-ameliore");
await scrollResults(0.45); await shot("19-ameliore-changements");
await scrollResults(1); await shot("20-ameliore-tests");

// 21. Transparence
await click("Transparence");
await shot("21-transparence");
await scrollResults(0.5); await shot("22-transparence-prompt");
await scrollResults(1); await shot("23-transparence-limites");

// 24. Historique
await js("document.querySelector('button[title=\"Historique\"]').click()");
await sleep(800);
await shot("24-historique");
await js("document.querySelector('.fixed.inset-0.z-50')?.click()");
await sleep(600);

// 25. Erreur de syntaxe (moteur expert pour aller vite)
await click("Automatique");
await click("Moteur expert local");
await click("Exemples");
await click("Erreur de syntaxe");
await click("Confirmé");
await click("Analyser");
await sleep(2500);
for (let i = 0; i < 30; i++) { if (await js("document.body.innerText.includes('Erreur de syntaxe') && !!__find('Constats','button')")) break; await sleep(500); }
await sleep(1500);
await click("Vue d'ensemble");
await shot("25-syntaxe");
await click("Constats");
await shot("26-syntaxe-constats");

ws.close();
edge.kill();
process.exit(0);
