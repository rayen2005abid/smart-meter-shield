import type { Topologie } from "../lib/api";
import { CONTOUR_TUNISIE, VILLES_PILOTES } from "./tunisie";

export const LARGEUR_CELLULE = 270;
export const HAUTEUR_CELLULE = 290;

export interface PointMeter { id: string; x: number; y: number; critique: string | null; zone: string }
export interface PointConc { id: string; x: number; y: number; zone: string; tx: number; ty: number }
export interface PointZone { id: string; cx: number; cy: number; rayon: number; indice: number }

export interface Silhouette {
  contours: { x: number; y: number }[][];
  villes: { x: number; y: number; nom: string; zone: number }[];
}

export interface Disposition {
  silhouette: Silhouette | null;
  largeur: number;
  hauteur: number;
  compteurs: PointMeter[];
  concentrateurs: PointConc[];
  zones: PointZone[];
  parId: Map<string, PointMeter>;
  concParId: Map<string, PointConc>;
}

const ANGLE_OR = 2.39996323; // angle d'or : disposition en tournesol, sans chevauchement
const ECART = 5.4;

/** Disposition déterministe : quartiers en grille, concentrateurs autour du transformateur,
 *  compteurs en tournesol autour de leur concentrateur. */
export function calculerDisposition(topo: Topologie): Disposition {
  const nbZones = topo.zones.length;
  const celluleL = LARGEUR_CELLULE;
  const celluleH = HAUTEUR_CELLULE;
  const hauteur = celluleH * 2 + 20;

  // Quatre zones pilotes : la carte de la Tunisie au centre, une zone de chaque côté du pays,
  // reliée à sa ville. Côté ouest : Béja et Sfax. Côté est : La Marsa et Sousse.
  const geographique = nbZones === 4;
  const largeurPays = 266, margePays = 20;
  const xPays = celluleL + margePays;
  const largeur = geographique ? celluleL * 2 + largeurPays + margePays * 2 : celluleL * 2;
  const emplacement = geographique
    ? [{ col: 1, lig: 0 }, { col: 1, lig: 1 }, { col: 0, lig: 1 }, { col: 0, lig: 0 }]
    : topo.zones.map((_, i) => ({ col: i % 2, lig: Math.floor(i / 2) }));

  const zones: PointZone[] = topo.zones.map((z, i) => ({
    id: z,
    cx: (emplacement[i].col === 0 ? 0 : celluleL + largeurPays + margePays * 2) + celluleL / 2,
    cy: celluleH * emplacement[i].lig + celluleH / 2 + 24,
    rayon: Math.min(celluleL, celluleH) * 0.44,
    indice: i,
  }));
  const zoneParId = new Map(zones.map((z) => [z.id, z]));

  const concentrateurs: PointConc[] = [];
  const concParId = new Map<string, PointConc>();
  const parZone = new Map<string, string[]>();
  for (const c of topo.concentrateurs) {
    const z = `zone-${c.split("-")[1]}`;
    parZone.set(z, [...(parZone.get(z) ?? []), c]);
  }
  for (const [zoneId, liste] of parZone) {
    const z = zoneParId.get(zoneId);
    if (!z) continue;
    liste.sort().forEach((id, j) => {
      const angle = -Math.PI / 2 + (j * 2 * Math.PI) / liste.length;
      const R = z.rayon * 0.5;
      const p: PointConc = { id, zone: zoneId, x: z.cx + R * Math.cos(angle), y: z.cy + R * Math.sin(angle), tx: z.cx, ty: z.cy };
      concentrateurs.push(p);
      concParId.set(id, p);
    });
  }

  const compteurs: PointMeter[] = [];
  const parId = new Map<string, PointMeter>();
  const rang = new Map<string, number>();
  for (const c of topo.compteurs) {
    const conc = concParId.get(c.concentrateur);
    if (!conc) continue;
    const i = rang.get(c.concentrateur) ?? 0;
    rang.set(c.concentrateur, i + 1);
    const r = ECART * Math.sqrt(i + 0.6);
    const a = i * ANGLE_OR;
    const p: PointMeter = { id: c.id, zone: c.zone, critique: c.critique, x: conc.x + r * Math.cos(a), y: conc.y + r * Math.sin(a) };
    compteurs.push(p);
    parId.set(c.id, p);
  }
  let silhouette: Silhouette | null = null;
  if (geographique) {
    const lats = CONTOUR_TUNISIE.flat().map((p) => p[1]), lons = CONTOUR_TUNISIE.flat().map((p) => p[0]);
    const latMin = Math.min(...lats), latMax = Math.max(...lats), lonMin = Math.min(...lons);
    const k = (hauteur - 40) / (latMax - latMin), kx = k * Math.cos((34 * Math.PI) / 180);
    const proj = (lon: number, lat: number) => ({ x: xPays + (lon - lonMin) * kx, y: 20 + (latMax - lat) * k });
    silhouette = {
      contours: CONTOUR_TUNISIE.map((r) => r.map(([lon, lat]) => proj(lon, lat))),
      villes: VILLES_PILOTES.map((v, i) => ({ ...proj(v.lon, v.lat), nom: v.nom, zone: i })),
    };
  }
  return { silhouette, largeur, hauteur, compteurs, concentrateurs, zones, parId, concParId };
}
