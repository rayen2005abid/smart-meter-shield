import type { Evenement } from "../types/evenement";

export type EvenementAffiche = Evenement & { libelle: string };

export interface Demande {
  id: string;
  compteur_id: string;
  commande: string;
  zone: string;
  raison_gel: string;
  approbations: string[];
  refus: string[];
  statut: string;
  creee_ms: number;
  expire_ms: number;
}

export interface Plan {
  id: string; operateur: string; nb_compteurs: number; duree_ms: number; expire_ms: number;
  actif: boolean; approbations: string[]; nb_faits: number; empreinte: string;
}

export interface EtatSysteme {
  plans: Plan[];
  terrain: { relie: boolean; url: string } | null;
  horloge_ms: number;
  reponse: { etat: string; libelle: string; niveau: number; depuis_ms: number };
  confinement: boolean;
  mode_degrade: boolean;
  sans_protection: boolean;
  mode_demo_autorise: boolean;
  concentrateurs_isoles: string[];
  compteurs_total: number;
  compteurs_coupes: number;
  coupes_par_zone: Record<string, number>;
  sites_critiques: { id: string; nature: string; zone: string; alimente: boolean }[];
  approbations_ouvertes: Demande[];
  approbateurs: string[];
  quorum_requis: number;
  nb_evenements: number;
  journal: { nb_lignes: number; dernier_hash: string };
}

export interface CompteurTopo {
  id: string;
  zone: string;
  concentrateur: string;
  transformateur: string;
  critique: string | null;
}
export interface Topologie {
  zones: string[];
  concentrateurs: string[];
  transformateurs: string[];
  compteurs: CompteurTopo[];
}

export interface ScenarioInfo { id: string; nom: string; attendu: string }
export interface ResultatScenario {
  id: string;
  nom: string;
  attendu: string;
  succes: boolean;
  verifications: Record<string, boolean>;
  mesures: Record<string, unknown>;
  nb_evenements: number;
}
export interface Metriques {
  nb_ordres: number;
  latence_ms: { mediane: number; p95: number; max: number } | null;
}
export interface VerificationJournal {
  valide: boolean;
  nb_lignes: number;
  premiere_ligne_corrompue: number | null;
  message: string;
}

export class ErreurApi extends Error {
  constructor(public code: string, message: string, public statut: number) {
    super(message);
  }
}

async function appel<T>(chemin: string, options?: RequestInit): Promise<T> {
  let reponse: Response;
  try {
    reponse = await fetch(chemin, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch {
    throw new ErreurApi("reseau", "Impossible de joindre l'API.", 0);
  }
  if (!reponse.ok) {
    let code = "erreur", message = "Une erreur est survenue.";
    try {
      const corps = await reponse.json();
      code = corps.erreur?.code ?? code;
      message = corps.erreur?.message ?? message;
    } catch { /* corps vide */ }
    throw new ErreurApi(code, message, reponse.status);
  }
  return reponse.json() as Promise<T>;
}

const post = <T>(chemin: string, corps?: unknown) =>
  appel<T>(chemin, { method: "POST", body: corps === undefined ? undefined : JSON.stringify(corps) });

/** Signature HMAC-SHA256 faite dans le navigateur : le code ne circule jamais. */
async function signerTexte(code: string, texte: string) {
  const enc = new TextEncoder();
  const cle = await crypto.subtle.importKey("raw", enc.encode(code.trim()), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = await crypto.subtle.sign("HMAC", cle, enc.encode(texte));
  return Array.from(new Uint8Array(sig), (o) => o.toString(16).padStart(2, "0")).join("");
}
const signer = (code: string, d: Demande, action: string) =>
  signerTexte(code, `${d.id}|${action}|${d.compteur_id}|${d.commande}`);

export interface Inspection {
  cas: string; ordre: Record<string, string | number>; octets_signes: string; decision: string; raison: string;
  libelle: string; niveau: number; details: Record<string, unknown>; ordres_envoyes: number; compteurs_coupes: number;
}
export interface Surveillance { injection: string | null; historique: Record<string, number | null>[] }
export interface Resultats {
  forges_bloques_pct: number; latence_ms: { mediane: number; p95: number }; gel_rafale_ms_max: number;
  detection_pct: Record<string, number>; fausses_alertes_pct: number; protocole: string;
  lente: { sans_shield: number; avant: number; apres: number };
  repartie: { sans_shield: number; avant: number; apres: number };
}

export const api = {
  etat: () => appel<EtatSysteme>("/api/etat"),
  topologie: () => appel<Topologie>("/api/topologie"),
  reseau: () => appel<{ compteurs_coupes: string[] }>("/api/reseau"),
  scenarios: () => appel<ScenarioInfo[]>("/api/scenarios"),
  metriques: () => appel<Metriques>("/api/metriques"),
  evenements: (limite = 2000) =>
    appel<{ evenements: EvenementAffiche[]; total: number }>(`/api/evenements?limite=${limite}`),
  verifierJournal: () => appel<VerificationJournal>("/api/journal/verifier"),
  verifierRecu: (recu: unknown) => post<VerificationJournal>("/api/journal/verifier-recu", recu),
  lancer: (id: string, reinitialiserAvant = true, seed = 0) =>
    post<ResultatScenario>(`/api/scenarios/${id}/lancer`, { seed, reinitialiser_avant: reinitialiserAvant }),
  reinitialiser: () => post<EtatSysteme>("/api/reinitialiser"),
  approuver: async (d: Demande, approbateur: string, code: string) =>
    post(`/api/approbations/${d.id}/approuver`, { approbateur, signature: await signer(code, d, "approuver") }),
  refuser: async (d: Demande, approbateur: string, code: string) =>
    post(`/api/approbations/${d.id}/refuser`, { approbateur, signature: await signer(code, d, "refuser") }),
  proposerPlan: (compteurs: string[], duree_ms: number) => post<Plan>("/api/plans", { compteurs, duree_ms }),
  approuverPlan: async (p: Plan, approbateur: string, code: string) =>
    post<Plan>(`/api/plans/${p.id}/approuver`, { approbateur, signature: await signerTexte(code, `${p.id}|plan|${p.empreinte}`) }),
  inspecter: (cas: string) => appel<Inspection>(`/api/inspecteur/${cas}`),
  surveillance: () => appel<Surveillance>("/api/surveillance"),
  injecter: (type: string) => post<Surveillance>(`/api/surveillance/injecter/${type}`),
  resultats: () => appel<Resultats | null>("/api/resultats"),
  avancer: (ms: number) => post("/api/temps/avancer", { ms }),
  sansProtection: (actif: boolean) => post<EtatSysteme>("/api/mode-demo/sans-protection", { actif }),
};
