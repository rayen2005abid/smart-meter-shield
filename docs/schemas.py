"""Schémas (SVG) et équations (MathML) du PDF final."""
from __future__ import annotations

import math
import random

MARINE, SARCELLE, OR, ROUGE, GRIS, VERT = "#0b2a4a", "#0e8f9a", "#f0a500", "#c0392b", "#5b6b7d", "#1f8a5b"
CLAIR, FOND = "#e0f3f5", "#f1f5f9"


# ------------------------------------------------------------------ équations (MathML)
def mi(x): return f"<mi>{x}</mi>"
def mt(x): return "<mtext>" + x.replace(" ", "\u00a0") + "</mtext>"  # sinon les espaces de bord disparaissent
def mn(x): return f"<mn>{x}</mn>"
def mo(x): return f"<mo>{x}</mo>"
def row(*x): return "<mrow>" + "".join(x) + "</mrow>"
def sub(a, b): return f"<msub>{a}{b}</msub>"
def sup(a, b): return f"<msup>{a}{b}</msup>"
def frac(a, b): return f"<mfrac>{a}{b}</mfrac>"
def rac(a): return f"<msqrt>{a}</msqrt>"
def chap(a, c="^"): return f'<mover accent="true">{a}<mo stretchy="false">{c}</mo></mover>'
def par(*x): return row('<mo>(</mo>', *x, '<mo>)</mo>')
def absolu(*x): return row('<mo stretchy="true">|</mo>', *x, '<mo stretchy="true">|</mo>')
def somme(b): return f'<munder><mo movablelimits="false">∑</mo>{b}</munder>'
def eq(n, *x): return f'<div class="eq"><math display="block">{row(*x)}</math><span>({n})</span></div>'


# ------------------------------------------------------------------ SVG
# Un rôle = une couleur, la même dans tous les schémas.
NOIR = "#1e1e1e"
ROLES = {"securite": ("#ffc9c9", "Sécurité"), "logique": ("#b2f2bb", "Logique de décision"), "physique": ("#ffec99", "Physique et statistique"),
         "donnees": ("#a5d8ff", "Données et interface"), "humain": ("#ffd8a8", "Décision humaine")}
POINTES = {"n": NOIR, "r": "#e03131", "o": "#e8590c", "b": "#1971c2", "g": "#868e96"}


def svg(l, h, corps, alt):
    m = "".join(f'<marker id="p{i}" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M1 1 L9 5 L1 9" fill="none" stroke="{c}" stroke-width="1.6"/></marker>' for i, c in POINTES.items())
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {l} {h}" role="img" aria-label="{alt}" font-family="Calibri,sans-serif"><defs>{m}</defs>{corps}</svg>')


def texte(x, y, t, taille=12, couleur=NOIR, gras=False, ancre="middle", main=False):
    return (f'<text x="{x}" y="{y}" font-size="{taille}" fill="{couleur}" text-anchor="{ancre}"'
            f'{" font-weight=\"bold\"" if gras else ""}{" font-family=\"Ink Free,Segoe Print,cursive\" font-weight=\"bold\"" if main else ""}>{t}</text>')


def noeud(x, y, l, h, titre, lignes=(), role="donnees", taille=14):
    fond = ROLES[role][0] if role in ROLES else role
    y0 = y + (h - 14 * (len(lignes) + 1)) / 2 + 12
    return (f'<rect x="{x}" y="{y}" width="{l}" height="{h}" rx="9" fill="{fond}" stroke="{NOIR}" stroke-width="1.5"/>' + texte(x + l / 2, y0, titre, taille)
            + "".join(texte(x + l / 2, y0 + 15 + 13 * i, t, 11.5, "#495057") for i, t in enumerate(lignes)))


