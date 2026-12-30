import * as THREE from "three";
import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "three/examples/jsm/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/examples/jsm/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/examples/jsm/postprocessing/OutputPass.js";
import { ShaderPass } from "three/examples/jsm/postprocessing/ShaderPass.js";
import { borne, mel, ss, V } from "./outils.js"; import { creerVille } from "./ville.js"; import { creerCompteur, creerPasserelle, creerPirate, creerSalon } from "./interieurs.js"; import * as son from "./son.js"; import { deploiement } from "./deploiement.js"; import { FIN, plan, SEG } from "./montage.js"; import "./style.css";
const $ = (i) => document.getElementById(i), Q = new URLSearchParams(location.search), fixe = Q.has("t"); if (fixe) document.body.classList.add("fixe");

/* ---------- textes ---------- */
const PG = 71.5;
const T = [
  [5.2, 9.2, "titre", "<b>Un quartier, 21 h 47.</b><span>Tunisie · 1 000 foyers, 1 000 compteurs intelligents</span>"], [10, 14.4, "bas", "Chaque compteur peut être coupé à distance."],
  [16.2, 20.6, "titre", "<b>Khadija, 72 ans.</b><span>Son oxygène dépend d’une prise</span>"], [21.4, 26.4, "bas", "Son petit-fils révise. La machine ronronne. Une soirée normale."], [28.2, 32.4, "bas", "Un ordre suffit pour tout éteindre."],
  [34, 38, "titre", "<b>Quelque part.</b><span>Un ordinateur portable, un compte opérateur volé</span>"], [38.8, 42.4, "bas", "300 ordres de coupure. Tous correctement signés."], [55, 56.9, "centre", "249 foyers dans le noir."],
  [58.4, 62.8, "bas", "— Mamie ? La machine s’est arrêtée."], [64.2, 67.8, "centre", "10 secondes.<br>Un seul compte volé.<small>Scénario simulé. Aucune attaque de ce type n’a été signalée publiquement en Tunisie.<br>C’est maintenant qu’il faut fermer la porte.</small>"],
  [PG + 1, PG + 4.6, "titre haut", "<b>Smart Meter Shield</b><span>Une passerelle entre le centre de contrôle et les compteurs</span>"],
  [PG + 5, PG + 9.6, "niveau", "<i>1</i><div><b>Qui parle ?</b><span>Signature HMAC-SHA256 : la fausse clé est rejetée.</span></div>"], [PG + 9.9, PG + 13.2, "niveau", "<i>1</i><div><b>Déjà entendu ?</b><span>Chaque ordre ne sert qu’une fois : le rejeu est rejeté.</span></div>"],
  [PG + 13.8, PG + 17.6, "niveau", "<i>2</i><div><b>À quel rythme ?</b><span>Une rafale anormale est gelée, même bien signée.</span></div>"], [PG + 17.9, PG + 21.2, "niveau", "<i>2</i><div><b>Qui approuve ?</b><span>Il faut 2 signatures sur 3 pour débloquer.</span></div>"],
  [PG + 21.7, PG + 27.6, "niveau", "<i>3</i><div><b>La physique est-elle respectée ?</b><span>L’énergie fournie doit égaler l’énergie mesurée, plus les pertes.</span></div>"],
  [100.2, 102.4, "bas", "La même nuit. La même attaque."], [109.6, 112.6, "bas", "295 ordres gelés sur 300. Le premier en 0,2 seconde de temps simulé."], [114, 118.4, "bas", "La machine n’a jamais cessé de ronronner."],
];
const boites = T.map(([a, b, c, h]) => { const d = document.createElement("div"); d.className = "txt " + c; d.innerHTML = h; $("sur").append(d); return { a, b, d }; });
const ETIQ = [["Centre de contrôle", V(-17.4, 1.9, 0), 2.4, 4.8], ["Fausse clé", V(-9, 3.9, 0), 7.2, 9.4, "rouge"], ["Rejeu", V(-9, 3.9, 0), 11.4, 13.2, "rouge"], ["Rafale gelée", V(-3.6, 3.1, 0), 15.6, 18.2, "ambre"], ["Approbateur 1", V(-5.45, 2.3, 0.6), 18.6, 21.4, "vert"], ["Approbateur 2", V(-3.9, 2.3, 0.6), 19.8, 21.4, "vert"], ["Transformateur", V(14, 0.7, -1.35), 22.4, 27.6], ["Somme des compteurs", V(14, -0.9, 1.35), 22.8, 27.6], ["Écart : mesures falsifiées", V(14, 2.6, 1.6), 24.6, 27.6, "rouge"]].map(([t, p, a, b, c = ""]) => { const d = document.createElement("div"); d.className = "etiq " + c; d.textContent = t; $("sur").append(d); return { p, a, b, d }; });

