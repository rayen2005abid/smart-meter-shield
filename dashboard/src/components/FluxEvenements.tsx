import { useMemo, useState } from "react";
import { Panel } from "./ui/Panel";
import { fr, formaterTemps } from "../i18n/fr";
import { COULEUR_DECISION } from "../lib/couleurs";
import type { EvenementAffiche } from "../lib/api";

type Filtre = "tous" | "bloques" | "acceptes" | "alertes";
const FILTRES: { id: Filtre; label: string }[] = [
  { id: "tous", label: fr.flux.tous }, { id: "bloques", label: fr.flux.bloques },
  { id: "acceptes", label: fr.flux.acceptes }, { id: "alertes", label: fr.flux.alertes },
];

function garde(e: EvenementAffiche, f: Filtre) {
  if (f === "tous") return true;
  if (f === "acceptes") return e.decision === "accepte" && e.raison !== "changement_etat";
  if (f === "bloques") return e.decision === "rejete" || e.decision === "gele";
  return e.type === "alerte" || e.decision === "quarantaine";
}

export function FluxEvenements({ evenements }: { evenements: EvenementAffiche[] }) {
  const [filtre, setFiltre] = useState<Filtre>("tous");
  const lignes = useMemo(() => {
    const out: EvenementAffiche[] = [];
    for (let i = evenements.length - 1; i >= 0 && out.length < 120; i--) if (garde(evenements[i], filtre)) out.push(evenements[i]);
    return out;
  }, [evenements, filtre]);

  return (
    <Panel titre={fr.flux.titre} id="titre-flux" className="flex min-h-[260px] flex-1 flex-col"
      droite={<span className="text-sm text-doux">{fr.nombre.format(evenements.length)} récents</span>}>
      <div className="mb-2 flex gap-1.5" role="group" aria-label="Filtrer les décisions">
        {FILTRES.map((f) => (
          <button key={f.id} type="button" onClick={() => setFiltre(f.id)} aria-pressed={filtre === f.id}
            className={`rounded-full border px-2.5 py-0.5 text-[13px] transition-colors ${filtre === f.id ? "border-bleu bg-bleu/15 text-encre" : "border-filet text-doux hover:text-encre"}`}>
            {f.label}
          </button>
        ))}
      </div>
      {lignes.length === 0 ? (
        <p className="text-sm text-doux">{fr.flux.vide}</p>
      ) : (
        <ol className="min-h-0 flex-1 space-y-px overflow-y-auto pr-1" aria-live="off">
          {lignes.map((e) => (
            <li key={e.id} className="grid grid-cols-[4.2rem_5.2rem_1fr] items-baseline gap-2 border-b border-filet/40 py-1 text-[13px]">
              <span className="tabular-nums text-doux">{formaterTemps(e.horodatage_ms)}</span>
              <span className="font-medium" style={{ color: COULEUR_DECISION[e.decision] }}>
                {e.raison === "changement_etat" ? "Réponse" : fr.decisions[e.decision]}
              </span>
              <span>
                {e.raison === "changement_etat"
                  ? `${(e.details as Record<string, string>).de} vers ${(e.details as Record<string, string>).vers}`
                  : e.libelle}
                <span className="text-doux">{`  ${e.cible}`}</span>
              </span>
            </li>
          ))}
        </ol>
      )}
    </Panel>
  );
}
