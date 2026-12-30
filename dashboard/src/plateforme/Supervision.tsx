import { useEffect, useMemo, useRef, useState } from "react";
import { api, type Demande, type Surveillance } from "../lib/api";
import type { useSysteme } from "../state/store";
import { Courbe } from "./Courbe";
import { puissance, type Monde } from "./donnees";
import { dec, heureTexte, kw, nb, nomCompteur, quartier, T, watts } from "./textes";
import { VueVille } from "./VueVille";
import type { Ville } from "./ville";

type S = ReturnType<typeof useSysteme>;
const X = T.supervision, DEPART = 80, SEUIL = 0.05; // 20 h
const AMBRE = "#b87400", BLEU = "#1f5fbf";

export function Supervision({ monde, etat, actions }: { monde: Monde; etat: S["etat"]; actions: S["actions"] }) {
  const [pas, setPas] = useState(DEPART), [joue, setJoue] = useState(false);
  const [choix, setChoix] = useState<number | null>(null);
  const [ville, setVille] = useState<Ville | null>(null);
  const [surv, setSurv] = useState<Surveillance | null>(null);
  const [occupe, setOccupe] = useState(false);
  const { systeme, coupes, effets, evenements } = etat;
  const indices = useMemo(() => new Map(monde.compteurs.map((c, i) => [c.id, i])), [monde]);

  useEffect(() => {
    if (!joue) return;
    let id = 0, avant = performance.now();
    const f = (t: number) => { const d = (t - avant) / 1000; if (d > 0.05) { avant = t; setPas((p) => (p + d * 1.8) % 96); } id = requestAnimationFrame(f); };
    id = requestAnimationFrame(f); return () => cancelAnimationFrame(id);
  }, [joue]);
  useEffect(() => { ville?.allumer((i) => puissance(monde, i, pas)); ville?.heure(pas / 4); }, [ville, monde, pas]);
  useEffect(() => { ville?.selectionner(choix); }, [ville, choix]);

  // Le terrain, puis les ordres en vol. Une coupure réelle n'éteint la maison qu'à l'arrivée de l'ordre.
  const vus = useRef(0), eteints = useRef(new Set<string>());
  useEffect(() => {
    if (!ville) { eteints.current = new Set(); return; }
    monde.compteurs.forEach((c, i) => {
      const coupe = coupes.has(c.id), avant = eteints.current.has(c.id);
      if (coupe && !avant) { eteints.current.add(c.id); ville.tirer(i, "passe", () => { if (eteints.current.has(c.id)) ville.alimenter(i, false); }); }
      if (!coupe && avant) { eteints.current.delete(c.id); ville.alimenter(i, true); }
    });
  }, [ville, coupes, monde]);
  useEffect(() => {
    const neufs = effets.filter((e) => e.cle > vus.current); if (!neufs.length) return;
    vus.current = neufs[neufs.length - 1].cle; if (!ville) return;
    for (const e of neufs) { const i = indices.get(e.id); if (i !== undefined) setTimeout(() => ville.tirer(i, e.kind === "gel" ? "gele" : "rejete"), Math.min(e.delai, 4000)); }
  }, [effets, ville, indices]);

  useEffect(() => { let vif = true; const lire = () => api.surveillance().then((s) => vif && setSurv(s), () => {}); lire(); const id = setInterval(lire, 3000); return () => { vif = false; clearInterval(id); }; }, []);

  const parQuartier = useMemo(() => {
    const t = monde.zones.map(() => ({ kw: 0, allumes: 0, nb: 0 })), rang = new Map(monde.zones.map((z, k) => [z.id, k]));
    monde.compteurs.forEach((c, i) => { const q = t[rang.get(c.zone)!]; q.nb++; if (!coupes.has(c.id)) { q.allumes++; q.kw += puissance(monde, i, pas) / 1000; } });
    return t;
  }, [monde, coupes, pas]);
  const journee = useMemo(() => monde.zones[0].somme_w.map((_, p) => monde.zones.reduce((s, z) => s + z.somme_w[p], 0)), [monde]);
  const total = parQuartier.reduce((a, q) => a + q.kw, 0), allumes = parQuartier.reduce((a, q) => a + q.allumes, 0);
  const ecarts = surv?.historique.at(-1), etatNom = systeme?.reponse.etat ?? "NORMAL";
  const alertes = useMemo(() => {
    const l: { id: string; texte: string; fois: number; bon: boolean }[] = [];
    for (const e of [...evenements].reverse()) {
      if (e.raison === "ordre_valide" || e.raison === "approbation_enregistree") continue;
      const texte = e.raison === "changement_etat" ? `Le Shield passe en ${String(e.details?.vers).toLowerCase()}` : e.libelle, d = l[l.length - 1];
      if (d?.texte === texte) d.fois++; else l.push({ id: e.id, texte, fois: 1, bon: e.raison === "quorum_atteint" });
      if (l.length > 6) break;
    }
    return l;
  }, [evenements]);

  const exercice = async (quoi: string) => {
    setOccupe(true);
    try {
      if (quoi === "biais") setSurv(await api.injecter("biais"));
      else { ville?.cadrer(null); await actions.lancer(quoi); }
    } finally { setOccupe(false); }
  };
  const terminer = async () => { setSurv(await api.injecter("aucune").catch(() => surv)); await actions.reinitialiser(); ville?.toutAlimenter(); };
  const enExercice = !!surv?.injection || evenements.length > 0;
  const fiche = choix !== null ? monde.compteurs[choix] : null;

  return (
    <main className="supervision">
      <div className="scene">
        <>
          <VueVille monde={monde} shield prete={setVille} surCompteur={setChoix} surQuartier={(z) => ville?.cadrer(z)} titre={X.ville3d} etiquette={(k) => { const e = ecarts?.[`tr-${k}`]; return e != null && Math.abs(e) > SEUIL ? <strong>{X.ecart} {dec(Math.abs(e * 100))} %</strong> : kw(parQuartier[k].kw); }} />
          <div className="chiffres"><p><b>{nb(allumes)}</b> {X.alimentes}</p><p><b>{kw(total)}</b> {X.consommation}</p></div>
          <button className="cadre" onClick={() => ville?.cadrer(null)}>{X.toute}</button>
          <div className="temps">
            <button className="bouton" onClick={() => setJoue(!joue)}>{joue ? X.pause : X.lecture}</button>
            <output>{heureTexte(pas)}</output>
            <input type="range" min={0} max={95} step={1} value={Math.floor(pas)} aria-label={X.heure} aria-valuetext={heureTexte(pas)} onChange={(e) => { setJoue(false); setPas(Number(e.target.value)); }} />
            <p>{X.aide}</p>
          </div>
        </>
      </div>

      <aside className="panneau">
        {fiche && choix !== null ? <Fiche monde={monde} i={choix} pas={pas} coupe={coupes.has(fiche.id)} fermer={() => setChoix(null)} /> : <>
          <section className={`etat e-${etatNom.toLowerCase()}`} aria-live="polite"><h2>{X.etats[etatNom]}</h2><p>{X.details[etatNom]}</p>
            {etatNom !== "NORMAL" && <button className="lien" onClick={() => actions.avancer(60_000)}>{X.minute}</button>}</section>
          {systeme && systeme.approbations_ouvertes.length > 0 && <Accords demandes={systeme.approbations_ouvertes} noms={systeme.approbateurs} actions={actions} />}
          <section><h3>{X.quartiers}</h3>
            <table className="quartiers"><thead><tr><th scope="col"><span className="cache">Quartier</span></th><th scope="col">Alimentés</th><th scope="col">{X.ecart}</th></tr></thead><tbody>
              {monde.zones.map((z, k) => { const e = ecarts?.[`tr-${k}`], alarme = e != null && Math.abs(e) > SEUIL; return (
                <tr key={z.id} className={alarme ? "alarme" : ""}><th scope="row"><button className="lien" onClick={() => ville?.cadrer(k)}>{quartier(z.id)}</button></th>
                  <td>{nb(parQuartier[k].allumes)} / {nb(z.nb)}</td><td>{e == null ? "en cours" : `${e > 0 ? "+" : e < 0 ? "−" : ""}${dec(Math.abs(e * 100))} %`}</td></tr>); })}
            </tbody></table></section>
          <section><h3>{X.villeJour}</h3><Courbe titre={X.villeJour} haut={70} repere={Math.floor(pas)} format={(w) => kw(w / 1000)} series={[{ nom: "Consommation habituelle", valeurs: journee, couleur: AMBRE, aire: true }]} /></section>
          <section><h3>{X.alertes}</h3>
            {alertes.length === 0 ? <p className="doux">{X.aucune}</p> : <ul className="alertes" aria-live="polite">{alertes.map((a) => <li key={a.id} className={a.bon ? "bon" : ""}>{a.texte}{a.fois > 1 && <b>{nb(a.fois)} fois</b>}</li>)}</ul>}
            {alertes.length > 0 && <a className="lien" href="/api/rapport?format=html" target="_blank" rel="noreferrer">{X.rapport}</a>}</section>
          <section className="exercice"><h3>{X.exercice}</h3>
            <div>{Object.entries(X.exercices).map(([id, nom]) => <button key={id} className="bouton" disabled={occupe} onClick={() => exercice(id)}>{nom}</button>)}</div>
            {enExercice && <button className="lien" onClick={terminer}>{X.finExercice}</button>}
            {etat.erreur && <p className="erreur" role="alert">{etat.erreur}</p>}</section>
        </>}
      </aside>
    </main>
  );
}

