"""Génère le PDF final (HTML puis impression Edge) : python docs/rapport_final.py <profil Edge>.

Données : bench/resultats.json (bench.campagnes), docs/figures.json (docs.donnees_figures) et essais du
laboratoire (api.laboratoire), rejoués à chaque génération. Captures : docs/img/*.jpg (plateforme, 1366 px, rendu x2).
"""
import json, re, subprocess, sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
sys.path.insert(0, str(ICI.parent))
from schemas import *
from api.laboratoire import Attaque, essayer
from attacks.monde import construire_monde
from shield.config import Configuration

R = json.loads((ICI.parent / "bench" / "resultats.json").read_text(encoding="utf-8"))
F = json.loads((ICI / "figures.json").read_text(encoding="utf-8"))
fr = lambda x: f"{x:g}".replace(".", ",")

def table(entete, lignes, classe=""):
    return f"<table class='{classe}'><tr>" + "".join(f"<th>{c}</th>" for c in entete) + "</tr>" + "".join(
        "<tr>" + "".join(f"<td>{c}</td>" for c in l) + "</tr>" for l in lignes) + "</table>"

def figure(n, dessin, legende):
    return f"<figure>{dessin}<figcaption>Figure {n} : {legende}</figcaption></figure>"

def barres(titre, v):
    b = "".join(f'<div class="bl"><span>{n}</span><span class="piste"><i style="width:{100*x/v["sans_shield"]:.1f}%;background:{c}"></i></span><b>{x}</b></div>'
                for n, x, c in (("Sans passerelle", v["sans_shield"], ROUGE), ("1<sup>re</sup> version", v["avant"], OR), ("Version finale", v["apres"], SARCELLE)))
    return f'<div class="carte"><h3>{titre}</h3>{b}</div>'

def capture(nom, largeur, x, y, l, h):
    """Partie utile d'une capture de la plateforme (coordonnées à l'écran)."""
    return f'<svg class="cap" viewBox="{x} {y} {l} {h}" style="width:{largeur}%;margin:auto"><image href="img/{nom}.jpg" width="1366" height="768"/></svg>'

CFG = Configuration()
def essai(**k): return essayer(CFG, Attaque(**k))
U, PR, OSC, HOP, LEN, FAUX, OBS = (essai(**k) for k in (
    dict(type="compte_vole", nb=200), dict(type="mesures", cible="zone-1", nb=60, part_pct=60),
    dict(type="oscillation", cible="zone-2", nb=50, duree_s=60), dict(type="compte_vole", cible="hopital", nb=1),
    dict(type="compte_vole", cible="reseau", nb=300, duree_s=86400), dict(type="faux", cible="zone-3", nb=200),
    dict(type="compte_vole", nb=200, mode="observer")))
MENT = essai(type="mesures", cible="zone-2", nb=200, part_pct=10)
coupes = lambda e, k: f"{len(e[k]['coupes'])} coupés"
SIG = [100 * v for v in construire_monde(CFG.simulation, CFG.stat).reference.sigma_residu.values()]
SEUIL = max(max(CFG.stat.seuil_residu_sigma * v, 100 * CFG.stat.seuil_residu_rel_min) for v in SIG)
assert not HOP["avec"]["coupes"] and MENT["par_bilan"] and MENT["nb_faux"] > MENT["nb_vrais"]

# Budget du pilote : prix publics relevés en décembre 2026, cours moyens BCT du 3 décembre 2026 (La Presse, 6 déc. 2026).
# Serveurs : Dell PowerEdge R360 (dell.com/en-ie) ; coffres : YubiHSM 2 FIPS (yubico.com) ; compteurs : 180 DT (STEG, Business News, 27 nov. 2026).
EUR, USD = 3.3506, 3.06809
MOIS, TARIF = 9 + 5, 4000  # personnes-mois (hypothèse haute de l'équipe) et coût mensuel complet retenu, en dinars
SERVEURS, COFFRES, BANC = 2 * 15150.82 * EUR, 2 * 950 * USD, 50 * 180
SOUS_TOTAL = MOIS * TARIF + SERVEURS + COFFRES + BANC
TOTAL = 1.2 * SOUS_TOTAL
ANNUEL = 6 * TARIF + (SERVEURS + COFFRES) / 5
def dt(v, pas=100): return f"{round(v / pas) * pas:,.0f}".replace(",", "&nbsp;")

