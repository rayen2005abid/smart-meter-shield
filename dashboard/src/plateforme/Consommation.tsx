import { useEffect, useMemo, useRef, useState } from "react";
import { Courbe } from "./Courbe";
import type { Monde } from "./donnees";
import { Icone } from "./Icones";
import { dec, heureTexte, kw, nb, nomCompteur, quartier, T, watts } from "./textes";

// Une seule teinte, du clair (peu) au foncé (beaucoup).
const RAMPE = [[250, 246, 236], [255, 222, 150], [246, 170, 48], [196, 92, 20], [92, 34, 14]], MAX = 1500, D = T.donnees;
const couleur = (w: number) => { const k = Math.min(1, w / MAX) * (RAMPE.length - 1), a = Math.min(RAMPE.length - 2, Math.floor(k)); return RAMPE[a].map((c, j) => c + (RAMPE[a + 1][j] - c) * (k - a)); };
const kwh = (v: (number | null)[]) => v.reduce<number>((s, w) => s + (w ?? 0), 0) / 4000;

export function Consommation({ monde }: { monde: Monde }) {
  const toile = useRef<HTMLCanvasElement>(null), n = monde.compteurs.length;
  const [vise, setVise] = useState<{ i: number; p: number; x: number; y: number } | null>(null), [choix, setChoix] = useState(() => monde.compteurs.findIndex((c) => !c.critique && c.zone === "zone-1"));
  const date = useMemo(() => new Date(`${monde.date}T12:00:00`).toLocaleDateString("fr-FR", { dateStyle: "full" }), [monde.date]);
  const ville = useMemo(() => monde.zones[0].somme_w.map((_, p) => monde.zones.reduce((s, z) => s + z.somme_w[p], 0)), [monde]), pic = ville.indexOf(Math.max(...ville));
  useEffect(() => {
    const x = toile.current!.getContext("2d")!, im = x.createImageData(96, n);
    monde.charge_w.forEach((l, i) => l.forEach((w, p) => im.data.set([...couleur(w), 255], (i * 96 + p) * 4))); x.putImageData(im, 0, 0);
  }, [monde, n]);
  const viser = (e: React.PointerEvent | React.MouseEvent) => { const b = toile.current!.getBoundingClientRect(); return { i: Math.max(0, Math.min(n - 1, Math.floor(((e.clientY - b.top) / b.height) * n))), p: Math.max(0, Math.min(95, Math.floor(((e.clientX - b.left) / b.width) * 96))), x: e.clientX - b.left, y: e.clientY - b.top }; };
  const c = monde.compteurs[choix], v = monde.charge_w[choix];
  const moyenne = useMemo(() => { const f = monde.charge_w.filter((_, k) => monde.compteurs[k].zone === c.zone && !monde.compteurs[k].critique); return v.map((_, p) => f.reduce((s, l) => s + l[p], 0) / f.length); }, [monde, c, v]);

  return (
    <main className="pageClaire">
      <h1>{D.titre}</h1>
      <ol className="origines">{D.etapes.map((e) => <li key={e.titre}><Icone nom={e.icone} /><div><span className={`tag ${e.tag}`}>{D[e.tag]}</span><h2>{e.titre}</h2><p>{e.texte}</p></div></li>)}</ol>
      <p className="doux">{D.jour} : {date}. <a href={D.sourceUrl} target="_blank" rel="noreferrer">{D.source}</a></p>

      <section className="villeJour"><div><h2>Toute la ville, sur 24 heures</h2><p className="gros">{nb(kwh(ville))} kWh</p><p>consommés dans la journée. Le pic arrive à <b>{heureTexte(pic)}</b>, avec {kw(ville[pic] / 1000)}.</p></div>
        <Courbe titre="Consommation de la ville" haut={150} repere={pic} format={(w) => kw(w / 1000)} series={[{ nom: "Consommation des 1 000 compteurs", valeurs: ville, couleur: "#b87400", epaisse: true, aire: true }]} /></section>

      <section><h2>Par quartier : l'énergie fournie doit correspondre à l'énergie déclarée</h2><p className="doux">Quand tout va bien, les deux courbes se suivent. Un petit écart est normal : ce sont les pertes dans les câbles. Les petits trous sont des mesures perdues, simulées elles aussi.</p>
        <div className="quatre">{monde.zones.map((z) => <article key={z.id}><h3>{quartier(z.id)}</h3><p className="gros">{nb(kwh(z.somme_w))} kWh</p><Courbe titre={`Énergie de ${quartier(z.id)}`} haut={90} format={(w) => kw(w / 1000)} series={[{ nom: "Fournie", valeurs: z.transformateur_w, couleur: "#1f5fbf" }, { nom: "Déclarée", valeurs: z.somme_w, couleur: "#b87400" }]} /></article>)}</div></section>

      <section className="mille"><div><h2>Les 1 000 compteurs d'un seul coup d'œil <span className="tag simule">{D.simule}</span></h2><p className="doux">{D.grille}. {D.aide}</p>
        <div className="corpsGrille"><div className="lignes">{monde.zones.map((z) => <span key={z.id} style={{ flex: z.nb }}>{quartier(z.id)}</span>)}</div>
          <div className="image"><canvas ref={toile} width={96} height={n} role="img" aria-label={D.grille} onPointerMove={(e) => setVise(viser(e))} onPointerLeave={() => setVise(null)} onClick={(e) => setChoix(viser(e).i)} />
            <i className="curseur" style={{ top: `calc((100% - 24px) * ${(choix + 0.5) / n})` }} />
            {vise && <p className="bulle" style={{ left: Math.max(90, vise.x), top: vise.y }}>{nomCompteur(monde.compteurs[vise.i].id)}, {heureTexte(vise.p)}<b>{watts(monde.charge_w[vise.i][vise.p])}</b></p>}
            <div className="axe" aria-hidden="true"><span>0 h</span><span>6 h</span><span>12 h</span><span>18 h</span><span>24 h</span></div></div></div>
        <p className="echelle"><span>{D.faible}</span><i /><span>{D.fort}</span></p></div>
        <article className="ficheCompteur" aria-live="polite"><Icone nom={c.critique === "hopital" ? "hopital" : "compteur"} /><h3>{c.critique ? T.supervision[c.critique as "hopital"] : nomCompteur(c.id)}</h3><p className="doux">{quartier(c.zone)}</p><p className="gros">{dec(kwh(v))} kWh</p><p>sur la journée</p>
          <Courbe titre={`Consommation de ${nomCompteur(c.id)}`} haut={150} format={watts} series={[{ nom: "Ce compteur", valeurs: v, couleur: "#b87400", epaisse: true, aire: true }, ...(c.critique ? [] : [{ nom: "Foyer moyen du quartier", valeurs: moyenne, couleur: "#1f5fbf" }])]} />
          <div className="actions"><button className="bouton" onClick={() => setChoix(monde.compteurs.findIndex((x) => x.critique === "hopital"))}>Voir l'hôpital</button><button className="bouton" onClick={() => setChoix(Math.floor(Math.random() * n))}>Au hasard</button></div></article></section>
    </main>
  );
}
