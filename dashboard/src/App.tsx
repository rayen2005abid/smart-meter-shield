import { useEffect, useState } from "react";
import { CarteQuartier } from "./components/CarteQuartier";
import { ReponsePanel } from "./components/ReponsePanel";
import { ApprobationsPanel } from "./components/ApprobationsPanel";
import { PlansPanel } from "./components/PlansPanel";
import { FluxEvenements } from "./components/FluxEvenements";
import { ConsoleScenarios } from "./components/ConsoleScenarios";
import { JournalMetriques } from "./components/JournalMetriques";
import { Comparaison } from "./components/Comparaison";
import { Bouton } from "./components/ui/Panel";
import { VueArchitecture, VueAttaque, VueGains } from "./components/Vues";
import { useSysteme } from "./state/store";
import { COULEUR_ETAT_NUIT } from "./lib/couleurs";

import { fr, formaterTemps } from "./i18n/fr";

export default function App() {
  const { etat, actions } = useSysteme();
  const [presentation, setPresentation] = useState(false);
  const [comparaison, setComparaison] = useState(false);
  const [vue, setVue] = useState(() => window.location.hash.slice(1) || "reseau");
  const { systeme, topologie } = etat;

  useEffect(() => {
    const touche = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() === "p" && !(e.target instanceof HTMLInputElement) && !comparaison) setPresentation((v) => !v);
    };
    window.addEventListener("keydown", touche);
    return () => window.removeEventListener("keydown", touche);
  }, [comparaison]);

  const couleur = systeme ? COULEUR_ETAT_NUIT[systeme.reponse.etat] : "#35d6c8";

  return (
    <div className="flex min-h-full flex-col lg:h-full">
      <header className="sur-marine bg-marine px-5 py-3 text-white">
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
          <div className="flex items-center gap-3.5">
            <svg height="34" viewBox="0 0 24 28" aria-hidden><path d="M12 1 22 5v8c0 7-4.5 11.5-10 14C6.5 24.5 2 20 2 13V5z" fill={couleur} /><path d="M13.5 7 8 15h3.5L10.5 21 16 13h-3.5z" fill="#101b36" /></svg>
            <div>
              {!presentation && <p className="text-[13px] font-bold leading-tight text-or-doux">{fr.entete.defi}</p>}
              <h1 className="titre flex flex-wrap items-baseline gap-x-3 text-[22px] font-bold leading-tight">
                {fr.appNom}
                <span lang="ar" className="arabe text-lg font-medium text-or-doux">{fr.appNomArabe}</span>
              </h1>
              {!presentation && <p className="text-sm leading-tight text-white/75">{fr.appBaseline}</p>}
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            {systeme && <p className="text-sm text-white/75">{fr.horloge} <span className="font-bold tabular-nums text-white">{formaterTemps(systeme.horloge_ms)}</span></p>}
            <p className="flex items-center gap-1.5 text-sm text-white/75" role="status">
              <span className={`h-2 w-2 rounded-full ${etat.connecte ? "" : "respiration"}`} style={{ background: etat.connecte ? "#35d6c8" : "#ffa23a" }} />
              {etat.connecte ? fr.connexion.connecte : fr.connexion.deconnecte}
            </p>
            {systeme?.terrain && (
              <p className="flex items-center gap-1.5 text-sm text-white/75" role="status">
                <span className="h-2 w-2 rounded-full" style={{ background: systeme.terrain.relie ? "#35d6c8" : "#ff5a4d" }} />
                {systeme.terrain.relie ? fr.terrain.relie : fr.terrain.coupe}
              </p>
            )}
            <Bouton variante="marine" onClick={() => setComparaison(true)} disabled={!topologie} className="!border-or-doux !text-or-doux">{fr.comparaison.bouton}</Bouton>
            <Bouton variante="marine" onClick={() => setPresentation((v) => !v)} aria-pressed={presentation} titre="Raccourci : P">
              {presentation ? fr.presentation.quitter : fr.presentation.activer}
            </Bouton>
          </div>
        </div>
      </header>
      {!presentation && (
        <p className="flex flex-wrap items-center gap-x-5 gap-y-1 border-b border-filet bg-surface px-5 py-1.5 text-sm text-doux">
          <span className="flex items-center gap-1.5 font-bold text-turquoise">
            <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden><rect x="2" y="6" width="10" height="7" rx="1.5" fill="currentColor" /><path d="M4.5 6V4.5a2.5 2.5 0 0 1 5 0V6" fill="none" stroke="currentColor" strokeWidth="1.6" /></svg>
            {fr.entete.isole}
          </span>
          <span>{fr.entete.synthetique}</span>
          <span>{fr.entete.zones}</span>
        </p>
      )}

      <nav aria-label="Vues" className="flex flex-wrap gap-x-1 border-b border-filet bg-surface px-3">
        {[["reseau", "Réseau en direct"], ["attaque", "Contrôle d'un ordre"], ["architecture", "Architecture"], ["gains", "Gains et résultats"]].map(([id, nom]) => (
          <button key={id} type="button" aria-current={vue === id ? "page" : undefined} onClick={() => { setVue(id); window.location.hash = id; }}
            className={`border-b-4 px-3 pb-1.5 pt-2.5 font-bold ${vue === id ? "border-or" : "border-transparent text-doux hover:text-encre"}`}>{nom}</button>
        ))}
        <a href="/" className="ml-auto self-center px-2 text-bleu underline underline-offset-3">Retour à la plateforme</a>
      </nav>

      {etat.erreur && (
        <p role="alert" className="flex items-center justify-between gap-4 border-b border-confinement/50 bg-confinement/10 px-5 py-2 text-sm text-encre">
          <span>{etat.erreur === "Impossible de joindre l'API." ? fr.connexion.erreurApi : etat.erreur}</span>
          <button type="button" onClick={actions.effacerErreur} className="text-doux hover:text-encre">Fermer</button>
        </p>
      )}

      {vue === "attaque" && <VueAttaque />}
      {vue === "architecture" && <VueArchitecture />}
      {vue === "gains" && <VueGains />}
      <main hidden={vue !== "reseau"} style={vue !== "reseau" ? { display: "none" } : undefined} className="grid min-h-0 flex-1 grid-cols-1 lg:grid-cols-[minmax(0,1fr)_400px]">
        <div className="flex min-h-0 flex-col">
          <h2 className="sr-only">{fr.carte.titre}</h2>
          <div className="sur-marine flex min-h-0 flex-1 flex-col bg-marine text-white">
            {systeme && (
              <p className="titre flex flex-wrap items-baseline gap-x-3 px-5 pt-3 leading-none">
                <span className="text-5xl font-bold tabular-nums" style={{ color: systeme.compteurs_coupes > 0 ? "#ff9a90" : "#ffc65c" }}>
                  {fr.nombre.format(systeme.compteurs_total - systeme.compteurs_coupes)}
                </span>
                <span className="text-base font-normal text-white/80">sur {fr.nombre.format(systeme.compteurs_total)} compteurs alimentés</span>
              </p>
            )}
            <div className="relative min-h-[320px] flex-1">
              {topologie && systeme ? (
                <CarteQuartier topologie={topologie} coupes={etat.coupes} delais={etat.delaisCoupure} effets={etat.effets}
                  isoles={systeme.concentrateurs_isoles} bouclierActif={!systeme.sans_protection}
                  couleurEtat={COULEUR_ETAT_NUIT[systeme.reponse.etat]} coupesParZone={systeme.coupes_par_zone} />
              ) : (
                <p className="p-8 text-white/75">{etat.erreur ?? "Chargement du quartier"}</p>
              )}
            </div>
            <ul className="flex flex-wrap gap-x-5 gap-y-1 px-5 pb-3 text-sm text-white/80">
              <li className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 bg-or-doux" />{fr.carte.legendeAllume}</li>
              <li className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 border border-white/30 bg-eteint" />{fr.carte.legendeEteint}</li>
              <li className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full border-2 border-[#ffa23a]" />{fr.carte.legendeGel}</li>
              <li className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full border-2 border-[#ff5a4d]" />{fr.carte.legendeRejet}</li>
            </ul>
          </div>
          {!presentation && (
            <ConsoleScenarios scenarios={etat.scenarios} enCours={etat.scenarioEnCours} resultat={etat.resultat}
              lancer={(id) => actions.lancer(id)} reinitialiser={actions.reinitialiser} />
          )}
        </div>

        <aside className="flex min-h-0 flex-col divide-y divide-filet overflow-y-auto border-l border-filet bg-surface lg:max-h-full" aria-label="Réponse et décisions">
          {systeme && <ReponsePanel systeme={systeme} evenements={etat.evenements} />}
          {systeme && <ApprobationsPanel systeme={systeme} approuver={actions.approuver} refuser={actions.refuser} avancer={actions.avancer} />}
          {!presentation && systeme && topologie && <PlansPanel systeme={systeme} topologie={topologie} proposer={actions.proposerPlan} approuver={actions.approuverPlan} />}
          <FluxEvenements evenements={etat.evenements} />
          {!presentation && systeme && <JournalMetriques systeme={systeme} metriques={etat.metriques} />}
        </aside>
      </main>

      {comparaison && topologie && systeme && (
        <Comparaison topologie={topologie} autorise={systeme.mode_demo_autorise} fermer={() => setComparaison(false)} />
      )}
    </div>
  );
}
