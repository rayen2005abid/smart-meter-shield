"""Mode observation et laboratoire d'attaques."""
import pytest
from fastapi.testclient import TestClient

from api.laboratoire import Attaque, essayer
from api.main import create_app
from shield.config import Configuration
from shield.events import Commande, Decision, Raison
from shield.systeme import construire_systeme, preparer_systeme

CFG = Configuration()


def essai(**kw):
    return essayer(CFG, Attaque(**kw))


def test_observation_transmet_tout_et_signale():
    s = preparer_systeme(construire_systeme(cle_maitre=bytes(range(32))))
    s.passerelle.observation = True
    ids = [c.id for c in s.topologie.compteurs_de_zone("zone-0") if not c.critique][:30]
    evts = []
    for cid in ids:
        s.horloge.avancer(30)
        evts.append(s.passerelle.traiter_ordre(s.centre.emettre(cid, Commande.COUPURE)))
    assert all(e.decision == Decision.ACCEPTE for e in evts)
    assert s.reseau.nb_coupes() == 30
    signales = [e for e in evts if e.raison == Raison.OBSERVATION]
    assert len(signales) == 25 and all(e.details["aurait"] == "gele" for e in signales)
    assert not s.passerelle.demandes_ouvertes()


def test_observation_n_isole_aucun_concentrateur():
    s = preparer_systeme(construire_systeme(cle_maitre=bytes(range(32))))
    s.passerelle.observation = True
    s.passerelle.bloquer_concentrateur("dcu-0-0", Raison.CONCENTRATEUR_EN_QUARANTAINE)
    assert not s.reseau.concentrateurs_isoles() and not s.passerelle.concentrateurs_isoles


def test_protection_par_defaut():
    assert construire_systeme(cle_maitre=bytes(range(32))).passerelle.observation is False


def test_compte_vole_en_rafale():
    r = essai(type="compte_vole", cible="zone-0", nb=200, duree_s=10)
    assert len(r["sans"]["coupes"]) == 200 and len(r["avec"]["coupes"]) == 5
    assert r["arret"]["raison"] == "rafale_detectee" and r["reponse"] == "Confinement"
    assert r["sans"]["kw_perdus"] > r["avec"]["kw_perdus"] > 0


def test_attaque_lente_montre_la_limite():
    r = essai(type="compte_vole", cible="reseau", nb=300, duree_s=86_400)
    assert 0 < len(r["avec"]["coupes"]) <= CFG.masse.max_compteurs_coupes
    assert r["enseignement"]["ton"] == "limite"


def test_petite_attaque_non_bloquee_est_annoncee():
    r = essai(type="compte_vole", cible="zone-1", nb=3, duree_s=60)
    assert len(r["avec"]["coupes"]) == 3 and r["enseignement"]["ton"] == "faible"


@pytest.mark.parametrize("type_,raison", [("faux", "signature_invalide"), ("rejeu", "rejeu")])
def test_faux_et_rejeu_bloques(type_, raison):
    r = essai(type=type_, cible="zone-2", nb=50, duree_s=10)
    assert r["sans"]["coupes"] and not r["avec"]["coupes"]
    assert r["arret"]["raison"] == raison and r["avec"]["ordres_passes"] == 0


def test_hopital_reste_alimente():
    r = essai(type="compte_vole", cible="hopital")
    assert r["sans"]["critiques_coupes"] == ["hopital"] and not r["avec"]["critiques_coupes"]


def test_oscillation_limitee():
    r = essai(type="oscillation", cible="zone-0", nb=50, duree_s=60)
    assert r["sans"]["bascules"] == r["nb_ordres"] and r["avec"]["bascules"] <= 10


def test_mode_observer_ne_change_rien_au_reseau():
    r = essai(type="compte_vole", cible="zone-0", nb=100, duree_s=10, mode="observer")
    assert r["sans"]["coupes"] == r["avec"]["coupes"] and r["nb_refuses"] == 95


def test_compteurs_menteurs():
    gros = essai(type="mesures", cible="zone-1", nb=150, part_pct=60)
    petit = essai(type="mesures", cible="zone-1", nb=20, part_pct=1)
    assert gros["detecte"] and gros["par_bilan"] and gros["kwh_caches"] > 0
    assert not petit["detecte"] and petit["enseignement"]["ton"] == "faible"


def test_api_laboratoire_sans_effet_sur_la_supervision():
    with TestClient(create_app(cle_maitre=bytes(range(32)))) as c:
        avant = c.get("/api/etat").json()
        r = c.post("/api/laboratoire/essais", json={"type": "compte_vole", "cible": "zone-0", "nb": 200})
        assert r.status_code == 200 and len(r.json()["evenements"]) == 200
        assert c.get("/api/etat").json() == avant
        assert c.post("/api/laboratoire/essais", json={"type": "faux", "cible": "zone-9"}).status_code == 404
        assert c.post("/api/laboratoire/essais", json={"type": "faux", "nb": 5000}).status_code == 422
        d = c.get("/api/plateforme/donnees").json()
        assert len(d["compteurs"]) == len(d["charge_w"]) == 1000 and len(d["charge_w"][0]) == 96


@pytest.mark.parametrize("params,etape", [
    (dict(type="faux", nb=20), 0), (dict(type="rejeu", nb=5, duree_s=10), 2), (dict(type="rejeu", nb=1, duree_s=60), 2),
    (dict(type="compte_vole", cible="hopital"), 3), (dict(type="compte_vole", nb=50), 4),
])
def test_trajet_montre_le_controle_qui_arrete(params, etape):
    r = essai(**params)
    arrete, normal = r["exemples"]["arrete"], r["exemples"]["normal"]
    assert arrete["etape"] == etape and len(arrete["valeurs"]) == etape + 1
    assert normal["passe"] and normal["etape"] == 5 and len(normal["valeurs"]) == 5
    assert r["journal"]["intact"] and r["journal"]["lignes"] >= r["nb_ordres"]


def test_vieil_ordre_copie_arrete_par_l_heure():
    r = essai(type="rejeu", nb=10, duree_s=600)
    assert {e["etape"] for e in r["evenements"]} == {1, 2}  # copie récente, puis trop vieille


@pytest.mark.parametrize("params", [dict(type="compte_vole", cible="hopital"), dict(type="compte_vole", nb=50),
                                    dict(type="oscillation", nb=30, duree_s=60)])
def test_suite_les_deux_personnes_decident_vraiment(params):
    s = essai(**params)["suite"]
    i = s["accord"]["issues"]
    assert (i["refuser"]["statut"], i["refuser"]["change"]) == ("refusee", False)
    assert (i["attendre"]["statut"], i["attendre"]["change"]) == ("expiree", False)
    assert (i["accorder"]["statut"], i["accorder"]["change"]) == ("autorisee", True)
    assert "Rapport d'incident" in s["rapport"] and 1 <= s["retour_min"] <= 5


def test_suite_sans_ordre_gele_ne_demande_aucun_accord():
    assert essai(type="faux", nb=20)["suite"]["accord"] is None
    assert essai(type="compte_vole", nb=20, mode="observer")["suite"]["accord"] is None
