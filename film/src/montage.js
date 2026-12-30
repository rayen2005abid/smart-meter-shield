/** Montage du film : l'ordre et la durée de chaque segment. Les scènes d'origine gardent leurs instants (« de »). */
import { SCENES } from "./tournage.js";
const scene = (nom, de, a, ...chap) => ({ type: "scene", nom, de, duree: a - de, chap });
const clip = Object.entries(SCENES).reduce((l, [, s]) => { const d = l.duree; l.clics.push(...s.gestes.map((g) => d + g.t)); if (s.rafale) l.rafales.push([d + s.rafale[0], s.rafale[1]]); l.debuts.push(d); l.duree += s.duree; return l; }, { duree: 0, clics: [], rafales: [], debuts: [] });
const brut = [
  scene("histoire", 3.4, 68, ["La ville", 3.4], ["Khadija", 15], ["L’attaquant", 33], ["Le noir", 43.4]),
  { type: "carte", nom: "ukraine", duree: 7.5, chap: [["Déjà arrivé", 0]] },
  scene("reprise", 68, 119, ["Rembobiner", 68], ["Le Shield", 71.5], ["Même attaque", 99.5]),
  { type: "clip", nom: "prototype", duree: clip.duree, chap: [["Le prototype", 0], ["Le laboratoire", clip.debuts[1]]] },
  { type: "deploiement", nom: "deploiement", duree: 31, chap: [["Déploiement", 0]] },
  scene("fin", 130, 150, ["Résultats", 130]),
];
let t = 0;
export const SEG = brut.map((g) => { const a = t; t += g.duree; const de = g.de ?? 0; return { ...g, a, b: t, chap: g.chap.map(([n, x]) => [n, a + x - de]), clics: clip.clics.map((c) => c + a), rafales: clip.rafales.map(([x, d]) => [x + a, d]) }; });
export const FIN = t;
export const plan = (x) => SEG.find((g) => x < g.b) ?? SEG[SEG.length - 1];
/** Instant d'origine → instant dans le film monté, ou null si ce passage n'a pas été gardé. */
export const transposer = (x) => { const g = SEG.find((s) => s.type === "scene" && x >= s.de && x < s.de + s.duree); return g ? g.a + x - g.de : null; };
