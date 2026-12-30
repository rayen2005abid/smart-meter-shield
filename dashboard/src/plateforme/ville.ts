// La ville miniature : 4 quartiers, un bâtiment par compteur simulé, le Shield au centre.
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import type { CompteurDonnees } from "./donnees";

export type Teinte = "aucune" | "menteur" | "designe";
export interface Ville {
  allumer(watts: (i: number) => number): void;
  alimenter(i: number, allume: boolean): void;
  toutAlimenter(): void;
  teinter(i: number, t: Teinte): void;
  tirer(i: number, issue: "passe" | "gele" | "rejete", arrivee?: () => void): void;
  selectionner(i: number | null): void;
  cadrer(zone: number | null): void;
  heure(h: number): void;
  detruire(): void;
}
interface Options {
  compteurs: CompteurDonnees[];
  shield: boolean;
  /** Maquette de jour, sur fond clair (laboratoire). */
  clair?: boolean;
  surCompteur?: (i: number | null) => void;
  /** Position à l'écran (px) de chaque quartier, à chaque image. */
  surImage?: (positions: { x: number; y: number }[]) => void;
}

const DEMI = 22, ECART = 30, PAS = 2.35, RUE = 1.7;
const CENTRES = [[ECART, -ECART], [ECART, ECART], [-ECART, ECART], [-ECART, -ECART]] as const;
const NUIT = {
  nuit: new THREE.Color("#101b36"), jour: new THREE.Color("#3b5a8c"), chaux: new THREE.Color("#ffd9a0"),
  eteint: new THREE.Color("#1c2645"), lampe: new THREE.Color(1, 0.6, 0.14), noir: new THREE.Color("#0a1020"),
  menteur: new THREE.Color("#ff5a4d"), designe: new THREE.Color("#35d6c8"),
};
const CLAIR: typeof NUIT = { ...NUIT, nuit: new THREE.Color("#eaf1fb"), chaux: new THREE.Color("#ffc23d"), eteint: new THREE.Color("#2b3658"), lampe: new THREE.Color("#fff6d8"), noir: new THREE.Color("#141c33"), menteur: new THREE.Color("#e0301e"), designe: new THREE.Color("#0b9a8f") };
const ROUGE = [0.72, 0.05, 0.03];
const VOL = { passe: [1, 0.1, 0.06], gele: [1, 0.1, 0.06], rejete: [1, 0.1, 0.06] } as const;
const alea = (g: number) => () => { g = (g + 0x6d2b79f5) | 0; let t = Math.imul(g ^ (g >>> 15), 1 | g); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const position = (k: number) => k * PAS + Math.floor(k / 5.34) * RUE - (15 * PAS + 2 * RUE) / 2;

function halo() {
  const c = document.createElement("canvas"); c.width = c.height = 64;
  const x = c.getContext("2d")!, g = x.createRadialGradient(32, 32, 0, 32, 32, 32);
  g.addColorStop(0, "rgba(255,255,255,1)"); g.addColorStop(0.3, "rgba(255,255,255,.35)"); g.addColorStop(1, "rgba(255,255,255,0)");
  x.fillStyle = g; x.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(c);
}

export function creerVille(hote: HTMLElement, o: Options): Ville {
  const C = o.clair ? CLAIR : NUIT, N = o.compteurs.length, r = alea(7), S = new THREE.Scene();
  const calme = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const rendu = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
  rendu.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  hote.appendChild(rendu.domElement);
  S.background = C.nuit.clone();
  const hemi = o.clair ? new THREE.HemisphereLight("#ffffff", "#c9d6ee", 2.3) : new THREE.HemisphereLight("#8fa9e8", "#1a2140", 1.1); S.add(hemi);
  const lune = new THREE.DirectionalLight(o.clair ? "#ffffff" : "#c3d2ff", 1.5); lune.position.set(-40, 70, 25); S.add(lune);
  const cam = new THREE.OrthographicCamera(-80, 80, 50, -50, -400, 800);
  cam.position.set(100, 98, 100);
  const vue = new OrbitControls(cam, rendu.domElement);
  Object.assign(vue, { enableDamping: true, minZoom: 0.8, maxZoom: 7, minPolarAngle: 0.5, maxPolarAngle: 1.15, minAzimuthAngle: 0.35, maxAzimuthAngle: 1.22 });

  const mat = (c: string, p: THREE.MeshLambertMaterialParameters = {}) => new THREE.MeshLambertMaterial({ color: c, ...p });
  const bloc = (l: number, h: number, p: number, m: THREE.Material, x: number, y: number, z: number) => {
    const b = new THREE.Mesh(new THREE.BoxGeometry(l, h, p), m); b.position.set(x, y + h / 2, z); S.add(b); return b;
  };
  const D = new THREE.Object3D(), co = new THREE.Color();
  const cube = new THREE.BoxGeometry(1, 1, 1).translate(0, 0.5, 0);
  const lot = (g: THREE.BufferGeometry, m: THREE.Material, n: number) => { const i = new THREE.InstancedMesh(g, m, n); i.frustumCulled = false; S.add(i); return i; };
  const poser = (m: THREE.InstancedMesh, i: number, x: number, y: number, z: number, l: number, h: number, p: number) => {
    D.position.set(x, y, z); D.scale.set(l, h, p); D.updateMatrix(); m.setMatrixAt(i, D.matrix);
  };

  // --- socles et lignes vers le centre
  const sol = mat(o.clair ? "#c3d3ec" : "#26365f"), rue = mat(o.clair ? "#f7faff" : "#1b2748"), ligne = new THREE.MeshBasicMaterial({ color: o.clair ? "#8b99b8" : "#ffc65c" });
  const socles = CENTRES.map(([x, z]) => {
    bloc(DEMI * 2, 2.2, DEMI * 2, sol, x, -2.2, z);
    for (const q of [5.5, 10.5]) {
      const d = (position(q - 0.5) + position(q + 0.5)) / 2;
      bloc(DEMI * 2, 0.06, 1.9, rue, x, 0, z + d); bloc(1.9, 0.06, DEMI * 2, rue, x + d, 0, z);
    }
    const trait = bloc(Math.hypot(x, z) - DEMI * 1.34, 0.12, 0.35, ligne, (x * 0.27), -1.4, (z * 0.27)); trait.rotation.y = -Math.atan2(z, x);
    bloc(2, 1.7, 2, mat("#8391b8"), x - Math.sign(x) * 20.4, 0, z - Math.sign(z) * 20.4);
    return new THREE.Vector3(x, 0, z);
  });

  // --- maisons : 16 × 16 parcelles par quartier, une par compteur
  interface Maison { x: number; z: number; l: number; h: number; p: number; q: number; on: number; but: number; e: number; t: Teinte }
  const zones = [...new Set(o.compteurs.map((c) => c.zone))].sort();
  const libres = zones.map(() => { const l: [number, number][] = []; for (let a = 0; a < 16; a++) for (let b = 0; b < 16; b++) if (!(a > 13 && b > 13)) l.push([a, b]); return l; });
  const M: Maison[] = o.compteurs.map((c) => {
    const q = zones.indexOf(c.zone), [cx, cz] = CENTRES[q % 4];
    const [a, b] = c.critique ? [14.5, 14.5] : libres[q].shift()!;
    return { x: cx + position(a) + (c.critique ? 0 : (r() - 0.5) * 0.25), z: cz + position(b) + (c.critique ? 0 : (r() - 0.5) * 0.25),
      l: c.critique ? 4 : 1.45 + r() * 0.3, p: c.critique ? 3.6 : 1.45 + r() * 0.3, h: c.critique ? 5 : 1 + r() * r() * 2.4, q, on: 1, but: 1, e: 0.5, t: "aucune" };
  });
  const corps = lot(cube, mat("#ffffff"), N), toits = lot(cube, mat("#ffffff"), N);
  const vitres = lot(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial(), N * 4);
  const pts = new Float32Array(N * 3), cols = new Float32Array(N * 3);
  M.forEach((m, i) => {
    poser(corps, i, m.x, 0, m.z, m.l, m.h, m.p); poser(toits, i, m.x, m.h, m.z, m.l * 1.06, 0.12, m.p * 1.06);
    const g = o.compteurs[i].critique ? 2.4 : 1, y = m.h * 0.52;
    poser(vitres, i * 4, m.x - m.l * 0.2, y, m.z + m.p / 2, 0.42 * g, 0.5 * g, 0.06); poser(vitres, i * 4 + 1, m.x + m.l * 0.22, y, m.z + m.p / 2, 0.36 * g, 0.42 * g, 0.06);
    poser(vitres, i * 4 + 2, m.x + m.l / 2, y, m.z - m.p * 0.2, 0.06, 0.42 * g, 0.36 * g); poser(vitres, i * 4 + 3, m.x + m.l / 2, y, m.z + m.p * 0.22, 0.06, 0.42 * g, 0.36 * g);
    pts.set([m.x + 0.7, m.h * 0.6, m.z + 0.7], i * 3);
  });
  const tex = halo();
  const lueurs = (taille: number, p: Float32Array, c: Float32Array) => {
    const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(p, 3)); g.setAttribute("color", new THREE.BufferAttribute(c, 3));
    const l = new THREE.Points(g, new THREE.PointsMaterial({ map: tex, size: taille, sizeAttenuation: false, vertexColors: true, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false }));
    l.frustumCulled = false; S.add(l); return l;
  };
  const halos = lueurs(26, pts, cols);

  // --- repères : croix de l'hôpital, château d'eau
  o.compteurs.forEach((c, i) => {
    const m = M[i], vert = new THREE.MeshBasicMaterial({ color: o.clair ? "#d23a2a" : "#4be3a1" }), bleu = mat("#4d8fe0");
    if (c.critique === "hopital") { bloc(0.7, 2.4, 0.3, vert, m.x, m.h + 0.4, m.z); bloc(2.4, 0.7, 0.3, vert, m.x, m.h + 1.25, m.z); }
    if (c.critique === "pompage") { const t = new THREE.Mesh(new THREE.CylinderGeometry(2, 1.6, 2.2, 24), bleu); t.position.set(m.x, m.h + 1.7, m.z); S.add(t); }
  });

  // --- centre : le Shield, ou un simple relais sans contrôle
  bloc(9, 1.6, 9, mat(o.clair ? "#aebfdd" : "#31436f"), 0, -2.2, 0); bloc(2.6, 6, 2.6, mat(o.shield ? "#1f8f88" : "#5b6788"), 0, -0.6, 0);
  const dome = new THREE.Mesh(new THREE.IcosahedronGeometry(6.6, 2), new THREE.MeshBasicMaterial({ color: o.clair ? "#0b9a8f" : "#35d6c8", wireframe: true, transparent: true, opacity: 0.55 }));
  const voile = new THREE.Mesh(new THREE.SphereGeometry(6.5, 32, 20), new THREE.MeshBasicMaterial({ color: o.clair ? "#0b9a8f" : "#35d6c8", transparent: true, opacity: 0.14, depthWrite: false }));
  dome.position.y = voile.position.y = 2; dome.visible = voile.visible = o.shield; S.add(dome, voile);
  let choc = 0;

  // --- ordres en vol
  interface Vol { a: THREE.Vector3; b: THREE.Vector3; c: THREE.Vector3; t0: number; d: number; fin?: () => void; issue: keyof typeof VOL; arrete: boolean }
  const vols: Vol[] = [], NP = 3000, vp = new Float32Array(NP * 3), vc = new Float32Array(NP * 3), traces = lueurs(16, vp, vc);
  traces.material.blending = THREE.NormalBlending; // un rouge qui reste rouge, même au-dessus des fenêtres
  const centre = new THREE.Vector3(0, 5, 0), v = new THREE.Vector3();
  const chemin = (f: Vol, u: number) => {
    if (f.arrete) return v.copy(f.a).lerp(f.b, u);
    return u < 0.45 ? v.copy(f.a).lerp(f.b, u / 0.45) : (v.copy(f.b).lerp(f.c, (u - 0.45) / 0.55), v.setY(v.y + Math.sin(((u - 0.45) / 0.55) * Math.PI) * 7), v);
  };

  const anneau = new THREE.Mesh(new THREE.TorusGeometry(1.9, 0.16, 8, 40).rotateX(Math.PI / 2), new THREE.MeshBasicMaterial({ color: "#ffffff" }));
  const faisceau = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.1, 9, 8).translate(0, 4.5, 0), new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.7 }));
  anneau.visible = faisceau.visible = false; S.add(anneau, faisceau);

  function peindre(i: number) {
    const m = M[i], e = m.on * m.e;
    co.copy(C.eteint).lerp(C.chaux, o.clair ? m.on : m.on * (0.45 + 0.55 * m.e)); if (m.t !== "aucune") co.copy(C[m.t]).multiplyScalar(o.clair ? 1.1 : 1.7);
    corps.setColorAt(i, co); toits.setColorAt(i, co.multiplyScalar(m.t === "aucune" ? 0.74 : 1));
    co.copy(C.noir).lerp(C.lampe, o.clair ? m.on : e); for (let k = 0; k < 4; k++) vitres.setColorAt(i * 4 + k, co);
    const f = o.clair ? 0 : 0.42 * e; cols.set([f, f * 0.5, f * 0.1], i * 3);
  }
  let sale = true; const envoyer = () => { for (const m of [corps, toits, vitres]) m.instanceColor!.needsUpdate = true; halos.geometry.attributes.color.needsUpdate = true; };

  // --- cadrage : la ville entière tient dans l'image, quel que soit son format
  const but = { x: 0, z: 0, zoom: 1, actif: false };
  const tailler = () => {
    const l = hote.clientWidth || 1, h = hote.clientHeight || 1, demi = Math.max(54, (74 * h) / l);
    rendu.setSize(l, h); cam.left = (-demi * l) / h; cam.right = -cam.left; cam.top = demi; cam.bottom = -demi; cam.updateProjectionMatrix();
  };
  const obs = new ResizeObserver(tailler); obs.observe(hote); tailler();
  vue.addEventListener("start", () => { but.actif = false; });

  // --- choix d'une maison
  const rayon = new THREE.Raycaster(), pt = new THREE.Vector2(); let bas = [0, 0];
  const appui = (e: PointerEvent) => { bas = [e.clientX, e.clientY]; };
  const lache = (e: PointerEvent) => {
    if (Math.hypot(e.clientX - bas[0], e.clientY - bas[1]) > 5) return;
    const b = rendu.domElement.getBoundingClientRect(); pt.set(((e.clientX - b.left) / b.width) * 2 - 1, 1 - ((e.clientY - b.top) / b.height) * 2);
    rayon.setFromCamera(pt, cam); o.surCompteur?.(rayon.intersectObject(corps)[0]?.instanceId ?? null);
  };
  rendu.domElement.addEventListener("pointerdown", appui); rendu.domElement.addEventListener("pointerup", lache);

  // Le nom du quartier avant se place sur son côté droit, pour ne pas cacher le centre.
  const haut = CENTRES.map(([x, z]) => new THREE.Vector3(x + (x > 0 && z > 0 ? DEMI : -DEMI), 2, z - DEMI));
  const boucle = () => {
    const t = performance.now() / 1000;
    if (but.actif) {
      vue.target.x += (but.x - vue.target.x) * 0.09; vue.target.z += (but.z - vue.target.z) * 0.09;
      cam.position.x = vue.target.x + 100; cam.position.z = vue.target.z + 100; cam.position.y = 98;
      cam.zoom += (but.zoom - cam.zoom) * 0.09; cam.updateProjectionMatrix();
      if (Math.abs(but.zoom - cam.zoom) < 0.002) but.actif = false;
    }
    vue.update();
    M.forEach((m, i) => { if (m.on !== m.but) { m.on = Math.abs(m.but - m.on) < 0.06 ? m.but : m.on + (m.but - m.on) * 0.25; peindre(i); sale = true; } });
    if (sale) { envoyer(); sale = false; }
    let n = 0;
    for (let k = vols.length - 1; k >= 0; k--) {
      const f = vols[k], u = (t - f.t0) / f.d;
      if (u >= 1) { vols.splice(k, 1); if (f.arrete) choc = 1; f.fin?.(); continue; }
      const c = VOL[f.issue];
      for (let j = 0; j < 5 && n < NP; j++) { const w = u - j * 0.02; if (w < 0) break; chemin(f, w).toArray(vp, n * 3); vc.set(o.clair ? ROUGE : c, n * 3); n++; }
    }
    traces.geometry.setDrawRange(0, n);
    const px = (hote.clientHeight / (cam.top - cam.bottom)) * cam.zoom; // pixels par unité
    halos.material.size = Math.min(110, px * 6.2); traces.material.size = Math.min(40, px * 3.4);
    traces.geometry.attributes.position.needsUpdate = traces.geometry.attributes.color.needsUpdate = true;
    choc *= 0.92; (dome.material as THREE.MeshBasicMaterial).opacity = 0.4 + choc * 0.6; voile.material.opacity = (o.clair ? 0.3 : 0.12) + choc * 0.35;
    if (!calme) dome.rotation.y = t * 0.12;
    if (o.surImage) { const l = hote.clientWidth, h = hote.clientHeight; o.surImage(haut.map((p) => { v.copy(p).project(cam); return { x: ((v.x + 1) / 2) * l, y: ((1 - v.y) / 2) * h }; })); }
    rendu.render(S, cam);
  };
  M.forEach((_, i) => peindre(i)); rendu.setAnimationLoop(boucle);

  return {
    allumer(w) { M.forEach((m, i) => { m.e = Math.min(1, 0.22 + w(i) / 1300); peindre(i); }); sale = true; },
    alimenter(i, a) { M[i].but = a ? 1 : 0; },
    toutAlimenter() { vols.length = 0; M.forEach((m, i) => { m.but = m.on = 1; m.t = "aucune"; peindre(i); }); sale = true; },
    teinter(i, t) { M[i].t = t; peindre(i); sale = true; },
    tirer(i, issue, fin) {
      if (vols.length > 420) { fin?.(); return; }
      const m = M[i], a = new THREE.Vector3(-78 + r() * 16, 20 + r() * 22, 78 + r() * 16), arrete = issue !== "passe";
      const b = arrete ? centre.clone().addScaledVector(a.clone().sub(centre).normalize(), 6.6) : centre.clone();
      vols.push({ a, b, c: new THREE.Vector3(m.x, m.h, m.z), t0: performance.now() / 1000, d: arrete ? 0.55 : 1.05, fin, issue, arrete });
    },
    selectionner(i) { anneau.visible = faisceau.visible = i !== null; if (i !== null) { const m = M[i]; anneau.position.set(m.x, 0.3, m.z); anneau.scale.setScalar(m.l / 1.5); faisceau.position.set(m.x, m.h, m.z); } },
    cadrer(z) { Object.assign(but, z === null ? { x: 0, z: 0, zoom: 1, actif: true } : { x: socles[z].x, z: socles[z].z, zoom: 1.9, actif: true }); },
    heure(h) { if (o.clair) return; const j = Math.max(0, Math.sin(((h - 6) / 12) * Math.PI)); (S.background as THREE.Color).copy(C.nuit).lerp(C.jour, j * 0.75); hemi.intensity = 1.1 + j * 1.1; lune.intensity = 1.5 + j * 1.2; },
    detruire() {
      rendu.setAnimationLoop(null); obs.disconnect(); vue.dispose();
      S.traverse((x) => { if (x instanceof THREE.Mesh || x instanceof THREE.Points) { x.geometry.dispose(); (x.material as THREE.Material).dispose(); } });
      tex.dispose(); rendu.dispose(); rendu.domElement.remove();
    },
  };
}
