// Filme la vraie plateforme image par image, avec une horloge contrôlée : la vidéo est fluide quelle que soit la machine.
// node outils/plateforme.mjs <dossier> <ffmpeg|photos> <supervision|ukraine|libre> <port> [adresse] [instants…]
import { spawn } from "node:child_process"; import { writeFileSync } from "node:fs"; import { ouvrir } from "./cdp.mjs"; import { SCENES } from "../src/tournage.js";
const [dos, ff, nom, port, base = "http://127.0.0.1:8018", ...ts] = process.argv.slice(2), IPS = 30, scene = SCENES[nom], L = 1360, H = 765;
const horloge = `(()=>{let T=0,n=0,rafs=new Map(),min=new Map();const vraiST=setTimeout;window.__reel=vraiST;window.__n=0;
performance.now=()=>T;window.requestAnimationFrame=f=>{rafs.set(++n,f);return n};window.cancelAnimationFrame=i=>rafs.delete(i);
window.setTimeout=(f,d=0,...a)=>{if(!d)return vraiST(f,0,...a);min.set(++n+1e7,{f,a,t:T+d});return n+1e7};window.setInterval=(f,d,...a)=>{min.set(++n+1e7,{f,a,t:T+d,d});return n+1e7};
const ct=clearTimeout;window.clearTimeout=window.clearInterval=i=>{min.delete(i)||ct(i)};const vus=new WeakMap();
window.__pas=(ms)=>{T+=ms;for(const [i,m] of [...min])if(m.t<=T&&min.has(i)){if(m.d)m.t+=m.d;else min.delete(i);m.f(...m.a)}
const r=[...rafs.values()];rafs.clear();for(const f of r)f(T);
for(const a of document.getAnimations()){if(!vus.has(a)){vus.set(a,0);a.pause();a.currentTime=0}else{const v=vus.get(a)+ms;vus.set(a,v);const fin=a.effect?.getComputedTiming().endTime??0;if(v>=fin&&Number.isFinite(fin))a.finish();else a.currentTime=v}}
for(const s of document.querySelectorAll("svg"))if(s.querySelector("animateMotion")){s.pauseAnimations();const v=(vus.get(s)??0)+ms/1000;vus.set(s,v);s.setCurrentTime(v)}}})()`;
const p = await ouvrir("about:blank", { largeur: L, hauteur: H, profil: `${dos}/pf${port}`, port: +port });
await p.envoyer("Emulation.setDeviceMetricsOverride", { width: L, height: H, deviceScaleFactor: 1920 / L, mobile: false });
await p.envoyer("Page.addScriptToEvaluateOnNewDocument", { source: horloge }); await p.envoyer("Page.navigate", { url: `${base}/#${scene.page}` });
for (let i = 0; i < 80; i++) { await p.dormir(250); await p.js("window.__pas?.(33)"); if (await p.js("!!document.querySelector('.toile canvas')")) break; }
for (let i = 0; i < 12; i++) { await p.dormir(120); await p.js("__pas(33)"); }
// Mise en scène : la plateforme dans un cadre, un curseur, une légende. Rien n'est modifié dans l'application elle-même.
await p.js(`(()=>{const s=document.createElement("style");s.textContent=\`body{background:radial-gradient(ellipse at 80% 110%,#16455a,transparent 55%),linear-gradient(#060b1c,#0d1836)!important;overflow:hidden}
#cadre{position:fixed;left:91px;top:20px;width:1178px;height:663px;border-radius:12px;overflow:hidden;background:#f4f6fa;box-shadow:0 18px 60px #000a}#cadre *{scrollbar-width:none}#racine{position:absolute;left:0;top:0;width:1360px;height:765px;transform-origin:0 0}
#leg{position:fixed;left:0;right:0;top:695px;text-align:center;font:600 25px/1.3 "Readex Pro Variable";color:#fff}#leg small{display:block;font:400 14px/1.3 "Readex Pro Variable";color:#ffd48a}
#car{position:fixed;inset:0;display:flex;flex-direction:column;justify-content:center;padding:0 9vw;background:linear-gradient(90deg,#060b1cf2,#060b1ccc 60%,#060b1c99);color:#fff}#car b{font:700 62px/1.08 "Readex Pro Variable";letter-spacing:-.02em}#car span{margin-top:18px;font:400 25px/1.4 "Readex Pro Variable";color:#ffd48a}
#cur{position:fixed;left:0;top:0;width:30px;height:30px;filter:drop-shadow(0 2px 4px #0008)}#ond{position:fixed;width:52px;height:52px;margin:-26px;border-radius:50%;border:4px solid #ff9f1c}\`;document.head.append(s);
const c=document.createElement("div");c.id="cadre";const r=document.getElementById("racine");r.replaceWith(c);c.append(r);
document.body.insertAdjacentHTML("beforeend",'<div id="leg"></div><div id="ond"></div><svg id="cur" viewBox="0 0 24 24"><path d="M4 2l15 12h-7l4 7-3 1.500-4-7-5 5z" fill="#fff" stroke="#111" stroke-width="1.500"/></svg><div id="car"></div>');
window.__q=(t)=>{const[s,x="",f]=t.split("|");const l=[...document.querySelectorAll(s)];const e=l.find(e=>e.textContent.includes(x));return f?e?.querySelector(f):e};
window.__ou=(t)=>{const e=__q(t);if(!e)return null;const b=e.getBoundingClientRect();return[b.x+b.width/2,b.y+b.height/2]};
window.__pose=(z,cx,cy,x,y,o,ox,oy,leg,lo,car,co,vis)=>{const S=1178/1360*z,tx=Math.min(0,Math.max(1178-1360*S,589-cx*S)),ty=Math.min(0,Math.max(663-765*S,331-cy*S));document.getElementById("racine").style.transform="translate("+tx+"px,"+ty+"px) scale("+S+")";
document.getElementById("cur").style.transform="translate("+x+"px,"+y+"px)";document.getElementById("cur").style.opacity=vis;const w=document.getElementById("ond");w.style.left=ox+"px";w.style.top=oy+"px";w.style.opacity=o<0?0:1-o;w.style.transform="scale("+(.3+o)+")";
const l=document.getElementById("leg");if(l.dataset.t!==leg){l.innerHTML=leg;l.dataset.t=leg}l.style.opacity=lo;const k=document.getElementById("car");if(k.dataset.t!==car){k.innerHTML=car;k.dataset.t=car}k.style.opacity=co}})()`);
const borne = (x) => Math.min(1, Math.max(0, x)), lisse = (x) => { x = borne(x); return x * x * (3 - 2 * x); }, fondu = (t, a, b, d = 0.4) => borne(Math.min((t - a) / d, (b - t) / d));
let cur = [980, 640], dep = cur, but = cur, clicA = -9, clicOu = [0, 0]; const faits = new Set();
// Le curseur n'apparaît qu'autour des gestes.
const visible = (t) => Math.max(0, ...scene.gestes.map((g) => fondu(t, g.t - 1.3, g.t + (g.pendant ?? 0) + 1.2, 0.3)));
const enc = ff === "photos" ? null : spawn(ff, ["-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", IPS, "-i", "-", "-vf", "scale=1920:1080", "-c:v", "libx264", "-preset", "veryfast", "-threads", "2", "-crf", "17", "-pix_fmt", "yuv420p", `${dos}/p-${nom}.mp4`], { stdio: ["pipe", "inherit", "inherit"] });
const d0 = Date.now(), photos = new Set(ts.map((x) => Math.round(x * IPS)));
for (let n = 0; n < scene.duree * IPS; n++) {
  const t = n / IPS;
  for (const [i, g] of scene.gestes.entries()) {
    const va = g.t - 0.9; if (t >= va && !faits.has("v" + i)) { faits.add("v" + i); dep = cur; but = (await p.js(`__ou(${JSON.stringify(g.sur)})`)) ?? cur; if (!(await p.js(`!!__q(${JSON.stringify(g.sur)})`))) console.log("introuvable :", g.sur, "à", t); }
    if (t >= va && t < g.t) { const k = lisse((t - va) / 0.8); cur = [dep[0] + (but[0] - dep[0]) * k, dep[1] + (but[1] - dep[1]) * k]; }
    if (t >= g.t && !faits.has(i)) { faits.add(i); clicA = t; clicOu = cur;
      if (g.valeur === undefined) await p.js(`__q(${JSON.stringify(g.sur)}).click()`);
      await p.dormir(g.attendre ?? 250); }
    // Curseur de réglage ou liste : la valeur glisse, comme sous la main.
    if (g.valeur !== undefined && t >= g.t && t <= g.t + (g.pendant ?? 0) + 0.04) { const k = g.pendant ? lisse((t - g.t) / g.pendant) : 1, v = g.de === undefined ? g.valeur : Math.round(g.de + (g.valeur - g.de) * k);
      await p.js(`(()=>{const e=__q(${JSON.stringify(g.sur)}),q=e.tagName==="SELECT"?HTMLSelectElement:HTMLInputElement;Object.getOwnPropertyDescriptor(q.prototype,"value").set.call(e,${JSON.stringify(String(v))});e.dispatchEvent(new Event(e.tagName==="SELECT"?"change":"input",{bubbles:true}))})()`);
      if (g.de !== undefined) { const b = await p.js(`(()=>{const e=__q(${JSON.stringify(g.sur)}),b=e.getBoundingClientRect();return[b.x+b.width*(e.value-e.min)/(e.max-e.min),b.y+b.height/2]})()`); cur = b; } }
  }
  let z = scene.plans[0]; for (const q of scene.plans) if (t >= q[0]) z = q; const av = scene.plans[Math.max(0, scene.plans.indexOf(z) - 1)], k = lisse((t - z[0]) / 1.2), m = (i) => av[i] + (z[i] - av[i]) * k;
  const l = scene.legendes.find(([a, b]) => t >= a && t < b), c = scene.cartes?.find(([a, b]) => t >= a && t < b);
  await p.js(`__pas(${1000 / IPS});__pose(${m(1)},${m(2)},${m(3)},${cur[0]},${cur[1]},${t - clicA < 0.5 ? (t - clicA) * 2 : -1},${clicOu[0]},${clicOu[1]},${JSON.stringify(l?.[2] ?? "")},${l ? fondu(t, l[0], l[1]) : 0},${JSON.stringify(c?.[2] ?? "")},${c ? Math.min(t < 0.5 && c[0] === 0 ? 1 : 1, fondu(t, c[0] - (c[0] === 0 ? 1 : 0), c[1], 0.6)) : 0},${visible(t)})`);
  if (enc) { if (!enc.stdin.write(await p.image("jpeg", 95))) await new Promise((r) => enc.stdin.once("drain", r)); } else if (photos.has(n)) writeFileSync(`${dos}/${nom}-${String(Math.round(t)).padStart(2, "0")}.jpg`, await p.image("jpeg", 80));
}
if (enc) { enc.stdin.end(); await new Promise((r) => enc.on("close", r)); }
console.log(nom, ":", scene.duree, "s,", Math.round((Date.now() - d0) / scene.duree / IPS), "ms/image,", p.messages.join("\n") || "aucune erreur"); await p.fermer();
