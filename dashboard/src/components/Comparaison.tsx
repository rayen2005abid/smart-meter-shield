import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Bouton } from "./ui/Panel";
import { CarteQuartier } from "./CarteQuartier";
import { fr } from "../i18n/fr";
import { api, type EvenementAffiche, type Topologie } from "../lib/api";
import type { Effet } from "../state/store";

interface Cote {
  coupes: Set<string>;
  delais: Map<string, number>;
  effets: Effet[];
  duree: number;
}

const FACTEUR = 0.3;

function construireCote(evts: EvenementAffiche[], coupes: string[]): Cote {
  const concernes = evts.filter((e) => e.cible.startsWith("cpt-"));
  const ref = concernes.length ? concernes[0].horodatage_ms : 0;
  const delais = new Map<string, number>();
  const effets: Effet[] = [];
  let k = 0, duree = 0;
  for (const e of concernes) {
    const d = Math.min(6000, Math.max(0, (e.horodatage_ms - ref) * FACTEUR));
    duree = Math.max(duree, d);
    if (e.decision === "accepte") delais.set(e.cible, d);
    else if (e.decision === "gele") effets.push({ id: e.cible, kind: "gel", delai: d, cle: ++k });
    else if (e.decision === "rejete") effets.push({ id: e.cible, kind: "rejet", delai: d, cle: ++k });
  }
  return { coupes: new Set(coupes), delais, effets, duree };
}

function useCompteur(cote: Cote | null, depart: number) {
  const [n, setN] = useState(0);
  useEffect(() => {
    if (!cote) { setN(0); return; }
    const id = setInterval(() => {
      const t = performance.now() - depart;
      let c = 0;
      for (const [cpt, d] of cote.delais) if (cote.coupes.has(cpt) && d <= t) c++;
      setN(c);
    }, 60);
    return () => clearInterval(id);
  }, [cote, depart]);
  return n;
}

export function Comparaison({ topologie, autorise, fermer }: { topologie: Topologie; autorise: boolean; fermer: () => void }) {
  const [phase, setPhase] = useState<"pret" | "calcul" | "rejeu" | "erreur">("pret");
  const [sans, setSans] = useState<Cote | null>(null);
  const [avec, setAvec] = useState<Cote | null>(null);
  const [depart, setDepart] = useState(0);
  const [message, setMessage] = useState<string | null>(null);
  const [cle, setCle] = useState(0);
  const boutonFermer = useRef<HTMLButtonElement>(null);

  const jouer = useCallback(async () => {
    setPhase("calcul"); setMessage(null); setSans(null); setAvec(null);
    try {
      await api.reinitialiser();
      await api.sansProtection(true);
      await api.lancer("S3", false);
      const a = construireCote((await api.evenements()).evenements, (await api.reseau()).compteurs_coupes);
      await api.reinitialiser(); // remet la protection
      await api.lancer("S3", false);
      const b = construireCote((await api.evenements()).evenements, (await api.reseau()).compteurs_coupes);
      setSans(a); setAvec(b); setDepart(performance.now() + 400); setCle((c) => c + 1); setPhase("rejeu");
    } catch (e) {
      setMessage(e instanceof Error ? e.message : "Erreur inattendue."); setPhase("erreur");
    }
  }, []);

  useEffect(() => {
    boutonFermer.current?.focus();
    const touche = (e: KeyboardEvent) => { if (e.key === "Escape") fermer(); };
    window.addEventListener("keydown", touche);
    return () => window.removeEventListener("keydown", touche);
  }, [fermer]);

  const nSans = useCompteur(sans, depart);
  const nAvec = useCompteur(avec, depart);
  const total = topologie.compteurs.length;
  const vide = useMemo(() => ({}), []);

  return (
    <div role="dialog" aria-modal="true" aria-labelledby="titre-comparaison" className="fixed inset-0 z-50 flex flex-col bg-fond">
      <header className="sur-marine zellige flex items-center justify-between gap-4 border-b-[3px] border-or bg-marine px-6 py-3 text-white">
        <h2 id="titre-comparaison" className="titre text-2xl font-semibold">{fr.comparaison.titre}</h2>
        <div className="flex items-center gap-2">
          <Bouton variante="marine" onClick={jouer} disabled={!autorise || phase === "calcul"} className="!border-or-doux !text-or-doux">
            {phase === "calcul" ? fr.comparaison.enCours : fr.comparaison.lancer}
          </Bouton>
          <button ref={boutonFermer} type="button" onClick={fermer}
            className="rounded-champ border border-white/30 px-3 py-1.5 text-sm font-semibold hover:bg-white/15">{fr.comparaison.fermer}</button>
        </div>
      </header>
      {!autorise && <p className="mx-6 mt-4 rounded-champ border border-alerte/60 bg-alerte/10 px-4 py-3 text-sm">{fr.comparaison.indisponible}</p>}
      {message && <p role="alert" className="mx-6 mt-4 rounded-champ border border-confinement/60 bg-confinement/10 px-4 py-3 text-sm">{message}</p>}
      <div className="grid min-h-0 flex-1 grid-cols-1 gap-4 p-4 md:grid-cols-2">
        {([["sans", sans, nSans, false], ["avec", avec, nAvec, true]] as const).map(([id, cote, n, protege]) => (
          <section key={id} className={`flex min-h-[280px] flex-col overflow-hidden rounded-champ border ${protege ? "border-turquoise/40" : "border-confinement/40"}`}
            aria-label={protege ? fr.comparaison.avec : fr.comparaison.sans}>
            <div className={`flex items-end justify-between border-b px-5 py-3 ${protege ? "border-turquoise/30 bg-avec" : "border-confinement/30 bg-sans"}`}>
              <div>
                <h3 className={`titre text-xl font-bold ${protege ? "text-turquoise" : "text-confinement"}`}>
                  {protege ? fr.comparaison.avec : fr.comparaison.sans}
                </h3>
                <p className="text-sm text-encre">{protege ? fr.comparaison.avecDetail : fr.comparaison.sansDetail}</p>
              </div>
              <p className={`titre text-right text-4xl font-bold leading-none tabular-nums ${n > 20 ? "text-confinement" : "text-encre"}`}>
                {fr.nombre.format(n)}
                <span className="block text-sm font-normal text-doux">{fr.comparaison.coupesSans}</span>
              </p>
            </div>
            <div className="sur-marine zellige min-h-0 flex-1 bg-marine p-3 text-white">
              {cote ? (
                <CarteQuartier key={`${id}-${cle}`} topologie={topologie} coupes={cote.coupes} delais={cote.delais}
                  effets={cote.effets} isoles={[]} bouclierActif={protege} couleurEtat="#4fd1e8"
                  coupesParZone={vide} compact titre={protege ? fr.comparaison.avec : fr.comparaison.sans} />
              ) : (
                <div className="flex h-full items-center justify-center text-sm text-white/75">
                  {phase === "calcul" ? fr.comparaison.enCours : `${fr.nombre.format(total)} compteurs, prêts pour l'assaut.`}
                </div>
              )}
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