def lien(points, c="n", tirets=False, deux=False, ep=1.6):
    d = "M" + " L".join(f"{x} {y}" for x, y in points)
    return (f'<path d="{d}" fill="none" stroke="{POINTES[c]}" stroke-width="{ep}" marker-end="url(#p{c})"'
            f'{f" marker-start=\"url(#p{c})\"" if deux else ""}{" stroke-dasharray=\"6 4\"" if tirets else ""}/>')


def personne(x, y, nom, fond="#9775fa"):
    return (f'<circle cx="{x}" cy="{y + 10}" r="10" fill="{fond}" stroke="{NOIR}" stroke-width="1.5"/>'
            f'<rect x="{x - 20}" y="{y + 22}" width="40" height="21" rx="5" fill="{fond}" stroke="{NOIR}" stroke-width="1.5"/>' + texte(x, y + 58, nom, 13))


def cylindre(x, y, l, h, titre, ligne):
    e = 8
    return (f'<path d="M{x} {y + e} V{y + h - e} A{l / 2} {e} 0 0 0 {x + l} {y + h - e} V{y + e}" fill="#4dabf7" stroke="{NOIR}" stroke-width="1.5"/>'
            f'<ellipse cx="{x + l / 2}" cy="{y + e}" rx="{l / 2}" ry="{e}" fill="#a5d8ff" stroke="{NOIR}" stroke-width="1.5"/>'
            + texte(x + l / 2, y + h / 2 + 8, titre, 14) + texte(x + l / 2, y + h / 2 + 23, ligne, 11.5))


def zone(x, y, l, h, nom):
    return f'<rect x="{x}" y="{y}" width="{l}" height="{h}" rx="11" fill="#f1f3f5" stroke="#dee2e6"/>' + texte(x + 11, y + 17, nom, 12, "#6c757d", ancre="start")


def pastille(x, y, n):
    return f'<circle cx="{x}" cy="{y}" r="9.5" fill="#343a40"/>' + texte(x, y + 4.5, n, 12.5, "#fff")


def note(x, y, l, n, lignes):
    h = 13 + 14 * len(lignes)
    return (f'<rect x="{x}" y="{y}" width="{l}" height="{h}" rx="9" fill="#f8f9fa" stroke="#ced4da"/>' + pastille(x + 16, y + h / 2, n)
            + "".join(texte(x + 32, y + 18 + 14 * i, t, 12, "#495057", ancre="start") for i, t in enumerate(lignes)))


def legende(x, y, roles):
    c = ""
    for r in roles:
        c += f'<rect x="{x}" y="{y}" width="22" height="15" rx="4" fill="{ROLES[r][0]}" stroke="{NOIR}" stroke-width="1.3"/>' + texte(x + 28, y + 12, ROLES[r][1], 12, "#495057", ancre="start")
        x += 52 + 6.1 * len(ROLES[r][1])
    return c


