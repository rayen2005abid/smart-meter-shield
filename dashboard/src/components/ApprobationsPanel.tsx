import { useState } from "react";
import { Panel, Bouton } from "./ui/Panel";
import { fr, libellesRaisonGel } from "../i18n/fr";
import type { Demande, EtatSysteme } from "../lib/api";

interface Props {
  systeme: EtatSysteme;
  approuver: (d: Demande, qui: string, code: string) => void;
  refuser: (d: Demande, qui: string, code: string) => void;
  avancer: (ms: number) => void;
}

const cartesVisibles = (n: number) => (n > 6 ? 1 : Math.min(n, 3));

function nomCible(d: Demande, systeme: EtatSysteme) {
  const site = systeme.sites_critiques.find((s) => s.id === d.compteur_id);
  if (site) return `${site.nature === "hopital" ? fr.carte.hopital : fr.carte.pompage} (${d.compteur_id})`;
  return d.compteur_id;
}

export function ApprobationsPanel({ systeme, approuver, refuser, avancer }: Props) {
  const ouvertes = systeme.approbations_ouvertes;
  const tri = [...ouvertes].sort((a, b) =>
    Number(b.raison_gel === "site_critique_quorum") - Number(a.raison_gel === "site_critique_quorum"));
  const maxCartes = cartesVisibles(ouvertes.length);
  const visibles = tri.slice(0, maxCartes);
  const requis = systeme.quorum_requis;
  const [codes, setCodes] = useState<Record<string, string>>({});

  return (
    <Panel titre={fr.quorum.titre} id="titre-quorum"
      droite={ouvertes.length > 0 ? <span className="text-sm text-doux">{fr.nombre.format(ouvertes.length)} en attente</span> : undefined}>
      {ouvertes.length === 0 ? (
        <p className="text-sm text-doux">{fr.quorum.vide}</p>
      ) : (
        <>
          <fieldset className="mb-3 rounded-champ bg-bleu-doux p-2.5">
            <legend className="sr-only">Codes personnels des approbateurs</legend>
            <p className="mb-1.5 text-[13px] text-doux">Chaque approbateur signe avec son code (affiché au démarrage du serveur).</p>
            <div className="flex gap-1.5">
              {systeme.approbateurs.map((a, i) => (
                <input key={a} type="password" autoComplete="off" aria-label={`Code de l'approbateur ${i + 1}`} placeholder={`Code ${i + 1}`}
                  value={codes[a] ?? ""} onChange={(e) => setCodes({ ...codes, [a]: e.target.value })}
                  className="w-0 flex-1 rounded-champ border border-filet bg-surface px-2 py-1 text-sm" />
              ))}
            </div>
          </fieldset>
          <ul className="space-y-3">
            {visibles.map((d) => {
              const retractation = d.statut === "approuvee_retractation";
              return (
                <li key={d.id} className="rounded-champ border border-filet bg-surface p-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="font-medium">{nomCible(d, systeme)}</p>
                      <p className="text-sm text-doux">{libellesRaisonGel[d.raison_gel] ?? d.raison_gel}</p>
                    </div>
                    <div className="flex shrink-0 items-center gap-1 whitespace-nowrap" aria-label={`${d.approbations.length} ${fr.quorum.sur} ${requis} approbations`}>
                      {Array.from({ length: requis }).map((_, i) => (
                        <span key={i} className="h-2.5 w-2.5 rounded-full border border-normal"
                          style={{ background: i < d.approbations.length ? "#1f8a5b" : "transparent" }} />
                      ))}
                      <span className="ml-1 text-sm tabular-nums">{d.approbations.length} {fr.quorum.sur} {requis}</span>
                    </div>
                  </div>
                  {retractation && <p className="mt-2 text-sm text-alerte respiration">{fr.quorum.retractation}</p>}
                  <ul className="mt-2 space-y-1">
                    {systeme.approbateurs.map((a) => {
                      const ok = d.approbations.includes(a);
                      const non = d.refus.includes(a);
                      return (
                        <li key={a} className="flex items-center justify-between gap-2 text-sm">
                          <span className={`whitespace-nowrap ${ok ? "text-normal" : non ? "text-confinement" : "text-doux"}`}>
                            {a.replace("approbateur-", "Approbateur ")}
                            {ok ? <><span aria-hidden> ✓</span><span className="sr-only"> approuvé</span></> : non ? <><span aria-hidden> ✗</span><span className="sr-only"> refusé</span></> : null}
                          </span>
                          <span className="flex gap-1.5">
                            <Bouton onClick={() => approuver(d, a, codes[a] ?? "")} disabled={ok} className="!px-2 !py-0.5 !text-[13px]">{fr.quorum.approuver}</Bouton>
                            <Bouton onClick={() => refuser(d, a, codes[a] ?? "")} disabled={non} variante="discret" className="!px-2 !py-0.5 !text-[13px]">{fr.quorum.refuser}</Bouton>
                          </span>
                        </li>
                      );
                    })}
                  </ul>
                </li>
              );
            })}
          </ul>
          {ouvertes.length > maxCartes && (
            <p className="mt-2 text-sm text-doux">et {fr.nombre.format(ouvertes.length - maxCartes)} autres ordres gelés, du même motif</p>
          )}
          <div className="mt-3 flex items-center gap-2">
            <span className="text-sm text-doux">{fr.quorum.avancer}</span>
            <Bouton onClick={() => avancer(2000)} className="!px-2 !py-0.5 !text-[13px]">{fr.quorum.plus2s}</Bouton>
            <Bouton onClick={() => avancer(60000)} className="!px-2 !py-0.5 !text-[13px]">{fr.quorum.plus1min}</Bouton>
          </div>
        </>
      )}
    </Panel>
  );
}
