// La ville : 1 000 foyers. Le quartier visé en compte 249, comme zone-0 dans la simulation (scénario S3).
import * as THREE from "three";
import { alea, boite, borne, boule, cyl, filmer, halo, lueur, lum, maille, mat, mel, ss, toile, V } from "./outils.js";
export const relief = (x, z) => 8 * Math.exp(-(x * x + (z + 22) ** 2) / 1100) + 0.35 * Math.sin(x * 0.21) * Math.cos(z * 0.17) - 5 * ss(27, 40, z + 2 * Math.sin(x * 0.12));
const NB = 1000, NQ = 249, PASSES = 5, CENTRE = [7, 9];

export function creerVille() {
  const S = new THREE.Scene(), r = alea(11);
  S.fog = new THREE.FogExp2("#0b1430", 0.0085);
  const ciel = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false, uniforms: { aube: { value: 0 } },
    vertexShader: "varying vec3 p; void main(){p=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}",
    fragmentShader: `varying vec3 p; uniform float aube; void main(){ float h=clamp(p.y,0.,1.);
      vec3 nuit=mix(vec3(.030,.055,.135),vec3(.004,.007,.022),pow(h,.45));
      vec3 jour=mix(vec3(1.0,.46,.22),vec3(.10,.20,.46),pow(h,.42)); jour+=vec3(.7,.25,.08)*pow(max(0.,dot(p,normalize(vec3(-.55,.06,-.8)))),10.);
      gl_FragColor=vec4(mix(nuit,jour*.62,aube),1.); }` });
  S.add(new THREE.Mesh(new THREE.SphereGeometry(420, 48, 24), ciel));
  const pe = new Float32Array(1400 * 3); for (let i = 0; i < 1400; i++) { const a = r() * 6.283, h = 0.06 + r() * 0.9, q = Math.sqrt(1 - h * h); pe.set([Math.cos(a) * q * 400, h * 400, Math.sin(a) * q * 400], i * 3); }
  const etoiles = new THREE.Points(new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(pe, 3)), new THREE.PointsMaterial({ color: "#cfdcff", size: 1.5, sizeAttenuation: false, transparent: true, fog: false })); S.add(etoiles);
  const lune = new THREE.Mesh(new THREE.SphereGeometry(9, 32, 24), lum(2.2, 2.3, 2.6, { fog: false, transparent: true })); lune.position.set(-120, 105, -290); S.add(lune);
  const hl = lueur("#7f9be0", 120, -120, 105, -290, S, 0.35); hl.material.fog = false;
  const hemi = new THREE.HemisphereLight("#5f7fd0", "#1c1a2c", 0.85); S.add(hemi);
  const soleil = new THREE.DirectionalLight("#a9c0ff", 1.5); soleil.position.set(-45, 50, -25); soleil.castShadow = true;
  soleil.shadow.mapSize.set(2048, 2048); Object.assign(soleil.shadow.camera, { left: -60, right: 60, top: 60, bottom: -60, near: 1, far: 160 }); soleil.shadow.bias = -0.0006; soleil.shadow.normalBias = 0.06; S.add(soleil);

  const gs = new THREE.PlaneGeometry(420, 300, 210, 150).rotateX(-Math.PI / 2); gs.translate(0, 0, -60); const ps = gs.attributes.position, cs = new Float32Array(ps.count * 3), co = new THREE.Color();
  for (let i = 0; i < ps.count; i++) { const x = ps.getX(i), z = ps.getZ(i), loin = Math.hypot(x, z + 8); let y = relief(x, z); if (z < -50) y += 16 * ss(55, 130, loin) * (0.6 + 0.4 * Math.sin(x * 0.045) * Math.cos(z * 0.06 + 1)); ps.setY(i, y - 0.05); co.set(z > 24 ? "#b9a27c" : loin > 52 ? "#4d5a3e" : "#8f8470").multiplyScalar(0.85 + r() * 0.15); cs.set([co.r, co.g, co.b], i * 3); }
  gs.setAttribute("color", new THREE.BufferAttribute(cs, 3)); gs.computeVertexNormals();
  const sol = new THREE.Mesh(gs, mat("#ffffff", { vertexColors: true, roughness: 1 })); sol.receiveShadow = true; S.add(sol);
  const gm = new THREE.PlaneGeometry(420, 150, 150, 60).rotateX(-Math.PI / 2); gm.translate(0, -1.15, 96);
  const mer = new THREE.Mesh(gm, mat("#0c2347", { roughness: 0.22, metalness: 0.75, flatShading: true })); S.add(mer); const my = gm.attributes.position;

  // --- maisons -------------------------------------------------------------------------
  const reserve = [[-13, -4, 6], [19, 17, 4.4], [-3, -17, 4.2], [-27, 8, 5]], cand = [];
  for (let gx = -52; gx <= 52; gx += 2.45) for (let gz = -56; gz <= 25; gz += 2.45) {
    const x = gx + (r() - 0.5) * 0.6 + 2.4 * Math.sin(gz * 0.13), z = gz + (r() - 0.5) * 0.6 + 1.7 * Math.sin(gx * 0.12); if (z > 25) continue;
    if (Math.abs(x - 4 * Math.sin(z * 0.07)) < 1.5 || Math.abs(z + 6 - 4 * Math.sin(x * 0.06)) < 1.4 || Math.abs(z - 23.2 - Math.sin(x * 0.1)) < 1.2) continue;
    if (reserve.some(([a, b, d]) => Math.hypot(x - a, z - b) < d)) continue; cand.push({ x, z, d: Math.hypot(x * 0.92, z + 10) + r() * 5 });
  }
  const M = cand.sort((a, b) => a.d - b.d).slice(0, NB); if (M.length < NB) console.warn("maisons :", M.length);
  M.forEach((m) => { m.q = Math.hypot(m.x - CENTRE[0], (m.z - CENTRE[1]) * 1.15); m.l = 1.45 + r() * 0.6; m.p = 1.45 + r() * 0.6; m.h = 1.15 + r() * 1.15 + (r() > 0.85 ? 0.8 : 0); m.y = relief(m.x, m.z) - 0.35; m.a = (r() - 0.5) * 0.3; m.g = r(); });
  M.sort((a, b) => a.q - b.q); M.forEach((m, i) => { m.quartier = i < NQ; m.rang = i; });
  const ordre = M.slice(0, NQ).map((_, i) => i).sort((a, b) => M[a].q + M[a].g * 5 - (M[b].q + M[b].g * 5)); ordre.forEach((i, k) => (M[i].coup = k));
  const inst = (g, m, n) => { const o = new THREE.InstancedMesh(g, m, n); o.castShadow = o.receiveShadow = true; o.frustumCulled = false; S.add(o); return o; };
  const cube = new THREE.BoxGeometry(1, 1, 1).translate(0, 0.5, 0), D = new THREE.Object3D(), pose = (o, i, x, y, z, a, l, h, p) => { D.position.set(x, y, z); D.rotation.set(0, a, 0); D.scale.set(l, h, p); D.updateMatrix(); o.setMatrixAt(i, D.matrix); };
  const corps = inst(cube, mat("#ffffff"), NB), muret = inst(cube, mat("#ffffff"), NB), portes = inst(cube, mat("#1c5fb0", { roughness: 0.5 }), NB), domes = inst(new THREE.SphereGeometry(0.5, 14, 8, 0, 6.3, 0, 1.571), mat("#f3efe6"), NB);
  const fen = []; const teintes = ["#f4efe5", "#efe6d6", "#e9ecef", "#f6ead9", "#e7dccb"];
  M.forEach((m, i) => {
    pose(corps, i, m.x, m.y, m.z, m.a, m.l, m.h + 0.35, m.p); corps.setColorAt(i, co.set(teintes[(m.g * 5) | 0]));
    pose(muret, i, m.x, m.y + m.h + 0.3, m.z, m.a, m.l * 1.05, 0.14, m.p * 1.05); muret.setColorAt(i, co.set(teintes[(m.g * 17 | 0) % 5]));
    const c = Math.cos(m.a), s = Math.sin(m.a), loc = (u, w) => [m.x + u * c + w * s, m.z - u * s + w * c];
    const [px, pz] = loc(-m.l * 0.22, m.p / 2); pose(portes, i, px, m.y + 0.3, pz, m.a, 0.32, 0.62, 0.08);
    const dome = m.g > 0.86 ? m.l * 0.75 : 0.0001; pose(domes, i, m.x, m.y + m.h + 0.42, m.z, 0, dome, dome * 0.95, dome);
    const poser = (u, w, h, a) => { const [x, z] = loc(u, w); fen.push({ m: i, x, y: m.y + h, z, a: m.a + a, f: 0.55 + r() * 0.75, ton: r() }); };
    poser(m.l * 0.24, m.p / 2 + 0.01, 0.72, 0); if (m.h > 1.7) { poser(-m.l * 0.22, m.p / 2 + 0.01, 1.42, 0); poser(m.l * 0.22, m.p / 2 + 0.01, 1.42, 0); }
    if (r() > 0.35) poser(m.l / 2 + 0.01, 0, 0.8, Math.PI / 2); if (r() > 0.35) poser(-m.l / 2 - 0.01, 0.1, 0.8, Math.PI / 2); if (r() > 0.5) poser(0, -m.p / 2 - 0.01, 0.8, 0);
  });
  const vitres = new THREE.InstancedMesh(new THREE.BoxGeometry(0.3, 0.36, 0.05), new THREE.MeshBasicMaterial({ color: "#fff" }), fen.length); vitres.frustumCulled = false; S.add(vitres);
  fen.forEach((f, i) => { D.position.set(f.x, f.y, f.z); D.rotation.set(0, f.a, 0); D.scale.setScalar(1); D.updateMatrix(); vitres.setMatrixAt(i, D.matrix); vitres.setColorAt(i, co.set("#000")); });
  const ph = new Float32Array(NB * 3), ch = new Float32Array(NB * 3); M.forEach((m, i) => ph.set([m.x, m.y + 0.9, m.z + m.p * 0.65], i * 3));
  const gh = new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(ph, 3)).setAttribute("color", new THREE.BufferAttribute(ch, 3));
  const halos = new THREE.Points(gh, new THREE.PointsMaterial({ map: halo, size: 4.6, vertexColors: true, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false })); halos.frustumCulled = false; S.add(halos);

  // --- lampadaires, palmiers, repères ----------------------------------------------------
  const lam = []; for (let u = -50; u < 26; u += 3.6) lam.push([4 * Math.sin(u * 0.07) + 1.1, u]); for (let u = -48; u < 50; u += 3.6) { lam.push([u, 4 * Math.sin(u * 0.06) - 4.9]); lam.push([u, 24.2 + Math.sin(u * 0.1)]); }
  const pl = new Float32Array(lam.length * 3), cl = new Float32Array(lam.length * 3); lam.forEach(([x, z], i) => { pl.set([x, relief(x, z) + 1.5, z], i * 3); });
  const poteaux = inst(new THREE.CylinderGeometry(0.03, 0.04, 1.5, 5).translate(0, 0.75, 0), mat("#30384c"), lam.length); lam.forEach(([x, z], i) => pose(poteaux, i, x, relief(x, z), z, 0, 1, 1, 1));
  const lampes = new THREE.Points(new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(pl, 3)).setAttribute("color", new THREE.BufferAttribute(cl, 3)), new THREE.PointsMaterial({ map: halo, size: 3.4, vertexColors: true, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false })); lampes.frustumCulled = false; S.add(lampes);
  const feuille = new THREE.ConeGeometry(0.16, 1.7, 4).rotateZ(-Math.PI / 2 - 0.35).translate(0.75, -0.18, 0), NP = 46, troncs = inst(new THREE.CylinderGeometry(0.07, 0.12, 2.6, 6).translate(0, 1.3, 0), mat("#6e5640"), NP), palmes = inst(feuille, mat("#2f5b3a"), NP * 8);
  for (let i = 0; i < NP; i++) { const x = -52 + i * 2.3 + r(), z = 26 + Math.sin(x * 0.1) + r(), y = relief(x, z), h = 0.8 + r() * 0.5; pose(troncs, i, x, y, z, 0, 1, h, 1); for (let k = 0; k < 8; k++) { D.position.set(x, y + 2.6 * h, z); D.rotation.set(0, k * 0.785 + r() * 0.3, 0); D.scale.setScalar(0.9 + r() * 0.3); D.updateMatrix(); palmes.setMatrixAt(i * 8 + k, D.matrix); } }
  const bl = mat("#eef1f5"), sombre = mat("#2b3247", { metalness: 0.5, roughness: 0.5 });
  const enseigne = (texte, fond, l) => new THREE.MeshBasicMaterial({ map: toile(512, 128, (x) => { x.fillStyle = fond; x.fillRect(0, 0, 512, 128); x.fillStyle = "#fff"; x.font = "700 74px 'Readex Pro Variable'"; x.textAlign = "center"; x.fillText(texte, 256, 92); }) });
  { const g = new THREE.Group(); g.position.set(-13, relief(-13, -4) - 0.4, -4); S.add(g); boite(7, 4.6, 4, bl, 0, 2.3, 0, g); boite(3, 6.4, 3.6, bl, -1.5, 3.2, -0.3, g);
    const vm = lum(1.5, 1.7, 1.9); for (let i = 0; i < 6; i++) for (let j = 0; j < 3; j++) boite(0.62, 0.5, 0.05, vm, -2.8 + i * 1.12, 1.1 + j * 1.25, 2.02, g); const e = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 0.85), enseigne("مستشفى", "#0f8f6f")); e.position.set(1.6, 5.2, 1.6); g.add(e); lueur("#7fe0d0", 9, 0, 3, 3.5, g, 0.35); }
  { const g = new THREE.Group(); g.position.set(19, relief(19, 17), 17); S.add(g); for (const [a, b] of [[1, 1], [1, -1], [-1, 1], [-1, -1]]) cyl(0.11, 0.13, 4.4, sombre, a * 0.95, 2.2, b * 0.95, g, 8); cyl(1.8, 1.45, 2, bl, 0, 5.3, 0, g, 28); maille(new THREE.SphereGeometry(1.86, 32, 12, 0, 6.3, 0, 1.571), mat("#2d73bd"), 0, 6.28, 0, g).scale.y = 0.55; boite(2.4, 1.3, 1.8, bl, 2.6, 0.65, 0, g); boite(0.5, 0.5, 0.05, lum(1, 1.7, 2.4), 2.6, 0.8, 0.93, g); lueur("#4fb4ff", 6, 0, 5.2, 2, g, 0.4); }
  { const g = new THREE.Group(); g.position.set(-3, relief(-3, -17) - 0.3, -17); S.add(g); const p = mat("#efe4cf"); boite(5, 1.9, 4, p, 0.6, 0.95, 0, g); maille(new THREE.SphereGeometry(1.2, 24, 12, 0, 6.3, 0, 1.571), mat("#3f9c7a", { roughness: 0.4 }), 0.8, 1.9, 0, g); boite(1.3, 7, 1.3, p, -2.3, 3.5, 0.6, g); boite(1.65, 0.25, 1.65, p, -2.3, 7, 0.6, g); boite(0.75, 1.3, 0.75, p, -2.3, 7.7, 0.6, g); boite(0.5, 0.5, 0.8, lum(0.6, 2, 1), -2.3, 7.7, 0.6, g); maille(new THREE.ConeGeometry(0.5, 0.8, 4), mat("#3f9c7a"), -2.3, 8.7, 0.6, g); lueur("#58e08f", 5, -2.3, 7.8, 1.2, g, 0.5); }
  const pylone = (x, z) => { const y = relief(x, z), pts = [], h = 9, w = (k) => mel(1.1, 0.22, k); for (let i = 0; i < 6; i++) { const a = i / 6, b = (i + 1) / 6; for (const [u, v, u2, v2] of [[1, 1, 1, -1], [1, -1, -1, -1], [-1, -1, -1, 1], [-1, 1, 1, 1]]) pts.push(u * w(a), a * h, v * w(a), u * w(b), b * h, v * w(b), u * w(a), a * h, v * w(a), u2 * w(b), b * h, v2 * w(b), u * w(b), b * h, v * w(b), u2 * w(b), b * h, v2 * w(b)); } for (const q of [6.6, 8.2]) pts.push(0, q, -2, 0, q, 2, 0, q + 0.4, 0, 0, q, 2, 0, q + 0.4, 0, 0, q, -2); const l = new THREE.LineSegments(new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(pts, 3)), new THREE.LineBasicMaterial({ color: "#8d9cc4" })); l.position.set(x, y, z); S.add(l); lueur("#ff4a4a", 1.8, x, y + 9.2, z, S); return V(x, y, z); };
  const py = [[-62, 2], [-48, 6], [-36, 9]].map(([x, z]) => pylone(x, z)); for (let i = 0; i < 2; i++) for (const q of [6.6, 8.2]) for (const c of [-2, 2]) { const a = py[i].clone().add(V(0, q, c)), b = py[i + 1].clone().add(V(0, q, c)), m = a.clone().lerp(b, 0.5); m.y -= 1; S.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(new THREE.QuadraticBezierCurve3(a, m, b).getPoints(20)), new THREE.LineBasicMaterial({ color: "#6d7ba3" }))); }
  { const g = new THREE.Group(); g.position.set(-27, relief(-27, 8), 8); S.add(g); boite(6, 0.2, 5, mat("#5c6377"), 0, 0.1, 0, g); for (const x of [-1.6, 1.4]) { boite(1.6, 1.7, 1.8, sombre, x, 1, 0, g); for (let k = -1; k < 2; k++) { cyl(0.09, 0.14, 0.9, bl, x + k * 0.45, 2.2, 0, g, 8); } } lueur("#ffd08a", 6, 0, 2.5, 2, g, 0.6); }

  // --- ordres d'attaque et dôme ------------------------------------------------------------
  const traits = new THREE.InstancedMesh(new THREE.SphereGeometry(0.16, 8, 6), new THREE.MeshBasicMaterial({ color: "#fff" }), 300 * 5); traits.frustumCulled = false; S.add(traits);
  const cd = V(CENTRE[0], relief(...CENTRE) - 1.5, CENTRE[1]), RD = Math.max(...M.slice(0, NQ).map((m) => Math.hypot(m.x - cd.x, m.z - cd.z))) + 2.2;
  const chocs = Array.from({ length: 24 }, () => new THREE.Vector4(0, 1, 0, -9));
  const dome = new THREE.Mesh(new THREE.SphereGeometry(RD, 96, 48, 0, 6.3, 0, 1.62), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
    uniforms: { t: { value: 0 }, pose: { value: 0 }, chocs: { value: chocs } },
    vertexShader: "varying vec3 n,v,o; void main(){o=normalize(position);n=normalize(normalMatrix*normal);vec4 q=modelViewMatrix*vec4(position,1.);v=normalize(-q.xyz);gl_Position=projectionMatrix*q;}",
    fragmentShader: `varying vec3 n,v,o; uniform float t,pose; uniform vec4 chocs[24];
      float hexa(vec2 p){p=abs(p);return max(dot(p,vec2(.5,.8660254)),p.x);}
      float bord(vec2 u){vec2 r=vec2(1.,1.7320508),h=r*.5;vec2 a=mod(u,r)-h,b=mod(u-h,r)-h;vec2 g=dot(a,a)<dot(b,b)?a:b;return smoothstep(.40,.5,hexa(g));}
      void main(){ float f=pow(1.-abs(dot(n,v)),2.6); vec2 u=vec2(atan(o.z,o.x)*7.,asin(clamp(o.y,-1.,1.))*9.); float h=bord(u);
        float montee=smoothstep(pose*1.25-.12,pose*1.25-.2,o.y); float front=exp(-abs(o.y-(pose*1.25-.16))*26.)*step(pose,.99);
        vec3 c=vec3(.10,.75,.85)*(f*.6+h*(.045+f*.35)+.008); vec3 ambre=vec3(0.);
        for(int i=0;i<24;i++){float a=t-chocs[i].w; if(a>0.&&a<1.6){float d=distance(o,chocs[i].xyz); float on=exp(-abs(d-a*.35)*22.)*(1.-a/1.6); ambre+=vec3(1.1,.38,.07)*(on*(.05+h*.75)+exp(-d*34.)*(1.-a/1.6)*.7);}}
        gl_FragColor=vec4((c*montee+vec3(.3,1.6,1.7)*front)+ambre*montee,1.); }` })); dome.position.copy(cd); S.add(dome);
  const depart = (k) => V(-85 + (k * 37 % 40), 46 + (k * 23 % 20), 46 + (k * 53 % 40)), p1 = V(0, 0, 0), p2 = V(0, 0, 0);
  const quadr = (a, b, u, s) => s.copy(a).lerp(b, u).setY(mel(a.y, b.y, u) + Math.sin(u * Math.PI) * 9);
  const cibles = Array.from({ length: 300 }, (_, k) => { const m = M[ordre[k % NQ]]; return V(m.x, m.y + m.h, m.z); });
  const surDome = cibles.map((c, k) => { const d = depart(k).sub(c), o = c.clone().sub(cd), b = o.dot(d), a = d.lengthSq(), q = (-b + Math.sqrt(Math.max(0, b * b - a * (o.lengthSq() - RD * RD)))) / a; return c.clone().addScaledVector(d, q); });

  const camera = new THREE.PerspectiveCamera(38, 16 / 9, 0.1, 900);
  /** mode : "calme" | "attaque" | "bouclier" | "aube" ; ta : secondes depuis le premier ordre (300 ordres en 10 s). */
  function etat(t, mode, ta) {
    const aube = mode === "aube" ? 1 : 0; ciel.uniforms.aube.value = aube; etoiles.material.opacity = 1 - aube; lune.visible = hl.visible = !aube;
    S.fog.color.set(aube ? "#c07a62" : "#0b1430"); S.fog.density = aube ? 0.0042 : 0.0085; soleil.position.set(...(aube ? [-62, 24, -34] : [-45, 50, -25])); hemi.color.set(aube ? "#ffc9a8" : "#5f7fd0"); hemi.intensity = aube ? 1.0 : mode === "attaque" ? mel(0.85, 0.5, ss(0, 10, ta)) : 0.85; soleil.color.set(aube ? "#ffb27a" : "#a9c0ff"); soleil.intensity = aube ? 4.2 : mode === "attaque" ? mel(1.5, 0.75, ss(0, 10, ta)) : 1.5; mer.material.color.set(aube ? "#5a4a63" : "#0c2347");
    let eteints = 0; const eclat = new Float32Array(NB), lim = mode === "attaque" ? NQ : mode === "bouclier" ? PASSES : 0;
    M.forEach((m, i) => { let e = 1; if (m.quartier && m.coup < lim) { const a = ta - m.coup / 30; if (a > 0) { eteints++; e = a < 0.35 ? (Math.sin(a * 70 + i) > 0 ? 1.3 : 0.1) : 0; } } eclat[i] = e; });
    fen.forEach((f, i) => { const e = eclat[f.m] * f.f * (aube ? 0.75 : 1) * (0.97 + 0.03 * Math.sin(t * 3 + i)); e > 0 ? co.setRGB(2.7 * e, (1.35 + f.ton * 0.5) * e, (0.42 + f.ton * 0.5) * e) : co.setRGB(0.012, 0.018, 0.035); vitres.setColorAt(i, co); }); vitres.instanceColor.needsUpdate = true;
    M.forEach((m, i) => { const e = eclat[i] * (0.16 + m.g * 0.12) * (aube ? 0.45 : 1); ch[i * 3] = e * 1.5; ch[i * 3 + 1] = e * 0.78; ch[i * 3 + 2] = e * 0.3; }); gh.attributes.color.needsUpdate = true;
    const noir = mode === "attaque" ? ss(1, 9.5, ta) : 0; lam.forEach(([x, z], i) => { const d = Math.hypot(x - CENTRE[0], (z - CENTRE[1]) * 1.15), e = (d < M[NQ - 1].q ? 1 - ss(d / M[NQ - 1].q * 0.9, d / M[NQ - 1].q * 0.9 + 0.05, noir) : 1) * (aube ? 0.3 : 0.62); cl.set([e, e * 0.66, e * 0.32], i * 3); }); lampes.geometry.attributes.color.needsUpdate = true;
    for (let i = 0; i < my.count; i++) { const x = my.getX(i), z = my.getZ(i); my.setY(i, -1.15 + 0.13 * Math.sin(x * 0.55 + t * 1.1) * Math.cos(z * 0.7 - t * 0.8) + 0.07 * Math.sin(z * 1.6 + t * 1.7 + x * 0.2)); } my.needsUpdate = true;
    dome.visible = mode === "bouclier" || aube === 1; dome.material.uniforms.t.value = t; dome.material.uniforms.pose.value = mode === "bouclier" ? borne((ta + 3.2) / 2.4) : 1; if (aube) dome.material.uniforms.pose.value = 1;
    traits.visible = mode === "attaque" || mode === "bouclier"; if (!traits.visible) return eteints;
    let nc = 0; for (let k = 0; k < 300; k++) {
      const bloque = mode === "bouclier" && k >= PASSES, fin = bloque ? surDome[k] : cibles[k], u = 1 - (k / 30 - ta) / 0.95; depart(k).sub(fin).multiplyScalar(0.62).add(p2.copy(fin)); p1.copy(depart(k)).lerp(fin, 0.35);
      if (bloque && u >= 1 && u < 2.7 && k % 5 === 0) chocs[nc++ % 24].set(...p2.copy(fin).sub(cd).normalize().toArray(), t - (u - 1) * 0.95);
      for (let j = 0; j < 5; j++) { const v = u - j * 0.028, i = k * 5 + j; let s = 0;
        if (v > 0 && v < 1) { quadr(p1, fin, v, D.position); s = (1 - j * 0.17) * 1.15; co.setRGB(3.4, 0.32 + j * 0.05, 0.22); }
        else if (bloque && j === 0 && v >= 1) { D.position.copy(fin); s = 1.1; co.setRGB(1.7, 0.6, 0.08); }
        if (!s) D.position.set(0, -99, 0); D.rotation.set(0, 0, 0); D.scale.setScalar(s || 0.001); D.updateMatrix(); traits.setMatrixAt(i, D.matrix); traits.setColorAt(i, co); } }
    traits.instanceMatrix.needsUpdate = true; traits.instanceColor.needsUpdate = true; return eteints;
  }
  return { S, camera, etat, filmer: (t, p) => filmer(camera, t, p), khadija: M[ordre[60]], centre: cd };
}
