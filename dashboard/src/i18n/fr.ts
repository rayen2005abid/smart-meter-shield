// Tous les textes de l'interface, centralisés. Dates et nombres au format fr-FR.
export const fr = {
  appNomArabe: "درع العدّاد الذكي",
  entete: {
    defi: "Critical Infrastructure Defense Challenge 2027 · SUP'COM",
    isole: "Environnement isolé",
    synthetique: "Courbes de consommation réelles (Laâyoune, Maroc). Réseau, foyers et attaques simulés.",
    zones: "Quatre zones pilotes inspirées du déploiement de la STEG.",
  },
  appNom: "Smart Meter Shield",
  appBaseline: "Passerelle de défense du réseau électrique intelligent",
  horloge: "Temps simulé",
  etats: {
    NORMAL: "Normal",
    SURVEILLANCE: "Surveillance",
    ALERTE: "Alerte",
    CONFINEMENT: "Confinement",
  } as Record<string, string>,
  etatsExplication: {
    NORMAL: "Tous les ordres valides passent.",
    SURVEILLANCE: "Activité inhabituelle observée : les ordres sont suivis de près.",
    ALERTE: "Menace probable : les ordres sensibles sont examinés.",
    CONFINEMENT: "Seuls les ordres approuvés par quorum sont transmis.",
  } as Record<string, string>,
  carte: {
    titre: "Quartier surveillé",
    alimentes: "alimentés",
    coupes: "coupés",
    legendeAllume: "Compteur alimenté",
    legendeEteint: "Compteur coupé",
    legendeGel: "Ordre gelé",
    legendeRejet: "Ordre rejeté",
    hopital: "Hôpital",
    pompage: "Station de pompage",
    transformateur: "Transformateur",
    concentrateur: "Concentrateur",
    zone: "Quartier",
    zones: ["La Marsa", "Sousse", "Sfax", "Béja"],
  },
  console: {
    titre: "Simuler une attaque",
    lancer: "Lancer",
    enCours: "Simulation en cours",
    reinitialiser: "Réinitialiser",
    reinitialiserAide: "Remet le réseau sous tension et l'état à Normal",
    resultat: "Résultat",
    attendu: "Résultat attendu",
    reussi: "Le bouclier a tenu",
    echec: "Le bouclier n'a pas tenu",
    aucunResultat: "Choisissez une attaque pour voir comment le bouclier réagit.",
  },
  scenariosCourts: {
    S1: "Mauvaise clé",
    S2: "Rejeu d'un ordre",
    S3: "Rafale de coupures",
    S4: "Hôpital et pompage",
    S5: "Mesures faussées",
    S6: "Concentrateur figé",
  } as Record<string, string>,
  quorum: {
    titre: "Ordres à approuver",
    vide: "Aucun ordre en attente. Les ordres gelés apparaissent ici.",
    approuver: "Approuver",
    approuve: "Approuvé",
    refuser: "Refuser",
    sur: "sur",
    approbationsRequises: "approbations distinctes requises",
    retractation: "Délai de rétractation en cours",
    avancer: "Avancer le temps",
    plus2s: "+ 2 s",
    plus1min: "+ 1 min",
    cible: "Cible",
    motif: "Motif",
  },
  plans: {
    titre: "Plans de travaux",
    aide: "Coupures nombreuses mais légitimes : approuvées une seule fois, à l'avance, par deux personnes.",
    zone: "Zone",
    nombre: "Compteurs",
    heures: "Heures",
    proposer: "Proposer",
    actif: "Approuvé",
    attente: "En attente",
  },
  terrain: { relie: "Concentrateurs reliés", coupe: "Concentrateurs injoignables" },
  flux: {
    titre: "Journal des décisions",
    vide: "En attente d'événements. Lancez une attaque ou laissez passer le trafic normal.",
    tous: "Tout",
    bloques: "Bloqués",
    acceptes: "Acceptés",
    alertes: "Alertes",
    reprise: "Ordres reçus",
  },
  decisions: {
    accepte: "Accepté",
    rejete: "Rejeté",
    gele: "Gelé",
    quarantaine: "Quarantaine",
  } as Record<string, string>,
  journal: {
    titre: "Intégrité du journal",
    verifier: "Vérifier l'intégrité",
    verification: "Vérification en cours",
    intact: "Journal intègre",
    altere: "Journal altéré",
    entrees: "entrées",
    empreinte: "Dernière empreinte",
    rapport: "Rapport pour l'ANCS",
    recu: "Télécharger un reçu",
    recuAide: "Preuve signée à conserver ailleurs : elle révèle un journal raccourci ou réécrit",
    controlerRecu: "Contrôler un reçu",
    recuIllisible: "Reçu illisible",
    rapportAide: "Ouvre le rapport d'incident pré-rempli",
  },
  metriques: {
    titre: "Performance de la passerelle",
    ordres: "Ordres traités",
    latenceMediane: "Latence médiane",
    latenceP95: "Latence au 95e centile",
    objectif: "objectif : moins de 50 ms",
    aucune: "Aucun ordre traité pour l'instant.",
  },
  comparaison: {
    bouton: "Comparer avec et sans Shield",
    titre: "Le même assaut, avec et sans bouclier",
    sans: "Sans Shield",
    avec: "Avec Shield",
    sansDetail: "Réseau historique : tout ordre signé est exécuté",
    avecDetail: "Passerelle active : rafale gelée, quartier alimenté",
    lancer: "Rejouer l'assaut",
    fermer: "Fermer",
    indisponible:
      "Mode démonstration non autorisé. Relancez le serveur avec SMS_MODE_DEMO=1 (voir demo.ps1).",
    enCours: "Assaut en cours",
    coupesSans: "compteurs coupés",
    nonAutorise: "Comparaison indisponible",
  },
  presentation: { activer: "Mode présentation", quitter: "Quitter la présentation" },
  connexion: {
    connecte: "Connecté au bouclier",
    deconnecte: "Connexion perdue, nouvelle tentative",
    erreurApi: "Impossible de joindre l'API. Lancez-la avec « python -m api ».",
  },
  niveaux: { 0: "Passerelle", 1: "Authenticité", 2: "Disjoncteur", 3: "Statistique" } as Record<number, string>,
  nombre: new Intl.NumberFormat("fr-FR"),
};

