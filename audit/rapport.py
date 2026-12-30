"""Rapport d'incident pré-rempli pour l'ANCS (Agence nationale de la cybersécurité).

Généré automatiquement à partir du journal d'événements ; à valider par l'opérateur avant
tout envoi. Exports : Markdown et HTML (imprimable en PDF depuis un navigateur).
"""
from __future__ import annotations

import html
from collections import Counter

from shield.decision import LIBELLES_ETAT
from shield.events import Decision, Evenement, LIBELLES_RAISON, Raison, TypeEvenement
from shield.systeme import Systeme


def _horodatage(ms: int) -> str:
    s, ms = divmod(ms, 1000)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"T+{h:02d}:{m:02d}:{s:02d}.{ms:03d} (temps simulé)"


def _synthese(evenements: list[Evenement]) -> dict:
    ordres = [e for e in evenements if e.type == TypeEvenement.DECISION and e.niveau <= 2
              and e.raison not in (Raison.APPROBATION_ENREGISTREE,)]
    par_decision = Counter(e.decision.value for e in ordres)
    par_raison = Counter(e.raison for e in ordres if e.decision != Decision.ACCEPTE)
    zones = sorted({e.zone for e in ordres if e.decision in (Decision.REJETE, Decision.GELE)
                    and e.zone != "global"})
    return {"par_decision": par_decision, "par_raison": par_raison, "zones": zones,
            "nb_ordres": len(ordres)}


def generer_rapport_markdown(systeme: Systeme, evenements: list[Evenement] | None = None) -> str:
    p = systeme.passerelle
    evts = list(p.evenements if evenements is None else evenements)
    syn = _synthese(evts)
    transitions = [e for e in evts if e.raison == Raison.CHANGEMENT_ETAT]
    quarantaines = [e for e in evts if e.decision == Decision.QUARANTAINE]
    alertes_stat = [e for e in evts if e.type == TypeEvenement.ALERTE and e.niveau == 3
                    and e.raison != Raison.CHANGEMENT_ETAT]
    etat = systeme.automate.etat.etat
    journal = systeme.journal.verifier() if systeme.journal else None
    sites_coupes = systeme.reseau.sites_critiques_coupes()

    L: list[str] = []
    L.append("# Rapport d'incident pré-rempli : Smart Meter Shield")
    L.append("")
    L.append("*Destinataire : Agence nationale de la cybersécurité (ANCS). "
             "Document généré automatiquement à partir du journal d'audit ; à valider avant envoi. "
             "Toutes les données proviennent d'une simulation.*")
    L.append("")
    L.append("## 1. Synthèse")
    L.append(f"- État de la réponse : **{LIBELLES_ETAT[etat]}**")
    L.append(f"- Moment du rapport : {_horodatage(systeme.horloge.maintenant())}")
    L.append(f"- Ordres examinés : {syn['nb_ordres']}")
    for k, v in sorted(syn["par_decision"].items()):
        L.append(f"  - {k} : {v}")
    L.append(f"- Zones concernées par des ordres bloqués : {', '.join(syn['zones']) or 'aucune'}")
    L.append(f"- Compteurs actuellement coupés : {systeme.reseau.nb_coupes()} "
             f"sur {len(systeme.topologie)}")
    L.append(f"- Sites critiques coupés : {', '.join(sites_coupes) if sites_coupes else 'aucun'}")
    isoles = sorted(p.concentrateurs_isoles)
    L.append(f"- Concentrateurs en quarantaine : {', '.join(isoles) if isoles else 'aucun'}")
    L.append("")
    L.append("## 2. Motifs des blocages")
    if syn["par_raison"]:
        for raison, n in syn["par_raison"].most_common():
            L.append(f"- {LIBELLES_RAISON[raison]} : {n}")
    else:
        L.append("- Aucun ordre bloqué.")
    L.append("")
    L.append("## 3. Changements d'état de la réponse")
    if transitions:
        for e in transitions:
            d = e.details
            L.append(f"- {_horodatage(e.horodatage_ms)} : {d.get('de')} → **{d.get('vers')}** "
                     f"({d.get('motif')}, score {d.get('score')})")
    else:
        L.append("- Aucun changement d'état.")
    L.append("")
    L.append("## 4. Détection statistique et quarantaines")
    if alertes_stat or quarantaines:
        for e in alertes_stat + quarantaines:
            L.append(f"- {_horodatage(e.horodatage_ms)} : {LIBELLES_RAISON[e.raison]} "
                     f"(cible : {e.cible})")
    else:
        L.append("- Aucune alerte statistique.")
    L.append("")
    L.append("## 5. Intégrité du journal")
    if journal is None:
        L.append("- Aucun journal chaîné actif pour cette session.")
    else:
        L.append(f"- Entrées : {journal.nb_lignes} ; verdict : "
                 f"**{'intègre' if journal.valide else 'ALTÉRÉ'}** ({journal.message})")
        L.append(f"- Empreinte de la dernière entrée : `{systeme.journal.dernier_hash}`")
        L.append(f"- Sceau du journal : `{systeme.journal.recu()['sceau']}`")
    L.append("")
    L.append("## 6. Mesures recommandées")
    L.append("- Vérifier les identifiants des opérateurs concernés et les révoquer si nécessaire.")
    L.append("- Conserver le journal d'audit et son empreinte comme preuve.")
    L.append("- Ne lever le confinement qu'après analyse et approbation par quorum.")
    return "\n".join(L) + "\n"


def generer_rapport_html(systeme: Systeme, evenements: list[Evenement] | None = None) -> str:
    """Version HTML autonome, mise en page pour l'impression (PDF depuis le navigateur)."""
    md = generer_rapport_markdown(systeme, evenements)
    corps: list[str] = []
    liste_ouverte = False
    for ligne in md.splitlines():
        echap = html.escape(ligne)
        echap = _gras(echap)
        if ligne.startswith("# "):
            corps.append(f"<h1>{echap[2:]}</h1>")
        elif ligne.startswith("## "):
            if liste_ouverte:
                corps.append("</ul>"); liste_ouverte = False
            corps.append(f"<h2>{echap[3:]}</h2>")
        elif ligne.lstrip().startswith("- "):
            if not liste_ouverte:
                corps.append("<ul>"); liste_ouverte = True
            corps.append(f"<li>{echap.lstrip()[2:]}</li>")
        elif ligne.strip():
            if liste_ouverte:
                corps.append("</ul>"); liste_ouverte = False
            corps.append(f"<p>{echap}</p>")
    if liste_ouverte:
        corps.append("</ul>")
    return (
        "<!DOCTYPE html><html lang=\"fr\"><head><meta charset=\"utf-8\">"
        "<title>Rapport d'incident : Smart Meter Shield</title>"
        "<style>body{font-family:Segoe UI,Arial,sans-serif;max-width:800px;margin:2rem auto;"
        "color:#0f172a;line-height:1.5}h1{border-bottom:3px solid #f59e0b;padding-bottom:.3rem}"
        "h2{color:#0b3a66;margin-top:1.6rem}code{background:#eef2f7;padding:.1rem .3rem}"
        "@media print{body{margin:0}}</style></head><body>" + "\n".join(corps) + "</body></html>"
    )


def _gras(texte: str) -> str:
    import re
    texte = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", texte)
    texte = re.sub(r"`(.+?)`", r"<code>\1</code>", texte)
    return re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", texte)
