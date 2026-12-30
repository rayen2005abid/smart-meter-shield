import type { Attaque, TypeAttaque } from "./donnees";
import type { NomIcone } from "./Icones";

const f0 = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 }), f1 = new Intl.NumberFormat("fr-FR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
export const nb = (n: number) => f0.format(n);
export const kw = (n: number) => `${n < 100 ? f1.format(n) : f0.format(n)} kW`;
export const watts = (n: number) => (n >= 10_000 ? kw(n / 1000) : `${f0.format(n)} W`);
export const dec = (n: number) => f1.format(n);
export const heureTexte = (p: number) => { const m = Math.floor(p * 15) % 1440; return `${String(Math.floor(m / 60)).padStart(2, "0")} h ${String(m % 60).padStart(2, "0")}`; };
export const dureeTexte = (s: number) => (s < 60 ? `${dec(s).replace(",0", "")} s` : s < 3600 ? `${nb(s / 60)} min` : `${nb(s / 3600)} h`);
export const QUARTIERS = ["La Marsa", "Sousse", "Sfax", "Béja"];
export const quartier = (zone: string) => QUARTIERS[Number(zone.split("-")[1])] ?? zone;
export const nomCompteur = (id: string) => `Compteur ${Number(id.split("-")[1]) + 1}`;

export const T = {
  marque: "Smart Meter Shield",
  onglets: { supervision: "Supervision", laboratoire: "Laboratoire d'attaques", consommation: "Consommation", resultats: "Résultats" },
  simule: "Réseau simulé, formes de consommation réelles",
  chargement: "Préparation des 1 000 compteurs…",
  reessayer: "Réessayer",
  deconnecte: "Connexion au Shield perdue, nouvel essai en cours…",
  supervision: {
    ville3d: "La ville en 3D", villeJour: "La ville sur 24 heures",
    alimentes: "foyers et sites alimentés", consommation: "consommés en ce moment",
    aide: "Cliquez sur une maison pour ouvrir son compteur. Glissez pour tourner, molette pour zoomer.",
    lecture: "Lancer la journée", pause: "Mettre en pause", heure: "Heure de la journée",
    etats: { NORMAL: "Tout est normal", SURVEILLANCE: "Sous surveillance", ALERTE: "Alerte", CONFINEMENT: "Réseau protégé, ordres bloqués" } as Record<string, string>,
    details: {
      NORMAL: "Les ordres valides passent.", SURVEILLANCE: "Un signal suspect a été vu. Le Shield suit la situation de près.",
      ALERTE: "Plusieurs signaux suspects. L'équipe est prévenue.", CONFINEMENT: "Chaque coupure demande maintenant l'accord de deux personnes.",
    } as Record<string, string>,
    quartiers: "Les quartiers", ecart: "Écart d'énergie", toute: "Voir toute la ville",
    alertes: "Dernières alertes", aucune: "Aucune alerte. Lancez un exercice pour voir l'équipe réagir.",
    exercice: "Exercice d'équipe", exercices: { S3: "Compte volé", S4: "Hôpital visé", biais: "Compteurs menteurs" } as Record<string, string>,
    finExercice: "Terminer l'exercice", minute: "Laisser passer une minute",
    approuver: "Ordres en attente d'accord", codes: "Deux personnes signent avec leur code personnel.",
    code: "Code", oui: "Accorder", non: "Refuser", autres: (n: number) => `et ${nb(n)} autres. Sans accord, ils expirent au bout d'une minute.`,
    rapport: "Ouvrir le rapport d'incident",
    fermer: "Fermer la fiche", ville: "Voir dans la ville", maintenant: "en ce moment", jour: "sur la journée", moyenne: "Foyer moyen du quartier", ce: "Ce compteur",
    allume: "Alimenté", eteint: "Coupé", hopital: "Hôpital", pompage: "Station de pompage", foyer: "Foyer",
    origine: "La forme de la journée vient de mesures réelles. La part de ce foyer est simulée.",
  },
  donnees: {
    titre: "D'où viennent les 1 000 compteurs ?",
    reel: "Réel", simule: "Simulé", calcule: "Calculé",
    etapes: [
      { tag: "reel", icone: "oeil", titre: "4 zones mesurées", texte: "Un an de vraies mesures d'électricité à Laâyoune, au Maroc." },
      { tag: "simule", icone: "compteur", titre: "1 000 compteurs", texte: "Chaque foyer suit la courbe de sa zone, avec sa propre taille." },
      { tag: "simule", icone: "transfo", titre: "4 % de pertes", texte: "Un peu d'énergie se perd dans les câbles, comme sur un vrai réseau." },
      { tag: "calcule", icone: "balance", titre: "Le contrôle", texte: "On compare l'énergie fournie à l'énergie déclarée. Un mensonge se voit." },
    ] as { tag: "reel" | "simule" | "calcule"; icone: NomIcone; titre: string; texte: string }[],
    grille: "Une ligne par compteur, une colonne par quart d'heure",
    aide: "Plus c'est foncé, plus le foyer consomme. Cliquez pour choisir un compteur",
    faible: "0 W", fort: "1 500 W et plus",
    source: "Source : M. Bensalah et A. Hair, UCI Machine Learning Repository, 2025, licence CC BY 4.0", sourceUrl: "https://doi.org/10.24432/C5FC8R",
    jour: "Journée affichée", formes: "Les quatre courbes réelles",
  },
  labo: {
    titre: "Choisissez une attaque", bandeau: "Copie isolée : rien n'atteint la supervision", creer: "Créer la mienne",
    methode: "Méthode", cible: "Cible", nombre: { ordres: "Ordres", compteurs: "Compteurs" }, duree: "Durée", part: "Énergie cachée", heure: "Heure",
    mode: "Le Shield doit", modes: { proteger: "Bloquer", observer: "Observer" }, aideMode: { proteger: "Le Shield arrête ce qui est suspect.", observer: "Le Shield signale sans rien bloquer." },
    lancer: "Lancer l'attaque", encours: "Attaque en cours…", rejouer: "Revoir", pourquoi: "Voir ce que fait le Shield",
    chapitres: { attaque: "L'attaque", systeme: "Dans le système", suite: "Et après ?" },
    sans: "Sans Shield", avec: "Avec le Shield", suivez: "Les deux villes reçoivent exactement les mêmes ordres.",
    invite: "Lancez l'attaque : les deux villes recevront exactement les mêmes ordres.",
    cibles: { reseau: "Toute la ville", hopital: "L'hôpital", pompage: "La station de pompage" } as Record<string, string>,
    fourni: "Énergie fournie", attendu: "Énergie déclarée", legendeMenteur: "Menteur", legendeDesigne: "Trouvé par le Shield", sansVoir: "Personne ne voit le mensonge",
  },
};

export const METHODES: Record<TypeAttaque, { nom: string; aide: string }> = {
  compte_vole: { nom: "Compte volé", aide: "Le pirate a les vrais codes d'un opérateur et coupe des foyers." },
  faux: { nom: "Fausse identité", aide: "Le pirate invente des ordres sans connaître la clé secrète." },
  rejeu: { nom: "Ordre copié", aide: "Le pirate enregistre un vrai ordre de coupure et le renvoie plus tard." },
  oscillation: { nom: "Allumer et éteindre", aide: "Avec un compte volé, le pirate fait clignoter la consommation pour secouer le réseau." },
  mesures: { nom: "Compteurs menteurs", aide: "Les compteurs annoncent moins que la vraie consommation." },
};

const base: Attaque = { type: "compte_vole", cible: "zone-0", nb: 200, duree_s: 10, part_pct: 50, heure: 20, mode: "proteger" };
export interface Cas { id: string; icone: NomIcone; nom: string; genre: "Fait réel" | "Étude" | "Classique"; texte: string; nuance?: string; source?: { nom: string; url: string }; attaque: Attaque }
export const CAS: Cas[] = [
  { id: "ukraine", icone: "panne", nom: "Ukraine, 2015", genre: "Fait réel", texte: "Des pirates prennent la main sur des postes d'opérateurs. Environ 225 000 clients sont privés d'électricité.",
    nuance: "Ils ont ouvert des disjoncteurs du réseau. Ici, nous transposons la méthode aux compteurs.",
    source: { nom: "Wikipédia, d'après l'alerte américaine", url: "https://en.wikipedia.org/wiki/2015_Ukraine_power_grid_hack" }, attaque: base },
  { id: "portorico", icone: "menteur", nom: "Porto Rico, 2009", genre: "Fait réel", texte: "Des compteurs intelligents sont trafiqués pour réduire les factures de 50 à 75 %.",
    nuance: "La fraude s'est faite avec un accès physique aux compteurs.",
    source: { nom: "Krebs on Security", url: "https://krebsonsecurity.com/2012/04/fbi-smart-meter-hacks-likely-to-spread/" }, attaque: { ...base, type: "mesures", cible: "zone-1", nb: 60, part_pct: 60 } },
  { id: "oregon", icone: "vagues", nom: "Réseau secoué", genre: "Étude", texte: "Des chercheurs montrent qu'allumer et éteindre beaucoup de compteurs peut déstabiliser un réseau.",
    nuance: "C'est une étude, pas un incident. Nous mesurons les ordres arrêtés, pas la stabilité du réseau.",
    source: { nom: "Hackster, étude de l'université d'État de l'Oregon", url: "https://www.hackster.io/news/a-load-oscillating-attack-from-compromised-smart-meters-could-cause-a-blackout-say-researchers-1da5f32ecbe9" }, attaque: { ...base, type: "oscillation", cible: "zone-2", nb: 50, duree_s: 60 } },
  { id: "hopital", icone: "hopital", nom: "Hôpital visé", genre: "Classique", texte: "Un seul ordre, bien signé, pour couper l'hôpital.", attaque: { ...base, cible: "hopital", nb: 1 } },
  { id: "lente", icone: "discret", nom: "Attaque discrète", genre: "Classique", texte: "300 coupures étalées sur 24 heures pour ne pas se faire remarquer.", attaque: { ...base, cible: "reseau", nb: 300, duree_s: 86_400 } },
  { id: "faux", icone: "masque", nom: "Faux ordres", genre: "Classique", texte: "Des ordres inventés, envoyés à tout un quartier.", attaque: { ...base, type: "faux", cible: "zone-3" } },
];
export const DUREES = [10, 60, 600, 3600, 86_400];

/** L'architecture en marche (chapitre 2 du laboratoire). */
export const SYSTEME = {
  choix: "Que suivre ?", description: "Schéma : un ordre traverse les cinq contrôles du Shield, puis le relais, avant d'atteindre le compteur. Les mesures font le chemin inverse.",
  suivis: { tout: "Toute l'attaque", normal: "Un ordre habituel", passe: "Le dernier ordre passé", arrete: "Le premier ordre arrêté", signale: "Le premier ordre signalé" },
  portes: ["Signature", "Heure", "Numéro", "Site vital", "Rythme"],
  questions: ["L'ordre est-il signé avec la clé secrète ?", "L'ordre est-il récent ?", "Ce numéro a-t-il déjà servi ?", "Vise-t-il un site vital ?", "Y a-t-il trop de coupures ?"],
  oui: ["Oui. Le Shield refait le calcul et trouve la même signature.", "Oui. Il vient d'être envoyé.", "Non, c'est la première fois. Le Shield le retient.", "Non. L'ordre continue.", "Non. Le rythme reste normal."],
  non: ["Non. Sans la clé secrète, la signature ne correspond pas.", "Non. L'ordre est trop vieux : c'est sans doute une copie.", "Oui. C'est la copie d'un ordre déjà reçu.", "Oui. Même un compte valide ne suffit pas.", "Oui. C'est anormal, même avec un compte valide."],
  envoi: { faux: "Il l'invente, sans connaître la clé secrète.", rejeu: "Il renvoie un vrai ordre, enregistré plus tôt.", compte_vole: "Il utilise le compte volé d'un opérateur : la signature sera donc vraie.", oscillation: "Avec un compte volé, il coupe et rallume sans arrêt.", mesures: "" },
  envoiNormal: "Une coupure ordinaire, demandée par une personne autorisée.",
  transmis: "Tous les contrôles sont passés.", observe: "En mode observation, le Shield prévient l'équipe mais laisse passer.",
  rate: "Cet ordre du pirate a atteint sa cible.", normalFin: "Le travail habituel n'est pas gêné.",
  gele: "Il est mis en attente. Deux personnes doivent donner leur accord pour qu'il parte.", rejete: "Il est refusé. Personne ne peut le relancer.",
  cleOrdre: "Ordres", cleMesure: "Mesures d'énergie", cleAlerte: "Alertes et décisions",
  inviteTitre: "Tout le système", invite: "Lancez une attaque pour voir chaque ordre avancer, et où il s'arrête.", aidePieces: "Cliquez sur un élément du schéma pour savoir à quoi il sert.",
  etats: { reel: "Réalisé", simule: "Simulé" },
  pieces: {
    operateur: { etat: "simule", titre: "L'opérateur", texte: "Une personne autorisée. Elle demande de couper ou de rallumer un compteur.", technique: "Chaque ordre est signé avec une clé secrète (HMAC-SHA256)." },
    pirate: { etat: "simule", titre: "Le pirate", texte: "Il veut éteindre des foyers ou cacher de l'énergie. Il peut inventer, copier ou voler un compte.", technique: "Attaques simulées, jamais lancées sur un vrai réseau." },
    c0: { etat: "reel", titre: "1. La signature", texte: "Qui parle ? Sans la clé secrète, impossible de fabriquer un ordre valable.", technique: "HMAC-SHA256, une clé par opérateur et par zone (HKDF)." },
    c1: { etat: "reel", titre: "2. L'heure", texte: "L'ordre est-il récent ? Un vieil ordre est refusé.", technique: "Fenêtre de 30 secondes." },
    c2: { etat: "reel", titre: "3. Le numéro", texte: "Chaque ordre a un numéro unique. La copie d'un ordre est donc reconnue.", technique: "Nonce de 128 bits, accepté une seule fois." },
    c3: { etat: "reel", titre: "4. Le site vital", texte: "Hôpital ou station de pompage : un seul opérateur ne suffit jamais.", technique: "Deux accords sur trois exigés." },
    c4: { etat: "reel", titre: "5. Le rythme", texte: "Trop de coupures à la fois ? Le Shield gèle les ordres, même avec un vrai compte.", technique: "Seuil max(λ + 3√λ ; 5), 20 coupures en 10 s, 40 compteurs en 24 h." },
    relais: { etat: "simule", titre: "Le relais", texte: "Il transmet les ordres aux compteurs du quartier, et renvoie leurs mesures.", technique: "12 concentrateurs. Un traducteur vers le protocole de la STEG (par exemple DLMS/COSEM) reste à faire." },
    compteurs: { etat: "simule", titre: "Les compteurs", texte: "Ils mesurent l'énergie et peuvent couper le courant. Le Shield n'y change rien.", technique: "1 000 compteurs simulés, avec des courbes de consommation réelles." },
    transfo: { etat: "simule", titre: "Le transformateur", texte: "Il alimente le quartier et mesure l'énergie qui part vraiment.", technique: "Une mesure tous les quarts d'heure, avec un bruit simulé." },
    bilan: { etat: "reel", titre: "Le bilan d'énergie", texte: "L'énergie fournie doit correspondre à l'énergie déclarée. Sinon, quelqu'un ment.", technique: "Écart relatif par quartier, puis score z robuste par compteur." },
    journal: { etat: "reel", titre: "Le journal scellé", texte: "Chaque décision est écrite. Changer une ligne se voit tout de suite.", technique: "Chaîne d'empreintes SHA-256 et sceau." },
    reponse: { etat: "reel", titre: "La réponse", texte: "Quatre états : normal, surveillance, alerte, confinement. Plus c'est grave, plus le Shield est strict.", technique: "Le retour au calme se fait un niveau à la fois." },
    equipe: { etat: "simule", titre: "L'équipe", texte: "Elle reçoit les alertes, donne ou refuse son accord, et vérifie sur place.", technique: "Trois personnes, chacune avec son code. Deux doivent être d'accord." },
  } as Record<"operateur" | "pirate" | "c0" | "c1" | "c2" | "c3" | "c4" | "relais" | "compteurs" | "transfo" | "bilan" | "journal" | "reponse" | "equipe", { etat: "reel" | "simule"; titre: string; texte: string; technique: string }>,
};

/** Après l'attaque (chapitre 3). */
export const SUITE = {
  invite: "Lancez d'abord une attaque : vous verrez ensuite l'alerte, la décision de l'équipe et le rapport.",
  choix: { refuser: "Refuser", accorder: "Accorder", attendre: "Ne rien faire" },
  issues: { refuser: () => "Deux refus : l'ordre est annulé.", accorder: () => "Deux accords : l'ordre part.", attendre: (s: number) => `Sans réponse, l'ordre expire au bout de ${s} secondes.` } as Record<"refuser" | "accorder" | "attendre", (s: number) => string>,
};

export const RESULTATS = {
  titre: "Ce que le Shield change", absent: "Résultats absents. Lancez « python -m bench.campagnes », puis rechargez la page.",
  gains: { rafale: "Attaque rapide sur toute la ville", lente: "Attaque lente sur un quartier" }, maisons: "Une maison représente 10 foyers. « Sans Shield » suppose un réseau qui exécute tout ordre reçu.",
  objectifs: "Nos objectifs, mesurés", limites: "Ce que le Shield ne sait pas encore faire",
  autresLimites: ["Une attaque très lente coupe jusqu'à 40 foyers avant d'être arrêtée.", "Si presque tout un quartier ment, le Shield voit la fraude mais peut accuser des foyers honnêtes."],
  deploiement: "Une installation en trois étapes", promesse: "Conçu pour s'intégrer sans modifier les compteurs, et déployé par étapes pour limiter les risques.",
  phases: [
    { icone: "oeil", titre: "1. Observer", texte: "Le Shield écoute et note ce qu'il aurait bloqué. Rien ne change pour les abonnés.", etat: "Déjà disponible dans le laboratoire" },
    { icone: "alerte", titre: "2. Alerter", texte: "Il prévient l'équipe, qui garde toutes les décisions. On règle les seuils.", etat: "À faire avec un pilote" },
    { icone: "shield", titre: "3. Protéger", texte: "Il bloque les ordres suspects, d'abord sur une zone, puis sur les autres.", etat: "Démontré sur le réseau simulé" },
  ] as { icone: NomIcone; titre: string; texte: string; etat: string }[],
  fait: ["Les cinq contrôles des ordres et le bilan d'énergie", "L'accord de deux personnes, le journal scellé et le rapport d'incident", "Un essai sur 1 000 compteurs simulés, sur un simple ordinateur portable"],
  reste: ["Un accord avec la STEG et l'avis de l'ANCS", "Un traducteur vers le protocole de ses compteurs", "De vrais compteurs de test, hors du réseau", "Un second Shield de secours"],
};
