import { useCallback, useEffect, useState } from "react";
import { useSysteme } from "../state/store";
import { chargerMonde, type Monde } from "./donnees";
import { Consommation } from "./Consommation";
import { Laboratoire } from "./Laboratoire";
import { Resultats } from "./Resultats";
import { Supervision } from "./Supervision";
import { T } from "./textes";

type Onglet = keyof typeof T.onglets;
const lire = (): Onglet => { const h = location.hash.slice(1); return h in T.onglets ? (h as Onglet) : "supervision"; };

export default function App() {
  const [onglet, setOnglet] = useState<Onglet>(lire);
  const [monde, setMonde] = useState<Monde | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const { etat, actions } = useSysteme();
  const charger = useCallback(() => { setErreur(null); chargerMonde().then(setMonde, (e: Error) => setErreur(e.message)); }, []);
  useEffect(charger, [charger]);
  useEffect(() => { const f = () => setOnglet(lire()); addEventListener("hashchange", f); return () => removeEventListener("hashchange", f); }, []);

  return (
    <div className="page">
      <header className="tete">
        <p className="marque"><svg viewBox="0 0 24 28" aria-hidden="true"><path d="M12 1 22 5v8c0 7-4.5 11.500-10 14C6.500 24.500 2 20 2 13V5z" /><path d="M13.500 7 8 15h3.500L10.500 21 16 13h-3.500z" /></svg>{T.marque}</p>
        <nav aria-label="Pages">
          {(Object.keys(T.onglets) as Onglet[]).map((o) => <a key={o} href={`#${o}`} aria-current={onglet === o ? "page" : undefined}>{T.onglets[o]}</a>)}
        </nav>
        <p className="simule">{T.simule}</p>
      </header>
      {!etat.connecte && etat.systeme && <p className="avis" role="status">{T.deconnecte}</p>}
      {!monde ? (
        <main className="attente" role="status">{erreur ? <><p>{erreur}</p><button className="bouton fort" onClick={charger}>{T.reessayer}</button></> : <p>{T.chargement}</p>}</main>
      ) : onglet === "supervision" ? <Supervision monde={monde} etat={etat} actions={actions} /> : onglet === "laboratoire" ? <Laboratoire monde={monde} /> : onglet === "consommation" ? <Consommation monde={monde} /> : <Resultats />}
    </div>
  );
}
