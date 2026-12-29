import * as THREE from "three";
export const borne = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const mel = (a, b, k) => a + (b - a) * k;
export const ss = (a, b, x) => { const k = borne((x - a) / (b - a)); return k * k * (3 - 2 * k); };
export const doux = (k) => k * k * k * (k * (k * 6 - 15) + 10);
export const V = (x, y, z) => new THREE.Vector3(x, y, z);
export function alea(graine) { let s = graine >>> 0; return () => { s = (s + 0x6d2b79f5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
export const mat = (color, o = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.82, ...o });
export const lum = (r, g, b, o = {}) => new THREE.MeshBasicMaterial({ color: new THREE.Color(r, g, b), ...o });
export function maille(geo, m, x = 0, y = 0, z = 0, parent) { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; parent?.add(o); return o; }
export const boite = (l, h, p, m, x, y, z, parent) => maille(new THREE.BoxGeometry(l, h, p), m, x, y, z, parent);
export const cyl = (a, b, h, m, x, y, z, parent, n = 20) => maille(new THREE.CylinderGeometry(a, b, h, n), m, x, y, z, parent);
export const boule = (r, m, x, y, z, parent, n = 24) => maille(new THREE.SphereGeometry(r, n, Math.round(n * 0.7)), m, x, y, z, parent);
export function toile(l, h, dessin) {
  const c = document.createElement("canvas"); c.width = l; c.height = h; const x = c.getContext("2d");
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  t.redessiner = (...a) => { dessin(x, l, h, ...a); t.needsUpdate = true; }; t.redessiner(); return t;
}
export const halo = toile(128, 128, (x) => { const g = x.createRadialGradient(64, 64, 0, 64, 64, 64); g.addColorStop(0, "rgba(255,255,255,1)"); g.addColorStop(0.25, "rgba(255,255,255,.35)"); g.addColorStop(1, "rgba(255,255,255,0)"); x.fillStyle = g; x.fillRect(0, 0, 128, 128); });
export function lueur(couleur, taille, x, y, z, parent, opacite = 1) {
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: halo, color: couleur, blending: THREE.AdditiveBlending, transparent: true, opacity: opacite, depthWrite: false }));
  s.scale.setScalar(taille); s.position.set(x, y, z); parent?.add(s); return s;
}
const _a = V(0, 0, 0), _b = V(0, 0, 0);
/** plans : [début, fin, position A, position B, cible A, cible B, focale?] avec léger bougé de caméra. */
export function filmer(cam, t, plans) {
  const p = plans.find((q) => t < q[1]) ?? plans[plans.length - 1];
  const k = doux(borne((t - p[0]) / (p[1] - p[0]))) * 0.7 + borne((t - p[0]) / (p[1] - p[0])) * 0.3;
  cam.position.copy(_a.set(...p[2]).lerp(_b.set(...p[3]), k));
  const d = cam.position.length() * 0.0009 + 0.0015;
  cam.position.x += Math.sin(t * 0.9) * d + Math.sin(t * 2.1) * d * 0.4; cam.position.y += Math.sin(t * 1.3 + 2) * d;
  cam.lookAt(_a.set(...p[4]).lerp(_b.set(...(p[5] ?? p[4])), k));
  const f = p[6] ?? 38; if (cam.fov !== f) { cam.fov = f; cam.updateProjectionMatrix(); }
}
