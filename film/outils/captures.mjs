// Captures réelles du tableau de bord, utilisées dans la scène « prototype ».
import { writeFileSync } from "node:fs"; import { ouvrir } from "./cdp.mjs";
const [base, profil] = process.argv.slice(2);
const p = await ouvrir(base, { largeur: 1600, hauteur: 1000, profil }); await p.dormir(4000);
const clic = (t) => p.js(`[...document.querySelectorAll("button")].find(b=>b.textContent.includes(${JSON.stringify(t)}))?.click()`);
const garder = async (nom) => writeFileSync(new URL(`../src/img/${nom}.jpg`, import.meta.url), await p.image("jpeg", 86));
await clic("Rafale de coupures"); await p.dormir(5000); await garder("reseau");
await clic("Attaque en détail"); await p.dormir(700); await clic("Attaque lente"); await p.dormir(2500); await garder("attaque");
await clic("Architecture"); await p.dormir(600); await clic("Falsifier un quartier"); await p.dormir(9000); await garder("architecture");
await clic("Gains"); await p.dormir(1200); await garder("gains");
console.log(p.messages.join("\n") || "aucune erreur"); await p.fermer();