function Fiche({ monde, i, pas, coupe, fermer }: { monde: Monde; i: number; pas: number; coupe: boolean; fermer: () => void }) {
  const c = monde.compteurs[i], z = monde.zones.find((q) => q.id === c.zone)!, v = monde.charge_w[i];
  const foyers = monde.compteurs.flatMap((x, k) => (x.zone === c.zone && !x.critique ? [monde.charge_w[k]] : [])), moyenne = z.somme_w.map((_, p) => foyers.reduce((s, f) => s + f[p], 0) / foyers.length);
  return (
    <section className="fiche">
      <button className="lien" onClick={fermer}>{X.fermer}</button>
      <h2>{c.critique ? X[c.critique as "hopital"] : nomCompteur(c.id)}</h2>
      <p className="doux">{c.critique ? nomCompteur(c.id) : X.foyer}, {quartier(c.zone)}</p>
      <p className={`statut ${coupe ? "off" : ""}`}>{coupe ? X.eteint : X.allume}</p>
      <dl><div><dt>{X.maintenant}</dt><dd>{watts(coupe ? 0 : puissance(monde, i, pas))}</dd></div><div><dt>{X.jour}</dt><dd>{dec(v.reduce((a, w) => a + w, 0) / 4000)} kWh</dd></div></dl>
      <Courbe titre={`Consommation de ${nomCompteur(c.id)} sur la journée`} format={watts} haut={170} repere={Math.floor(pas)}
        series={[{ nom: X.ce, valeurs: v, couleur: AMBRE, epaisse: true, aire: true }, ...(c.critique ? [] : [{ nom: X.moyenne, valeurs: moyenne, couleur: BLEU }])]} />
      <p className="doux petit">{X.origine}</p>
    </section>
  );
}

