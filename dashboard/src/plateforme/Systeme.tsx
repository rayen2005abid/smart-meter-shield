import { useEffect, useMemo, useState } from "react";
import type { Essai, EssaiMesures, EssaiOrdres, Trace } from "./donnees";
import { Icone, type NomIcone } from "./Icones";
import { dec, nb, nomCompteur, quartier, SYSTEME as X } from "./textes";

/* L'architecture complète, en marche. Rien n'est scénarisé : l'étape d'arrêt et les valeurs viennent de la passerelle. */
const Y = 222, DEPART = 165, FIN = 1046, PORTES = [326, 438, 550, 662, 774], ICONES_PORTES: NomIcone[] = ["cle", "heure", "numero", "hopital", "rythme"];
const VITESSE = 380, ENVOI = 6; // unités par seconde ; secondes à l'écran pour toute l'attaque
type Suivi = "tout" | "normal" | "passe" | "arrete";
type Piece = keyof typeof X.pieces;
type Ton = "ok" | "stop" | "signale";
interface Etape { p: Piece; x: number; y: number; titre: string; texte: string; valeur?: string; ton?: Ton }

const calme = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const lancement = (e: EssaiOrdres, t: number) => (e.nb_ordres < 2 ? 0 : (t / 1000 / e.attaque.duree_s) * ENVOI);
const versPorte = (k: number) => (PORTES[k] - DEPART) / VITESSE, TRAVERSEE = (FIN - DEPART) / VITESSE;
const controle = (k: number) => `c${k}` as Piece;

function etapesOrdre(o: Trace, suivi: Suivi, e: EssaiOrdres): Etape[] {
  const cible = nomCompteur(o.compteur), pirate = suivi !== "normal";
  const l: Etape[] = [{ p: pirate ? "pirate" : "operateur", x: DEPART, y: pirate ? Y : 92, titre: pirate ? "Le pirate envoie un ordre" : "Un opérateur envoie un ordre", texte: pirate ? X.envoi[e.attaque.type] : X.envoiNormal, valeur: `${o.coupe ? "Couper" : "Rallumer"} : ${cible}` }];
  o.valeurs.forEach((valeur, k) => { const arret = k === o.etape; l.push({ p: controle(k), x: PORTES[k], y: Y, titre: X.questions[k], texte: arret ? X.non[k] : X.oui[k], valeur, ton: arret ? (o.passe ? "signale" : "stop") : "ok" }); });
  if (o.passe) l.push(
    { p: "relais", x: 874, y: Y, titre: o.etape < 5 ? "Signalé, mais transmis" : "L'ordre est transmis", texte: o.etape < 5 ? X.observe : X.transmis, ton: o.etape < 5 ? "signale" : "ok" },
    { p: "compteurs", x: FIN, y: Y, titre: o.coupe ? "Le compteur coupe le courant" : "Le compteur rallume le courant", texte: pirate ? X.rate : X.normalFin, valeur: cible, ton: pirate ? "stop" : "ok" });
  else l.push({ p: "reponse", x: PORTES[o.etape], y: Y + 56, titre: "L'ordre n'atteint pas le compteur", texte: o.decision === "gele" ? X.gele : X.rejete, valeur: `${cible} : aucun changement`, ton: "ok" });
  return l;
}

