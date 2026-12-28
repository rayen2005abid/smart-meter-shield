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

export interface EtatSysteme {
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

export const api = {
  etat: () => appel<EtatSysteme>("/api/etat"),
  topologie: () => appel<Topologie>("/api/topologie"),
  reseau: () => appel<{ compteurs_coupes: string[] }>("/api/reseau"),
  scenarios: () => appel<ScenarioInfo[]>("/api/scenarios"),
  metriques: () => appel<Metriques>("/api/metriques"),
  evenements: (limite = 2000) =>
    appel<{ evenements: EvenementAffiche[]; total: number }>(`/api/evenements?limite=${limite}`),
  verifierJournal: () => appel<VerificationJournal>("/api/journal/verifier"),
  lancer: (id: string, reinitialiserAvant = true, seed = 0) =>
    post<ResultatScenario>(`/api/scenarios/${id}/lancer`, { seed, reinitialiser_avant: reinitialiserAvant }),
  reinitialiser: () => post<EtatSysteme>("/api/reinitialiser"),
  approuver: (id: string, approbateur: string) =>
    post(`/api/approbations/${id}/approuver`, { approbateur }),
  refuser: (id: string, approbateur: string) =>
    post(`/api/approbations/${id}/refuser`, { approbateur }),
  avancer: (ms: number) => post("/api/temps/avancer", { ms }),
  sansProtection: (actif: boolean) => post<EtatSysteme>("/api/mode-demo/sans-protection", { actif }),
};