def architecture():
    c = zone(262, 8, 340, 382, "Smart Meter Shield · seul chemin vers le réseau")
    c += zone(672, 8, 180, 288, "Terrain simulé · autre programme")
    c += personne(40, 38, "Opérateur") + lien([(66, 66), (95, 66)])
    c += noeud(95, 38, 130, 56, "Centre de contrôle", ["signe chaque ordre"]) + lien([(225, 60), (275, 60)]) + texte(243, 53, "ordre", 11.5)
    c += personne(40, 138, "Attaquant", "#ff8787") + lien([(66, 172), (243, 172), (243, 82), (275, 82)], "r", True)
    c += texte(152, 164, "faux, rejoués, en rafale", 12, "#e03131")
    c += personne(40, 238, "3 approbateurs") + lien([(66, 270), (256, 270), (256, 163), (275, 163)], "o", deux=True) + texte(158, 262, "2 signatures sur 3", 12, "#e8590c")
    c += noeud(275, 38, 150, 56, "Authenticité", ["HMAC · 30 s · nonce"], "securite") + lien([(425, 66), (440, 66)])
    c += noeud(440, 38, 150, 56, "Disjoncteur de masse", ["seuil λ + 3√λ · plafonds"], "logique")
    c += lien([(500, 94), (500, 114), (350, 114), (350, 135)], "o") + texte(425, 109, "ordre gelé", 11.5, "#e8590c")
    c += noeud(275, 135, 150, 56, "Quorum", ["2 sur 3, puis 1 s"], "humain")
    c += noeud(440, 135, 150, 56, "Plans de travaux", ["approuvés à l'avance"], "humain") + lien([(560, 135), (560, 94)], "o")
    c += noeud(275, 222, 315, 56, "Détection physique", ["bilan d'énergie · score z robuste · compteurs muets"], "physique")
    c += lien([(350, 278), (350, 314)]) + texte(357, 301, "score", 11.5, ancre="start")
    c += noeud(275, 314, 150, 60, "Automate", ["4 états, du normal", "au confinement"], "logique") + cylindre(440, 306, 150, 74, "Journal", "chaîné et scellé") + lien([(425, 344), (440, 344)])
    c += lien([(590, 66), (685, 66)]) + texte(637, 58, "acceptés", 12)
    c += noeud(685, 38, 154, 56, "12 concentrateurs", ["n'obéissent qu'au Shield"]) + lien([(762, 94), (762, 135)])
    c += noeud(685, 135, 154, 56, "1 000 compteurs", ["non modifiés"]) + lien([(762, 222), (762, 191)], "g") + texte(770, 211, "énergie", 11.5, "#868e96", ancre="start")
    c += noeud(685, 222, 154, 56, "Transformateur", ["mesure indépendante"], "physique")
    c += lien([(685, 163), (637, 163), (637, 238), (590, 238)], "b", True) + texte(631, 204, "mesures", 12, "#1971c2", ancre="end")
    c += lien([(685, 262), (590, 262)], "b", True) + texte(637, 277, "référence", 12, "#1971c2")
    c += lien([(350, 374), (350, 414)]) + lien([(515, 380), (515, 414)])
    c += noeud(275, 414, 150, 44, "Tableau de bord", ["en direct"]) + noeud(440, 414, 150, 44, "Rapport d'incident", ["pré-rempli pour l'ANCS"])
    c += pastille(275, 38, 1) + pastille(590, 38, 2) + pastille(275, 222, 3)
    c += note(622, 308, 230, 1, ["Une clé par opérateur et par zone :", "une clé volée n'ouvre pas tout."])
    c += note(622, 358, 230, 2, ["Trop d'ordres, ou site critique :", "gelé jusqu'à deux signatures."])
    c += note(622, 408, 230, 3, ["Les compteurs peuvent mentir,", "l'énergie fournie les contredit."])
    c += legende(60, 478, ROLES)
    return svg(860, 498, c, "Architecture de Smart Meter Shield")


def parcours():
    b = (("Ordre signé", "coupure, rétabl.", "donnees"), ("Signature", "valide ?", "securite"), ("Fraîcheur", "moins de 30 s ?", "securite"), ("Nonce", "jamais vu ?", "securite"),
         ("Cible", "non critique ?", "logique"), ("Rythme", "sous les seuils ?", "logique"), ("Transmis", "au concentrateur", "donnees"))
    c = ""
    for i, (t, d, r) in enumerate(b):
        x = 5 + 125 * i
        c += noeud(x, 12, 100, 54, t, [d], r)
        if i < 6:
            c += lien([(x + 100, 39), (x + 125, 39)]) + (texte(x + 111, 32, "oui", 11) if i else "")
        if 1 <= i <= 3:
            c += lien([(x + 50, 66), (x + 50, 116)], "r") + texte(x + 57, 94, "non", 11.5, "#e03131", ancre="start")
        if 4 <= i <= 5:
            c += lien([(x + 50, 66), (x + 50, 116)], "o") + texte(x + 57, 94, "non", 11.5, "#e8590c", ancre="start")
    c += noeud(130, 116, 350, 44, "Rejeté", ["aucun compteur touché, tentative comptée par l'automate"], "securite")
    c += noeud(505, 116, 225, 44, "Gelé", ["attend deux signatures, expire après 60 s"], "humain")
    c += lien([(730, 138), (805, 138), (805, 66)], "o") + texte(800, 154, "quorum + 1 s", 12, "#e8590c")
    return svg(860, 166, c, "Parcours d'un ordre")


