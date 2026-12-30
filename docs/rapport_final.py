"""Génère le PDF final (HTML puis impression Edge) à partir de bench/resultats.json."""
import json, subprocess, sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
R = json.loads((ICI.parent / "bench" / "resultats.json").read_text(encoding="utf-8"))
fr = lambda x: f"{x:g}".replace(".", ",")

def table(entete, lignes):
    return "<table><tr>" + "".join(f"<th>{c}</th>" for c in entete) + "</tr>" + "".join(
        "<tr>" + "".join(f"<td>{c}</td>" for c in l) + "</tr>" for l in lignes) + "</table>"

def barres(titre, v):
    b = "".join(f'<div class="bl"><span>{n}</span><span class="piste"><i style="width:{100*x/v["sans_shield"]:.1f}%;background:{c}"></i></span><b>{x}</b></div>'
                for n, x, c in (("Sans passerelle", v["sans_shield"], "#e0607e"), ("1<sup>re</sup> version", v["avant"], "#f0a840"), ("Version finale", v["apres"], "#2fae8e")))
    return f'<div class="carte"><h3>{titre}</h3>{b}<p class="note">Compteurs coupés.</p></div>'

def bloc(t, d, s, fort=""):
    return f'<div class="bloc {fort}"><b>{t}</b><span>{d}</span><em>{s}</em></div>'

