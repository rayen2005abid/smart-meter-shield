import { Bouton } from "./ui/Panel";
import { fr, libellesVerification } from "../i18n/fr";
import type { ResultatScenario, ScenarioInfo } from "../lib/api";

interface Props {
  scenarios: ScenarioInfo[];
  enCours: string | null;
  resultat: ResultatScenario | null;
  lancer: (id: string) => void;
  reinitialiser: () => void;
}

function lignesMesures(r: ResultatScenario): string[] {
  const m = r.mesures as Record<string, number | string | null>;
  const out: string[] = [];
  if (typeof m.delai_premier_gel_ms === "number") out.push(`Premier gel après ${fr.nombre.format(m.delai_premier_gel_ms)} ms`);
  if (typeof m.ordres_passes_avant_gel === "number") out.push(`${m.ordres_passes_avant_gel} ordres passés avant le gel`);
  if (typeof m.ordres_geles === "number") out.push(`${fr.nombre.format(m.ordres_geles)} ordres gelés`);
  if (typeof m.compteurs_coupes === "number") out.push(`${m.compteurs_coupes} compteurs coupés`);
  return out;
}

export function ConsoleScenarios({ scenarios, enCours, resultat, lancer, reinitialiser }: Props) {
  return (
    <section aria-labelledby="titre-console" className="border-t border-filet px-5 py-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="titre-console" className="text-[17px] font-semibold">{fr.console.titre}</h2>
        <Bouton variante="discret" onClick={reinitialiser} titre={fr.console.reinitialiserAide}>{fr.console.reinitialiser}</Bouton>
      </div>
      <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
        {scenarios.map((s) => {
          const actif = enCours === s.id || resultat?.id === s.id;
          return (
            <button key={s.id} type="button" onClick={() => lancer(s.id)} disabled={enCours !== null} title={s.nom}
              className={`rounded-champ border px-3 py-2 text-left transition-colors disabled:opacity-50 ${actif ? "border-bleu bg-bleu/10" : "border-filet bg-surface hover:bg-surface-haut"}`}>
              <span className="block text-sm font-semibold">{s.id}</span>
              <span className="block text-[13px] text-doux">{fr.scenariosCourts[s.id] ?? s.nom}</span>
            </button>
          );
        })}
      </div>
      <div className="mt-3 min-h-[3.5rem]" aria-live="polite">
        {enCours ? (
          <p className="text-sm text-doux respiration">{fr.console.enCours}</p>
        ) : resultat ? (
          <div className="grid gap-x-8 gap-y-1 md:grid-cols-2">
            <div>
              <p className="font-medium" style={{ color: resultat.succes ? "#1f8a5b" : "#d7001a" }}>
                {resultat.succes ? fr.console.reussi : fr.console.echec}
              </p>
              <p className="text-sm text-doux">{resultat.attendu}</p>
              {lignesMesures(resultat).length > 0 && (
                <p className="mt-1 text-sm">{lignesMesures(resultat).join(", ")}.</p>
              )}
            </div>
            <ul className="space-y-0.5 text-sm">
              {Object.entries(resultat.verifications).map(([cle, ok]) => (
                <li key={cle} className="flex gap-2">
                  <span aria-hidden style={{ color: ok ? "#1f8a5b" : "#d7001a" }}>{ok ? "✓" : "✗"}</span>
                  <span className="sr-only">{ok ? "Vérifié : " : "Non vérifié : "}</span>
                  <span className={ok ? "" : "text-confinement"}>{libellesVerification[cle] ?? cle.replace(/_/g, " ")}</span>
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <p className="text-sm text-doux">{fr.console.aucunResultat}</p>
        )}
      </div>
    </section>
  );
}