def sequence():
    x = {"v": 90, "s": 330, "a": 570, "c": 775}
    c = '<rect x="250" y="206" width="600" height="104" rx="7" fill="#fff4e6" stroke="#e8590c" stroke-dasharray="6 4"/>' + texte(258, 221, "Seulement si deux personnes confirment l'ordre", 11.5, "#e8590c", ancre="start")
    for k, nom, r in (("v", "Compte volé", "securite"), ("s", "Smart Meter Shield", "logique"), ("a", "Approbateurs", "humain"), ("c", "Concentrateur", "donnees")):
        c += f'<line x1="{x[k]}" y1="34" x2="{x[k]}" y2="318" stroke="#adb5bd" stroke-dasharray="3 3"/>' + noeud(x[k] - 75, 5, 150, 29, nom, (), r)
    for y, de, a, t, coul in ((60, "v", "s", "5 ordres bien signés", "n"), (84, "s", "c", "5 coupures transmises", "n"), (108, "v", "s", "6e ordre : N = 6 &gt; 5, à 198 ms", "r"),
                              (132, "s", "v", "gelé, comme les 294 suivants", "r"), (240, "s", "a", "demande d'approbation", "n"), (262, "a", "s", "◆ signature 1", "o"), (284, "a", "s", "◆ signature 2", "o"), (303, "s", "c", "après 1 s : ordre transmis", "n")):
        c += lien([(x[de], y), (x[a], y)], coul) + texte((x[de] + x[a]) / 2, y - 5, t, 12, POINTES[coul])
    c += noeud(205, 148, 250, 44, "Confinement", ["alerte, journal, rapport pré-rempli pour l'ANCS"], "logique")
    return svg(860, 322, c, "Séquence d'une rafale lancée depuis un compte volé")


# ------------------------------------------------------------------ croquis : ce que disent les équations
def trait(x1, y1, x2, y2, coul=NOIR, ep=2.0, tirets=False, graine=1):
    """Trait légèrement irrégulier, comme dessiné à la main."""
    r = random.Random(graine * 1000 + x1 * 7 + y1 * 13 + x2)
    j = lambda: r.uniform(-1.6, 1.6)
    return (f'<path d="M{x1} {y1} Q{(x1 + x2) / 2 + j():.1f} {(y1 + y2) / 2 + j():.1f} {x2 + j() / 2:.1f} {y2 + j() / 2:.1f}" fill="none" stroke="{coul}" '
            f'stroke-width="{ep}" stroke-linecap="round"{" stroke-dasharray=\"6 5\"" if tirets else ""}/>')


def carre(x, y, l, h, fond, coul):
    return (f'<rect x="{x}" y="{y}" width="{l}" height="{h}" fill="{fond}"/>' + trait(x, y, x + l, y, coul) + trait(x + l, y, x + l, y + h, coul)
            + trait(x + l, y + h, x, y + h, coul) + trait(x, y + h, x, y, coul))