/* ---------- rendu ---------- */
const R = new THREE.WebGLRenderer({ canvas: $("c"), antialias: false, powerPreference: "high-performance", preserveDrawingBuffer: fixe }); R.shadowMap.enabled = true; R.shadowMap.type = THREE.PCFShadowMap; R.toneMapping = THREE.ACESFilmicToneMapping;
const cible = new THREE.WebGLRenderTarget(16, 16, { type: THREE.HalfFloatType, samples: 4 }), comp = new EffectComposer(R, cible), passe = new RenderPass(new THREE.Scene(), new THREE.PerspectiveCamera()), eclat = new UnrealBloomPass(new THREE.Vector2(16, 16), 0.5, 0.55, 0.9);
const film = new ShaderPass({ uniforms: { tDiffuse: { value: null }, t: { value: 0 }, rw: { value: 0 }, froid: { value: 0 } }, vertexShader: "varying vec2 u; void main(){u=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}", fragmentShader: `varying vec2 u; uniform sampler2D tDiffuse; uniform float t,rw,froid; float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
  void main(){ vec2 q=u; float l=floor(u.y*90.); q.x+=rw*(h(vec2(l,floor(t*24.)))-.5)*.045; float bande=smoothstep(.06,0.,abs(fract(u.y-t*1.4)-.5)); q.x+=rw*bande*.05; vec2 d=(u-.5); float ab=.0009+rw*.007+dot(d,d)*.0016;
  vec3 c=vec3(texture2D(tDiffuse,q+vec2(ab,0.)).r,texture2D(tDiffuse,q).g,texture2D(tDiffuse,q-vec2(ab,0.)).b); c=mix(c,vec3(dot(c,vec3(.3,.59,.11)))*vec3(.85,.95,1.15),rw*.55+froid*.3); c*=1.-dot(d,d)*.85; c+=(h(u*vec2(1931.,1087.)+fract(t)*7.)-.5)*(.028+rw*.12); c+=rw*bande*.09; gl_FragColor=vec4(c,1.);}` });
[passe, eclat, new OutputPass(), film].forEach((p) => comp.addPass(p));
const L = {}; let qualite = 1, largeur = 16, hauteur = 9;
function taille() { largeur = innerWidth; hauteur = innerHeight; const dpr = fixe ? 1 : Math.min(devicePixelRatio, 1.5) * qualite; R.setPixelRatio(dpr); R.setSize(largeur, hauteur, false); comp.setPixelRatio(dpr); comp.setSize(largeur, hauteur); for (const k in L) { L[k].camera.aspect = largeur / hauteur; L[k].camera.updateProjectionMatrix(); } }

