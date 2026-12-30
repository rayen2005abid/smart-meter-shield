import { useState } from "react";
import { Panel, Bouton } from "./ui/Panel";
import { fr, formaterMs } from "../i18n/fr";
import { api, type EtatSysteme, type Metriques, type VerificationJournal } from "../lib/api";

export function JournalMetriques({ systeme, metriques }: { systeme: EtatSysteme; metriques: Metriques | null }) {
  const [verif, setVerif] = useState<VerificationJournal | null>(null);
  const [enCours, setEnCours] = useState(false);

  const verifier = async () => {
    setEnCours(true);
    try { setVerif(await api.verifierJournal()); } finally { setEnCours(false); }
  };
  const controler = async (fichier?: File) => {
    if (!fichier) return;
    try { setVerif(await api.verifierRecu(JSON.parse(await fichier.text()))); }
    catch { setVerif({ valide: false, nb_lignes: 0, premiere_ligne_corrompue: null, message: fr.journal.recuIllisible }); }
  };
  const lien = "rounded-champ border border-filet px-3 py-1.5 text-sm font-medium text-doux hover:bg-surface-haut hover:text-encre";
  const lat = metriques?.latence_ms;

  return (
    <Panel titre={fr.journal.titre} id="titre-journal">
      <p className="text-sm text-doux">
        {fr.nombre.format(systeme.journal.nb_lignes)} {fr.journal.entrees}. {fr.journal.empreinte} : <span className="text-encre">{systeme.journal.dernier_hash.slice(0, 12)}</span>
      </p>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <Bouton onClick={verifier} disabled={enCours}>{enCours ? fr.journal.verification : fr.journal.verifier}</Bouton>
        <a href="/api/rapport?format=html" target="_blank" rel="noreferrer" title={fr.journal.rapportAide}
          className={lien}>
          {fr.journal.rapport}
        </a>
        <a href="/api/journal/recu" download="recu-journal.json" title={fr.journal.recuAide} className={lien}>{fr.journal.recu}</a>
        <label className={`${lien} cursor-pointer focus-within:outline focus-within:outline-2`} title={fr.journal.recuAide}>
          {fr.journal.controlerRecu}
          <input type="file" accept="application/json,.json" className="sr-only" onChange={(e) => { controler(e.target.files?.[0]); e.target.value = ""; }} />
        </label>
        <span aria-live="polite" className="text-sm font-medium" style={{ color: verif ? (verif.valide ? "#0b766f" : "#c02f21") : undefined }}>
          {verif ? (verif.valide ? fr.journal.intact : verif.message) : ""}
        </span>
      </div>
      <h3 className="mt-4 text-sm font-semibold">{fr.metriques.titre}</h3>
      {lat ? (
        <dl className="mt-1 grid grid-cols-3 gap-3">
          <div><dt className="text-[13px] text-doux">{fr.metriques.ordres}</dt><dd className="titre text-xl font-semibold">{fr.nombre.format(metriques!.nb_ordres)}</dd></div>
          <div><dt className="text-[13px] text-doux">{fr.metriques.latenceMediane}</dt><dd className="titre text-xl font-semibold">{formaterMs(lat.mediane)}</dd></div>
          <div><dt className="text-[13px] text-doux">{fr.metriques.latenceP95}</dt><dd className="titre text-xl font-semibold">{formaterMs(lat.p95)}</dd></div>
        </dl>
      ) : <p className="mt-1 text-sm text-doux">{fr.metriques.aucune}</p>}
      {lat && <p className="mt-1 text-[13px] text-doux">{fr.metriques.objectif}</p>}
    </Panel>
  );
}