def croquis(d):
    v = lambda n, k=1: f"{n:.{k}f}".replace(".", ",").replace("-", "−")
    m = lambda x, y, t, coul=NOIR, taille=14.5, ancre="start": texte(x, y, t, taille, coul, ancre=ancre, main=True)
    vert, viol, rouge, gris = "#2b8a3e", "#6741d9", "#e03131", "#868e96"
    c = trait(430, 8, 430, 432, "#ced4da", 1.5, True) + trait(8, 220, 852, 220, "#ced4da", 1.5, True)
    # A. Poisson
    lam, seuil = d["lambda_max"], d["seuil_lambda"]
    c += m(8, 22, "Trop d'ordres pour être normal", taille=18) + m(8, 40, "équation (4)", gris, 13)
    for k in range(6):
        h = 118 * math.exp(-lam) * lam**k / math.factorial(k)
        c += carre(20 + 30 * k, 180 - h, 20, h, "#d3f9d8", vert) if h > 1.5 else trait(20 + 30 * k, 180, 40 + 30 * k, 180, vert)
    c += trait(12, 181, 232, 181, gris, 1.4) + "".join(m(30 + 30 * k, 196, str(k), rouge if k == 6 else gris, 13, "middle") for k in range(7))
    c += trait(196, 72, 196, 186, rouge, 2, True) + m(190, 68, "seuil 5", rouge, 14, "middle") + f'<circle cx="210" cy="172" r="6" fill="{rouge}"/>' + m(20, 212, "ordres sensibles en 10 s", gris, 13)
    for i, (t, q) in enumerate(((f"trafic normal : λ = {v(lam, 2)}", vert), (f"λ + 3√λ = {v(seuil)}", NOIR), (f"max({v(seuil)} ; 5) = 5", NOIR), ("attaque : N = 6", rouge), ("6 &gt; 5, donc gel", rouge))):
        c += m(250, 82 + 25 * i, t, q)
    # B. Bilan d'énergie
    f = d["bilans"]["moins_10"]; att = f["somme_kw"] * 1.04; ecart = f["transfo_kw"] - att
    e = 0.92
    c += m(444, 22, "L'énergie fournie contredit les menteurs", taille=18) + m(444, 40, "équation (7)", gris, 13)
    c += carre(462, 180 - e * f["transfo_kw"], 62, e * f["transfo_kw"], "#d3f9d8", vert) + carre(556, 180 - e * att, 62, e * att, "#e5dbff", viol)
    c += trait(524, 180 - e * f["transfo_kw"], 630, 180 - e * f["transfo_kw"], rouge, 1.8, True)
    c += f'<rect x="556" y="{180 - e * f["transfo_kw"]:.1f}" width="62" height="{e * ecart:.1f}" fill="#ffc9c9"/>' + m(587, 59, "écart", rouge, 13, "middle")
    c += trait(448, 181, 636, 181, gris, 1.4) + m(493, 197, "fournie", vert, 14, "middle") + m(587, 197, "déclarée", viol, 14, "middle") + m(587, 212, "+ 4 % de pertes", gris, 12.5, "middle")
    for i, (t, q) in enumerate(((f"transfo : {v(f['transfo_kw'])} kW", vert), (f"attendu : {v(att)} kW", viol), (f"écart : {v(ecart)} kW", rouge), (f"r = {v(ecart)} / {v(att)} = {v(100 * ecart / att)} %", NOIR), ("plus de 5 % : alerte", rouge))):
        c += m(646, 82 + 25 * i, t, q)
    # C. Score z
    c += m(8, 246, "Un tricheur sort de ses habitudes", taille=18) + m(8, 264, "équation (10)", gris, 13)
    c += f'<rect x="20" y="300" width="212" height="38" fill="#d3f9d8" opacity=".75"/>' + trait(20, 319, 232, 319, vert, 1.8, True) + m(24, 294, "ses habitudes", vert, 13)
    r = random.Random(4)
    for k in range(17):
        bon = k < 11
        c += f'<circle cx="{27 + 12.4 * k:.1f}" cy="{(319 if bon else 388) + r.uniform(-11, 11):.1f}" r="4" fill="{vert if bon else rouge}"/>'
    c += trait(222, 322, 222, 374, rouge, 1.8) + m(24, 366, "il déclare", rouge, 13) + m(24, 383, "30 % de moins", rouge, 13)
    c += trait(12, 412, 234, 412, gris, 1.4) + m(120, 428, "temps", gris, 13, "middle")
    for i, (t, q) in enumerate((("médiane = 1,00", vert), ("MAD = 0,05", vert), ("x = 0,70", rouge), ("z = −0,30 / 0,074", NOIR), ("z = −4 : anormal", rouge))):
        c += m(250, 306 + 25 * i, t, q)
    # D. Journal chaîné
    c += m(444, 246, "Un journal qu'on ne peut pas retoucher", taille=18) + m(444, 264, "équations (12) et (13)", gris, 13)
    for i, (n, e1, h1, q, fd) in enumerate((("1", "ordre gelé", "h = 3f…", vert, "#d3f9d8"), ("2", "modifié !", "h = 9c… b1…", rouge, "#ffe3e3"), ("3", "alerte", "attend 9c…", gris, "#f1f3f5"))):
        x = 448 + 138 * i
        c += carre(x, 288, 108, 62, fd, q) + m(x + 54, 308, f"ligne {n}", gris, 13, "middle") + m(x + 54, 325, e1, q, 14, "middle") + m(x + 54, 342, h1, NOIR, 12.5, "middle")
        if i < 2:
            c += trait(x + 110, 319, x + 134, 319, q, 2.2)
    c += m(709, 312, "✕", rouge, 20, "middle")
    c += m(448, 376, "Changer la ligne 2 change son empreinte :") + m(448, 395, "la ligne 3 ne la reconnaît plus.", rouge)
    c += m(448, 420, "Le sceau fixe aussi le nombre de lignes : couper la fin se voit.", viol, 13.5)
    return svg(860, 438, c, "Ce que disent les équations, avec des nombres")