function etapesMesures(e: EssaiMesures): Etape[] {
  const kwh = (v: (number | null)[]) => `${nb(Math.round(v.reduce<number>((s, w) => s + (w ?? 0), 0) / 4000))} kWh sur la journée`;
  return [
    { p: "compteurs", x: FIN, y: Y, titre: "Des compteurs mentent", texte: `${nb(e.nb_vises)} compteurs annoncent ${e.attaque.part_pct} % de moins que la réalité.`, valeur: quartier(e.zone), ton: "stop" },
    { p: "bilan", x: 846, y: 352, titre: "Combien les compteurs déclarent-ils ?", texte: "Le Shield additionne tous les compteurs du quartier et ajoute les pertes normales des câbles.", valeur: kwh(e.attendu_w), ton: "ok" },
    { p: "transfo", x: FIN, y: 418, titre: "Combien d'énergie est vraiment partie ?", texte: "Le transformateur la mesure de son côté. Dans notre scénario, le pirate ne le contrôle pas.", valeur: kwh(e.fourni_w), ton: "ok" },
    { p: "bilan", x: 846, y: 418, titre: "Les deux totaux sont-ils d'accord ?", texte: e.par_bilan ? "Non. De l'énergie est consommée sans être déclarée." : "L'écart reste dans les variations habituelles.", valeur: `Écart ${dec(e.ecart_pct)} %, alerte au-delà de ${dec(e.seuil_pct)} %`, ton: e.par_bilan ? "stop" : "ok" },
    { p: "bilan", x: 738, y: 326, titre: "Qui a changé d'habitude ?", texte: "Chaque compteur est comparé à ses voisins, puis à sa propre habitude.", valeur: `${nb(e.nb_vrais)} menteurs trouvés sur ${nb(e.nb_vises)}${e.nb_faux ? `, ${nb(e.nb_faux)} honnêtes désignés à tort` : ""}`, ton: e.nb_vrais ? "stop" : "ok" },
    { p: "reponse", x: 362, y: 326, titre: "Que fait le Shield ?", texte: e.enseignement.texte, valeur: `État : ${e.reponse}`, ton: e.detecte ? "stop" : "ok" },
    ...(e.detecte ? [{ p: "equipe" as Piece, x: DEPART, y: 388, titre: "L'équipe est prévenue", texte: "Le Shield désigne des suspects, mais ne coupe personne. Quelqu'un vérifie sur place.", ton: "ok" as const }] : []),
  ];
}