/* ---------- montage ---------- */
const nf = new Intl.NumberFormat("fr-FR"); const compteur = (n, l, c) => { $("cpt").className = "vu " + c; $("cpt").innerHTML = `<b>${nf.format(n)}</b><span>${l}</span>`; };
/** t : instant dans le film monté. Chaque segment rejoue une scène d'origine, une carte, le prototype filmé ou le déploiement. */
function image(t) {
  const g = plan(t), p = t - g.a; $("clip").classList.toggle("vu", g.type === "clip"); $("ukr").style.opacity = g.type === "carte" ? borne(Math.min(p / 0.7, (g.b - t) / 0.5)) : 0; $("dep").style.opacity = g.type === "deploiement" ? borne(Math.min(p / 0.6, (g.b - t) / 0.6)) : 0;
  if (g.type === "scene") return acte(g.de + p);
  for (const e of [...boites.map((b) => b.d), $("res"), $("fin")]) { e.style.opacity = 0; } ETIQ.forEach((e) => e.d.classList.remove("vu")); $("cpt").className = ""; $("rw").classList.remove("vu"); $("voile").style.opacity = g.type === "deploiement" ? 0 : 1;
  if (g.type === "clip") { if (!fixe) { const v = $("clip"); if (Math.abs(v.currentTime - p) > 0.25) v.currentTime = p; if (lit && v.paused) v.play().catch(() => {}); } return; }
  if (g.type === "carte") { $("ukr").style.setProperty("--k", p / (g.b - g.a)); return; }
  $("dep").innerHTML = deploiement(p); const s = L.ville, C = s.centre; s.etat(t, "calme", 0); s.filmer(p, [[0, g.b - g.a, [C.x - 34, 20, C.z + 62], [C.x + 6, 24, C.z + 64], [C.x, 6, C.z], undefined, 40]]);
  passe.scene = s.S; passe.camera = s.camera; eclat.strength = 0.4; film.uniforms.t.value = t % 60; film.uniforms.rw.value = 0; film.uniforms.froid.value = 0.4; comp.render();
}
function acte(t) {
  let s, voile = 0, rw = 0, froid = 0, bloom = 0.5; $("cpt").className = ""; const K = L.ville.khadija, C = L.ville.centre, k0 = [K.x, K.y + 1, K.z];
  if (t < 15) { s = L.ville; s.etat(t, "calme", 0); s.filmer(t, [[3, 15, [-30, 6, 62], [K.x - 3, 8.5, K.z + 20], [0, 5, -6], k0, 36]]); voile = 1 - ss(3.4, 5.6, t) + ss(14.3, 15, t); }
  else if (t < 27) { s = L.salon; s.etat(t, 1, 0); s.filmer(t, [[15, 21.2, [1.2, 1.45, 4.1], [0.55, 1.25, 3.25], [-0.05, 0.82, -0.5], [-0.15, 0.8, -0.5], 38], [21.2, 24, [-0.35, 1.5, 1.25], [-0.52, 1.46, 0.98], [-0.62, 1.2, -0.8], undefined, 32], [24, 27, [-0.35, 0.85, 1.5], [-0.75, 0.82, 1.1], [-1.55, 0.6, -0.5], undefined, 36]]); voile = 1 - ss(15, 15.8, t); }
  else if (t < 33) { s = L.compteur; s.etat(t, 1, t > 30.5 ? 1 : 0); s.filmer(t, [[27, 33, [-1.15, 0.15, 2.7], [-0.32, 0.22, 1.75], [0.05, 0.08, 0], [0.02, 0.16, 0], 38]]); voile = ss(32.5, 33, t); }
  else if (t < 43.4) { s = L.pirate; s.etat(t); s.filmer(t, [[33, 38.4, [1.95, 1.75, 2.35], [0.95, 1.5, 2.05], [0, 1.3, -0.2], [0, 1.34, -0.1], 38], [38.4, 41, [0.42, 1.2, 1.5], [0.28, 1.3, 1.24], [0, 1.44, 0], undefined, 30], [41, 43.4, [0.75, 1.52, -0.75], [0.5, 1.5, -0.95], [-0.1, 1.42, -1.7], undefined, 42]]); voile = 1 - ss(33, 33.6, t); bloom = 0.6; }
  else if (t < 57) { const ta = t - 44.2; s = L.ville; const n = s.etat(t, "attaque", ta); s.filmer(t, [[43.4, 49.5, [C.x - 21, 13, C.z + 33], [C.x - 8, 14.5, C.z + 31], [C.x, 2, C.z - 5], [C.x, 2, C.z - 4], 40], [49.5, 57, [C.x + 9, 11, C.z + 25], [C.x + 24, 33, C.z + 44], [C.x, 2, C.z - 1], [C.x - 6, 0, C.z - 12], 40]]); if (ta > 0 && t < 54.9) compteur(1000 - n, "foyers alimentés sur 1 000", n > 20 ? "rouge" : ""); voile = ss(56.5, 57, t); }
  else if (t < 64) { s = L.salon; s.etat(t, 0, 1); s.filmer(t, [[57, 60.6, [0.9, 1.3, 3.7], [0.45, 1.15, 3.0], [0, 0.78, -0.5], [-0.05, 0.76, -0.4], 38], [60.6, 64, [-0.75, 1.15, 0.95], [-0.95, 1.12, 0.62], [-1.0, 0.98, -0.7], [-0.8, 1.05, -0.75], 38]]); voile = 1 - ss(57, 57.7, t) + ss(63.2, 64, t); froid = 1; }
  else if (t < 68) { s = L.ville; voile = 1; s.etat(t, "attaque", 12); s.filmer(t, [[64, 68, [0, 20, 60], [0, 20, 60], [0, 0, 0]]]); }
  else if (t < PG) { const u = (t - 68) / 3.5; rw = 1; s = L.ville; const n = s.etat(t, "attaque", mel(11, -0.6, u)); s.filmer(t, [[68, PG, [C.x + 24, 33, C.z + 44], [C.x - 21, 13, C.z + 33], [C.x - 6, 0, C.z - 12], [C.x, 2, C.z - 5], 40]]); compteur(1000 - n, "foyers alimentés", ""); voile = ss(71.1, PG, t); }
  else if (t < 99.5) { const p = t - PG; s = L.passerelle; s.etat(p); s.filmer(p, [[0, 5, [-26, 6.5, 17], [-19, 3.2, 12], [-4, 0, 0], [-10, 0.4, 0], 42], [5, 13.4, [-16.5, 2.4, 8.6], [-14, 1.5, 7.6], [-9.6, 0.4, 0], [-9.2, 0.5, 0], 42], [13.4, 21.3, [-8.2, 2.8, 10.6], [-6, 2.6, 10.8], [-2.8, 0.9, 0], [-2.8, 1.25, 0], 42], [21.3, 28, [6.4, 2.2, 10], [8.6, 2, 8.4], [11.4, 0.2, 0], [12.2, 0.4, 0], 42]]); voile = 1 - ss(0, 0.8, p) + ss(27.4, 28, p); bloom = 0.42; s.camera.updateMatrixWorld(); for (const e of ETIQ) { const v = e.p.clone().project(s.camera), on = p > e.a && p < e.b && v.z < 1; e.d.classList.toggle("vu", on); if (on) { e.d.style.left = (v.x * 0.5 + 0.5) * 100 + "%"; e.d.style.top = (-v.y * 0.5 + 0.5) * 100 + "%"; } } }
  else if (t < 113) { const ta = t - 102.7; s = L.ville; const n = s.etat(t, "bouclier", ta); s.filmer(t, [[99.5, 106.4, [C.x - 50, 15, C.z + 56], [C.x - 32, 13, C.z + 60], [C.x - 2, 8, C.z], undefined, 40], [106.4, 113, [C.x + 30, 22, C.z + 48], [C.x + 14, 36, C.z + 62], [C.x + 2, 6, C.z], [C.x, 5, C.z - 2], 40]]); if (ta > 0) compteur(1000 - n, "foyers alimentés sur 1 000", "vert"); voile = 1 - ss(99.5, 100.3, t) + ss(112.5, 113, t); bloom = 0.55; }
  else if (t < 119) { s = L.salon; s.etat(t, 1, 0); s.filmer(t, [[113, 119, [0.35, 1.2, 2.9], [1.0, 1.45, 3.9], [-0.1, 0.8, -0.5], [0, 0.82, -0.5], 38]]); voile = 1 - ss(113, 113.8, t) + ss(118.4, 119, t); }
  else { s = L.ville; s.etat(t, "aube", 0); s.filmer(t, [[130, 150, [34, 15, 66], [2, 24, 74], [-9, 8, -4], [-12, 11, -14], 40]]); voile = 1 - ss(130, 131.4, t) + ss(148.4, 149.8, t); bloom = 0.42; }
  if (!(t >= PG && t < 99.5)) ETIQ.forEach((e) => e.d.classList.remove("vu"));
  passe.scene = s.S; passe.camera = s.camera; eclat.strength = bloom; film.uniforms.t.value = t % 60; film.uniforms.rw.value = rw; film.uniforms.froid.value = froid; $("voile").style.opacity = borne(voile);
  $("rw").classList.toggle("vu", rw > 0); if (rw) { const x = 47 * 60 + 10 - (t - 68) * 3; $("tc").textContent = `21:${String((x / 60) | 0).padStart(2, "0")}:${String((x % 60) | 0).padStart(2, "0")}`; }
  boites.forEach((b) => { const o = borne(Math.min((t - b.a) / 0.55, (b.b - t) / 0.45)); b.d.style.opacity = o; b.d.style.setProperty("--k", 1 - ss(0, 1, borne((t - b.a) / 0.9))); b.d.style.visibility = o > 0 ? "visible" : "hidden"; });
  const fondu = (e, a, b) => (e.style.opacity = borne(Math.min((t - a) / 0.9, (b - t) / 0.7))); fondu($("res"), 131, 140.8); fondu($("fin"), 141, 149.8);
  document.querySelectorAll(".duel div,.mes div").forEach((e, i) => { const k = ss(0, 0.8, t - [131.4, 132.2, 133.2, 133.6, 134][i]); e.style.opacity = k; e.style.transform = `translateY(${(1 - k) * 16}px)`; });
  comp.render();
}

