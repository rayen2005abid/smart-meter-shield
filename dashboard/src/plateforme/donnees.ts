import { ErreurApi } from "../lib/api";

export interface CompteurDonnees { id: string; zone: string; concentrateur: string; critique: string | null }
export interface Monde {
  date: string; profil: string; pas_min: number; pertes_pct: number;
  compteurs: CompteurDonnees[]; charge_w: number[][];
  zones: { id: string; nb: number; forme_reelle: number[] | null; transformateur_w: (number | null)[]; somme_w: number[] }[];
}
export type TypeAttaque = "faux" | "rejeu" | "compte_vole" | "oscillation" | "mesures";
export interface Attaque { type: TypeAttaque; cible: string; nb: number; duree_s: number; part_pct: number; heure: number; mode: "observer" | "proteger" }
export interface Bilan { ordres_passes: number; bascules: number; touches: number; coupes: string[]; kw_perdus: number; kw_bascules: number; critiques_coupes: string[] }
export interface Enseignement { ton: "bon" | "limite" | "faible" | "observe"; texte: string }
/** Un ordre suivi pas à pas. etape : contrôle qui l'a arrêté (0 à 4), 5 si tout est passé. */
export interface Trace { compteur: string; coupe: boolean; operateur: string; numero: string; signature: string; t: number; etape: number; decision: string; passe: boolean; libelle: string; valeurs: string[] }
export interface EssaiOrdres {
  genre: "ordres"; attaque: Attaque; nb_ordres: number; nb_vises: number; sans: Bilan; avec: Bilan; nb_refuses: number;
  evenements: { t: number; c: string; coupe: boolean; sans: boolean; avec: boolean; decision: "accepte" | "gele" | "rejete"; niveau: number; etape: number }[];
  arret: { t: number; niveau: number; decision: string; raison: string; libelle: string; details: Record<string, unknown> } | null;
  exemples: { normal: Trace; passe: Trace | null; arrete: Trace | null };
  etats: { t: number; libelle: string }[]; journal: { lignes: number; empreinte: string; intact: boolean };
  suite: { etat: string; rapport: string; retour_min: number;
    accord: { compteur: string; critique: string | null; geles: number; expiration_s: number; issues: Record<"refuser" | "accorder" | "attendre", { statut: string; change: boolean }> } | null };
  reponse: string; enseignement: Enseignement;
}
export interface EssaiMesures {
  genre: "mesures"; attaque: Attaque; nb_vises: number; menteurs: string[]; detecte: boolean; par_bilan: boolean; designes: string[];
  nb_vrais: number; nb_faux: number; ecart_pct: number; seuil_pct: number; kwh_caches: number; zone: string;
  fourni_w: (number | null)[]; attendu_w: number[]; reponse: string; enseignement: Enseignement;
}
export type Essai = EssaiOrdres | EssaiMesures;

async function appeler<T>(chemin: string, corps?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(chemin, corps === undefined ? undefined : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corps) });
  } catch { throw new ErreurApi("reseau", "Le serveur ne répond pas. Vérifiez qu'il est lancé, puis réessayez.", 0); }
  if (!r.ok) { const c = await r.json().catch(() => null); throw new ErreurApi(c?.erreur?.code ?? "erreur", c?.erreur?.message ?? "L'essai n'a pas pu se faire.", r.status); }
  return r.json() as Promise<T>;
}
export const chargerMonde = () => appeler<Monde>("/api/plateforme/donnees");
export const essayer = (a: Attaque) => appeler<Essai>("/api/laboratoire/essais", a);
/** Puissance (W) d'un compteur à l'instant p (en pas de 15 min, avec fraction). */
export const puissance = (m: Monde, i: number, p: number) => { const c = m.charge_w[i], a = Math.floor(p) % c.length; return c[a] + (c[(a + 1) % c.length] - c[a]) * (p % 1); };