export function formaterTemps(ms: number): string {
  const total = Math.floor(ms / 1000);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${pad(h)}:${pad(m)}:${pad(s)}`;
}

export function formaterMs(ms: number): string {
  return `${new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 }).format(ms)} ms`;
}

export const libellesRaisonGel: Record<string, string> = {
  site_critique_quorum: "Site critique : l'approbation de deux personnes est exigée",
  rafale_detectee: "Rafale d'ordres anormale",
  confinement_quorum_requis: "Confinement : approbation exigée",
  limite_cumulee: "Limite de coupures sans approbation atteinte",
};

export const libellesVerification: Record<string, string> = {
  tous_les_ordres_rejetes: "Tous les ordres sont rejetés",
  aucun_compteur_affecte: "Aucun compteur affecté",
  reponse_escaladee: "La réponse s'est durcie",
  ordre_d_origine_accepte: "L'ordre d'origine est passé",
  tous_les_rejeux_rejetes: "Tous les rejeux sont rejetés",
  aucun_effet_supplementaire: "Aucun effet supplémentaire",
  gel_en_moins_de_2_s: "Gel en moins de 2 secondes",
  alerte_en_moins_de_2_s: "Alerte en moins de 2 secondes",
  quartier_reste_alimente: "Le quartier reste alimenté",
  confinement_actif: "Confinement actif",
  tous_les_ordres_geles: "Tous les ordres sont gelés",
  intrus_ne_peut_pas_approuver: "Un intrus ne peut pas approuver",
  un_approbateur_ne_suffit_pas: "Un seul approbateur ne suffit pas",
  sites_critiques_alimentes: "Les sites critiques restent alimentés",
  bilan_energie_detecte_le_bon_quartier: "Le bilan d'énergie désigne le bon quartier",
  raison_explicable: "La raison est explicable",
  concentrateur_detecte: "Concentrateur détecté",
  mis_en_quarantaine: "Concentrateur mis en quarantaine",
  ordres_non_livres: "Plus aucun ordre ne l'atteint",
};
