import { useEffect, useMemo, useRef, useState } from "react";
import { Courbe } from "./Courbe";
import { essayer, puissance, type Attaque, type Essai, type EssaiOrdres, type Monde, type TypeAttaque } from "./donnees";
import { Icone } from "./Icones";
import { Suite } from "./Suite";
import { Systeme } from "./Systeme";
import { CAS, dec, DUREES, dureeTexte, kw, METHODES, nb, nomCompteur, quartier, T } from "./textes";
import { VueVille } from "./VueVille";
import type { Ville } from "./ville";

const L = T.labo, LECTURE = 7; // secondes à l'écran, quelle que soit la durée simulée
type Chapitre = keyof typeof L.chapitres;

export function Laboratoire({ monde }: { monde: Monde }) {
  const [a, setA] = useState<Attaque>(CAS[0].attaque), [cas, setCas] = useState<string | null>(CAS[0].id);
  const [essai, setEssai] = useState<Essai | null>(null), [phase, setPhase] = useState<"repos" | "calcul" | "lecture" | "fin">("repos"), [numero, setNumero] = useState(0);
  const [erreur, setErreur] = useState<string | null>(null), [chapitre, setChapitre] = useState<Chapitre>("attaque");
  const N = monde.compteurs.length, [vifs, setVifs] = useState({ sans: N, avec: N });
  const [sans, setSans] = useState<Ville | null>(null), [avec, setAvec] = useState<Ville | null>(null);
  const indices = useMemo(() => new Map(monde.compteurs.map((c, i) => [c.id, i])), [monde]), image = useRef(0), attente = useRef(0);
  const occupe = phase === "calcul" || phase === "lecture", unique = !(a.cible === "reseau" || a.cible.startsWith("zone-")), choisi = CAS.find((c) => c.id === cas), mesures = a.type === "mesures";
  const maxNb = mesures ? 249 : a.type === "oscillation" ? 100 : 300;

  useEffect(() => { for (const v of [sans, avec]) v?.allumer((i) => puissance(monde, i, a.heure * 4)); }, [sans, avec, monde, a.heure]);
  useEffect(() => () => { cancelAnimationFrame(image.current); clearTimeout(attente.current); }, []);

  const remettre = () => { cancelAnimationFrame(image.current); clearTimeout(attente.current); for (const v of [sans, avec]) v?.toutAlimenter(); setVifs({ sans: N, avec: N }); };
  // Toute modification annule le résultat affiché : il ne correspondrait plus à l'attaque choisie.
  const poser = (x: Attaque, c: string | null) => { setA(x); setCas(c); setEssai(null); setPhase("repos"); setChapitre("attaque"); remettre(); };
  const changer = (p: Partial<Attaque>) => poser({ ...a, ...p }, null);

  function lire(e: EssaiOrdres) {
    setPhase("lecture");
    const coupes = { sans: new Set<string>(), avec: new Set<string>() }, debut = performance.now(), total = e.attaque.duree_s * 1000;
    let k = 0, enVol = 0;
    const envoyer = (cote: "sans" | "avec", v: Ville | null, c: string, coupe: boolean, issue: "passe" | "gele" | "rejete") => {
      enVol++;
      const fin = () => { enVol--; if (issue === "passe") { if (coupe) coupes[cote].add(c); else coupes[cote].delete(c); v?.alimenter(indices.get(c)!, !coupe); } };
      if (v) v.tirer(indices.get(c)!, issue, fin); else fin();
    };
    const pas = () => {
      const t = Math.min(1, (performance.now() - debut) / 1000 / (e.nb_ordres < 5 ? 1.5 : LECTURE)) * total;
      while (k < e.evenements.length && e.evenements[k].t <= t) {
        const x = e.evenements[k++];
        envoyer("sans", sans, x.c, x.coupe, x.sans ? "passe" : "rejete"); envoyer("avec", avec, x.c, x.coupe, x.avec ? "passe" : x.decision === "gele" ? "gele" : "rejete");
      }
      setVifs({ sans: N - coupes.sans.size, avec: N - coupes.avec.size });
      if (t < total || enVol > 0) image.current = requestAnimationFrame(pas); else setPhase("fin");
    };
    image.current = requestAnimationFrame(pas);
  }
  function montrer(e: Essai) {
    remettre(); if (e.genre === "ordres") return lire(e);
    e.menteurs.forEach((c) => avec?.teinter(indices.get(c)!, "menteur"));
    attente.current = window.setTimeout(() => e.designes.forEach((c) => avec?.teinter(indices.get(c)!, "designe")), 1500); setPhase("fin");
  }
  async function lancer() {
    setErreur(null); setEssai(null); setChapitre("attaque"); setPhase("calcul"); remettre();
    try { const e = await essayer(a); setEssai(e); setNumero((n) => n + 1); montrer(e); } catch (x) { setErreur((x as Error).message); setPhase("repos"); }
  }

  return (
    <main className="labo">
      <div className="entete"><h1>{L.titre}</h1><p className="isole">{L.bandeau}</p></div>
      <div className="attaques" role="group" aria-label={L.titre}>
        {CAS.map((c) => <button type="button" key={c.id} aria-pressed={cas === c.id} disabled={occupe} onClick={() => poser(c.attaque, c.id)}><Icone nom={c.icone} /><span>{c.nom}<small>{c.genre}</small></span></button>)}
        <button type="button" aria-pressed={cas === null} disabled={occupe} onClick={() => poser({ ...a }, null)}><Icone nom="outils" /><span>{L.creer}<small>Sur mesure</small></span></button>
      </div>
      <form className="reglage" onSubmit={(e) => { e.preventDefault(); void lancer(); }}>
        {choisi ? <p className="recit"><b>{choisi.texte}</b> {choisi.nuance} {choisi.source && <a href={choisi.source.url} target="_blank" rel="noreferrer">Source : {choisi.source.nom}</a>}</p> : <div className="champs">
          <label>{L.methode}<select value={a.type} disabled={occupe} onChange={(e) => { const type = e.target.value as TypeAttaque; changer({ type, nb: Math.min(a.nb, type === "mesures" ? 249 : type === "oscillation" ? 100 : 300) }); }}>{Object.entries(METHODES).map(([k, m]) => <option key={k} value={k}>{m.nom}</option>)}</select></label>
          <label>{L.cible}<select value={a.cible} disabled={occupe} onChange={(e) => changer({ cible: e.target.value })}>{monde.zones.map((z) => <option key={z.id} value={z.id}>{quartier(z.id)}</option>)}{Object.entries(L.cibles).map(([k, n]) => <option key={k} value={k}>{n}</option>)}{indices.has(a.cible) && <option value={a.cible}>{nomCompteur(a.cible)}</option>}</select></label>
          {!(unique && a.type !== "faux" && a.type !== "rejeu") && <label>{mesures || a.type === "oscillation" ? L.nombre.compteurs : L.nombre.ordres} : {nb(Math.min(a.nb, maxNb))}<input type="range" min={1} max={maxNb} value={Math.min(a.nb, maxNb)} disabled={occupe} onChange={(e) => changer({ nb: Number(e.target.value) })} /></label>}
          {mesures ? <label>{L.part} : {a.part_pct} %<input type="range" min={1} max={90} value={a.part_pct} disabled={occupe} onChange={(e) => changer({ part_pct: Number(e.target.value) })} /></label>
            : <><label>{L.duree} : {dureeTexte(a.duree_s)}<input type="range" min={0} max={DUREES.length - 1} value={Math.max(0, DUREES.indexOf(a.duree_s))} aria-valuetext={dureeTexte(a.duree_s)} disabled={occupe} onChange={(e) => changer({ duree_s: DUREES[Number(e.target.value)] })} /></label>
              <label>{L.heure} : {a.heure} h<input type="range" min={0} max={23} value={a.heure} disabled={occupe} onChange={(e) => changer({ heure: Number(e.target.value) })} /></label></>}
          <p className="doux">{METHODES[a.type].aide}</p></div>}
        {!mesures && <div className="modes" role="group" aria-label={L.mode}>{(["proteger", "observer"] as const).map((m) => <button type="button" key={m} title={L.aideMode[m]} aria-pressed={a.mode === m} disabled={occupe} onClick={() => poser({ ...a, mode: m }, cas)}>{L.modes[m]}</button>)}</div>}
        <button className="bouton attaque" disabled={occupe}>{occupe ? L.encours : L.lancer}</button>
      </form>
      {erreur && <p className="erreur" role="alert">{erreur}</p>}

      <div className="chapitres" role="group" aria-label="Étapes">{(Object.keys(L.chapitres) as Chapitre[]).map((c, k) => <button type="button" key={c} aria-pressed={chapitre === c} onClick={() => setChapitre(c)}><b>{k + 1}</b>{L.chapitres[c]}</button>)}</div>
      <div className="plateau">
        <section className={`duel ${chapitre === "attaque" ? "" : "enFond"}`} inert={chapitre !== "attaque"}>
          {(["sans", "avec"] as const).map((cote) => (
            <div key={cote} className={`cote ${cote}`}>
              <header><h2>{L[cote]}</h2>{mesures ? <p>{cote === "sans" ? L.sansVoir : <span className="clesVille"><i className="menteur" />{L.legendeMenteur}<i className="designe" />{L.legendeDesigne}</span>}</p> : <p className="allumes"><b>{nb(N - vifs[cote])}</b> {N - vifs[cote] > 1 ? "coupés" : "coupé"}</p>}</header>
              <VueVille monde={monde} clair shield={cote === "avec"} prete={cote === "avec" ? setAvec : setSans} titre={L[cote]} surCompteur={(i) => { if (i !== null && !occupe) changer({ cible: monde.compteurs[i].critique ?? monde.compteurs[i].id }); }} surQuartier={(z) => { if (!occupe) changer({ cible: monde.zones[z].id }); }} />
            </div>))}
          <div className="verdict" aria-live="polite">{phase === "fin" && essai ? <Verdict e={essai} voir={() => setChapitre("systeme")} revoir={() => montrer(essai)} /> : <p className="invite">{occupe ? L.suivez : L.invite}</p>}</div>
        </section>
        {chapitre === "systeme" && <Systeme key={`s${numero}${essai ? "" : "v"}`} essai={essai} occupe={occupe} suite={() => setChapitre("suite")} />}
        {chapitre === "suite" && <Suite key={numero} essai={essai} />}
      </div>
    </main>
  );
}

