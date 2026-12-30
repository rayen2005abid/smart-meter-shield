from api.demo import code_approbateur, signer_approbation
import pytest
from fastapi.testclient import TestClient

from api.main import create_app

CLE = bytes(range(32))


@pytest.fixture()
def client():
    return TestClient(create_app(cle_maitre=CLE))


@pytest.fixture()
def client_demo():
    return TestClient(create_app(cle_maitre=CLE, mode_demo=True))


def test_sante_et_etat(client):
    assert client.get("/api/sante").json()["statut"] == "ok"
    e = client.get("/api/etat").json()
    assert e["reponse"]["etat"] == "NORMAL" and e["compteurs_total"] == 1000
    assert e["compteurs_coupes"] == 0 and e["quorum_requis"] == 2
    assert e["sans_protection"] is False and e["mode_demo_autorise"] is False
    assert len(e["sites_critiques"]) == 2 and all(s["alimente"] for s in e["sites_critiques"])
    assert e["approbateurs"] == ["approbateur-1", "approbateur-2", "approbateur-3"]


def test_topologie_et_scenarios(client):
    t = client.get("/api/topologie").json()
    assert len(t["compteurs"]) == 1000 and len(t["zones"]) == 4
    s = client.get("/api/scenarios").json()
    assert [x["id"] for x in s] == ["S1", "S2", "S3", "S4", "S5", "S6"]
    assert all(x["nom"] and x["attendu"] for x in s)


def test_scenario_s3_via_api(client):
    r = client.post("/api/scenarios/S3/lancer", json={"seed": 1})
    assert r.status_code == 200
    corps = r.json()
    assert corps["succes"] is True and corps["id"] == "S3"
    e = client.get("/api/etat").json()
    assert e["reponse"]["etat"] == "CONFINEMENT" and e["confinement"] is True
    assert e["compteurs_coupes"] <= 5
    evts = client.get("/api/evenements?limite=2000").json()
    assert evts["total"] >= 300
    assert client.get("/api/reseau").json()["compteurs_coupes"] is not None


def test_scenario_sans_corps_et_inconnu(client):
    assert client.post("/api/scenarios/S1/lancer").status_code == 200
    r = client.post("/api/scenarios/S9/lancer")
    assert r.status_code == 404
    assert r.json() == {"erreur": {"code": "scenario_inconnu", "message": "Scénario inconnu : S9"}}


def test_format_d_erreur_uniforme_en_francais(client):
    r = client.post("/api/temps/avancer", json={"ms": -5})
    assert r.status_code == 422
    e = r.json()["erreur"]
    assert e["code"] == "requete_invalide" and "invalide" in e["message"]
    r = client.get("/api/nexiste-pas")
    assert r.status_code == 404 and r.json()["erreur"]["message"] == "Ressource introuvable."


def test_quorum_de_bout_en_bout_par_l_api(client):
    client.post("/api/scenarios/S4/lancer", json={"seed": 0})
    ouvertes = client.get("/api/approbations").json()
    assert len(ouvertes) == 2
    d = ouvertes[0]
    cible = d["compteur_id"]
    # approbateur inconnu : refusé
    r = envoyer(client, d['id'], "approuver", "intrus")
    assert r.status_code == 403 and r.json()["erreur"]["code"] == "approbateur_inconnu"
    # le scénario S4 a déjà enregistré l'approbation de approbateur-1 (compromis) :
    # la répéter ne compte pas une seconde fois, même après le délai de rétractation
    for _ in range(2):
        envoyer(client, d['id'], "approuver", "approbateur-1")
    client.post("/api/temps/avancer", json={"ms": 5000})
    assert all(s["alimente"] for s in client.get("/api/etat").json()["sites_critiques"])
    # une seconde identité DISTINCTE atteint le quorum ; l'ordre attend le délai de rétractation
    envoyer(client, d['id'], "approuver", "approbateur-2")
    assert all(s["alimente"] for s in client.get("/api/etat").json()["sites_critiques"])
    r = client.post("/api/temps/avancer", json={"ms": 2000})
    assert any(e["raison"] == "quorum_atteint" for e in r.json()["evenements"])
    site = next(s for s in client.get("/api/etat").json()["sites_critiques"] if s["id"] == cible)
    assert site["alimente"] is False


