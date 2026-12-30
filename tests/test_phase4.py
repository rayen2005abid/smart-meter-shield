import numpy as np
import pytest

from shield import stat
from shield.config import ConfigAutomate, ConfigSimulation, ConfigStat
from shield.decision import Etat, TransitionInterdite, TRANSITIONS, traiter_signal, EtatReponse
from shield.events import Commande, Decision, Raison
from shield.systeme import construire_systeme
from sim.load import generer_charge
from sim.topology import generer_topologie
from sim.transformer import DefautsMesure, mesures_transformateurs

CS, ST = ConfigSimulation(), ConfigStat()
IPJ = 96


@pytest.fixture(scope="module")
def monde():
    topo = generer_topologie(CS)
    ch = generer_charge(topo, CS, IPJ * 45)
    mes = mesures_transformateurs(topo, ch, CS, DefautsMesure(prob_manquante=0.01, prob_decalage=0.01))
    cal = IPJ * 30
    ref = stat.calibrer_reference(topo, ch[:, :cal], {k: v[:cal] for k, v in mes.items()}, CS, ST)
    return topo, ch, mes, ref


def analyser(monde, rep, jour=40, horodatages=None):
    topo, _, mes, ref = monde
    sl = slice(jour * IPJ, (jour + 1) * IPJ)
    return stat.analyser(ref, topo, rep[:, sl], {k: v[sl] for k, v in mes.items()}, CS, ST,
                         jour * IPJ, horodatages)


def test_calibration_demande_7_jours(monde):
    topo, ch, mes, _ = monde
    with pytest.raises(ValueError):
        stat.calibrer_reference(topo, ch[:, :IPJ * 3], {k: v[:IPJ * 3] for k, v in mes.items()}, CS, ST)


def test_aucune_alerte_en_fonctionnement_normal(monde):
    topo, ch, _, _ = monde
    faux, total = 0, 0
    for jour in range(30, 44):
        r = analyser(monde, ch, jour)
        assert not r.transformateurs and not r.concentrateurs
        faux += len(r.compteurs)
        total += len(topo)
    assert faux / total < 0.05


def test_donnees_manquantes_ne_sont_pas_une_fraude(monde):
    topo, ch, mes, ref = monde
    sl = slice(40 * IPJ, 41 * IPJ)
    m = {k: v[sl].copy() for k, v in mes.items()}
    m["tr-0"][::2] = np.nan  # la moitié des mesures manque
    r = stat.analyser(ref, topo, ch[:, sl], m, CS, ST, 40 * IPJ)
    assert not r.transformateurs


@pytest.mark.parametrize("facteur", [0.7, 1.3, 0.9, 1.1])
def test_biais_zone_entiere_detecte_par_bilan_energie(monde, facteur):
    topo, ch, _, _ = monde
    rep = ch.copy()
    idx = [topo.indice(c.id) for c in topo.compteurs_de_zone("zone-0")]
    rep[idx] *= facteur
    r = analyser(monde, rep)
    assert [a.transformateur for a in r.transformateurs] == ["tr-0"]
    assert r.transformateurs[0].raison == Raison.BILAN_ENERGIE_ANORMAL
    assert r.score_global > 0


def test_biais_partiel_detecte_par_score_z(monde):
    topo, ch, _, _ = monde
    rep = ch.copy()
    cibles = [c.id for c in topo.compteurs_de_zone("zone-0")][:50]
    for cid in cibles:
        rep[topo.indice(cid)] *= 0.9
    r = analyser(monde, rep)
    detectes = {a.compteur_id for a in r.compteurs}
    assert len(detectes & set(cibles)) >= 45
    assert len(detectes - set(cibles)) <= 5


def test_mad_nul_sans_erreur(monde):
    topo, ch, _, ref = monde
    z = stat.scores_z(ref, topo, np.ones_like(ch[:, :IPJ]), 40 * IPJ)
    assert np.isfinite(z).all()


def test_concentrateur_fige_detecte_et_exclu(monde):
    topo, ch, _, _ = monde
    rep = ch.copy()
    conc = "dcu-1-0"
    idx = [topo.indice(c.id) for c in topo.compteurs_de_concentrateur(conc)]
    d = 40
    rep[np.ix_(idx, range(d * IPJ + 40, (d + 1) * IPJ))] = rep[np.ix_(idx, [d * IPJ + 39])]
    r = analyser(monde, rep, d)
    assert [a.concentrateur for a in r.concentrateurs] == [conc]
    assert all(topo.compteur(a.compteur_id).concentrateur != conc for a in r.compteurs)


def test_horodatages_incoherents_detectes(monde):
    topo, ch, _, _ = monde
    ts = {c: np.arange(IPJ) * CS.pas_ms for c in topo.concentrateurs}
    ts["dcu-2-1"] = ts["dcu-2-1"].copy()
    ts["dcu-2-1"][50:] = ts["dcu-2-1"][49]
    r = analyser(monde, ch, 40, ts)
    assert [a.concentrateur for a in r.concentrateurs] == ["dcu-2-1"]