export function Systeme({ essai, occupe, suite }: { essai: Essai | null; occupe: boolean; suite: () => void }) {
  const ordres = essai?.genre === "ordres" ? essai : null, mesures = essai?.genre === "mesures" ? essai : null;
  const [suivi, setSuivi] = useState<Suivi>(ordres && ordres.nb_ordres < 5 && ordres.exemples.arrete ? "arrete" : "tout");
  const [t, setT] = useState(0), [rang, setRang] = useState(0), [joue, setJoue] = useState(!calme()), [tour, setTour] = useState(0), [piece, setPiece] = useState<Piece | null>(null);
  const foule = !!ordres && suivi === "tout", trace = ordres && suivi !== "tout" ? ordres.exemples[suivi] : null, duree = ENVOI + TRAVERSEE + 0.5;
  const etapes = useMemo(() => (mesures ? etapesMesures(mesures) : ordres && trace ? etapesOrdre(trace, suivi, ordres) : []), [mesures, ordres, trace, suivi]);

  useEffect(() => {
    if (!foule) return;
    if (calme()) { setT(duree); return; }
    const debut = performance.now(); let image = 0;
    const pas = () => { const s = (performance.now() - debut) / 1000; setT(Math.min(s, duree)); if (s < duree) image = requestAnimationFrame(pas); };
    pas(); return () => cancelAnimationFrame(image);
  }, [foule, duree, tour]);
  useEffect(() => {
    if (!joue || piece || !etapes.length || rang >= etapes.length - 1) return;
    const m = setTimeout(() => setRang(rang + 1), 2800); return () => clearTimeout(m);
  }, [joue, rang, etapes, piece]);

  const suivre = (s: Suivi) => { setSuivi(s); setRang(0); setPiece(null); setJoue(!calme()); setTour((n) => n + 1); };
  const aller = (n: number) => { setPiece(null); setJoue(false); setRang(Math.max(0, Math.min(etapes.length - 1, n))); };

  // Toute l'attaque : positions et compteurs déduits du temps écoulé.
  const arretes = [0, 0, 0, 0, 0], signales = [0, 0, 0, 0, 0], points: { x: number; y: number; o: number; c: string; k: number }[] = [];
  let livres = 0;
  if (foule) ordres.evenements.forEach((e, k) => {
    const s = t - lancement(ordres, e.t); if (s < 0) return;
    const y = Y + ((k * 7) % 5 - 2) * 2.6, stop = e.avec ? -1 : e.etape, marque = e.avec && e.etape < 5 ? e.etape : -1;
    if (marque >= 0 && s >= versPorte(marque)) signales[marque]++;
    if (stop >= 0 && s >= versPorte(stop)) { arretes[stop]++; const c = (s - versPorte(stop)) / 0.4; if (c < 1) points.push({ x: PORTES[stop], y: y + c * 44, o: 1 - c * 0.7, c: "", k }); return; }
    if (s >= TRAVERSEE) { livres++; return; }
    points.push({ x: DEPART + s * VITESSE, y, o: 1, c: marque >= 0 && s >= versPorte(marque) ? "signale" : "", k });
  });
  const etape = piece ? undefined : etapes[rang], actif = piece ?? etape?.p;
  const ton = (p: Piece): string => {
    if (foule) { const k = p[0] === "c" && p.length === 2 ? Number(p[1]) : -1; return k >= 0 ? (arretes[k] ? "stop" : signales[k] ? "signale" : "") : p === "pirate" || p === "compteurs" && livres ? "stop" : ""; }
    if (ordres && p === "pirate" && suivi !== "normal") return "stop";
    let r = ""; etapes.forEach((e, i) => { if (e.p === p && i <= rang) r = e.ton ?? ""; }); return r;
  };
  const dernier = ordres?.etats.filter((e) => !foule || t >= lancement(ordres, e.t) + versPorte(4)).at(-1);
  const etat = mesures ? (rang >= 5 ? mesures.reponse : "Normal") : ordres && (foule || (suivi === "arrete" && rang >= etapes.length - 1)) ? dernier?.libelle ?? "Normal" : "Normal";
  const tuile = (p: Piece, icone: NomIcone, x: number, y: number, l: number, h: number, titre: string, sous?: string) => (
    <g className={`tuile ${ton(p)} ${actif === p ? "vue" : ""}`} role="button" tabIndex={0} aria-label={titre} onClick={() => setPiece(p)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setPiece(p); } }}>
      <rect x={x - l / 2} y={y - h / 2} width={l} height={h} rx="8" /><Icone nom={icone} x={x - (h > 118 ? 28 : 25)} y={y - h / 2 + 10} taille={h > 118 ? 56 : 50} />
      <text x={x} y={y + h / 2 - (sous ? 28 : 13)}>{titre}</text>{sous && <text x={x} y={y + h / 2 - 9} className="sous">{sous}</text>}</g>);
  const mesure = (d: string, s: number) => [0, 1, 2].map((k) => <circle key={k} r="5" className="mesure"><animateMotion dur={`${s}s`} begin={`${(-s * k) / 3}s`} repeatCount="indefinite" path={d} /></circle>);

  return (
    <div className="systeme">
      <div className="plan">
        {ordres && <div className="choix" role="group" aria-label={X.choix}>{(["tout", "normal", "passe", "arrete"] as const).filter((s) => s === "tout" || ordres.exemples[s]).map((s) => (
          <button key={s} type="button" aria-pressed={suivi === s} onClick={() => suivre(s)}>{s === "arrete" && ordres.attaque.mode === "observer" ? X.suivis.signale : X.suivis[s]}</button>))}</div>}
        <div className="defile"><svg viewBox="0 0 1200 492" aria-label={X.description}>
          <rect x="262" y="8" width="576" height="476" rx="16" className="enceinte" /><text x="284" y="46" className="nomShield">Smart Meter Shield</text>
          <g className={`etatShield ${etat === "Normal" ? "" : "alarme"}`}><rect x="654" y="22" width="166" height="34" rx="6" /><text x="737" y="45">{etat}</text></g>
          <path d="M160 92 H212 V222" className="tuyau fin" /><path d="M160 222 H1050" className="tuyau" />
          <path d="M1050 262 H1000 M940 278 V352 H815" className="lien" /><path d="M1050 418 H815" className="lien" /><path d="M665 388 H435 M265 388 H160" className="lien alerte" />
          {mesure("M940 278 V352 H842", 4)}{mesure("M1046 418 H842", 4)}
          {foule || !etapes.length ? null : <circle cx={etape?.x} cy={etape?.y} r="0" />}
          {tuile("operateur", "operateur", 95, 92, 134, 112, "Opérateur")}{tuile("pirate", "pirate", 95, 222, 134, 112, "Pirate")}{tuile("equipe", "equipe", 95, 388, 134, 124, "Équipe", "décide et vérifie")}
          {PORTES.map((x, k) => <g key={x}><path d={`M${x} 182 V212`} className="pied" />{tuile(controle(k), ICONES_PORTES[k], x, 126, 100, 108, X.portes[k])}
            {foule && (arretes[k] || signales[k]) ? <text x={x} y={Y + 64} className={`compte ${arretes[k] ? "" : "signale"}`}>{nb(arretes[k] || signales[k])} {arretes[k] ? "arrêtés" : "signalés"}</text> : null}</g>)}
          {tuile("relais", "relais", 940, 222, 124, 112, "Relais")}{tuile("compteurs", "maison", 1118, 222, 136, 124, "Compteurs", foule ? `${nb(livres)} ${livres > 1 ? "ordres reçus" : "ordre reçu"}` : "1 000 foyers et sites")}{tuile("transfo", "transfo", 1118, 418, 136, 124, "Transformateur", "énergie fournie")}
          {tuile("reponse", "alerte", 362, 388, 160, 124, "Réponse", "alerter, bloquer")}{tuile("journal", "journal", 550, 388, 160, 124, "Journal scellé", ordres ? `${nb(ordres.journal.lignes)} lignes écrites` : "tout est écrit")}{tuile("bilan", "balance", 738, 388, 160, 124, "Bilan d'énergie", "fourni = déclaré ?")}
          {points.map((p) => <circle key={p.k} cx={p.x} cy={p.y} r="7" opacity={p.o} className={`ordre ${p.c}`} />)}
          {etape && <g className={`paquet ${suivi === "normal" && ordres ? "sain" : ""}`} style={{ transform: `translate(${etape.x}px, ${etape.y}px)` }}><rect x="-19" y="-13" width="38" height="26" rx="4" /><path d="M-19 -11 0 4 19 -11" /></g>}
        </svg></div>
        <p className="cles"><i className="o" />{X.cleOrdre}<i className="m" />{X.cleMesure}<i className="a" />{X.cleAlerte}</p>
      </div>

      <aside className="recitSysteme" aria-live="polite">
        {piece ? <><p className={`tag ${X.pieces[piece].etat}`}>{X.etats[X.pieces[piece].etat]}</p><h2>{X.pieces[piece].titre}</h2><p>{X.pieces[piece].texte}</p><p className="doux">{X.pieces[piece].technique}</p><div className="actions"><button className="bouton" type="button" onClick={() => setPiece(null)}>Fermer</button></div></>
          : !essai ? <><h2>{occupe ? "Calcul en cours…" : X.inviteTitre}</h2><p>{X.invite}</p><p>{X.aidePieces}</p></>
          : foule ? <><h2>{nb(ordres.nb_ordres)} ordres envoyés</h2>
            <p className="grands"><span className="stop"><b>{nb(ordres.avec.ordres_passes)}</b>transmis</span><span className={ordres.attaque.mode === "observer" ? "signale" : "ok"}><b>{nb(ordres.nb_refuses)}</b>{ordres.attaque.mode === "observer" ? "signalés" : "arrêtés"}</span></p>
            <p>{ordres.enseignement.texte}</p><div className="actions">{ordres.exemples.arrete && <button className="bouton fort" type="button" onClick={() => suivre("arrete")}>Suivre un ordre</button>}<button className="bouton" type="button" onClick={() => suivre("tout")}>Revoir</button></div></>
          : etape && <><p className="doux">Étape {rang + 1} sur {etapes.length}</p><h2>{etape.titre}</h2><p>{etape.texte}</p>{etape.valeur && <p className={`valeur ${etape.ton ?? ""}`}>{etape.valeur}</p>}
            <div className="actions"><button className="bouton" type="button" disabled={rang === 0} onClick={() => aller(rang - 1)}>Précédent</button>{rang < etapes.length - 1 ? <button className="bouton fort" type="button" onClick={() => aller(rang + 1)}>Suivant</button> : <button className="bouton fort" type="button" onClick={suite}>Et après ?</button>}</div>
            {rang < etapes.length - 1 && <button className="lien" type="button" onClick={() => setJoue(!joue)}>{joue ? "Mettre en pause" : "Lecture automatique"}</button>}</>}
      </aside>
    </div>
  );
}
