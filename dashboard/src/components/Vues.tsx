import { useEffect, useState, type ReactNode } from "react";
import { api, type Inspection, type Resultats, type Surveillance } from "../lib/api";

const Carte = ({ titre, children, className = "" }: { titre: string; children: ReactNode; className?: string }) => (
  <section className={`rounded-3xl border border-filet bg-surface p-5 shadow-sm ${className}`}>
    <h2 className="titre mb-3 text-lg font-semibold text-bleu">{titre}</h2>
    {children}
  </section>
);
const Page = ({ children }: { children: ReactNode }) => <div className="min-h-0 flex-1 overflow-y-auto p-5"><div className="mx-auto max-w-6xl space-y-5">{children}</div></div>;

/* ---------------------------------------------------------------- Attaque en détail */
const CAS = [
  { id: "legitime", emoji: "✅", nom: "Ordre légitime", qui: "Un opérateur autorisé coupe un compteur.", bloque: 0, type: "Référence" },
  { id: "mauvaise_cle", emoji: "🔑", nom: "Mauvaise clé", qui: "L'attaquant fabrique un ordre sans la bonne clé.", bloque: 1, type: "Protéger" },
  { id: "rejeu", emoji: "🔁", nom: "Rejeu", qui: "L'attaquant a intercepté un vrai ordre et le renvoie.", bloque: 2, type: "Protéger" },
  { id: "perime", emoji: "⏰", nom: "Ordre périmé", qui: "Un ordre intercepté est envoyé deux minutes plus tard.", bloque: 3, type: "Protéger" },
  { id: "rafale", emoji: "⚡", nom: "Rafale", qui: "Un compte compromis envoie 40 coupures en 1,3 s.", bloque: 4, type: "Détecter et répondre" },
  { id: "lente", emoji: "🐢", nom: "Attaque lente", qui: "Une coupure toutes les 15 s pour passer inaperçu.", bloque: 4, type: "Détecter et répondre" },
  { id: "site_critique", emoji: "🏥", nom: "Site critique", qui: "Coupure d'un hôpital avec un compte valide.", bloque: 4, type: "Répondre" },
];
const ETAPES = ["Signature HMAC", "Nonce jamais vu", "Fraîcheur", "Comportement"];
// Ordre réel des contrôles : signature, fraîcheur, nonce, comportement.
const SEQUENCE = [1, 3, 2, 4];

