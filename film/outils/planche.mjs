// Planche-contact : node outils/planche.mjs <dossier> <profil> t1 t2 ...
import { writeFileSync } from "node:fs"; import { ouvrir } from "./cdp.mjs";
const [dos, profil, ...ts] = process.argv.slice(2), L = 960, H = 540;
const p = await ouvrir(new URL("../index.html", import.meta.url).href + "?t=0", { largeur: L, hauteur: H, profil });
for (let i = 0; i < 160 && !(await p.js("window.__pret===true")); i++) await p.dormir(250);
console.log("prêt :", await p.js("window.__pret===true"), await p.js("(()=>{const g=document.createElement('canvas').getContext('webgl2');const e=g.getExtension('WEBGL_debug_renderer_info');return g.getParameter(e.UNMASKED_RENDERER_WEBGL)})()"));
const im = []; for (const t of ts) { const d = await p.js(`(()=>{const a=performance.now();__image(${t});return performance.now()-a})()`); im.push((await p.image("jpeg", 88)).toString("base64")); if (d > 60) console.log(t, "s :", Math.round(d), "ms"); }
console.log(p.messages.slice(0, 6).join("\n") || "aucune erreur"); const col = 2, lig = Math.ceil(im.length / col);
await p.envoyer("Emulation.setDeviceMetricsOverride", { width: L * col, height: H * lig, deviceScaleFactor: 0.85, mobile: false }); await p.envoyer("Page.navigate", { url: "about:blank" }); await p.dormir(300);
await p.js(`document.body.style.margin=0;document.body.innerHTML=${JSON.stringify(im.map((b, i) => `<div style="float:left;position:relative;width:${L}px;height:${H}px"><img src="data:image/jpeg;base64,${b}"><b style="position:absolute;left:4px;top:4px;background:#fff;color:#000;font:16px Arial">${ts[i]}</b></div>`).join(""))}`); await p.dormir(400);
writeFileSync(`${dos}/planche-${ts[0]}.png`, await p.image()); await p.fermer();
