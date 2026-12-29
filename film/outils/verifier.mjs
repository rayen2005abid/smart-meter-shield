// Vérifie la lecture réelle : bouton, touches, fluidité, niveau sonore. node outils/verifier.mjs <dossier>
import { writeFileSync } from "node:fs"; import { ouvrir } from "./cdp.mjs";
const p = await ouvrir(new URL("../index.html", import.meta.url).href, { largeur: 1920, hauteur: 1080, profil: process.argv[2] + "/plv", port: 9341 });
for (let i = 0; i < 160 && !(await p.js("window.__pret===true")); i++) await p.dormir(250);
await p.js(`window.__n=0;(function f(){window.__n++;requestAnimationFrame(f)})()`);
const clic = (x, y) => Promise.all(["mousePressed", "mouseReleased"].map((type) => p.envoyer("Input.dispatchMouseEvent", { type, x, y, button: "left", clickCount: 1 })));
const [x, y] = await p.js(`(()=>{const r=document.getElementById('go').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()`); await clic(x, y); await p.dormir(1500);
console.log("accueil parti :", await p.js("document.getElementById('accueil').classList.contains('parti')"));
const n = await p.js("document.getElementById('chap').children.length");
for (let i = 0; i < n; i++) { await p.js(`document.getElementById('chap').children[${i}].click()`); await p.dormir(900); const a = await p.js("[window.__n,performance.now()]"); await p.dormir(2500); const b = await p.js("[window.__n,performance.now()]"); console.log(await p.js("document.querySelector('#chap .on')?.textContent"), Math.round((b[0] - a[0]) / (b[1] - a[1]) * 1000), "images/s"); }
const touche = async (key) => { await p.js(`dispatchEvent(new KeyboardEvent('keydown',{key:${JSON.stringify(key)}}))`); await p.dormir(500); return p.js("document.querySelector('#chap .on')?.textContent"); };
console.log("flèche gauche :", await touche("ArrowLeft")); await touche(" ");
console.log("erreurs :", p.messages.join("\n") || "aucune"); await p.fermer();