K, P, M, X = mi("K"), mi("P"), mi("M"), mi("x")
o, z, c, a, n, t, i = (mi(v) for v in "ozcanti")
bar, vir, lam = mo("‖"), mo(","), mi("λ")
Koz, zbar = sub(K, row(o, vir, z)), chap(z, "¯")
med = lambda b: sub(mt("méd"), b)
EQ1 = eq(1, Koz, mo("="), mt("HKDF-SHA256"), par(sub(K, mt("maître")), vir, mt("contexte"), bar, o, bar, z))
EQ2 = eq(2, mi("τ"), mo("="), sub(mt("HMAC"), Koz), par(o, bar, z, bar, c, bar, a, bar, n, bar, t))
EQ3 = eq(3, mt("accepté si "), mi("τ"), mt(" valide,   "), absolu(sub(t, mt("reçu")), mo("−"), t), mo("≤"), mt("30 s,   "), n, mt(" jamais vu"))
EQ4 = eq(4, mt("gel si "), sub(mi("N"), row(o, vir, z)), mo("&gt;"), mt("max"), par(lam, mo("+"), mn(3), rac(lam), vir, mn(5)))
EQ5 = eq(5, sub(mi("C"), mt("10 s")), mo("≤"), mn(20), mt("  et  "), sub(mi("S"), mt("24 h")), mo("≤"), mn(40))
EQ6 = eq(6, mt("libéré si "), absolu(mt("signataires")), mo("≥"), mn(2), mt(" sur 3"))
attendu = row(par(mn(1), mo("+"), mi("ρ")), somme(i), sub(P, i), par(t))
EQ7 = eq(7, mi("r"), par(t), mo("="), frac(row(sub(P, mt("transfo")), par(t), mo("−"), attendu), attendu))
EQ8 = eq(8, mt("anomalie si "), absolu(mi("r"), par(t), mo("−"), mi("μ")), mo("&gt;"), mt("max"), par(mn(4), mi("σ"), vir, mt("5 %")))
EQ9 = eq(9, sub(chap(P), i), par(t), mo("="), sub(mi("w"), i), mo("·"), med(mi("j")), sub(P, mi("j")), par(t))
EQ10 = eq(10, sub(z, i), mo("="), frac(row(sub(X, i), mo("−"), mt("méd"), par(sub(X, i))), row(mn("1,4826"), mo("·"), mt("MAD"), par(sub(X, i)))), mt(" ,  "), sub(X, i), mo("="), frac(sub(P, i), row(med(mi("j")), sub(P, mi("j")))))
EQ11 = eq(11, mi("s"), mo("="), mi("f"), mo("·"), mt("min"), par(mn(1), vir, frac(absolu(chap(mi("r"), "¯"), mo("−"), mi("μ")), mn("0,25"))))
EQ12 = eq(12, sub(mi("h"), n), mo("="), mt("SHA-256"), par(sub(mi("h"), row(n, mo("−"), mn(1))), bar, sub(mi("e"), n)))
EQ13 = eq(13, mt("sceau"), mo("="), sub(mt("HMAC"), mi("J")), par(n, bar, sub(mi("h"), n)))
poisson = f"{F['poisson_plus_de_5']:.1e}".split("e")
poisson = f"{poisson[0].replace('.', ',')} × 10<sup>{int(poisson[1])}</sup>".replace("-", "−")
B = F["bilans"]