export function VueAttaque() {
  const [cas, setCas] = useState(CAS[1]);
  const [r, setR] = useState<Inspection | null>(null);
  useEffect(() => { setR(null); let actif = true; api.inspecter(cas.id).then((x) => actif && setR(x)).catch(() => {}); return () => { actif = false; }; }, [cas]);
  const rang = SEQUENCE.indexOf(cas.bloque);
  return (
    <Page>
      <div className="flex flex-wrap gap-2">
        {CAS.map((c) => (
          <button key={c.id} type="button" onClick={() => setCas(c)} aria-pressed={c.id === cas.id}
            className={`rounded-2xl border-2 px-4 py-2 text-sm font-bold ${c.id === cas.id ? "border-bleu bg-bleu-doux" : "border-filet bg-surface"}`}>
            <span aria-hidden className="mr-1.5">{c.emoji}</span>{c.nom}
          </button>
        ))}
      </div>
      <Carte titre={`${cas.emoji} ${cas.nom} · ${cas.type}`}>
        <p className="mb-4">{cas.qui}</p>
        <ol className="grid gap-3 sm:grid-cols-4">
          {SEQUENCE.map((etape, i) => {
            const stop = rang === i, saute = rang >= 0 && i > rang;
            return (
              <li key={etape} className={`rounded-2xl p-3 text-center ${stop ? "bg-sans ring-2 ring-confinement" : saute ? "bg-surface-haut opacity-50" : "bg-avec"}`}>
                <p className="text-2xl" aria-hidden>{stop ? "🛑" : saute ? "⏸️" : "💚"}</p>
                <p className="font-bold">{ETAPES[etape - 1]}</p>
                <p className="text-sm text-doux">{stop ? "Bloqué ici" : saute ? "Non atteint" : "Réussi"}</p>
              </li>
            );
          })}
        </ol>
        {r && <p className="titre mt-4 text-center text-xl font-semibold" role="status">{r.libelle}</p>}
      </Carte>
      {r ? (
        <div className="grid gap-5 lg:grid-cols-2">
          <Carte titre="📨 L'ordre envoyé">
            <dl className="space-y-1 text-sm">
              {Object.entries(r.ordre).map(([k, v]) => (
                <div key={k} className="flex gap-3"><dt className="w-32 shrink-0 font-bold text-doux">{k}</dt><dd className="break-all font-mono">{v}</dd></div>
              ))}
            </dl>
            <p className="mt-3 text-sm font-bold text-doux">Octets signés (format fixe)</p>
            <p className="break-all rounded-xl bg-surface-haut p-2 font-mono text-xs">{r.octets_signes}</p>
          </Carte>
          <Carte titre="🛡️ La décision">
            <dl className="space-y-1 text-sm">
              {Object.entries({ "décision": r.decision, "code de raison": r.raison, "ordres envoyés": r.ordres_envoyes, "compteurs coupés au total": r.compteurs_coupes, ...r.details }).map(([k, v]) => (
                <div key={k} className="flex gap-3"><dt className="w-48 shrink-0 font-bold text-doux">{k}</dt><dd className="break-all font-mono">{String(v)}</dd></div>
              ))}
            </dl>
          </Carte>
        </div>
      ) : <p className="text-doux">Simulation en cours…</p>}
    </Page>
  );
}

/* ---------------------------------------------------------------- Architecture */
const Bloc = ({ emoji, titre, texte, statut, fort }: { emoji: string; titre: string; texte: string; statut: string; fort?: boolean }) => (
  <div className={`flex-1 rounded-3xl border-2 p-4 text-center ${fort ? "border-bleu bg-bleu-doux" : "border-filet bg-surface"}`}>
    <p className="text-3xl" aria-hidden>{emoji}</p>
    <p className="titre font-semibold">{titre}</p>
    <p className="text-sm text-doux">{texte}</p>
    <p className={`mt-2 inline-block rounded-full px-2.5 py-0.5 text-xs font-bold ${statut === "Prévu (pilote)" ? "bg-sans" : "bg-avec"}`}>{statut}</p>
  </div>
);
const Fleche = ({ texte }: { texte: string }) => (
  <div className="flex shrink-0 flex-col items-center justify-center text-bleu">
    <span className="respiration text-2xl" aria-hidden>➜</span><span className="text-xs font-bold">{texte}</span>
  </div>
);

