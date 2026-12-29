import { useEffect, useMemo, useRef, useState } from "react";
import type { Topologie } from "../lib/api";
import type { Effet } from "../state/store";
import { fr } from "../i18n/fr";
import { calculerDisposition } from "./carteLayout";

interface Props {
  topologie: Topologie;
  coupes: Set<string>;
  delais: Map<string, number>;
  effets: Effet[];
  isoles: string[];
  bouclierActif: boolean;
  couleurEtat: string;
  coupesParZone: Record<string, number>;
  /** Légende et libellés de zone masqués (petite vue de comparaison). */
  compact?: boolean;
  titre?: string;
}

interface Anim { lum: number; cible: number; changeA: number }
interface EffetActif { x: number; y: number; kind: string; debut: number; rayonMax: number }

const COULEURS: Record<string, string> = { gel: "#ff9340", rejet: "#ff5a6a", quarantaine: "#4fd1e8" };
const DUREE_EFFET = 950;

export function CarteQuartier(p: Props) {
  const zoneRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const dispo = useMemo(() => calculerDisposition(p.topologie), [p.topologie]);
  const anims = useRef<Map<string, Anim>>(new Map());
  const actifs = useRef<EffetActif[]>([]);
  const traites = useRef(0);
  const props = useRef(p);
  props.current = p;
  const [survol, setSurvol] = useState<{ x: number; y: number; texte: string } | null>(null);
  const reduit = useRef(false);

  useEffect(() => {
    reduit.current = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }, []);

  // Cibles de luminosité : les compteurs coupés s'éteignent à l'instant prévu par la rafale.
  useEffect(() => {
    const maintenant = performance.now();
    let n = 0;
    for (const m of dispo.compteurs) {
      const cible = p.coupes.has(m.id) ? 0 : 1;
      let a = anims.current.get(m.id);
      if (!a) { a = { lum: 1, cible: 1, changeA: 0 }; anims.current.set(m.id, a); }
      if (a.cible !== cible) {
        a.cible = cible;
        const d = reduit.current ? 0 : (p.delais.get(m.id) ?? (cible === 0 ? n * 4 : 0));
        a.changeA = maintenant + d;
        n += 1;
      }
    }
  }, [p.coupes, p.delais, dispo]);

  // Nouveaux effets (gel, rejet, quarantaine) : programmés à l'instant simulé de leur événement.
  useEffect(() => {
    if (p.effets.length < traites.current) { traites.current = 0; actifs.current = []; }
    const maintenant = performance.now();
    for (let i = traites.current; i < p.effets.length; i++) {
      const e = p.effets[i];
      const m = dispo.parId.get(e.id);
      const c = dispo.concParId.get(e.id);
      const pos = m ?? c;
      if (!pos) continue;
      actifs.current.push({ x: pos.x, y: pos.y, kind: e.kind, debut: maintenant + (reduit.current ? 0 : e.delai), rayonMax: c ? 46 : 13 });
    }
    traites.current = p.effets.length;
    if (actifs.current.length > 600) actifs.current.splice(0, actifs.current.length - 600);
  }, [p.effets, dispo]);

  useEffect(() => {
    const canvas = canvasRef.current, zone = zoneRef.current;
    if (!canvas || !zone) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    let echelle = 1, dpr = 1, ox = 0, oy = 0, largeurCss = 0, hauteurCss = 0;
    let raf = 0, precedent = performance.now();

    const redimensionner = () => {
      const r = zone.getBoundingClientRect();
      largeurCss = Math.max(200, r.width); hauteurCss = Math.max(150, r.height);
      dpr = Math.min(2, window.devicePixelRatio || 1);
      canvas.width = Math.round(largeurCss * dpr); canvas.height = Math.round(hauteurCss * dpr);
      canvas.style.width = `${largeurCss}px`; canvas.style.height = `${hauteurCss}px`;
      echelle = Math.min(largeurCss / dispo.largeur, hauteurCss / dispo.hauteur);
      ox = (largeurCss - dispo.largeur * echelle) / 2; oy = (hauteurCss - dispo.hauteur * echelle) / 2;
    };
    const obs = new ResizeObserver(redimensionner);
    obs.observe(zone); redimensionner();

    const dessiner = (now: number) => {
      const dt = Math.min(0.05, (now - precedent) / 1000); precedent = now;
      const pr = props.current;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, largeurCss, hauteurCss);
      ctx.translate(ox, oy); ctx.scale(echelle, echelle);

      // La Tunisie, ses quatre villes pilotes et les liaisons vers les zones agrandies
      const pays = dispo.silhouette;
      if (pays) {
        ctx.beginPath();
        for (const anneau of pays.contours) { anneau.forEach((pt, i) => (i === 0 ? ctx.moveTo(pt.x, pt.y) : ctx.lineTo(pt.x, pt.y))); ctx.closePath(); }
        ctx.fillStyle = "rgba(255,214,107,0.07)"; ctx.fill();
        ctx.lineWidth = 1.6; ctx.lineJoin = "round"; ctx.strokeStyle = "rgba(255,214,107,0.6)"; ctx.stroke();
        for (const v of pays.villes) {
          const z = dispo.zones[v.zone];
          const gauche = z.cx < v.x;
          const bx = gauche ? z.cx + z.rayon : z.cx - z.rayon, by = z.cy;
          ctx.beginPath(); ctx.moveTo(v.x, v.y); ctx.bezierCurveTo(v.x + (bx - v.x) * 0.5, v.y, v.x + (bx - v.x) * 0.5, by, bx, by);
          ctx.setLineDash([4, 5]); ctx.lineWidth = 1.2; ctx.strokeStyle = "rgba(255,214,107,0.5)"; ctx.stroke(); ctx.setLineDash([]);
          const coupe = (pr.coupesParZone[z.id] ?? 0) > 0;
          const pulse = 0.5 + 0.5 * Math.sin(now / 420 + v.zone);
          ctx.beginPath(); ctx.arc(v.x, v.y, 7 + 3 * pulse, 0, Math.PI * 2);
          ctx.fillStyle = coupe ? `rgba(255,90,106,${0.25 + 0.15 * pulse})` : `rgba(255,214,107,${0.18 + 0.12 * pulse})`; ctx.fill();
          ctx.beginPath(); ctx.arc(v.x, v.y, 3.6, 0, Math.PI * 2); ctx.fillStyle = coupe ? "#ff5a6a" : "#ffd66b"; ctx.fill();
        }
      }

      // Quartiers : dôme du bouclier et libellés
      for (const z of dispo.zones) {
        ctx.beginPath(); ctx.arc(z.cx, z.cy, z.rayon, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(93,70,150,0.55)"; ctx.fill();
        ctx.lineWidth = pr.bouclierActif ? 1.6 : 1.2;
        ctx.setLineDash(pr.bouclierActif ? [] : [5, 6]);
        ctx.strokeStyle = pr.bouclierActif ? hexAlpha(pr.couleurEtat, 0.55) : "rgba(255,90,106,0.45)";
        ctx.stroke(); ctx.setLineDash([]);
        if (!pr.compact) {
          const n = pr.coupesParZone[z.id] ?? 0;
          ctx.font = "700 18px Carlito, sans-serif";
          const nom = fr.carte.zones[z.indice] ?? `${fr.carte.zone} ${z.indice + 1}`;
          const reste = n > 0 ? `, ${fr.nombre.format(n)} ${fr.carte.coupes}` : "";
          const largeurNom = ctx.measureText(nom).width, largeurReste = ctx.measureText(reste).width;
          const x0 = z.cx - (largeurNom + largeurReste) / 2;
          ctx.textAlign = "left";
          ctx.fillStyle = "#cfdcec"; ctx.fillText(nom, x0, z.cy - z.rayon - 9);
          if (n > 0) { ctx.fillStyle = "#ff6b78"; ctx.fillText(reste, x0 + largeurNom, z.cy - z.rayon - 9); }
        }
      }
      // Liaisons concentrateur - transformateur
      ctx.lineWidth = 1; ctx.strokeStyle = "rgba(255,214,107,0.28)";
      for (const c of dispo.concentrateurs) { ctx.beginPath(); ctx.moveTo(c.tx, c.ty); ctx.lineTo(c.x, c.y); ctx.stroke(); }

      // Compteurs : fenêtres éclairées
      for (const m of dispo.compteurs) {
        let a = anims.current.get(m.id);
        if (!a) { a = { lum: 1, cible: 1, changeA: 0 }; anims.current.set(m.id, a); }
        if (now >= a.changeA) {
          const vitesse = reduit.current ? 1 : (a.cible === 0 ? 7 : 3);
          a.lum += Math.sign(a.cible - a.lum) * Math.min(Math.abs(a.cible - a.lum), vitesse * dt);
        }
        if (m.critique) continue;
        const l = a.lum;
        if (l > 0.02) { ctx.fillStyle = `rgba(255,214,107,${0.16 * l})`; ctx.fillRect(m.x - 2.6, m.y - 2.6, 5.2, 5.2); }
        ctx.fillStyle = l > 0.5 ? `rgba(255,214,107,${0.35 + 0.65 * l})` : "#5a4a86";
        ctx.fillRect(m.x - 1.5, m.y - 1.5, 3, 3);
      }
      // Sites critiques
      for (const m of dispo.compteurs) {
        if (!m.critique) continue;
        const a = anims.current.get(m.id);
        const allume = (a?.lum ?? 1) > 0.5;
        dessinerSite(ctx, m.x, m.y, m.critique, allume, now, pr.compact === true);
      }
      // Concentrateurs et transformateurs
      for (const c of dispo.concentrateurs) {
        const isole = pr.isoles.includes(c.id);
        khatem(ctx, c.x, c.y, 6.5);
        ctx.fillStyle = isole ? "#ff5a6a" : "#4e3a85"; ctx.strokeStyle = isole ? "#ff5a6a" : "#c9b3ff"; ctx.lineWidth = 1.4;
        ctx.fill(); ctx.stroke();
      }
      for (const z of dispo.zones) {
        ctx.fillStyle = "#3b2b66"; ctx.strokeStyle = "#ffd66b"; ctx.lineWidth = 2;
        hexagone(ctx, z.cx, z.cy, 9); ctx.fill(); ctx.stroke();
      }

      // Effets : anneaux de gel, de rejet, de quarantaine
      const vivants: EffetActif[] = [];
      for (const e of actifs.current) {
        const age = now - e.debut;
        if (age < 0) { vivants.push(e); continue; }
        if (age > DUREE_EFFET) continue;
        vivants.push(e);
        const t = age / DUREE_EFFET;
        ctx.beginPath(); ctx.arc(e.x, e.y, 3 + (e.rayonMax - 3) * easeOut(t), 0, Math.PI * 2);
        ctx.lineWidth = e.kind === "quarantaine" ? 2.5 : 1.5;
        ctx.strokeStyle = hexAlpha(COULEURS[e.kind] ?? "#fff", 1 - t); ctx.stroke();
      }
      actifs.current = vivants;
      raf = requestAnimationFrame(dessiner);
    };
    raf = requestAnimationFrame(dessiner);

    const surMouvement = (ev: PointerEvent) => {
      const r = canvas.getBoundingClientRect();
      const x = (ev.clientX - r.left - ox) / echelle, y = (ev.clientY - r.top - oy) / echelle;
      let meilleur: { id: string; d: number; critique: string | null; zone: string } | null = null;
      for (const m of dispo.compteurs) {
        const d = (m.x - x) ** 2 + (m.y - y) ** 2;
        if (d < 49 && (!meilleur || d < meilleur.d)) meilleur = { id: m.id, d, critique: m.critique, zone: m.zone };
      }
      if (!meilleur) { setSurvol(null); return; }
      const alimente = (anims.current.get(meilleur.id)?.cible ?? 1) === 1;
      const nature = meilleur.critique === "hopital" ? `${fr.carte.hopital}, ` : meilleur.critique === "pompage" ? `${fr.carte.pompage}, ` : "";
      setSurvol({ x: ev.clientX - r.left, y: ev.clientY - r.top, texte: `${nature}${meilleur.id}, ${alimente ? fr.carte.alimentes : fr.carte.coupes}` });
    };
    canvas.addEventListener("pointermove", surMouvement);
    const surSortie = () => setSurvol(null);
    canvas.addEventListener("pointerleave", surSortie);
    return () => { cancelAnimationFrame(raf); obs.disconnect(); canvas.removeEventListener("pointermove", surMouvement); canvas.removeEventListener("pointerleave", surSortie); };
  }, [dispo]);

  const total = p.topologie.compteurs.length;
  const nbCoupes = p.coupes.size;
  return (
    <div ref={zoneRef} className="relative h-full w-full">
      <canvas ref={canvasRef} role="img" className="absolute inset-0"
        aria-label={`${p.titre ?? fr.carte.titre} : ${total - nbCoupes} compteurs alimentés sur ${total}, ${nbCoupes} coupés.`} />
      {survol && (
        <div className="pointer-events-none absolute z-10 rounded-champ border border-filet bg-surface px-2 py-1 text-sm text-encre shadow-md"
          style={{ left: survol.x + 12, top: survol.y + 12 }}>{survol.texte}</div>
      )}
    </div>
  );
}