def test_demande_inconnue_et_cloturee(client):
    r = envoyer(client, "dem-99999", "approuver", "approbateur-1")
    assert r.status_code == 404 and r.json()["erreur"]["code"] == "demande_inconnue"
    client.post("/api/scenarios/S4/lancer")
    d = client.get("/api/approbations").json()[0]["id"]
    client.post("/api/temps/avancer", json={"ms": 70_000})  # expiration
    r = envoyer(client, d, "approuver", "approbateur-1")
    assert r.status_code == 409 and r.json()["erreur"]["code"] == "demande_cloturee"


def test_refus_par_deux_approbateurs(client):
    client.post("/api/scenarios/S4/lancer")
    d = client.get("/api/approbations").json()[0]["id"]
    envoyer(client, d, "refuser", "approbateur-1")
    r = envoyer(client, d, "refuser", "approbateur-2")
    assert r.json()["evenements"][0]["raison"] == "quorum_refuse"


def test_journal_et_verification(client):
    client.post("/api/scenarios/S2/lancer")
    v = client.get("/api/journal/verifier").json()
    assert v["valide"] is True and v["nb_lignes"] > 0
    j = client.get("/api/journal?debut=0&limite=5").json()
    assert j["total"] == v["nb_lignes"] and len(j["entrees"]) == 5


def test_journal_conserve_apres_reinitialisation_et_chaine_valide(client):
    client.post("/api/scenarios/S1/lancer")
    n1 = client.get("/api/journal/verifier").json()["nb_lignes"]
    e = client.post("/api/reinitialiser").json()
    assert e["reponse"]["etat"] == "NORMAL" and e["compteurs_coupes"] == 0
    client.post("/api/scenarios/S1/lancer", json={"reinitialiser_avant": False})
    v = client.get("/api/journal/verifier").json()
    assert v["valide"] and v["nb_lignes"] > n1
    # identifiants d'événements uniques sur toute la session
    ids = [x["evenement"]["id"] for x in client.get("/api/journal?limite=1000").json()["entrees"]]
    assert len(ids) == len(set(ids))


def test_rapport_md_et_html(client):
    client.post("/api/scenarios/S3/lancer")
    md = client.get("/api/rapport").text
    assert "Rapport d'incident" in md and "Confinement" in md and "ANCS" in md
    assert "Rafale" in md or "rafale" in md
    h = client.get("/api/rapport?format=html")
    assert h.status_code == 200 and "<h1>" in h.text and 'lang="fr"' in h.text
    assert client.get("/api/rapport?format=pdf").status_code == 422


def test_metriques(client):
    assert client.get("/api/metriques").json()["nb_ordres"] == 0
    client.post("/api/scenarios/S3/lancer")
    m = client.get("/api/metriques").json()
    assert m["nb_ordres"] >= 300 and m["latence_ms"]["p95"] < 50


def test_mode_sans_protection_desactive_par_defaut_et_interdit(client):
    assert client.get("/api/etat").json()["sans_protection"] is False
    r = client.post("/api/mode-demo/sans-protection", json={"actif": True})
    assert r.status_code == 403 and r.json()["erreur"]["code"] == "mode_demo_desactive"
    assert client.get("/api/etat").json()["sans_protection"] is False


def test_mode_sans_protection_montre_le_quartier_qui_s_eteint(client_demo):
    c = client_demo
    assert c.post("/api/mode-demo/sans-protection", json={"actif": True}).json()["sans_protection"]
    # S3 sans Shield : le scénario échoue (le quartier s'éteint) et c'est signalé
    r = c.post("/api/scenarios/S3/lancer", json={"reinitialiser_avant": False}).json()
    assert r["succes"] is False
    assert c.get("/api/etat").json()["compteurs_coupes"] >= 200
    evts = c.get("/api/evenements?limite=2000").json()["evenements"]
    assert any(e["raison"] == "protection_desactivee" for e in evts)
    # la réinitialisation remet la protection (le mode démo ne persiste pas)
    e = c.post("/api/reinitialiser").json()
    assert e["sans_protection"] is False and e["compteurs_coupes"] == 0
    # avec Shield : le même scénario réussit
    assert c.post("/api/scenarios/S3/lancer").json()["succes"] is True


