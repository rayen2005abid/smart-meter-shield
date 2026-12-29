import { Panel } from "./ui/Panel";
import { fr, formaterTemps } from "../i18n/fr";
import { COULEUR_ETAT, ORDRE_ETATS } from "../lib/couleurs";
import type { EtatSysteme, EvenementAffiche } from "../lib/api";

export function ReponsePanel({ systeme, evenements }: { systeme: EtatSysteme; evenements: EvenementAffiche[] }) {
  const etat = systeme.reponse.etat;
  const couleur = COULEUR_ETAT[etat];
  const niveau = systeme.reponse.niveau;
  const dernier = [...evenements].reverse().find((e) => e.raison === "changement_etat");
  const motif = dernier ? String((dernier.details as Record<string, unknown>).motif ?? "") : "";
  const depuis = systeme.horloge_ms - systeme.reponse.depuis_ms;

  return (
    <Panel titre="Réponse du bouclier" id="titre-reponse" className="border-t-0">
      <p className="titre text-[44px] font-bold leading-none" style={{ color: couleur }} aria-live="polite">
        {fr.etats[etat]}
      </p>
      {niveau > 0 && (
        <p className="mt-1 text-sm text-doux">depuis {formaterTemps(Math.max(0, depuis))} de temps simulé</p>
      )}
      <div className="mt-3 flex gap-1.5" role="img" aria-label={`Niveau ${niveau + 1} sur 4`}>
        {ORDRE_ETATS.map((e, i) => (
          <div key={e} className="h-1.5 flex-1 rounded-full transition-colors duration-500"
            style={{ background: i <= niveau ? COULEUR_ETAT[e] : "#eadcf2" }} />
        ))}
      </div>
      <p className="mt-3 text-sm text-doux">{fr.etatsExplication[etat]}</p>
      {motif && niveau > 0 && <p className="mt-1 text-sm text-encre">Déclenché par : {motif}.</p>}
      {systeme.sans_protection && (
        <p className="mt-3 rounded-champ border border-confinement/60 bg-confinement/10 px-3 py-2 text-sm text-encre">
          Protection désactivée : démonstration du réseau sans bouclier.
        </p>
      )}
    </Panel>
  );
}
