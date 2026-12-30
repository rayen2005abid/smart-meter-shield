import { useState, type ReactNode } from "react";
import type { Essai } from "./donnees";
import { Icone, type NomIcone } from "./Icones";
import { dureeTexte, nb, nomCompteur, quartier, SUITE as X } from "./textes";

type Choix = "refuser" | "accorder" | "attendre";
const Carte = ({ icone, titre, children }: { icone: NomIcone; titre: string; children: ReactNode }) => <li><Icone nom={icone} /><h3>{titre}</h3>{children}</li>;

/** Après l'attaque : ce que l'équipe voit et décide. Les issues ont été réellement jouées sur des copies du réseau. */
export function Suite({ essai }: { essai: Essai | null }) {
  const [choix, setChoix] = useState<Choix | null>(null);
  if (!essai) return <p className="videEtape">{X.invite}</p>;
  if (essai.genre === "mesures") return (
    <ol className="suite trois">
      <Carte icone="alerte" titre="1. L'équipe est prévenue"><p>{essai.detecte ? <>Le Shield passe en <b>{essai.reponse.toLowerCase()}</b> pour le quartier {quartier(essai.zone)}.</> : "Aucune alerte : ce mensonge est trop petit pour être vu."}</p></Carte>
      <Carte icone="menteur" titre="2. Des suspects, avec les raisons"><p><b className="gros">{nb(essai.designes.length)}</b> compteurs à vérifier{essai.nb_faux ? `, dont ${nb(essai.nb_faux)} honnêtes` : ""}.</p>{essai.designes.length > 0 && <p className="doux">{essai.designes.slice(0, 4).map(nomCompteur).join(", ")}{essai.designes.length > 4 ? "…" : ""}</p>}</Carte>
      <Carte icone="equipe" titre="3. Une personne va voir"><p>Le Shield ne coupe jamais un foyer soupçonné. Une vérification sur place décide.</p></Carte>
    </ol>);
  const { accord, etat, retour_min, rapport } = essai.suite, observe = essai.attaque.mode === "observer", cible = accord && (accord.critique ? `${accord.critique === "hopital" ? "l'hôpital" : "la station de pompage"}` : `le ${nomCompteur(accord.compteur).toLowerCase()}`);
  const telecharger = () => { const u = URL.createObjectURL(new Blob([rapport], { type: "text/markdown;charset=utf-8" })), a = document.createElement("a"); a.href = u; a.download = "rapport-incident.md"; a.click(); setTimeout(() => URL.revokeObjectURL(u), 1000); };
  return (
    <ol className="suite">
      <Carte icone="alerte" titre="1. L'alerte">{essai.arret ? <><p><b className="gros">{essai.arret.t === 0 ? "1er ordre" : dureeTexte(Math.round(essai.arret.t / 100) / 10)}</b>{essai.arret.t === 0 ? "suffit pour réagir" : "pour réagir"}</p><p>État du Shield : <b>{etat}</b></p></> : <p>Rien d'anormal n'a été vu.</p>}</Carte>
      <Carte icone="attente" titre={accord ? "2. Les ordres attendent" : "2. Les ordres"}>{accord ? <p><b className="gros">{nb(accord.geles)}</b>{accord.geles > 1 ? "ordres gelés. Aucun ne part" : "ordre gelé. Il ne part pas"} sans l'accord de deux personnes.</p> : observe ? <p><b className="gros">{nb(essai.nb_refuses)}</b>ordres signalés. Rien n'est bloqué : le Shield observe seulement.</p> : <p><b className="gros">{nb(essai.nb_refuses)}</b>ordres refusés tout de suite. Ils sont faux : personne n'a besoin de décider.</p>}</Carte>
      <Carte icone="equipe" titre="3. À vous de décider">{accord ? <>
        <p>L'ordre demande de couper {cible}. Que font les deux personnes ?</p>
        <div className="decision">{(["refuser", "accorder", "attendre"] as const).map((c) => <button key={c} type="button" className="bouton" aria-pressed={choix === c} onClick={() => setChoix(c)}>{X.choix[c]}</button>)}</div>
        {choix && <p className={`valeur ${accord.issues[choix].change ? "stop" : "ok"}`} role="status">{X.issues[choix](accord.expiration_s)}{accord.issues[choix].change ? " Le compteur est coupé." : " Le compteur ne change pas."}</p>}</> : <p>Rien à approuver cette fois. L'équipe lit l'alerte et cherche d'où vient l'attaque.</p>}</Carte>
      <Carte icone="journal" titre="4. La preuve"><p><b className="gros">{nb(essai.journal.lignes)}</b>lignes au journal, {essai.journal.intact ? "vérifiées intactes" : "ALTÉRÉES"}.</p><p className="doux">Empreinte {essai.journal.empreinte.slice(0, 10)}… : changer une ligne changerait ce code.</p></Carte>
      <Carte icone="rapport" titre="5. Le rapport et le calme"><p>Le rapport d'incident pour l'ANCS est prérempli. Une personne le relit avant l'envoi.</p><button type="button" className="bouton" onClick={telecharger}>Télécharger le rapport</button><p>{retour_min ? <>Sans nouvelle attaque, retour à la normale en <b>{nb(retour_min)} min</b>.</> : "Le Shield est resté en état normal."}</p></Carte>
    </ol>
  );
}