function Verdict({ e, voir, revoir }: { e: Essai; voir: () => void; revoir: () => void }) {
  const suite = <div className="actions"><button className="bouton fort" type="button" onClick={voir}>{L.pourquoi}</button>{e.genre === "ordres" && <button className="bouton" type="button" onClick={revoir}>{L.rejouer}</button>}</div>;
  if (e.genre === "mesures") return <><div className="phrase"><h2>{e.detecte ? <>{nb(e.nb_vrais)} menteurs trouvés sur {nb(e.nb_vises)}</> : "Ce mensonge n'est pas détecté"}</h2><p>{dec(e.kwh_caches)} kWh cachés dans la journée. {e.enseignement.texte}</p></div>
    <Courbe titre="Énergie fournie et énergie annoncée" haut={56} format={(w) => kw(w / 1000)} series={[{ nom: L.fourni, valeurs: e.fourni_w, couleur: "#1f5fbf" }, { nom: L.attendu, valeurs: e.attendu_w, couleur: "#d23a2a" }]} />{suite}</>;
  const vital = e.sans.critiques_coupes[0], s = e.sans.coupes.length, v = e.avec.coupes.length, kwSauves = e.sans.kw_perdus - e.avec.kw_perdus;
  const titre = e.attaque.mode === "observer" ? `Le Shield aurait arrêté ${nb(e.nb_refuses)} ordres sur ${nb(e.nb_ordres)}`
    : e.attaque.type === "oscillation" ? `${nb(e.sans.bascules)} coupures et rallumages sans Shield, ${nb(e.avec.bascules)} avec`
    : vital ? `${L.cibles[vital]} ${e.avec.critiques_coupes.length ? "est coupé" : "reste allumé"}` : `${nb(s)} ${s > 1 ? "foyers coupés" : "foyer coupé"} sans Shield, ${nb(v)} avec`;
  return <><div className="phrase"><h2>{titre}</h2><p>{kwSauves > 0 && e.attaque.mode === "proteger" ? `${kw(kwSauves)} de consommation maintenue. ` : ""}{e.enseignement.texte}</p></div>{suite}</>;
}
