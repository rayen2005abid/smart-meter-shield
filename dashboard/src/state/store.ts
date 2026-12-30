import type { Demande, Plan } from "../lib/api";
import { useCallback, useEffect, useReducer, useRef } from "react";
import {
  api,
  ErreurApi,
  type EtatSysteme,
  type EvenementAffiche,
  type Metriques,
  type ResultatScenario,
  type ScenarioInfo,
  type Topologie,
} from "../lib/api";
import { ouvrirFlux, type MessageFlux } from "../lib/flux";

export type TypeEffet = "gel" | "rejet" | "quarantaine";
export interface Effet { id: string; kind: TypeEffet; delai: number; cle: number }

export interface Etat {
  connecte: boolean;
  erreur: string | null;
  topologie: Topologie | null;
  scenarios: ScenarioInfo[];
  systeme: EtatSysteme | null;
  evenements: EvenementAffiche[];
  coupes: Set<string>;
  delaisCoupure: Map<string, number>;
  effets: Effet[];
  scenarioEnCours: string | null;
  resultat: ResultatScenario | null;
  metriques: Metriques | null;
}

const ETAT_INITIAL: Etat = {
  connecte: false, erreur: null, topologie: null, scenarios: [], systeme: null,
  evenements: [], coupes: new Set(), delaisCoupure: new Map(), effets: [],
  scenarioEnCours: null, resultat: null, metriques: null,
};

type Action =
  | { t: "statut"; connecte: boolean }
  | { t: "erreur"; message: string | null }
  | { t: "topologie"; topologie: Topologie }
  | { t: "scenarios"; scenarios: ScenarioInfo[] }
  | { t: "systeme"; systeme: EtatSysteme }
  | { t: "reprise"; evenements: EvenementAffiche[]; systeme: EtatSysteme }
  | { t: "evenement"; evt: EvenementAffiche; effet: Effet | null; delaiCoupure: number }
  | { t: "reinit" }
  | { t: "coupes"; coupes: string[] }
  | { t: "enCours"; id: string | null }
  | { t: "resultat"; resultat: ResultatScenario | null }
  | { t: "metriques"; metriques: Metriques };

const MAX_EVENEMENTS = 400;

function reducteur(e: Etat, a: Action): Etat {
  switch (a.t) {
    case "statut": return { ...e, connecte: a.connecte, erreur: a.connecte ? null : e.erreur };
    case "erreur": return { ...e, erreur: a.message };
    case "topologie": return { ...e, topologie: a.topologie };
    case "scenarios": return { ...e, scenarios: a.scenarios };
    case "systeme": return { ...e, systeme: a.systeme };
    case "reprise": return { ...e, evenements: a.evenements.slice(-MAX_EVENEMENTS), systeme: a.systeme };
    case "evenement": {
      const dej = e.evenements.length && e.evenements[e.evenements.length - 1].id === a.evt.id;
      if (dej) return e;
      const evenements = [...e.evenements, a.evt].slice(-MAX_EVENEMENTS);
      const delais = a.delaiCoupure >= 0 && a.evt.decision === "accepte"
        ? new Map(e.delaisCoupure).set(a.evt.cible, a.delaiCoupure) : e.delaisCoupure;
      return { ...e, evenements, delaisCoupure: delais, effets: a.effet ? [...e.effets, a.effet] : e.effets };
    }
    case "reinit":
      return { ...e, evenements: [], coupes: new Set(), delaisCoupure: new Map(), effets: [], resultat: null };
    case "coupes": return { ...e, coupes: new Set(a.coupes) };
    case "enCours": return { ...e, scenarioEnCours: a.id };
    case "resultat": return { ...e, resultat: a.resultat };
    case "metriques": return { ...e, metriques: a.metriques };
  }
}

const FACTEUR_RALENTI = 0.3; // 10 s simulées sont rejouées en 3 s à l'écran
const DELAI_MAX = 6000;