/* ---------- lecture ---------- */
const CH = SEG.flatMap((g) => g.chap.map(([n, t]) => [t, n])); let debut = 0, pos = 0, lit = false, audio = null;
function lire(t) { pos = t; $("clip").pause(); son.arreter(); audio = son.jouer(t, FIN); debut = audio.currentTime + 0.05 - t; lit = true; } function pause() { if (!lit) return lire(pos); lit = false; $("clip").pause(); audio?.suspend(); }
let nb = 0, depuis = 0; // résolution adaptée à la carte graphique
function adapter() { const m = performance.now(); if (++nb < 24) return; const d = (m - depuis) / nb; nb = 0; depuis = m; if (d > 30 && d < 400 && qualite > 0.5) { qualite = Math.max(0.5, qualite * 0.82); taille(); } }
function boucle() { requestAnimationFrame(boucle); if (!lit) { nb = 0; depuis = performance.now(); return; } adapter(); pos = audio.currentTime - debut; if (pos >= FIN) { lit = false; son.arreter(); pos = 0; $("accueil").classList.remove("parti"); return; } image(Math.max(0, pos)); [...$("chap").children].forEach((b, i) => b.classList.toggle("on", pos >= CH[i][0] && pos < (CH[i + 1]?.[0] ?? 999))); }
function interface_() { CH.forEach(([t, n]) => { const b = document.createElement("button"); b.textContent = n; b.onclick = () => lire(t); $("chap").append(b); }); let m; addEventListener("mousemove", () => { document.body.classList.add("bouge"); clearTimeout(m); m = setTimeout(() => document.body.classList.remove("bouge"), 1800); }); const lancer = (plein) => { if (plein) document.documentElement.requestFullscreen?.().catch(() => {}); $("accueil").classList.add("parti"); lire(0); }; $("go").onclick = () => lancer(true);
  addEventListener("keydown", (e) => { if (!$("accueil").classList.contains("parti")) return; const i = CH.findLastIndex((c) => pos >= c[0]); if (e.key === " ") { e.preventDefault(); pause(); } if (e.key === "ArrowRight") lire(CH[Math.min(CH.length - 1, i + 1)][0]); if (e.key === "ArrowLeft") lire(CH[Math.max(0, i - 1)][0]); if (e.key === "f") document.documentElement.requestFullscreen?.(); if (e.key === "r") lire(0); }); }
async function demarrer() {
  await Promise.all(["800 40px 'Bricolage Grotesque Variable'", "700 40px 'Readex Pro Variable'"].map((f) => document.fonts.load(f, "Aéمستشفى")));
  const etapes = [["ville", creerVille], ["salon", creerSalon], ["compteur", creerCompteur], ["pirate", creerPirate], ["passerelle", creerPasserelle]]; for (const [i, [n, f]] of etapes.entries()) { $("go").textContent = `Chargement ${Math.round((i / etapes.length) * 100)} %`; await new Promise((r) => setTimeout(r, 15)); L[n] = f(); } taille(); addEventListener("resize", () => { taille(); if (!lit) image(pos); });
  for (const t of [5, 17, 27, 33, 84]) image(t); image(0); window.__image = image; window.__fin = FIN; window.__son = (ctx) => son.jouer(0, FIN, ctx); window.__pret = true; if (fixe) image(+Q.get("t")); else { $("go").disabled = false; $("go").textContent = "Lancer le film"; interface_(); boucle(); }
}
demarrer().catch((e) => { console.error(e.stack); $("go").textContent = "Le film demande un navigateur récent avec WebGL"; });