def automate():
    c = ""
    for i, (n, d, f) in enumerate((("Normal", "ordres valides", "#b2f2bb"), ("Surveillance", "suivi renforcé", "#ffec99"), ("Alerte", "équipe prévenue", "#ffd8a8"), ("Confinement", "quorum obligatoire", "#ffc9c9"))):
        x = 5 + 233 * i
        c += noeud(x, 18, 150, 48, n, [d], f)
        if i < 3:
            c += lien([(x + 150, 32), (x + 233, 32)], "r") + texte(x + 191, 25, ("s ≥ 0,30", "s ≥ 0,60", "s ≥ 0,85")[i], 12, "#e03131")
            c += lien([(x + 233, 53), (x + 150, 53)]) + texte(x + 191, 69, "60 s calmes", 11.5)
    return svg(860, 76, c, "Automate de réponse à quatre états")


def axes(l, h, g, b, haut, ymin, ymax, traits, unite):
    y = lambda v: haut + (ymax - v) / (ymax - ymin) * (h - haut - b)
    c = "".join(f'<line x1="{g}" x2="{l - 8}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="#dde5ec"/>' + texte(g - 5, y(v) + 3.5, f"{v}{unite}", 9.5, GRIS, ancre="end") for v in traits)
    return y, c


def courbe(points, couleur, ep=2):
    return f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in points)}" fill="none" stroke="{couleur}" stroke-width="{ep}" stroke-linejoin="round"/>'