def test_suspects_expliques_et_tries(monde):
    topo, ch, _, _ = monde
    rep = ch.copy()
    rep[[topo.indice(c.id) for c in topo.compteurs_de_zone("zone-0")]] *= 0.7
    s = analyser(monde, rep).suspects()
    assert s and all("raison" in l and "score" in l for l in s)
    assert [l["score"] for l in s] == sorted([l["score"] for l in s], reverse=True)


def test_cusum_derive_lente():
    rng = np.random.default_rng(0)
    s = np.zeros(1)
    for _ in range(200):
        s = stat.cusum_pas(s, rng.normal(0, 1, 1), 1.0)
    bruit = s[0]
    s = np.zeros(1)
    for _ in range(200):
        s = stat.cusum_pas(s, rng.normal(2.0, 1, 1), 1.0)
    assert s[0] > bruit + 50


# --- automate -----------------------------------------------------------------------
CFGA = ConfigAutomate()


def test_table_transitions_complete():
    assert Etat.NORMAL not in TRANSITIONS[Etat.CONFINEMENT]
    assert Etat.SURVEILLANCE not in TRANSITIONS[Etat.CONFINEMENT]


def test_escalade_immediate_et_retour_progressif():
    e = EtatReponse()
    e, t = traiter_signal(e, 0.9, 1000, CFGA)
    assert t == (Etat.NORMAL, Etat.CONFINEMENT)
    # trop tôt : pas de retour
    e, t = traiter_signal(e, 0.0, 1000 + CFGA.duree_retour_normal_ms - 1, CFGA)
    assert t is None and e.etat == Etat.CONFINEMENT
    # un cran à la fois
    e, t = traiter_signal(e, 0.0, 1000 + CFGA.duree_retour_normal_ms, CFGA)
    assert t == (Etat.CONFINEMENT, Etat.ALERTE)
    e, t = traiter_signal(e, 0.0, 1000 + CFGA.duree_retour_normal_ms + 1, CFGA)
    assert t is None
    d = 1000 + 2 * CFGA.duree_retour_normal_ms
    e, t = traiter_signal(e, 0.0, d, CFGA)
    assert t == (Etat.ALERTE, Etat.SURVEILLANCE)
    e, t = traiter_signal(e, 0.0, d + CFGA.duree_retour_normal_ms, CFGA)
    assert t == (Etat.SURVEILLANCE, Etat.NORMAL)


def test_signal_soutenu_empeche_le_retour():
    e = EtatReponse()
    traiter_signal(e, 0.9, 0, CFGA)
    traiter_signal(e, 0.9, CFGA.duree_retour_normal_ms - 1, CFGA)
    _, t = traiter_signal(e, 0.0, CFGA.duree_retour_normal_ms + 5, CFGA)
    assert t is None and e.etat == Etat.CONFINEMENT


def test_transition_hors_table_interdite():
    # la table interdit Confinement -> Normal : on vérifie la garde en forçant l'état
    assert Etat.NORMAL not in TRANSITIONS[Etat.CONFINEMENT]
    with pytest.raises(TransitionInterdite):
        # simule une cible invalide via une table volontairement altérée
        import shield.decision as d
        sauve = d.TRANSITIONS[Etat.NORMAL]
        d.TRANSITIONS[Etat.NORMAL] = frozenset()
        try:
            d.traiter_signal(EtatReponse(), 0.9, 0, CFGA)
        finally:
            d.TRANSITIONS[Etat.NORMAL] = sauve


def test_automate_rafale_passe_en_confinement_et_quorum_exige():
    s = construire_systeme(cle_maitre=bytes(range(32)))
    ordinaires = [c for c in s.topologie.compteurs if not c.critique and c.zone == "zone-0"]
    for k in range(60):
        s.horloge.avancer(30)
        s.passerelle.traiter_ordre(s.centre.emettre(ordinaires[k].id, Commande.COUPURE))
    assert s.automate.etat.etat == Etat.CONFINEMENT and s.passerelle.confinement
    # en confinement, un ordre sensible ordinaire exige le quorum
    s.horloge.avancer(30_000)
    e = s.passerelle.traiter_ordre(s.centre.emettre(ordinaires[100].id, Commande.COUPURE))
    assert e.decision == Decision.GELE and e.raison == Raison.CONFINEMENT_QUORUM_REQUIS


def test_automate_ordres_falsifies_repetes():
    from shield import auth
    from shield.keys import GestionnaireCles
    s = construire_systeme(cle_maitre=bytes(range(32)))
    mauvaise = GestionnaireCles(b"z" * 32)
    for i in range(3):
        o = auth.signer(mauvaise, "op-1", "zone-0", "cpt-0001", Commande.COUPURE,
                        f"{i:032x}", s.horloge.maintenant())
        s.passerelle.traiter_ordre(o)
    assert s.automate.etat.etat == Etat.SURVEILLANCE


