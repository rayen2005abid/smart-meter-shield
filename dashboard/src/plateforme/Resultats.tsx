import { useEffect, useState } from "react";
import { api, type Resultats as R } from "../lib/api";
import { Icone } from "./Icones";
import { nb, RESULTATS as X } from "./textes";

const n3 = (v: number) => v.toLocaleString("fr-FR", { maximumFractionDigits: 3 });
/** Une maison pour dix foyers : ce qui est éteint se compte à l'œil. */
const Maisons = ({ coupes, total }: { coupes: number; total: number }) => <div className="maisons" aria-hidden="true">{Array.from({ length: Math.ceil(total / 10) }, (_, k) => <svg key={k} viewBox="0 0 20 18"><path d="M1 9 10 1l9 8v9H1z" fill={k < Math.round(coupes / 10) ? "#3a4666" : "#ffc65c"} /></svg>)}</div>;

export function Resultats() {
  const [r, setR] = useState<R | null>(null), [erreur, setErreur] = useState(false);
  useEffect(() => { api.resultats().then((x) => (x ? setR(x) : setErreur(true)), () => setErreur(true)); }, []);
  const objectifs = r && [
    { nom: "Faux ordres, copies et ordres trop vieux bloqués", v: `${n3(r.forges_bloques_pct)} %`, but: "100 %", ok: r.forges_bloques_pct >= 100 },
    { nom: "Temps pour geler une rafale", v: `${n3(r.gel_rafale_ms_max)} ms au plus`, but: "moins de 2 s", ok: r.gel_rafale_ms_max < 2000 },
    { nom: "Quartier qui ment de 10 % : détecté", v: `${n3(r.detection_pct["10 %"])} %`, but: "90 % ou plus", ok: r.detection_pct["10 %"] >= 90 },
    { nom: "Fausses alertes", v: `${n3(r.fausses_alertes_pct)} %`, but: "moins de 5 %", ok: r.fausses_alertes_pct < 5 },
    { nom: "Temps ajouté à chaque ordre", v: `${n3(r.latence_ms.p95)} ms`, but: "moins de 50 ms", ok: r.latence_ms.p95 < 50 },
  ];
  return (
    <main className="pageClaire">
      <h1>{X.titre}</h1>
      {erreur && <p className="erreur" role="alert">{X.absent}</p>}
      {r && objectifs && <>
        <div className="gains">{([["rafale", r.repartie], ["lente", r.lente]] as const).map(([k, g]) => <section key={k}><h2>{X.gains[k]}</h2>
          <div className="avantApres"><div><p className="gros rouge">{nb(g.sans_shield)}</p><p>foyers coupés sans Shield</p><Maisons coupes={g.sans_shield} total={300} /></div><div><p className="gros vert">{nb(g.apres)}</p><p>foyers coupés avec le Shield</p><Maisons coupes={g.apres} total={300} /></div></div></section>)}</div>
        <p className="doux">{X.maisons}</p>
        <section><h2>{X.objectifs}</h2><table className="objectifs"><thead><tr><th scope="col">Ce que nous mesurons</th><th scope="col">Résultat</th><th scope="col">Objectif</th><th scope="col">Atteint</th></tr></thead><tbody>{objectifs.map((o) => <tr key={o.nom}><th scope="row">{o.nom}</th><td><b>{o.v}</b></td><td>{o.but}</td><td className={o.ok ? "vert" : "rouge"}>{o.ok ? "Oui" : "Non"}</td></tr>)}</tbody></table><p className="doux">Protocole : {r.protocole}.</p></section>
        <section className="limites"><h2>{X.limites}</h2><ul><li>Un quartier qui ment de seulement 5 % n'est vu que dans {n3(r.detection_pct["5 %"])} % des cas.</li>{X.autresLimites.map((l) => <li key={l}>{l}</li>)}</ul></section>
      </>}
      <section><h2>{X.deploiement} <span className="tag simule">Plan proposé</span></h2><p>{X.promesse}</p>
        <ol className="phases">{X.phases.map((p) => <li key={p.titre}><Icone nom={p.icone} /><h3>{p.titre}</h3><p>{p.texte}</p><p className="doux">{p.etat}</p></li>)}</ol></section>
      <section className="existe"><div><h2>Ce qui existe aujourd'hui</h2><ul>{X.fait.map((x) => <li key={x}>{x}</li>)}</ul></div><div><h2>Ce qu'il faut pour un vrai pilote</h2><ul>{X.reste.map((x) => <li key={x}>{x}</li>)}</ul></div></section>
    </main>
  );
}