def graphe_rafale(d):
    l, h, g, b = 372, 190, 34, 30
    y, c = axes(l, h, g, b, 22, 0, 300, (0, 100, 200, 300), "")
    x = lambda i, n: g + i / (n - 1) * (l - 12 - g)
    sans, avec = d["rafale_sans"]["courbe"], d["rafale_avec"]["courbe"]
    c += courbe([(x(i, len(sans)), y(v)) for i, v in enumerate(sans)], ROUGE, 2.4)
    c += courbe([(x(i, len(avec)), y(v)) for i, v in enumerate(avec)], SARCELLE, 2.8)
    c += texte(4, 12, "Compteurs coupés pendant une rafale de 300 ordres signés", 11, MARINE, True, "start")
    c += texte(236, 62, "Sans Shield : 300", 11, ROUGE, True, "end")
    c += texte(l - 14, y(5) - 9, f"Avec Shield : {d['rafale_avec']['final']}, gel à {d['rafale_avec']['premier_gel']['instant_ms']} ms", 11, SARCELLE, True, "end")
    c += "".join(texte(g + s / 10 * (l - 12 - g), h - 15, f"{s} s", 9.5, GRIS) for s in (0, 2, 4, 6, 8, 10))
    return svg(l, h, c, "Rafale : 300 compteurs coupés sans Shield, 5 avec")


def graphe_bilan(d):
    l, h, g, b = 372, 190, 38, 30
    y, c = axes(l, h, g, b, 22, -10, 20, (-10, 0, 10, 20), " %")
    x = lambda i: g + i / 95 * (l - 12 - g)
    s = d["seuil_pct"]
    c += f'<rect x="{g}" y="{y(s):.1f}" width="{l - 8 - g}" height="{y(-s) - y(s):.1f}" fill="{SARCELLE}" opacity=".13"/>'
    for nom, coul in (("normal", SARCELLE), ("moins_10", ROUGE)):
        c += courbe([(x(i), y(v)) for i, v in enumerate(d["bilans"][nom]["residu_pct"])], coul, 1.6)
    c += texte(4, 12, "Écart du bilan d'énergie sur une journée, zone 0", 11, MARINE, True, "start")
    c += texte(l - 14, y(15.2), "Mesures réduites de 10 % : alerte", 11, ROUGE, True, "end")
    c += texte(l - 14, y(-8.6), "Mesures honnêtes, dans la zone tolérée (± 5 %)", 10.5, SARCELLE, True, "end")
    c += "".join(texte(x(q * 4 if q < 24 else 95), h - 15, f"{q} h", 9.5, GRIS) for q in (0, 6, 12, 18, 24))
    return svg(l, h, c, "Écart du bilan d'énergie : normal et falsifié")


def deploiement():
    """Trois étapes de mise en service : observer, alerter, protéger."""
    c = ""
    for k, (titre, effet, detail) in enumerate((
            ("1. Observer", "Le réseau ne change pas", "Le Shield lit une copie des ordres."),
            ("2. Alerter", "Aucun ordre bloqué", "Tout passe, les anomalies sont signalées."),
            ("3. Protéger", "Seul le suspect attend", "Le trafic normal continue."))):
        x = 6 + k * 254
        c += f'<rect x="{x}" y="4" width="240" height="196" rx="11" fill="#f8fafc" stroke="#d5dee6"/>' + texte(x + 14, 28, titre, 17, MARINE, True, "start")
        c += noeud(x + 8, 44, 58, 40, "Centre") + noeud(x + 174, 44, 58, 40, "Relais")
        if k == 0:
            c += lien([(x + 66, 64), (x + 174, 64)]) + lien([(x + 120, 64), (x + 120, 106)], "b", True) + texte(x + 128, 90, "copie", 12, "#1971c2", ancre="start")
            c += noeud(x + 80, 108, 80, 34, "Shield", role="logique")
        else:
            c += noeud(x + 94, 40, 52, 48, "Shield", role="logique", taille=13) + lien([(x + 66, 64), (x + 94, 64)]) + lien([(x + 146, 64), (x + 174, 64)])
            c += lien([(x + 120, 88), (x + 120, 106)], "o") + noeud(x + 45, 108, 150, 34, "Alerte" if k == 1 else "Accord de 2 personnes", role="humain", taille=13)
        c += texte(x + 120, 167, effet, 15, VERT, True) + texte(x + 120, 186, detail, 12, GRIS)
    return svg(760, 204, c, "Mise en service en trois étapes : observer, alerter, protéger")