html = f"""<!doctype html><html lang="fr"><meta charset="utf-8"><title>Smart Meter Shield - Idée détaillée finale</title><style>
@page {{ size:A4; margin:13mm 14mm 14mm; @bottom-right {{ content: counter(page) " / " counter(pages); font:8pt Calibri; color:#5b6b7d }}
 @bottom-left {{ content:"Smart Meter Shield · Critical Infrastructure Defense Challenge 2027 · SUP'COM · Phase 2, idée détaillée finale"; font:8pt Calibri; color:#5b6b7d }} }}
body {{ font:10pt/1.34 Calibri,sans-serif; color:#1c2b3a; margin:0; -webkit-print-color-adjust:exact; print-color-adjust:exact }}
h1 {{ font-size:26pt; margin:0; line-height:1.15 }} h2 {{ color:{MARINE}; border-bottom:1px solid #d5dee6; font-size:14pt; margin:11px 0 6px; padding-left:8px; border-left:4px solid {OR}; break-after:avoid }}
h3 {{ color:{SARCELLE}; font-size:11pt; margin:7px 0 3px; break-after:avoid }} .page {{ break-before:page }} .bloc {{ break-inside:avoid }} p {{ margin:3px 0 }} ul {{ margin:3px 0; padding-left:16px }} li {{ margin:1px 0 }}
.tete {{ background:{MARINE}; color:#fff; padding:12px 18px; border-bottom:4px solid {OR} }} .tete small {{ color:#ffc845; font-weight:bold }}
.resume {{ background:#fff6df; border-left:4px solid {OR}; padding:7px 12px; margin:8px 0 }}
table {{ width:100%; border-collapse:collapse; font-size:9pt; margin:5px 0; break-inside:avoid }}
th {{ background:{MARINE}; color:#fff; text-align:left; padding:3px 6px }} td {{ border-bottom:1px solid #dde5ec; padding:2.5px 6px; vertical-align:top }} tr:nth-child(odd) td {{ background:#f1f5f9 }}
.duo {{ display:flex; gap:10px }} .duo>* {{ flex:1; min-width:0 }} .carte {{ border:1px solid #d5dee6; border-radius:7px; padding:3px 10px 7px; break-inside:avoid }}
.rouge {{ background:#fdecea; border-color:{ROUGE} }} .rouge h3 {{ color:{ROUGE} }} .bleu {{ background:{CLAIR}; border-color:{SARCELLE} }}
.chiffres {{ display:flex; gap:4px; margin:6px 0 }} .chiffres div {{ flex:1; background:{CLAIR}; text-align:center; padding:5px }}
.chiffres b {{ display:block; font-size:16pt; color:{MARINE}; line-height:1.15 }} .chiffres span {{ font-size:8.5pt }}
.bl {{ display:flex; gap:6px; align-items:center; font-size:9pt; margin:2px 0 }} .bl>span:first-child {{ width:86px }} .piste {{ flex:1; height:9px; background:#e8eef3; border-radius:9px }} .piste i {{ display:block; height:9px; border-radius:9px }} .bl b {{ width:26px; text-align:right }}
figure {{ margin:5px 0; break-inside:avoid }} img {{ width:100%; border:1px solid #d5dee6; border-radius:6px }} svg {{ width:100%; display:block }} .cap {{ border:1px solid #d5dee6; border-radius:6px }} figcaption {{ font-size:8.5pt; color:#5b6b7d; text-align:center; font-style:italic; margin-top:2px }}
.eq {{ display:flex; align-items:center; background:#f8fafc; border-left:3px solid {SARCELLE}; padding:3px 8px; margin:3px 0; break-inside:avoid }} .eq math {{ flex:1; font-size:11.5pt; font-family:"Cambria Math" }} .eq span {{ color:#5b6b7d; font-size:9pt }}
.expl {{ font-size:9.3pt }} .src {{ font-size:7.8pt; word-break:break-all; line-height:1.28 }}
</style><body>

<div class="tete"><small>CRITICAL INFRASTRUCTURE DEFENSE CHALLENGE 2027 · PHASE 2 · IDÉE DÉTAILLÉE FINALE</small><h1>Smart Meter Shield</h1>
Protéger le réseau électrique intelligent tunisien : une passerelle de défense qui authentifie les ordres, bloque les coupures en rafale et détecte la falsification des mesures.</div>
{table(["Infrastructure visée","Type de solution","Équipe (SUP'COM)"], [["<b>Énergie</b> : Smart Grid de la STEG<br>Dépendance <b>Eau</b> : pompage de la SONEDE","<b>Cyberdéfense</b> : protège, détecte, répond<br>Démontrée en environnement isolé","<b>Tijani Bourbia · Mouin Ben Aouicha<br>Dhia Elabed · Rayen Abid</b>"]])}
<div class="resume"><b>Résumé exécutif.</b> La STEG déploie des compteurs pilotables à distance [3][4]. Un ordre falsifié, rejoué ou envoyé en rafale pourrait éteindre des quartiers entiers. Smart Meter Shield se place entre le centre de contrôle et les concentrateurs, sans modifier les compteurs. L'idée de la phase 1 est devenue un <b>démonstrateur qui fonctionne</b> sur 1 000 compteurs simulés : {fr(R['forges_bloques_pct'])} % des ordres invalides bloqués, une rafale de 300 coupures arrêtée après {F['rafale_avec']['final']} compteurs, et une fraude de 10 % sur un quartier révélée par la physique.</div>

<h2>1. Le problème : un réseau qui se numérise plus vite qu'il ne se protège</h2>
<div class="chiffres"><div><b>≈ 5 millions</b><span>d'abonnés visés d'ici 2035 [1]</span></div><div><b>≈ 280 000</b><span>compteurs posés en novembre 2026 [18], contre 80 000 à 85 000 au printemps [2][3]</span></div><div><b>450 000</b><span>visés en 2027 [18] ; 500 000 étaient annoncés pour fin 2026 [13]</span></div></div>
<p>Le compteur intelligent communique dans les deux sens et permet de couper ou de rétablir le service à distance [3][4]. Ce pouvoir se concentre en un point : un compte d'opérateur compromis suffirait à émettre des milliers d'ordres d'apparence légitime. Trois risques en découlent :</p>
<ul><li><b>Coupures de masse</b> : quartiers, hôpitaux et stations de pompage compris.</li><li><b>Falsification des mesures</b> : facturation faussée, pertes non détectées, pilotage du réseau trompé.</li><li><b>Concentrateur compromis</b> : des centaines de compteurs isolés ou trompés d'un seul coup.</li></ul>
<p>L'effet domino est déjà visible : les coupures de courant affectent les stations de pompage de la SONEDE [5][12]. Protéger l'énergie, c'est aussi protéger l'eau.</p>
<p><b>Un contexte qui impose d'anticiper.</b> Le détournement de l'application MyTT a montré que les opérateurs publics tunisiens sont des cibles [6]. Une circulaire impose de signaler sans délai tout incident à l'ANCS [7], et la stratégie nationale de cybersécurité 2026-2030 est finalisée [8]. En octobre 2026, la STEG a suspendu son site à titre préventif face à une alerte mondiale, sans attaque avérée [9]. <b>Aucun incident sur les compteurs de la STEG n'a été publiquement rapporté</b> : le projet est préventif. Avec environ 6 % du parc posé, la sécurité peut encore être conçue avant le déploiement de masse.</p>
<div class="duo"><div class="carte rouge"><h3>Sans protection (simulé)</h3>Un compte d'opérateur est volé. En 10 secondes, 300 ordres de coupure correctement signés partent vers les concentrateurs. <b>300 compteurs s'éteignent</b>, sans trace fiable.</div><div class="carte bleu"><h3>Avec Smart Meter Shield (simulé)</h3>La cadence anormale est détectée et les ordres sont gelés en {F['rafale_avec']['premier_gel']['instant_ms']} ms. <b>{F['rafale_avec']['final']} compteurs sont coupés</b>, l'alerte part et le rapport pour l'ANCS est prêt.</div></div>

<h3>De l'idée (phase 1) à la réalisation (phase 2)</h3>
{table(["Prévu en phase 1","Réalisé en phase 2"], [
["Signatures, nonces, anti-rejeu","Fait, y compris après un redémarrage de la passerelle"],
["Disjoncteur de masse et quorum 2 sur 3","Fait, plus des plafonds sur tout le réseau et des plans de travaux approuvés à l'avance"],
["Score z robuste et bilan d'énergie","Fait, plus l'estimation des compteurs qui se taisent. CUSUM écrit, pas encore activé"],
["Données synthétiques","Remplacées par la forme de courbes réelles mesurées au Maroc [15]"],
["Journal chaîné, rapport pour l'ANCS","Fait, plus un sceau qui révèle la suppression des dernières lignes"],
["Non prévu","<b>Ajoutés</b> : laboratoire d'attaques sur copie isolée et mode observation (signaler sans bloquer)"]])}

<h2 class="page">2. La solution : une défense en profondeur à trois niveaux</h2>
<p>La passerelle est le <b>seul chemin</b> vers les concentrateurs ; un test automatique le vérifie. Elle pose trois questions indépendantes&nbsp;: un attaquant qui trompe un niveau doit encore tromper les suivants.</p>
{figure(1, architecture(), "architecture du démonstrateur. L'adaptateur vers le protocole réel (par exemple DLMS/COSEM) reste à développer avec la STEG.")}
{figure(2, parcours(), "parcours d'un ordre de coupure ou de rétablissement. En confinement, tout ordre de ce type est gelé.")}
{figure(3, sequence(), "une rafale de 300 coupures lancée depuis un compte volé, dont les signatures sont pourtant valides.")}

<h2 class="page">3. Les équations de la solution</h2>
<p>Ces formules sont celles du code. Aucune boîte noire : chaque décision peut être recalculée à la main.</p>
{figure(4, croquis(F), "ce que disent les équations, avec des nombres. En haut : valeurs du démonstrateur ; en bas : exemples illustratifs.")}
<h3>Niveau 1 : qui parle ? (cryptographie)</h3>
<div class="duo"><div>{EQ1}</div><div>{EQ2}</div></div>{EQ3}
<p class="expl"><i>o</i> opérateur, <i>z</i> zone, <i>c</i> compteur, <i>a</i> action, <i>n</i> nonce, <i>t</i> heure d'émission. Chaque couple (opérateur, zone) a sa propre clé : une clé volée ne vaut que pour cette zone. Changer un seul champ rend τ invalide.</p>
<h3>Niveau 2 : que demande-t-il, à quel rythme ? (comportement)</h3>
{EQ4}<div class="duo"><div>{EQ5}</div><div>{EQ6}</div></div>
<p class="expl"><i>N</i> compte les ordres sensibles d'un opérateur dans une zone en 10 s. En trafic normal, <i>N</i> suit approximativement une loi de Poisson de moyenne λ et d'écart-type √λ, d'où le seuil à trois écarts-types. Dans nos données λ ≤ {fr(F['lambda_max'])} : le plancher de 5 s'applique, et la probabilité théorique de geler par erreur une fenêtre normale est de {poisson}. <i>C</i> (coupures sur tout le réseau) et <i>S</i> (compteurs coupés sans approbation) arrêtent les attaques réparties ou lentes.</p>
{figure(5, f"<div class='duo'>{graphe_rafale(F)}{graphe_bilan(F)}</div>", "les niveaux 2 et 3 en action (courbes calculées par le démonstrateur).")}
<h3>Niveau 3 : la physique est-elle respectée ? (conservation de l'énergie)</h3>
{EQ7}<div class="duo"><div>{EQ8}</div><div>{EQ9}</div></div>
<p class="expl">Le transformateur mesure ce qui est réellement fourni ; ρ = 4 % de pertes techniques. μ et σ sont calibrés sans attaque puis figés (σ de {fr(round(min(SIG), 1))} à {fr(round(max(SIG), 1))}&nbsp;% selon le quartier, soit un seuil de 5 à {fr(round(SEUIL, 1))}&nbsp;%). Alerte si l'anomalie dure au moins la moitié de la fenêtre. L'équation (9) estime un compteur muet par son poids habituel <i>w</i> et la médiane de sa zone : se taire ne cache pas une fraude, tant que moins de 30 % de l'énergie est estimée.</p>
{EQ10}
<p class="expl">Le score z repère un compteur isolé qui s'écarte de ses habitudes (même heure, même type de jour). Médiane et MAD (écart absolu médian) résistent aux valeurs aberrantes ; 1,4826 ramène la MAD à un écart-type. Alerte si le z moyen, recentré sur sa zone, dépasse 0,6 en valeur absolue.</p>
<h3>Réponse graduée et preuve</h3>
{EQ11}<div class="duo"><div>{EQ12}</div><div>{EQ13}</div></div>
<p class="expl"><i>s</i> est le score du bilan d'énergie, <i>f</i> la part d'intervalles anormaux ; le score le plus élevé pilote l'automate. Une rafale vaut 0,9, donc confinement immédiat. Exemple : 10 % de fraude donne s = {fr(round(B['moins_10']['score'], 2))} (surveillance), 30 % donne s = {fr(B['moins_30']['score'])} (confinement). Dans (12) et (13), <i>h</i> est l'empreinte d'une ligne du journal, <i>e</i> son contenu, <i>J</i> la clé du journal et <i>n</i> le nombre de lignes.</p>
{figure(6, automate(), "automate de réponse. La montée est immédiate, la descente se fait un cran à la fois.")}

<h2>4. Ce qui a été réalisé</h2>
<p>Démonstrateur complet en Python (FastAPI) et plateforme web, sur un ordinateur portable, sans GPU, cloud ni apprentissage automatique. <b>178 tests automatiques réussis.</b> Le centre de contrôle, la passerelle et les concentrateurs peuvent tourner en trois programmes séparés reliés par des messages signés. La forme de la consommation vient de <b>mesures réelles à Laâyoune (Maroc)</b> [15] ; le réseau, les foyers et les attaques sont simulés.</p>
<p>La plateforme compte quatre pages : <b>Supervision</b> (la ville, les alertes et les ordres à approuver), <b>Laboratoire d'attaques</b>, <b>Consommation</b> et <b>Résultats</b>. Dans le laboratoire, chacun choisit une attaque connue ou crée la sienne. Elle est jouée sur des copies isolées du réseau, avec et sans Shield, par le même code que la passerelle.</p>
{figure(7, capture("labo-systeme", 82, 24, 302, 1318, 448), "le laboratoire, dans le système. Les ordres d'un compte volé franchissent quatre contrôles et sont gelés par le cinquième, le rythme.")}
{figure(8, capture("labo-villes", 78, 30, 308, 1306, 342), f"la même attaque sur les deux villes : {len(U['sans']['coupes'])} foyers coupés sans Shield (en noir), {len(U['avec']['coupes'])} avec.")}
{figure(9, "<div class='duo' style='margin:0 5%'>" + capture("supervision", 88, 0, 60, 1366, 708) + capture("consommation", 88, 22, 142, 1330, 690) + "</div>", "à gauche, la supervision ; à droite, la consommation des 1 000 compteurs sur une journée et la fiche de l'un d'eux.")}
<p><b>Après le blocage</b>, le laboratoire montre la suite : l'alerte, les ordres en attente, la décision de deux personnes (refuser, accorder, ou laisser expirer après 60 s), le journal scellé et le rapport d'incident prérempli.</p>
{table(["Attaque jouée dans le laboratoire","Sans Shield","Avec le Shield","Ce qui l'arrête"], [
["Compte volé, 200 coupures en 10 s (inspirée de l'Ukraine, 2015 [16])",coupes(U,"sans"),f"<b>{coupes(U,'avec')}</b>","Rythme (4)"],
["200 faux ordres, sans la clé",coupes(FAUX,"sans"),f"<b>{coupes(FAUX,'avec')}</b>","Signature (2)"],
["Un ordre valide contre l'hôpital","Hôpital coupé","<b>Hôpital alimenté</b>","Deux accords (6)"],
["50 compteurs allumés et éteints sans arrêt, 1 min",f"{OSC['sans']['bascules']} bascules",f"<b>{OSC['avec']['bascules']} bascules</b>","Rythme (4)"],
["300 coupures étalées sur 24 h",coupes(LEN,"sans"),f"<b>{coupes(LEN,'avec')}</b>","Plafond sur 24 h (5)"],
["60 compteurs déclarant 60 % de moins (Porto Rico, 2009 [17])","Non vue",f"<b>{PR['nb_vrais']} désignés sur {PR['nb_vises']}</b>, {PR['nb_faux']} à tort","Bilan, score z (8)(10)"]])}
<p class="expl">« Sans Shield » suppose un réseau qui exécute tout ordre reçu. En mode observation, le Shield signale {OBS['nb_refuses']} des {OBS['nb_ordres']} ordres du premier cas et n'en bloque aucun. Six scénarios automatiques couvrent aussi le rejeu, le biais de ± 30 % et le concentrateur figé.</p>

<h2>5. Résultats mesurés face aux objectifs de la phase 1</h2>
{table(["Indicateur","Objectif","Mesuré","Protocole"], [
["Ordres falsifiés, rejoués ou périmés bloqués","100 %",f"<b>{fr(R['forges_bloques_pct'])} %</b>","1 000 ordres invalides"],
["Rafale de coupures gelée","&lt; 2 s",f"<b>{R['gel_rafale_ms_max']} ms</b> au pire","S3, 50 répétitions, temps simulé"],
["Falsification d'un quartier (biais de 10 %)","≥ 90 %",f"<b>{fr(R['detection_pct']['10 %'])} %</b> (biais × ou +)","4 zones, 15 jours hors calibrage"],
["Même fraude, 25 compteurs muets sur 250","≥ 90 %",f"<b>{fr(R['detection_10_pct_avec_25_muets'])} %</b>","4 zones, 15 jours"],
["Fausses alertes","&lt; 5 %",f"<b>{fr(R['fausses_alertes_pct'])} %</b> des compteurs-jours","15 jours sans attaque"],
["Latence ajoutée (95<sup>e</sup> centile)","&lt; 50 ms",f"<b>{fr(R['latence_ms']['p95'])} ms</b>","10 000 ordres, hors disque et réseau"]])}
<p><b>Limite mesurée :</b> un biais de 5 % n'est détecté que dans {fr(R['detection_pct']['5 %'])} % des cas, car il crée un écart situé juste autour du seuil de l'équation (8), voire en dessous.</p>
<div class="bloc"><h3>Nous avons attaqué notre propre passerelle</h3>
<p>La première version ne comptait que les rafales par opérateur et par zone : une coupure toutes les 15 s passait sans alerte. Nous avons ajouté les plafonds de l'équation (5). Compteurs coupés :</p>
<div class="duo">{barres("Attaque lente sur un quartier", R["lente"])}{barres("Rafale répartie sur 4 zones", R["repartie"])}</div></div>

<h2>6. Un déploiement qui respecte le réseau existant</h2>
{table(["Phase","Période","Contenu","Prérequis"], [["<b>A&nbsp;·&nbsp;Démonstrateur</b>","Déc. 2026","Réseau simulé et isolé (<b>réalisé</b>)","Aucun"],["<b>B · Banc d'essai</b>","Début&nbsp;2027","Matériel réel hors réseau, adaptateur au protocole de la STEG","Accord STEG, avis ANCS"],["<b>C · Pilote</b>","2027","Observer (mode déjà écrit), alerter, puis protéger une zone équipée [11]","Clés STEG, équipe formée"],["<b>D&nbsp;·&nbsp;Généralisation</b>","2027‑2035","Redondance active-passive, supervision par le SOC","Stratégie nationale [8]"]])}
<h3>Plus simple qu'il n'y paraît</h3>
<p>Le Shield est un logiciel placé sur le chemin des <b>ordres</b>, pas sur celui du <b>courant</b>. On l'ajoute au réseau en service, par petites étapes.</p>
{figure(10, deploiement(), "mise en service proposée. On passe à l'étape suivante seulement quand la précédente donne satisfaction.")}
<ul><li><b>Rien à changer chez les abonnés.</b> Les compteurs posés restent en place, sans modification ni visite.</li>
<li><b>Pas de coupure si le Shield s'arrête.</b> Le courant ne le traverse pas : les foyers restent alimentés. Seuls les ordres à distance attendent la reprise par le serveur de secours prévu.</li>
<li><b>Retour en arrière facile.</b> Cesser de bloquer pour seulement signaler est un seul réglage, déjà écrit et testé.</li>
<li><b>Un quartier d'abord.</b> Le pilote commence sur une zone, puis s'étend.</li></ul>
<p><b>Ce qu'il reste à faire :</b> un adaptateur pour parler le langage des équipements de la STEG, à développer et à tester hors réseau avec elle. <b>Ordre de grandeur :</b> environ {dt(TOTAL, 10000)} dinars pour un pilote, soit le prix d'environ {dt(TOTAL / 180)} compteurs [18] ou {fr(round(100 * TOTAL / EUR / 120e6, 2))}&nbsp;% du prêt de l'AFD au programme [10][14]. C'est notre estimation, avant devis.</p>
<p><b>Limites connues.</b> Les seuils devront être réglés sur des données tunisiennes. Un compte volé peut encore couper jusqu'à 40 compteurs en 24 h. Si la plupart des compteurs d'un quartier mentent, il faut vérifier sur place, car des compteurs honnêtes peuvent être désignés. Les échanges sont signés, mais pas encore chiffrés.</p>

<h2>7. Innovation, impact et conformité</h2>
<p><b>Trois défenses de natures différentes dans une seule passerelle</b> : cryptographie, comportement et physique. <b>Explicable</b> : des règles et des statistiques, justifiables devant un régulateur. <b>Protection des dépendances</b> : les charges vitales (santé, eau) exigent toujours deux personnes. <b>Souveraine</b> : logiciel local, sans cloud étranger, code propriété de l'équipe.</p>
<p><b>Objectifs de développement durable :</b> énergie fiable (ODD 7), infrastructures et villes résilientes (ODD 9 et 11), continuité de la santé et de l'eau (ODD 3 et 6), institutions efficaces grâce au journal vérifiable et au rapport pour l'ANCS (ODD 16) [7].</p>
<p><b>Conformité :</b> problème tunisien sourcé ; cyberdéfense uniquement ; démonstrateur réalisé pendant la phase de développement ; environnement isolé, aucun test sur un système réel.</p>

<h3>Sources</h3><div class="src">
[1] La Presse via allAfrica, avril 2026 : https://fr.allafrica.com/stories/202604020366.html<br>
[2] La Presse : https://www.lapresse.tn/?p=4324569<br>
[3] Webdo, mars 2026 : https://www.webdo.tn/fr/actualite/national/80-000-compteurs-poses-5-millions-programmes-la-steg-lance-sa-revolution-intelligente/395508/<br>
[4] https://fr.allafrica.com/stories/202603290119.html &nbsp; [5] https://fr.allafrica.com/stories/202607160597.html<br>
[6] https://www.tunisienumerique.com/cyberattaque-sur-mytt-un-signal-dalerte-pour-la-cybersecurite-tunisienne/<br>
[7] https://www.tunisienumerique.com/la-cheffe-du-gouvernement-publie-une-circulaire-pour-renforcer-la-cybersecurite-des-structures-publiques/<br>
[8] https://fr.allafrica.com/stories/202510080546.html<br>
[9] https://businessnews.com.tn/2026/10/23/apres-la-steg-lagence-tunisienne-de-cooperation-technique-suspend-a-son-tour-son-site-internet/1424747/<br>
[10] https://www.tresor.economie.gouv.fr/Articles/2025/02/28/projet-smart-grid-de-la-steg-finance-par-l-afd-succes-de-la-phase-experimentale-et-lancement-de-la-mise-en-production<br>
[11] https://businessnews.com.tn/2026/04/01/smart-grid-la-steg-deploie-des-compteurs-intelligents-pour-plus-defficacite-de-transparence-et-des-factures-reelles/1394594/<br>
[12] https://businessnews.com.tn/2026/07/20/jusqua-mille-coupures-delectricite-par-jour-affectant-les-stations-de-pompage/1410892/<br>
[13] https://fr.allafrica.com/stories/202604250110.html<br>
[14] https://www.afd.fr/fr/actualites/communique-de-presse/compteurs-electriques-intelligents-tunisie<br>
[15] M. Bensalah, A. Hair, High-Resolution Load Dataset from Smart Meters Across Various Cities in Morocco, UCI, 2025, CC BY 4.0 : https://doi.org/10.24432/C5FC8R<br>
[16] https://en.wikipedia.org/wiki/2015_Ukraine_power_grid_hack<br>
[17] https://krebsonsecurity.com/2012/04/fbi-smart-meter-hacks-likely-to-spread/<br>
[18] Business News, 27 nov. 2026 : https://businessnews.com.tn/2026/11/27/steg-450-000-compteurs-intelligents-prevus-dici-2027-vers-la-fin-des-factures-estimatives/1431070/
</div></body></html>"""

(ICI / "rapport_final.html").write_text(html, encoding="utf-8")
sortie = ICI.parent.parent / "Smart_Meter_Shield_Final.pdf"
subprocess.run([r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", "--headless=new", "--disable-gpu",
                f"--user-data-dir={sys.argv[1]}", "--no-pdf-header-footer", f"--print-to-pdf={sortie}",
                (ICI / "rapport_final.html").as_uri()], check=True, capture_output=True)
print(sortie, "pages :", len(re.findall(rb"/Type\s*/Page[^s]", sortie.read_bytes())))