def test_automate_stat_quarantaine_concentrateur(monde):
    topo, ch, _, _ = monde
    s = construire_systeme(cle_maitre=bytes(range(32)))
    rep = ch.copy()
    idx = [topo.indice(c.id) for c in topo.compteurs_de_concentrateur("dcu-1-0")]
    rep[np.ix_(idx, range(40 * IPJ + 40, 41 * IPJ))] = rep[np.ix_(idx, [40 * IPJ + 39])]
    r = analyser(monde, rep, 40)
    evts = s.automate.appliquer_stat(r)
    assert "dcu-1-0" in s.passerelle.concentrateurs_isoles
    assert any(e.decision == Decision.QUARANTAINE for e in evts)
    victime = next(c for c in topo.compteurs_de_concentrateur("dcu-1-0") if not c.critique)
    # le score maximal place l'automate en Confinement : un ordre sensible exige alors le quorum
    sensible = s.passerelle.traiter_ordre(s.centre.emettre(victime.id, Commande.COUPURE))
    assert sensible.raison == Raison.CONFINEMENT_QUORUM_REQUIS
    # un ordre non sensible atteint le concentrateur, qui est isolé : il n'est pas livré
    e = s.passerelle.traiter_ordre(s.centre.emettre(victime.id, Commande.LECTURE))
    assert e.raison == Raison.CONCENTRATEUR_ISOLE


def test_automate_reinitialisation():
    s = construire_systeme(cle_maitre=bytes(range(32)))
    s.automate.signaler(0.9, s.horloge.maintenant(), "test")
    assert s.passerelle.confinement
    s.automate.reinitialiser()
    assert s.automate.etat.etat == Etat.NORMAL and not s.passerelle.confinement


def test_mode_degrade_n_est_jamais_contourne_par_confinement():
    s = construire_systeme(cle_maitre=bytes(range(32)))
    s.passerelle.indisponible = True
    s.automate.signaler(0.9, s.horloge.maintenant(), "test")
    e = s.passerelle.traiter_ordre(s.centre.emettre("cpt-0003", Commande.COUPURE))
    assert e.raison == Raison.MODE_DEGRADE


# --- compteurs muets -------------------------------------------------------------------
@pytest.mark.parametrize("nb_muets", [1, 10, 25])
@pytest.mark.parametrize("facteur", [0.7, 0.9, 1.1])
def test_compteurs_muets_ne_masquent_pas_une_fraude(monde, nb_muets, facteur):
    topo, ch, _, _ = monde
    rep = ch.copy()
    idx = [topo.indice(c.id) for c in topo.compteurs_de_zone("zone-1")]
    rep[idx] *= facteur
    rep[idx[:nb_muets]] = np.nan
    r = analyser(monde, rep)
    assert [a.transformateur for a in r.transformateurs] == ["tr-1"]
    assert [(a.transformateur, len(a.compteurs)) for a in r.silences] == [("tr-1", nb_muets)]


def test_silence_signale_sans_accuser_de_fraude(monde):
    topo, ch, _, _ = monde
    assert not analyser(monde, ch).silences
    rep = ch.copy()
    rep[topo.indice(topo.compteurs_de_zone("zone-0")[3].id)] = np.nan
    r = analyser(monde, rep)
    assert not r.transformateurs and len(r.silences) == 1 and r.score_global < 0.3
    rep[[topo.indice(c.id) for c in topo.compteurs_de_zone("zone-0")]] = np.nan  # zone entière muette
    r = analyser(monde, rep)
    assert not r.transformateurs and 0.6 <= r.score_global < 0.85


def test_compteur_muet_ne_masque_pas_un_concentrateur_fige(monde):
    topo, ch, _, _ = monde
    rep = ch[:, 40 * IPJ:41 * IPJ].copy()
    idx = [topo.indice(c.id) for c in topo.compteurs_de_concentrateur("dcu-0-0")]
    rep[idx, -12:] = rep[idx, -12][:, None]
    rep[idx[0]] = np.nan
    assert [a.concentrateur for a in stat.concentrateurs_figes(topo, rep, ST)] == ["dcu-0-0"]


def test_silence_journalise_par_l_automate(monde):
    topo, ch, _, _ = monde
    rep = ch.copy()
    rep[topo.indice(topo.compteurs[3].id)] = np.nan
    s = construire_systeme(cle_maitre=bytes(range(32)))
    r = analyser(monde, rep)
    r.compteurs.clear()  # le jour 40 contient une fausse alerte de score z, sans rapport
    evts = s.automate.appliquer_stat(r)
    assert [e.raison for e in evts] == [Raison.COMPTEURS_MUETS]
    assert s.automate.etat.etat == Etat.NORMAL