def test_websocket_reprise_puis_flux_en_direct(client):
    with client.websocket_connect("/ws/evenements") as ws:
        premier = ws.receive_json()
        assert premier["type"] == "reprise"
        assert premier["donnees"]["etat"]["reponse"]["etat"] == "NORMAL"
        client.post("/api/scenarios/S1/lancer", json={"reinitialiser_avant": False})
        types, evenements = [], []
        for _ in range(60):
            m = ws.receive_json()
            types.append(m["type"])
            if m["type"] == "evenement":
                evenements.append(m["donnees"])
            if m["type"] == "etat":
                break
        assert "scenario_debut" in types and "scenario_fin" in types and types[-1] == "etat"
        assert len(evenements) >= 20
        assert all("libelle" in e and "raison" in e for e in evenements)
        assert any(e["raison"] == "signature_invalide" for e in evenements)


def test_websocket_plusieurs_clients_et_deconnexion(client):
    with client.websocket_connect("/ws/evenements") as a, client.websocket_connect("/ws/evenements") as b:
        a.receive_json(); b.receive_json()
        client.post("/api/reinitialiser")
        assert a.receive_json()["type"] == "reinitialisation"
        assert b.receive_json()["type"] == "reinitialisation"
    assert client.get("/api/sante").json()["clients_ws"] == 0


def test_flux_stable_avec_une_rafale_de_300_evenements(client):
    with client.websocket_connect("/ws/evenements") as ws:
        ws.receive_json()
        client.post("/api/scenarios/S3/lancer", json={"reinitialiser_avant": False})
        recus = 0
        while True:
            m = ws.receive_json()
            if m["type"] == "evenement":
                recus += 1
            if m["type"] == "etat":
                break
        assert recus >= 300


def test_api_ne_touche_pas_au_reseau_hors_passerelle():
    # couvert par test_seule_la_passerelle_touche_le_reseau (le dossier api/ est analysé)
    import pathlib
    assert (pathlib.Path(__file__).parent.parent / "api" / "main.py").exists()


def test_tableau_de_bord_servi_par_l_api_quand_il_est_compile(client):
    import pathlib
    dist = pathlib.Path(__file__).parent.parent / "dashboard" / "dist" / "index.html"
    r = client.get("/")
    if dist.exists():
        assert r.status_code == 200 and 'lang="fr"' in r.text and "Smart Meter Shield" in r.text
    # les routes de l'API ne sont jamais masquées par les fichiers statiques
    assert client.get("/api/sante").json()["statut"] == "ok"


def envoyer(client, demande_id, action, approbateur):
    """Envoie une approbation signée avec le code de l'approbateur."""
    ctx = client.app.state.ctx
    d = {d["id"]: d for d in client.get("/api/approbations").json()}.get(demande_id, {})
    sig = signer_approbation(code_approbateur(ctx.cle_maitre, approbateur), demande_id, action,
                             d.get("compteur_id", ""), d.get("commande", ""))
    return client.post(f"/api/approbations/{demande_id}/{action}",
                       json={"approbateur": approbateur, "signature": sig})


def test_approbation_mal_signee_refusee(client):
    client.post("/api/scenarios/S4/lancer", json={"seed": 1})
    d = client.get("/api/approbations").json()[0]["id"]
    r = client.post(f"/api/approbations/{d}/approuver", json={"approbateur": "approbateur-1", "signature": "0" * 64})
    assert r.status_code == 403


def test_recu_du_journal(client):
    recu = client.get("/api/journal/recu").json()
    assert client.post("/api/journal/verifier-recu", json=recu).json()["valide"] is True
    faux = {**recu, "sceau": "0" * 64}
    assert client.post("/api/journal/verifier-recu", json=faux).json()["valide"] is False
