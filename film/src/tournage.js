/** Mise en scène du prototype. Tout ce qui s'affiche vient de la plateforme en marche ; seuls le cadre, le curseur et les légendes sont ajoutés.
    gestes : clics et réglages ; plans : [instant, zoom, x, y] ; legendes et cartes : [début, fin, texte]. */
export const SCENES = {
  supervision: { page: "supervision", duree: 29, rafale: [15.4, 3],
    cartes: [[0, 4, "<b>Ce n'est pas qu'un film.</b><span>Voici notre plateforme, filmée en marche.<br>Le réseau et les attaques sont simulés. Les décisions du Shield sont calculées en direct.</span>"]],
    plans: [[0, 1, 680, 382], [4, 1, 680, 382], [10.2, 1.5, 1180, 250], [15.2, 1, 680, 382], [20.2, 1.55, 1180, 330], [25.8, 1, 680, 382]],
    gestes: [{ t: 5, sur: "button|Lancer la journée" }, { t: 15.4, sur: "button|Compte volé", attendre: 2500 }],
    legendes: [[4.3, 9.8, "1 000 compteurs, quatre quartiers, suivis heure par heure."], [10, 14.8, "Le Shield compare sans cesse l'énergie fournie et l'énergie déclarée."], [15, 19.9, "Exercice : un compte volé envoie 300 ordres de coupure."], [20.1, 25.4, "5 foyers touchés. Les 295 autres ordres sont gelés, l'équipe est prévenue."], [25.6, 28.8, "La ville reste allumée."]] },
  ukraine: { page: "laboratoire", duree: 34, rafale: [6.4, 7.8],
    plans: [[0, 1, 680, 382], [0.8, 1.35, 500, 200], [5, 1, 680, 382]],
    gestes: [{ t: 2, sur: ".attaques button|Ukraine" }, { t: 6.4, sur: "button.attaque", attendre: 1500 }, { t: 18.2, sur: ".chapitres button|Dans le système" }, { t: 27.6, sur: ".chapitres button|Et après" }, { t: 29.6, sur: ".decision button|Refuser" }],
    legendes: [[0.3, 5.9, "Un cas inspiré du réel : l'Ukraine, en 2015."], [6.2, 14, "Les deux villes reçoivent exactement les mêmes ordres."], [14.2, 17.8, "200 foyers coupés sans Shield. 5 avec."], [18.2, 22.6, "Les ordres sont bien signés : le pirate a les vrais codes."], [22.8, 27.3, "C'est leur rythme qui le trahit. Le Shield gèle la suite."], [27.6, 33.7, "Aucun ordre gelé ne part sans l'accord de deux personnes."]] },
  libre: { page: "laboratoire", duree: 27, rafale: [10.4, 7.8],
    plans: [[0, 1, 680, 382], [2, 1.3, 520, 200], [8.9, 1, 680, 382]],
    gestes: [{ t: 1.4, sur: ".attaques button|Créer la mienne" }, { t: 3.4, sur: ".champs label|Cible|select", valeur: "reseau" }, { t: 5, sur: ".champs label|Ordres|input", de: 200, valeur: 300, pendant: 1.6 }, { t: 7.5, sur: ".champs label|Heure|input", de: 20, valeur: 13, pendant: 1 }, { t: 10.4, sur: "button.attaque", attendre: 1500 }],
    legendes: [[0.3, 4.6, "Et si l'attaque était différente ? Inventez la vôtre."], [4.8, 10, "La cible, le nombre d'ordres, l'heure : tout se règle."], [10.2, 18.6, "Cette fois, toute la ville est visée."], [18.8, 22.6, "300 foyers coupés sans Shield. 14 avec."], [22.8, 26.7, "Rien n'est écrit d'avance : le Shield décide en direct."]] },
};