function Niveau3() {
  const [s, setS] = useState<Surveillance | null>(null);
  useEffect(() => {
    const lire = () => api.surveillance().then(setS).catch(() => {});
    lire(); const t = setInterval(lire, 1500); return () => clearInterval(t);
  }, []);
  const zones = s?.historique.length ? Object.keys(s.historique[0]) : [];
  return (
    <Carte titre="📈 Niveau 3 en continu : bilan d'énergie par transformateur">
      <p className="mb-3 text-sm text-doux">Écart entre le transformateur et la somme de ses compteurs. Proche de zéro : tout va bien. Seuil d'alerte : 5 %.</p>
      <div className="mb-3 flex flex-wrap gap-2">
        {[["aucune", "Fonctionnement normal"], ["biais", "Falsifier un quartier (−30 %)"], ["muet", "Falsifier et faire taire 10 compteurs"], ["fige", "Figer un concentrateur"]].map(([id, nom]) => (
          <button key={id} type="button" onClick={() => api.injecter(id).then(setS)} aria-pressed={(s?.injection ?? "aucune") === id}
            className={`rounded-full px-4 py-1.5 text-sm font-bold ${(s?.injection ?? "aucune") === id ? "bg-bleu text-white" : "bg-bleu-doux text-bleu"}`}>{nom}</button>
        ))}
      </div>
      {!zones.length && <p className="text-doux">Préparation des mesures…</p>}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {zones.map((z) => {
          const serie = s!.historique.map((h) => h[z] ?? 0);
          const dernier = serie[serie.length - 1];
          const anormal = Math.abs(dernier) > 0.05;
          const y = (v: number) => 40 - Math.max(-0.5, Math.min(0.5, v)) * 76;
          return (
            <figure key={z} className={`rounded-2xl p-3 ${anormal ? "bg-sans" : "bg-avec"}`}>
              <figcaption className="flex justify-between text-sm font-bold"><span>{z}</span><span>{(dernier * 100).toFixed(1)} %</span></figcaption>
              <svg viewBox="0 0 188 80" className="w-full" role="img" aria-label={`Écart du transformateur ${z}`}>
                <rect x="0" y={y(0.05)} width="188" height={y(-0.05) - y(0.05)} fill="#0e8a82" opacity="0.15" />
                <polyline fill="none" stroke={anormal ? "#d7001a" : "#7c4fd0"} strokeWidth="2.5" strokeLinejoin="round"
                  points={serie.map((v, i) => `${i * 4},${y(v)}`).join(" ")} />
              </svg>
            </figure>
          );
        })}
      </div>
    </Carte>
  );
}

export function VueArchitecture() {
  return (
    <Page>
      <Carte titre="🧩 Où se place Smart Meter Shield">
        <div className="flex flex-col items-stretch gap-2 lg:flex-row">
          <Bloc emoji="🖥️" titre="Centre de contrôle" texte="Programme séparé : signe chaque ordre (HMAC-SHA256)" statut="Simulé" />
          <Fleche texte="POST /api/ordres, signé" />
          <Bloc emoji="🛡️" titre="Smart Meter Shield" texte="Authenticité, rythme, physique, quorum, journal chaîné" statut="Réalisé" fort />
          <Fleche texte="lien HTTP signé" />
          <Bloc emoji="🔌" titre="Adaptateur" texte="Traduit vers le protocole du réseau, par exemple DLMS/COSEM (à confirmer avec la STEG)" statut="Prévu (pilote)" />
          <Fleche texte="" />
          <Bloc emoji="📡" titre="Concentrateurs" texte="Programme séparé : 12 concentrateurs" statut="Simulé" />
          <Fleche texte="" />
          <Bloc emoji="🏠" titre="Compteurs" texte="1 000 compteurs, non modifiés" statut="Simulé" />
        </div>
      </Carte>
      <Carte titre="🔐 Les trois niveaux">
        <div className="grid gap-3 md:grid-cols-3">
          {[["1 · Qui parle ?", "HMAC-SHA256, clé par opérateur et zone (HKDF), nonce unique, fenêtre de 30 s", "Protéger"],
            ["2 · Que demande-t-il, à quel rythme ?", "Seuil λ + 3√λ, 20 coupures max en 10 s, 40 compteurs coupés max en 24 h sans quorum signé 2 sur 3 ; plans de travaux approuvés à l'avance", "Répondre"],
            ["3 · La physique est-elle respectée ?", "Bilan d'énergie, score z robuste, concentrateur figé, automate à 4 états", "Détecter"]].map(([t, d, v]) => (
            <div key={t} className="rounded-2xl bg-surface-haut p-4">
              <p className="titre font-semibold">{t}</p><p className="text-sm">{d}</p><p className="mt-2 text-xs font-bold text-turquoise">{v}</p>
            </div>
          ))}
        </div>
      </Carte>
      <Niveau3 />
    </Page>
  );
}

