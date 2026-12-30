import { useState } from "react";
import { Panel, Bouton } from "./ui/Panel";
import { fr } from "../i18n/fr";
import type { EtatSysteme, Plan, Topologie } from "../lib/api";

interface Props {
  systeme: EtatSysteme;
  topologie: Topologie;
  proposer: (compteurs: string[], heures: number) => void;
  approuver: (p: Plan, qui: string, code: string) => void;
}

const champ = "w-full rounded-champ border border-filet bg-surface px-2 py-1 text-sm";

export function PlansPanel({ systeme, topologie, proposer, approuver }: Props) {
  const [zone, setZone] = useState(topologie.zones[0]);
  const [nombre, setNombre] = useState(60);
  const [heures, setHeures] = useState(8);
  const [codes, setCodes] = useState<Record<string, string>>({});
  const cibles = topologie.compteurs.filter((c) => c.zone === zone && !c.critique).slice(0, nombre).map((c) => c.id);

  return (
    <Panel titre={fr.plans.titre} id="titre-plans">
      <p className="mb-2 text-[13px] text-doux">{fr.plans.aide}</p>
      <form className="flex items-end gap-1.5" onSubmit={(e) => { e.preventDefault(); proposer(cibles, heures); }}>
        <label className="flex-1 text-[13px]">{fr.plans.zone}
          <select value={zone} onChange={(e) => setZone(e.target.value)} className={champ}>
            {topologie.zones.map((z) => <option key={z} value={z}>{fr.carte.zones[Number(z.split("-")[1])] ?? z}</option>)}
          </select>
        </label>
        <label className="w-20 text-[13px]">{fr.plans.nombre}
          <input type="number" min={1} max={200} required value={nombre} onChange={(e) => setNombre(Number(e.target.value))} className={champ} />
        </label>
        <label className="w-16 text-[13px]">{fr.plans.heures}
          <input type="number" min={1} max={24} required value={heures} onChange={(e) => setHeures(Number(e.target.value))} className={champ} />
        </label>
        <Bouton type="submit" className="!px-2 !py-1 !text-[13px]">{fr.plans.proposer}</Bouton>
      </form>
      <ul className="mt-3 space-y-2">
        {systeme.plans.map((p) => (
          <li key={p.id} className="rounded-champ border border-filet p-2.5 text-sm">
            <p className="flex justify-between font-medium">
              <span>{p.nb_compteurs} compteurs, {fr.nombre.format(p.duree_ms / 3_600_000)} h</span>
              <span className={p.actif ? "text-normal" : "text-alerte"}>
                {p.actif ? `${fr.plans.actif}, ${p.nb_faits} coupés` : `${fr.plans.attente}, ${p.approbations.length} ${fr.quorum.sur} ${systeme.quorum_requis}`}
              </span>
            </p>
            {!p.actif && systeme.approbateurs.map((a, i) => (
              <div key={a} className="mt-1.5 flex gap-1.5">
                <input type="password" autoComplete="off" aria-label={`Code de l'approbateur ${i + 1} pour le plan`} placeholder={`Code ${i + 1}`}
                  value={codes[a] ?? ""} onChange={(e) => setCodes({ ...codes, [a]: e.target.value })} className={champ} />
                <Bouton onClick={() => approuver(p, a, codes[a] ?? "")} disabled={p.approbations.includes(a)} className="!px-2 !py-0.5 !text-[13px]">{fr.quorum.approuver}</Bouton>
              </div>
            ))}
          </li>
        ))}
      </ul>
    </Panel>
  );
}