function easeOut(t: number) { return 1 - (1 - t) * (1 - t); }
function hexAlpha(hex: string, a: number) {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${Math.max(0, Math.min(1, a))})`;
}
/** Étoile à huit branches : deux carrés superposés, motif du zellige tunisien. */
function khatem(ctx: CanvasRenderingContext2D, x: number, y: number, r: number) {
  ctx.beginPath();
  for (let i = 0; i < 16; i++) {
    const rayon = i % 2 === 0 ? r : r * 0.72, a = (i * Math.PI) / 8 - Math.PI / 2;
    ctx.lineTo(x + rayon * Math.cos(a), y + rayon * Math.sin(a));
  }
  ctx.closePath();
}
function hexagone(ctx: CanvasRenderingContext2D, x: number, y: number, r: number) {
  ctx.beginPath();
  for (let i = 0; i < 6; i++) { const a = Math.PI / 6 + (i * Math.PI) / 3; ctx.lineTo(x + r * Math.cos(a), y + r * Math.sin(a)); }
  ctx.closePath();
}
function dessinerSite(ctx: CanvasRenderingContext2D, x: number, y: number, nature: string, allume: boolean, now: number, compact: boolean) {
  const couleur = allume ? "#ffd66b" : "#ff5a6a";
  const pulse = allume ? 0 : 0.5 + 0.5 * Math.sin(now / 160);
  ctx.beginPath(); ctx.arc(x, y, 9.5, 0, Math.PI * 2);
  ctx.fillStyle = allume ? "rgba(255,214,107,0.18)" : `rgba(255,90,106,${0.2 + 0.25 * pulse})`; ctx.fill();
  ctx.lineWidth = 1.8; ctx.strokeStyle = couleur; ctx.stroke();
  ctx.fillStyle = couleur;
  if (nature === "hopital") { ctx.fillRect(x - 1.6, y - 5, 3.2, 10); ctx.fillRect(x - 5, y - 1.6, 10, 3.2); }
  else { ctx.beginPath(); ctx.moveTo(x, y - 5.5); ctx.quadraticCurveTo(x + 5, y + 0.5, x, y + 5); ctx.quadraticCurveTo(x - 5, y + 0.5, x, y - 5.5); ctx.fill(); }
  if (!compact) {
    ctx.font = "700 15px Carlito, sans-serif"; ctx.textAlign = "left";
    const nom = nature === "hopital" ? fr.carte.hopital : fr.carte.pompage;
    ctx.lineWidth = 4; ctx.strokeStyle = "#3b2b66"; ctx.lineJoin = "round"; ctx.strokeText(nom, x + 14, y + 4);
    ctx.fillStyle = "#ffffff"; ctx.fillText(nom, x + 14, y + 4);
  }
}