/* ---------------------------------------------------------------- Gains et résultats */
function Barres({ titre, v }: { titre: string; v: { sans_shield: number; avant: number; apres: number } }) {
  return (
    <Carte titre={titre}>
      {([["Sans Shield", v.sans_shield, "#ff8fa8"], ["Sans limites cumulées", v.avant, "#ffc46b"], ["Avec Shield", v.apres, "#5fd0b0"]] as const).map(([n, x, c]) => (
        <div key={n} className="mb-2">
          <p className="flex justify-between text-sm font-bold"><span>{n}</span><span>{x} coupés</span></p>
          <div className="h-4 rounded-full bg-surface-haut"><div className="h-4 rounded-full" style={{ width: `${(100 * x) / v.sans_shield}%`, background: c }} /></div>
        </div>
      ))}
    </Carte>
  );
}

export function VueGains() {
  const [r, setR] = useState<Resultats | null>(null);
  useEffect(() => { api.resultats().then(setR).catch(() => {}); }, []);
  if (!r) return <Page><p className="text-doux">Aucun résultat : lancer « python -m bench.campagnes ».</p></Page>;
  const chiffres = [
    [`${r.forges_bloques_pct} %`, "de 1 000 ordres falsifiés, rejoués ou périmés bloqués", "objectif 100 %"],
    [`${r.gel_rafale_ms_max} ms`, "au plus pour geler une rafale (temps simulé)", "objectif < 2 s"],
    [`${r.detection_pct["10 %"]} %`, "des falsifications de 10 % d'un quartier détectées", "objectif ≥ 90 %"],
    [`${r.fausses_alertes_pct} %`, "de fausses alertes (compteurs-jours)", "objectif < 5 %"],
    [`${r.latence_ms.p95} ms`, "de latence ajoutée (95e centile)", "objectif < 50 ms"],
  ];
  return (
    <Page>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {chiffres.map(([n, t, o]) => (
          <div key={t} className="rounded-3xl bg-bleu-doux p-4 text-center">
            <p className="titre text-3xl font-bold text-bleu">{n}</p><p className="text-sm">{t}</p><p className="mt-1 text-xs text-doux">{o}</p>
          </div>
        ))}
      </div>
      <p className="text-sm text-doux">Protocole : {r.protocole}. Détection d'un biais de 5 % : {r.detection_pct["5 %"]} %.</p>
      <div className="grid gap-5 md:grid-cols-2">
        <Barres titre="🐢 Attaque lente sur un quartier" v={r.lente} />
        <Barres titre="🌐 Rafale répartie sur 4 zones" v={r.repartie} />
      </div>
      <div className="grid gap-5 md:grid-cols-2">
        <Carte titre="🇹🇳 Réponse au cahier des charges">
          <ul className="space-y-2 text-sm">
            <li><b>Problème tunisien :</b> le déploiement du Smart Grid de la STEG (environ 5 millions d'abonnés visés d'ici 2035) ; la SONEDE dépend de l'électricité pour ses pompes.</li>
            <li><b>Cyberdéfense :</b> protéger (signatures), détecter (rythme et physique), répondre (gel, quorum, quarantaine, rapport ANCS).</li>
            <li><b>Faisable :</b> Python sur un portable, sans GPU ni cloud ni modification des compteurs.</li>
            <li><b>Données :</b> forme de la consommation mesurée dans quatre zones de Laâyoune, au Maroc (Bensalah et Hair, UCI, 2025, CC BY 4.0). Répartition entre foyers, topologie, ordres et attaques simulés.</li>
            <li><b>Éthique :</b> environnement isolé, aucun système réel.</li>
          </ul>
        </Carte>
        <Carte titre="🗺️ Déploiement envisagé">
          <ol className="space-y-2 text-sm">
            <li><b>A · Preuve de concept</b> (ce démonstrateur)</li>
            <li><b>B · Banc d'essai 2027</b> : vrais compteurs hors réseau et adaptateur de protocole</li>
            <li><b>C · Pilote</b> : observation seule, puis blocage, sur une zone équipée</li>
            <li><b>D · Généralisation</b> : redondance et supervision par le SOC</li>
          </ol>
          <p className="mt-3 text-xs text-doux">Prérequis : convention avec la STEG, avis de l'ANCS, clés détenues par la STEG.</p>
        </Carte>
      </div>
    </Page>
  );
}