export function useSysteme() {
  const [etat, dispatch] = useReducer(reducteur, ETAT_INITIAL);
  const rafraichissement = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const rafale = useRef({ refSim: 0, refReel: 0, dernierReel: 0 });
  const cle = useRef(0);

  const rafraichir = useCallback(() => {
    clearTimeout(rafraichissement.current);
    rafraichissement.current = setTimeout(async () => {
      try {
        const [reseau, metriques] = await Promise.all([api.reseau(), api.metriques()]);
        dispatch({ t: "coupes", coupes: reseau.compteurs_coupes });
        dispatch({ t: "metriques", metriques });
      } catch { /* la prochaine mise à jour réessaiera */ }
    }, 120);
  }, []);

  const traiter = useCallback((m: MessageFlux) => {
    switch (m.type) {
      case "reprise":
        dispatch({ t: "reprise", evenements: m.donnees.evenements, systeme: m.donnees.etat });
        rafraichir();
        break;
      case "etat": dispatch({ t: "systeme", systeme: m.donnees }); rafraichir(); break;
      case "reinitialisation": rafale.current = { refSim: 0, refReel: 0, dernierReel: 0 }; dispatch({ t: "reinit" }); break;
      case "evenement": {
        const evt = m.donnees;
        const maintenant = Date.now();
        const r = rafale.current;
        if (maintenant - r.dernierReel > 1500) { r.refSim = evt.horodatage_ms; r.refReel = maintenant; }
        r.dernierReel = maintenant;
        const delai = Math.min(DELAI_MAX, Math.max(0, (evt.horodatage_ms - r.refSim) * FACTEUR_RALENTI));
        const estCompteur = evt.cible.startsWith("cpt-");
        let effet: Effet | null = null;
        if (estCompteur && evt.decision === "gele") effet = { id: evt.cible, kind: "gel", delai, cle: ++cle.current };
        else if (estCompteur && evt.decision === "rejete") effet = { id: evt.cible, kind: "rejet", delai, cle: ++cle.current };
        else if (evt.decision === "quarantaine") effet = { id: evt.cible, kind: "quarantaine", delai, cle: ++cle.current };
        dispatch({ t: "evenement", evt, effet, delaiCoupure: estCompteur ? delai : -1 });
        break;
      }
      default: break;
    }
  }, [rafraichir]);

  useEffect(() => {
    let vivant = true;
    (async () => {
      try {
        const [topologie, scenarios, systeme] = await Promise.all([api.topologie(), api.scenarios(), api.etat()]);
        if (!vivant) return;
        dispatch({ t: "topologie", topologie });
        dispatch({ t: "scenarios", scenarios });
        dispatch({ t: "systeme", systeme });
      } catch (e) {
        if (vivant) dispatch({ t: "erreur", message: e instanceof ErreurApi ? e.message : "Erreur inattendue." });
      }
    })();
    const fermer = ouvrirFlux(traiter, (connecte) => dispatch({ t: "statut", connecte }));
    return () => { vivant = false; fermer(); };
  }, [traiter]);

  const actions = {
    async lancer(id: string, reinitialiserAvant = true) {
      dispatch({ t: "enCours", id });
      dispatch({ t: "resultat", resultat: null });
      try {
        const res = await api.lancer(id, reinitialiserAvant);
        dispatch({ t: "resultat", resultat: res });
        dispatch({ t: "erreur", message: null });
      } catch (e) {
        dispatch({ t: "erreur", message: e instanceof Error ? e.message : "Erreur inattendue." });
      } finally {
        dispatch({ t: "enCours", id: null });
      }
    },
    async reinitialiser() {
      try { await api.reinitialiser(); dispatch({ t: "erreur", message: null }); }
      catch (e) { dispatch({ t: "erreur", message: e instanceof Error ? e.message : "Erreur inattendue." }); }
    },
    async approuver(d: Demande, qui: string, code: string) {
      try { await api.approuver(d, qui, code); } catch (e) { dispatch({ t: "erreur", message: (e as Error).message }); }
    },
    async refuser(d: Demande, qui: string, code: string) {
      try { await api.refuser(d, qui, code); } catch (e) { dispatch({ t: "erreur", message: (e as Error).message }); }
    },
    async proposerPlan(compteurs: string[], heures: number) {
      try { await api.proposerPlan(compteurs, Math.round(heures * 3_600_000)); } catch (e) { dispatch({ t: "erreur", message: (e as Error).message }); }
    },
    async approuverPlan(p: Plan, qui: string, code: string) {
      try { await api.approuverPlan(p, qui, code); dispatch({ t: "erreur", message: null }); } catch (e) { dispatch({ t: "erreur", message: (e as Error).message }); }
    },
    async avancer(ms: number) {
      try { await api.avancer(ms); } catch (e) { dispatch({ t: "erreur", message: (e as Error).message }); }
    },
    effacerErreur() { dispatch({ t: "erreur", message: null }); },
  };

  return { etat, actions };
}