function Accords({ demandes, noms, actions }: { demandes: Demande[]; noms: string[]; actions: S["actions"] }) {
  const [codes, setCodes] = useState<Record<string, string>>({});
  const tri = [...demandes].sort((a, b) => Number(b.raison_gel === "site_critique_quorum") - Number(a.raison_gel === "site_critique_quorum")).slice(0, 2);
  const signer = async (d: Demande, oui: boolean) => {
    for (const n of noms.filter((x) => codes[x]?.trim())) { if (oui && !d.approbations.includes(n)) await actions.approuver(d, n, codes[n]); if (!oui && !d.refus.includes(n)) await actions.refuser(d, n, codes[n]); }
    if (oui) await actions.avancer(1100); // délai de rétractation avant l'exécution
  };
  const pret = noms.some((n) => codes[n]?.trim());
  return (
    <section className="accords"><h3>{X.approuver}</h3><p className="doux">{X.codes}</p>
      <div className="codes">{noms.map((n, k) => <input key={n} type="password" autoComplete="off" placeholder={`${X.code} ${k + 1}`} aria-label={`${X.code} ${k + 1}`} value={codes[n] ?? ""} onChange={(e) => setCodes({ ...codes, [n]: e.target.value })} />)}</div>
      <ul>{tri.map((d) => <li key={d.id}><span>{d.raison_gel === "site_critique_quorum" ? "Couper un site vital" : "Couper un foyer"}<small>{nomCompteur(d.compteur_id)}, {quartier(d.zone)}. Accords : {d.approbations.length} sur 2</small></span>
        <button className="bouton" disabled={!pret} onClick={() => signer(d, false)}>{X.non}</button><button className="bouton" disabled={!pret} onClick={() => signer(d, true)}>{X.oui}</button></li>)}</ul>
      {demandes.length > tri.length && <p className="doux petit">{X.autres(demandes.length - tri.length)}</p>}
    </section>
  );
}
