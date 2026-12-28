import pytest

from attacks import SCENARIOS, ResultatScenario, Scenario, lancer
from attacks.s4_site_critique import S4SiteCritique
from shield.decision import Etat
from shield.events import Decision, Raison
from shield.systeme import construire_systeme, preparer_systeme

CLE = bytes(range(32))


def pret(**kw):
    return preparer_systeme(construire_systeme(cle_maitre=CLE, **kw))


@pytest.mark.parametrize("sid", ["S1", "S2", "S3", "S4", "S5", "S6"])
def test_scenario_produit_le_resultat_attendu(sid):
    s = pret()
    res = lancer(sid, s, seed=1)
    assert isinstance(res, ResultatScenario) and res.id == sid
    assert res.evenements, "le scénario doit produire des événements"
    assert res.succes, res.verifications
    assert res.attendu


def test_interface_commune():
    assert set(SCENARIOS) == {"S1", "S2", "S3", "S4", "S5", "S6"}
    for cls in SCENARIOS.values():
        assert issubclass(cls, Scenario) and cls.nom and cls.attendu
    with pytest.raises(KeyError):
        lancer("S9", pret())


def test_preparation_laisse_le_reseau_sous_tension_et_calibre():
    s = pret()
    assert s.reseau.nb_coupes() == 0 and s.passerelle.etat_masse.figee
    assert s.automate.etat.etat == Etat.NORMAL


@pytest.mark.parametrize("seed", [0, 1, 2, 3, 4])
def test_s3_plusieurs_graines(seed):
    res = lancer("S3", pret(), seed)
    m = res.mesures
    assert res.succes, res.verifications
    assert m["delai_premier_gel_ms"] < 2000 and m["delai_alerte_ms"] < 2000
    assert m["ordres_passes_avant_gel"] <= 5 and m["compteurs_coupes"] <= 5
    assert m["ordres_geles"] >= 290


def test_s3_sans_calibrage_marche_aussi_avec_lambda_par_defaut():
    s = construire_systeme(cle_maitre=CLE)
    assert lancer("S3", s, 0).succes


@pytest.mark.parametrize("seed", [0, 1])
def test_s5_les_deux_signes_du_biais(seed):
    res = lancer("S5", pret(), seed)
    assert res.succes, res.verifications
    assert res.mesures["biais_applique"] in (-0.3, 0.3)


def test_s5_les_deux_signes_sont_couverts():
    signes = {lancer("S5", pret(), g).mesures["biais_applique"] for g in range(6)}
    assert signes == {-0.3, 0.3}


def test_s4_chemin_legitime_fonctionne_apres_l_attaque():
    s = pret()
    res = S4SiteCritique(s).run(0)
    assert res.succes
    # un humain légitime, avec deux approbateurs distincts, peut toujours agir
    ouvertes = s.passerelle.demandes_ouvertes()
    assert ouvertes
    d = ouvertes[0]
    s.passerelle.approuver(d.id, "approbateur-2")  # + approbateur-1 déjà enregistré
    s.horloge.avancer(s.cfg.masse.delai_retractation_ms)
    evts = s.passerelle.avancer_temps()
    assert any(e.raison == Raison.QUORUM_ATTEINT and e.decision == Decision.ACCEPTE for e in evts)
    assert not s.reseau.est_alimente(d.ordre.compteur_id)


def test_scenarios_deterministes_pour_une_graine():
    def empreinte(sid):
        r = lancer(sid, pret(), 7)
        return [(e.horodatage_ms, e.decision.value, e.raison.value, e.cible) for e in r.evenements]
    for sid in ("S1", "S2", "S3", "S4"):
        assert empreinte(sid) == empreinte(sid)


def test_journal_integre_apres_chaque_scenario():
    from audit.journal import Journal
    for sid in SCENARIOS:
        j = Journal()
        s = pret(journal=j)
        lancer(sid, s, 0)
        assert j.verifier().valide and len(j) > 0


def test_s1_ne_laisse_aucune_trace_sur_le_reseau():
    s = pret()
    res = lancer("S1", s, 0)
    assert res.mesures["compteurs_coupes"] == 0
    assert all(e.decision == Decision.REJETE for e in res.evenements if e.niveau == 1)