html = f"""<!doctype html><html lang="fr"><meta charset="utf-8"><title>Smart Meter Shield - Idée détaillée finale</title><style>
@page {{ size:A4; margin:13mm 14mm 14mm; @bottom-right {{ content: counter(page) " / " counter(pages); font:8pt Calibri; color:#777 }}
 @bottom-left {{ content:"Smart Meter Shield · Critical Infrastructure Defense Challenge 2027 · SUP'COM · Phase 2"; font:8pt Calibri; color:#777 }} }}
body {{ font:10pt/1.38 Calibri,sans-serif; color:#241b3a; margin:0; -webkit-print-color-adjust:exact; print-color-adjust:exact }}
h1 {{ font-size:27pt; margin:2px 0 }} h2 {{ color:#3b2b66; border-bottom:2px solid #f48fc0; font-size:14pt; margin:12px 0 7px; break-after:avoid }}
h3 {{ color:#7c4fd0; font-size:11pt; margin:8px 0 4px; break-after:avoid }} p {{ margin:4px 0 }} ul {{ margin:4px 0; padding-left:17px }}
.tete {{ background:#3b2b66; color:#fff; padding:14px 18px; border-radius:10px }} .tete small {{ color:#ffd66b; font-weight:bold }}
.resume {{ background:#f0e7fd; border-left:4px solid #7c4fd0; padding:8px 12px; margin:10px 0 }}
table {{ width:100%; border-collapse:collapse; font-size:9pt; margin:5px 0; break-inside:avoid }}
th {{ background:#3b2b66; color:#fff; text-align:left; padding:3px 6px }} td {{ border-bottom:1px solid #e3d8ee; padding:3px 6px; vertical-align:top }}
.duo {{ display:flex; gap:10px }} .duo>* {{ flex:1 }} .carte {{ border:1px solid #e3d8ee; border-radius:8px; padding:4px 10px; break-inside:avoid }}
.chiffres {{ display:flex; gap:6px; margin:6px 0 }} .chiffres div {{ flex:1; background:#f0e7fd; border-radius:8px; text-align:center; padding:6px }}
.chiffres b {{ display:block; font-size:17pt; color:#7c4fd0 }} .chiffres span {{ font-size:8.5pt }}
.flux {{ display:flex; gap:4px; align-items:stretch; margin:6px 0 }} .flux>u {{ text-decoration:none; align-self:center; color:#7c4fd0; font-weight:bold }}
.bloc {{ flex:1; border:1.5px solid #cdb9ee; border-radius:8px; padding:6px; text-align:center; font-size:8.5pt; display:flex; flex-direction:column; gap:3px }}
.bloc b {{ font-size:9.5pt }} .bloc em {{ color:#0e8a82; font-weight:bold; font-style:normal; margin-top:auto }} .fort {{ background:#f0e7fd; border-color:#7c4fd0 }}
.bl {{ display:flex; gap:6px; align-items:center; font-size:9pt; margin:3px 0 }} .bl>span:first-child {{ width:86px }} .piste {{ flex:1; height:9px; background:#f1ebf8; border-radius:9px }} .piste i {{ display:block; height:9px; border-radius:9px }} .bl b {{ width:26px; text-align:right }}
figure {{ margin:6px 0; break-inside:avoid }} img {{ width:100%; border:1px solid #cdb9ee; border-radius:6px }} figcaption,.note {{ font-size:8.5pt; color:#6d5c87 }}
.ac {{ background:#fff1a8 }} .src {{ font-size:8pt; word-break:break-all }}
</style><body>

<div class="tete"><small>CRITICAL INFRASTRUCTURE DEFENSE CHALLENGE 2027 · IDÉE DÉTAILLÉE FINALE</small><h1>Smart Meter Shield</h1>
Une passerelle de défense pour le réseau électrique intelligent tunisien : elle authentifie les ordres, limite les coupures et détecte la falsification des mesures.</div>
{table(["Infrastructure visée","Type de solution","Équipe (SUP'COM, INDP1)"], [["<b>Énergie</b> : Smart Grid de la STEG ; dépendance <b>Eau</b> (pompage de la SONEDE)","<b>Cyberdéfense</b> : protéger, détecter, répondre","Mouine Ben Aouicha (responsable)<br><span class='ac'>[coéquipiers : nom, rôle]</span>"]])}
<div class="resume"><b>Résumé.</b> La STEG déploie des compteurs pilotables à distance [3][4]. Un compte d'opérateur compromis pourrait ordonner des coupures en masse. Smart Meter Shield se place entre le centre de contrôle et les concentrateurs, sans modifier les compteurs. Nous avons réalisé un démonstrateur sur <b>1 000 compteurs simulés</b> : ordres falsifiés, rejoués ou périmés bloqués, rafales gelées, falsification d'un quartier détectée par la physique.</div>

<h2>1. Le problème</h2>
<div class="chiffres"><div><b>≈ 5 millions</b><span>d'abonnés visés d'ici 2035 [1]</span></div><div><b>≈ 80 000</b><span>compteurs basse tension posés au printemps 2026 [3]</span></div><div><b>450 000 à 500 000</b><span>annoncés d'ici fin 2026, selon les sources [2][13]</span></div></div>
<p>Le compteur intelligent communique dans les deux sens et permet de couper ou rétablir le service à distance [3][4]. Ce pouvoir se concentre en un point. Trois risques :</p>
<ul><li><b>Coupures de masse</b> : quartiers, hôpitaux et stations de pompage.</li><li><b>Falsification des mesures</b> : facturation faussée, pertes non détectées.</li><li><b>Concentrateur compromis ou figé</b> : des dizaines ou centaines de compteurs trompés.</li></ul>
<p>Les coupures de courant affectent les stations de pompage de la SONEDE [5][12]. Le contexte impose d'anticiper : attaque contre l'application d'un opérateur tunisien [6], obligation de signaler les incidents à l'ANCS [7], stratégie nationale de cybersécurité 2026-2030 [8]. <b>Aucun incident sur les compteurs de la STEG n'a été publiquement rapporté</b> : le projet est préventif, et le parc encore petit permet d'intégrer la défense avant le déploiement de masse.</p>

<h2>2. La solution et son architecture</h2>
<div class="flux">{bloc("Centre de contrôle","Signe chaque ordre","Simulé")}<u>➜</u>{bloc("Smart Meter Shield","3 niveaux, quorum, journal chaîné","Réalisé","fort")}<u>➜</u>{bloc("Adaptateur de protocole","ex. DLMS/COSEM, à confirmer avec la STEG","Prévu (pilote)")}<u>➜</u>{bloc("Concentrateurs","12 dans la simulation","Simulé")}<u>➜</u>{bloc("Compteurs","1 000, non modifiés","Simulé")}</div>
<p class="note">La passerelle est le seul chemin vers le réseau simulé ; un test automatique d'architecture le vérifie.</p>
{table(["Niveau","Menaces","Mécanisme réalisé","Réponse"], [
["<b>1 · Qui parle ?</b><br>Protéger","Ordre falsifié, rejoué, périmé","HMAC-SHA256 sur une sérialisation à champs fixes (opérateur, zone, compteur, commande, nonce, horodatage) ; clé par opérateur et zone dérivée par HKDF ; nonce unique ; fenêtre de 30 s ; comparaison en temps constant","Rejet et journal"],
["<b>2 · Que demande-t-il ?</b><br>Répondre","Rafale, attaque lente ou répartie, site critique","Fenêtre glissante de 10 s, seuil λ + 3√λ par opérateur et zone (λ calibré puis figé) ; au plus 20 coupures en 10 s sur tout le réseau ; au plus 40 compteurs coupés sans quorum","Gel ; quorum signé 2 sur 3 ; obligatoire pour hôpital et pompage"],
["<b>3 · La physique ?</b><br>Détecter","Mesures falsifiées, concentrateur figé","Bilan d'énergie au transformateur ; score z robuste par compteur, heure et type de jour ; détection des valeurs figées","Alerte, confinement, quarantaine"]])}
<div class="duo"><div><h3>Formules</h3><p>tag = HMAC<sub>K</sub>(id ‖ cmd ‖ nonce ‖ t)<br>Gel si N &gt; λ + 3√λ<br>z = (x − méd) / (1,4826 · MAD)<br>r(t) = P<sub>transfo</sub>(t) − (1 + pertes) · ΣP<sub>i</sub>(t)<br>h<sub>n</sub> = SHA256(h<sub>n−1</sub> ‖ e<sub>n</sub>)</p></div>
<div><h3>Réponse et traçabilité</h3><p>Automate à quatre états : Normal, Surveillance, Alerte, Confinement. Journal chaîné par hachage et scellé par HMAC : modification, insertion et suppression, même des dernières lignes, sont détectées ; un reçu signé peut être conservé ailleurs. Rapport d'incident pré-rempli pour l'ANCS. En mode dégradé, les ordres de coupure ne sont pas transmis. Les approbations sont signées : un nom seul ne suffit pas.</p></div></div>

<h2>3. Ce qui a été réalisé</h2>
<p>Démonstrateur complet en Python (FastAPI) avec tableau de bord web, exécutable sur un ordinateur portable, sans GPU, cloud ni apprentissage automatique. 139 tests automatiques réussis. La forme de la consommation des quatre zones vient de <b>mesures réelles à Laâyoune (Maroc)</b> [15] ; le réseau, les foyers et les attaques sont simulés.</p>
<figure><img src="img/reseau.png"><figcaption>Figure 1 : réseau simulé en direct (quatre zones pilotes, hôpital, station de pompage) et lanceur d'attaques.</figcaption></figure>
<figure><img src="img/attaque.png"><figcaption>Figure 2 : une attaque en détail : ordre envoyé, octets signés, contrôle qui bloque et code de raison.</figcaption></figure>
{table(["Scénario joué (simulé)","Niveau","Résultat"], [["S1 · Mauvaise clé","1","Rejet, aucun compteur touché"],["S2 · Rejeu d'un ordre légitime","1","Rejet : nonce déjà vu"],["S3 · Rafale de 300 coupures en 10 s","2","Gel en moins de 2 s, confinement"],["S4 · Coupure d'un hôpital ou d'une station de pompage","2","Quorum et délai de rétractation"],["S5 · Biais de ± 30 % sur un quartier","3","Détecté par le bilan d'énergie"],["S6 · Concentrateur figé","3","Quarantaine"]])}

<h2>4. Résultats mesurés</h2>
{table(["Indicateur","Objectif","Mesuré","Protocole"], [
["Ordres invalides bloqués","100 %",f"<b>{fr(R['forges_bloques_pct'])} %</b>","1 000 ordres : mauvaise clé, rejeu, périmé"],
["Gel d'une rafale","&lt; 2 s",f"<b>{R['gel_rafale_ms_max']} ms</b> au pire","S3, 50 répétitions, temps simulé"],
["Falsification d'un quartier ≥ 10 %","≥ 90 %",f"<b>{fr(R['detection_pct']['10 %'])} %</b> (multiplicatif) ; <b>{fr(R['detection_additive_10_pct'])} %</b> (additif)","Courbes réelles, 15 jours hors calibrage, 4 zones"],
["Même fraude, 10 % des compteurs muets","≥ 90 %",f"<b>{fr(R['detection_10_pct_avec_25_muets'])} %</b>","25 compteurs muets sur 250, biais de ± 10 %"],
["Fausses alertes","&lt; 5 %",f"<b>{fr(R['fausses_alertes_pct'])} %</b> des compteurs-jours","15 jours sans attaque"],
["Latence ajoutée (95<sup>e</sup> centile)","&lt; 50 ms",f"<b>{fr(R['latence_ms']['p95'])} ms</b>","10 000 ordres, calcul seul, hors réseau"]])}
<p>Compléments : un biais de 5 % sur un quartier n'est détecté que dans <b>{fr(R['detection_pct']['5 %'])} %</b> des cas ; un compteur isolé falsifié de −30 % est repéré dans {fr(R['detection_compteur_isole_30_pct'])} % de 200 essais.</p>
<h3>Nous avons attaqué notre propre passerelle</h3>
<p>La première version ne comptait que les rafales par opérateur et par zone. Une coupure toutes les 15 s passait sans alerte, et une rafale répartie sur quatre zones coupait 48 compteurs. Nous avons ajouté des plafonds cumulés sur tout le réseau.</p>
<div class="duo">{barres("Attaque lente sur un quartier", R["lente"])}{barres("Rafale répartie sur 4 zones", R["repartie"])}</div>

<h2>5. Déploiement envisagé, coût et conditions</h2>
{table(["Phase","Période","Contenu","Prérequis"], [["A · Preuve de concept","Déc. 2026","Démonstrateur simulé (réalisé)","Aucun"],["B · Banc d'essai","T1–T2 2027","Compteurs et concentrateurs réels hors réseau ; adaptateur au protocole de la STEG","Convention STEG, avis ANCS"],["C · Pilote","2027","Observation seule, puis blocage, sur une zone déjà équipée [11]","Clés gérées par la STEG, opérateurs formés"],["D · Généralisation","2027–2035","Redondance active-passive, supervision par le SOC","Intégration à la stratégie nationale [8]"]])}
<h3>Coût : estimation de l'équipe, à valider (aucun devis obtenu)</h3>
{table(["Poste (phases B et C)","Ordre de grandeur"], [["Développement de l'adaptateur et intégration au centre de contrôle","<span class='ac'>6 à 9 personnes-mois</span>"],["Validation sur banc, audit de sécurité, formation","<span class='ac'>3 à 5 personnes-mois</span>"],["Matériel : 2 serveurs standard en redondance et un coffre à clés (HSM)","serveurs courants ; HSM à chiffrer par devis"],["Modification des compteurs","Aucune"]])}
<p>À titre de repère, le programme Smart Grid de la STEG est soutenu par un financement de l'AFD d'environ 120 millions d'euros [10][14] : la passerelle s'ajoute au système de gestion sans remplacer d'équipement.</p>
<h3>Limites assumées</h3>
<ul><li>L'architecture et les protocoles réels de la STEG ne sont pas publics : l'adaptateur reste à développer.</li>
<li>La source marocaine mesure des zones, pas des foyers : la répartition entre foyers, leur bruit et les pertes restent simulés. Les seuils devront être recalibrés sur des données de la STEG.</li>
<li>Avant tout quorum, un attaquant disposant d'un compte valide peut encore couper jusqu'à 40 compteurs. Une coupure légitime plus large demande aussi une approbation.</li>
<li>Si l'attaquant remplace le journal et son sceau par d'anciennes copies, seul un reçu conservé ailleurs le révèle.</li>
<li>Le bilan d'énergie suppose de connaître quels compteurs dépendent de quel transformateur.</li>
<li>La détection des dérives lentes des mesures (CUSUM) est écrite mais non activée.</li>
<li>La passerelle complète la sécurité propre des compteurs (chiffrement, mises à jour signées) sans la remplacer.</li></ul>

<h2>6. Innovation et impact</h2>
<p>Trois défenses indépendantes dans une seule passerelle (cryptographie, comportement, conservation de l'énergie) ; décisions explicables par des règles et des statistiques, rejouables devant un régulateur ; protection prioritaire des charges dont dépendent l'eau et la santé ; logiciel local, code propriété de l'équipe.</p>
{table(["ODD","Contribution"], [["7 · Énergie","Fiabilité du réseau, support de l'intégration des renouvelables"],["9 · Infrastructures","Défense conçue et maîtrisée localement"],["11 · Villes durables","Continuité de service face aux coupures malveillantes"],["3 et 6 · Santé, eau","Hôpitaux et pompage sur la liste des charges critiques"],["16 · Institutions","Journal vérifiable et rapport pour l'ANCS"]])}
<p><b>Conformité :</b> problème tunisien sourcé ; cyberdéfense uniquement ; démonstrateur fonctionnel réalisé pendant la phase de développement ; aucun test sur un système réel.</p>

<h3>Sources</h3><div class="src">
[1] allAfrica (La Presse), avril 2026 : https://fr.allafrica.com/stories/202604020366.html<br>
[2] La Presse : https://www.lapresse.tn/?p=4324569<br>
[3] Webdo, mars 2026 : https://www.webdo.tn/fr/actualite/national/80-000-compteurs-poses-5-millions-programmes-la-steg-lance-sa-revolution-intelligente/395508/<br>
[4] https://fr.allafrica.com/stories/202603290119.html &nbsp; [5] https://fr.allafrica.com/stories/202607160597.html<br>
[6] https://www.tunisienumerique.com/cyberattaque-sur-mytt-un-signal-dalerte-pour-la-cybersecurite-tunisienne/<br>
[7] https://www.tunisienumerique.com/la-cheffe-du-gouvernement-publie-une-circulaire-pour-renforcer-la-cybersecurite-des-structures-publiques/<br>
[8] https://fr.allafrica.com/stories/202510080546.html<br>
[10] https://www.tresor.economie.gouv.fr/Articles/2025/02/28/projet-smart-grid-de-la-steg-finance-par-l-afd-succes-de-la-phase-experimentale-et-lancement-de-la-mise-en-production<br>
[11] https://businessnews.com.tn/2026/04/01/smart-grid-la-steg-deploie-des-compteurs-intelligents-pour-plus-defficacite-de-transparence-et-des-factures-reelles/1394594/<br>
[12] https://businessnews.com.tn/2026/07/20/jusqua-mille-coupures-delectricite-par-jour-affectant-les-stations-de-pompage/1410892/<br>
[13] https://fr.allafrica.com/stories/202604250110.html<br>
[14] https://www.afd.fr/fr/actualites/communique-de-presse/compteurs-electriques-intelligents-tunisie<br>
[15] M. Bensalah, A. Hair, High-Resolution Load Dataset from Smart Meters Across Various Cities in Morocco, UCI, 2025, CC BY 4.0 : https://doi.org/10.24432/C5FC8R
</div></body></html>"""

# Numérotation continue des sources (la source 9 n'est plus citée).
for a, b in ((10, 9), (11, 10), (12, 11), (13, 12), (14, 13), (15, 14)):
    html = html.replace(f"[{a}]", f"[{b}]")
(ICI / "rapport_final.html").write_text(html, encoding="utf-8")
sortie = ICI.parent.parent / "Smart_Meter_Shield_Final.pdf"
subprocess.run([r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", "--headless=new", "--disable-gpu",
                f"--user-data-dir={sys.argv[1]}", "--no-pdf-header-footer", f"--print-to-pdf={sortie}",
                (ICI / "rapport_final.html").as_uri()], check=True, capture_output=True)
import re
print(sortie, "pages :", len(re.findall(rb"/Type\s*/Page[^s]", sortie.read_bytes())))
