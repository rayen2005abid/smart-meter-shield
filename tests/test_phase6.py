"""Limite cumulée, plans de travaux, rejeu après redémarrage et mode réseau."""
import json
import socket
import threading
import time
import urllib.error
import urllib.request

import pytest
import uvicorn
from fastapi.testclient import TestClient

from api.demo import code_approbateur, signer_plan
from api.main import create_app
from shield.auth import EtatAuth, verifier
from shield.config import ConfigAuth
from shield.events import Commande, Decision, Ordre, Raison
from shield.keys import GestionnaireCles
from shield.quorum import ErreurQuorum
from shield.systeme import construire_systeme, preparer_systeme
from shield.terrain import LienTerrain, signer_message
from terrain import creer_terrain

CLE = bytes(range(32))
H = 3_600_000


def systeme(**kw):
    return preparer_systeme(construire_systeme(cle_maitre=CLE, **kw))


def ordinaires(s, n, zone="zone-0"):
    return [c.id for c in s.reseau.topologie.compteurs if c.zone == zone and not c.critique][:n]


def couper(s, cid, commande=Commande.COUPURE, pause=30_000):
    s.horloge.avancer(pause)
    return s.passerelle.traiter_ordre(s.centre.emettre(cid, commande))


# --- limite cumulée ---------------------------------------------------------------------
def test_la_limite_se_libere_apres_24_h():
    s = systeme()
    evts = [couper(s, c) for c in ordinaires(s, 41)]
    assert [e.decision for e in evts] == [Decision.ACCEPTE] * 40 + [Decision.GELE]
    assert evts[-1].raison == Raison.LIMITE_CUMULEE
    s.horloge.avancer(23 * H)
    for _ in range(3):  # le confinement redescend cran par cran
        s.horloge.avancer(H // 3)
        s.automate.tick()
    assert not s.passerelle.confinement
    assert couper(s, ordinaires(s, 42)[-1]).decision == Decision.ACCEPTE


def test_retablir_libere_une_place():
    s = systeme()
    cs = ordinaires(s, 41)
    for c in cs[:40]:
        couper(s, c)
    assert couper(s, cs[0], Commande.RETABLISSEMENT).decision == Decision.ACCEPTE
    assert couper(s, cs[40]).decision == Decision.ACCEPTE


def test_ordre_gele_ou_approuve_ne_compte_pas():
    s = systeme()
    c = ordinaires(s, 1)[0]
    s.passerelle.confinement = True
    e = couper(s, c)
    assert e.decision == Decision.GELE and not s.passerelle.etat_masse.compteurs_coupes
    for a in ("approbateur-1", "approbateur-2"):
        s.passerelle.approuver(e.details["demande_id"], a)
    s.horloge.avancer(120_000)
    s.passerelle.avancer_temps()
    assert s.reseau.nb_coupes() == 1 and not s.passerelle.etat_masse.compteurs_coupes


def test_retablissement_par_quorum_decompte():
    s = systeme()
    c = ordinaires(s, 1)[0]
    couper(s, c)
    assert c in s.passerelle.etat_masse.compteurs_coupes
    s.passerelle.confinement = True
    e = couper(s, c, Commande.RETABLISSEMENT)
    for a in ("approbateur-1", "approbateur-2"):
        s.passerelle.approuver(e.details["demande_id"], a)
    s.horloge.avancer(120_000)
    s.passerelle.avancer_temps()
    assert s.reseau.nb_coupes() == 0 and not s.passerelle.etat_masse.compteurs_coupes


# --- plans de travaux -------------------------------------------------------------------
def test_60_coupures_en_8_h_passent_avec_un_plan():
    s = systeme()
    cs = ordinaires(s, 60)
    p = s.passerelle.proposer_plan("op-1", cs, 9 * H)
    s.passerelle.approuver_plan(p.id, "approbateur-1")
    s.passerelle.approuver_plan(p.id, "approbateur-1")  # deux fois la même personne
    assert not p.actif
    s.passerelle.approuver_plan(p.id, "approbateur-2")
    assert p.actif
    assert all(couper(s, c, pause=8 * H // 60).decision == Decision.ACCEPTE for c in cs)
    assert not s.passerelle.etat_masse.compteurs_coupes  # la limite reste entière


def test_un_plan_ne_desactive_pas_les_autres_defenses():
    s = systeme()
    cs = ordinaires(s, 60)
    p = s.passerelle.proposer_plan("op-1", cs, H)
    for a in ("approbateur-1", "approbateur-2"):
        s.passerelle.approuver_plan(p.id, a)
    evts = [couper(s, c, pause=50) for c in cs]
    assert any(e.raison == Raison.RAFALE_DETECTEE for e in evts)
    s.passerelle.confinement = True
    assert couper(s, cs[-1]).decision == Decision.GELE
    critique = next(c.id for c in s.reseau.topologie.compteurs if c.critique)
    for mauvais in ([critique], ["cpt-9999"], []):
        with pytest.raises(ErreurQuorum):
            s.passerelle.proposer_plan("op-1", mauvais, H)


def test_plan_expire_et_usage_unique():
    s = systeme()
    c = ordinaires(s, 1)[0]
    p = s.passerelle.proposer_plan("op-1", [c], H)
    for a in ("approbateur-1", "approbateur-2"):
        s.passerelle.approuver_plan(p.id, a)
    plans = s.passerelle.etat_plans
    assert plans.couvre("op-2", c, s.horloge.maintenant()) is None
    assert couper(s, c).decision == Decision.ACCEPTE
    assert plans.couvre("op-1", c, s.horloge.maintenant()) is None
    s.horloge.avancer(H)
    plans.purger(s.horloge.maintenant())
    assert not plans.plans


def test_plan_par_l_api_exige_des_signatures_valides():
    client = TestClient(create_app(cle_maitre=CLE))
    p = client.post("/api/plans", json={"compteurs": ["cpt-0001", "cpt-0002"], "duree_ms": H}).json()
    url = f"/api/plans/{p['id']}/approuver"
    assert client.post(url, json={"approbateur": "approbateur-1", "signature": "0" * 64}).status_code == 403
    for a in ("approbateur-1", "approbateur-2"):
        sig = signer_plan(code_approbateur(CLE, a), p["id"], p["empreinte"])
        r = client.post(url, json={"approbateur": a, "signature": sig})
        assert r.status_code == 200, r.text
    assert client.get("/api/etat").json()["plans"][0]["actif"] is True


# --- rejeu ------------------------------------------------------------------------------
def test_nonce_avec_saut_de_ligne_refuse():
    s = systeme()
    d = s.centre.emettre("cpt-0001", Commande.COUPURE).model_dump()
    for champ in ("nonce", "etiquette"):
        with pytest.raises(ValueError):
            Ordre(**{**d, champ: d[champ] + "\n"})


def test_rejeu_refuse_apres_redemarrage(tmp_path):
    chemin = tmp_path / "j.jsonl"
    a = create_app(cle_maitre=CLE, chemin_journal=chemin)
    ctx = a.state.ctx
    ordre = ctx.systeme.centre.emettre("cpt-0001", Commande.COUPURE).model_dump(mode="json")
    assert TestClient(a).post("/api/ordres", json=ordre).json()["decision"] == "accepte"
    ctx.reconstruire()
    # le temps ne recule jamais : l'ordre est déjà périmé après la reconstruction
    refus = ("rejeu", "horodatage_hors_fenetre")
    assert TestClient(a).post("/api/ordres", json=ordre).json()["raison"] in refus
    ctx.fermer()
    b = create_app(cle_maitre=CLE, chemin_journal=chemin)
    assert TestClient(b).post("/api/ordres", json=ordre).json()["raison"] in refus
    b.state.ctx.fermer()


def test_registre_des_nonces_survit_au_redemarrage(tmp_path):
    """Même heure, même ordre : seul le registre sur disque peut révéler le rejeu."""
    s, f = systeme(), tmp_path / "n"
    o, t = s.centre.emettre("cpt-0001", Commande.COUPURE), s.horloge.maintenant()
    cles, cfg = GestionnaireCles(CLE), ConfigAuth()
    e = EtatAuth(f)
    assert verifier(o, e, cles, cfg, t)[1].ok
    e.fermer()
    e = EtatAuth(f)
    assert verifier(o, e, cles, cfg, t)[1].raison == Raison.REJEU
    assert verifier(o, EtatAuth(), cles, cfg, t)[1].ok  # témoin : sans registre, il passerait
    e.fermer()


def test_registre_des_nonces_tronque_ou_altere(tmp_path):
    f = tmp_path / "n"
    e = EtatAuth(f)
    e.ajouter(("op-1", "a"), 100)
    e.fermer()
    with f.open("a", encoding="utf-8") as h:
        h.write('[200, "op-1"')  # arrêt brutal
    e = EtatAuth(f)
    assert len(e) == 1
    e.fermer()
    f.write_text("n'importe quoi\n" + f.read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(ValueError):
        EtatAuth(f)


def test_identifiant_de_demande_jamais_reutilise():
    ids = set()
    for _ in range(2):
        s = systeme()
        s.passerelle.confinement = True
        ids.add(couper(s, "cpt-0001").details["demande_id"])
    assert len(ids) == 2


# --- entrée réseau et terrain -----------------------------------------------------------
def test_entree_reseau_des_ordres():
    client = TestClient(create_app(cle_maitre=CLE))
    centre = client.app.state.ctx.systeme.centre
    o = centre.emettre("cpt-0001", Commande.COUPURE).model_dump(mode="json")
    faux = {**o, "etiquette": "0" * 64}
    assert client.post("/api/ordres", json=faux).json()["raison"] == "signature_invalide"
    assert client.post("/api/ordres", json=o).json()["decision"] == "accepte"
    assert client.post("/api/ordres", json=o).json()["raison"] == "rejeu"
    assert client.post("/api/ordres", json={**o, "nonce": "x"}).status_code == 422
    for champ, v in (("operateur", "é" * 70_000), ("horodatage_ms", 2**70), ("horodatage_ms", -1)):
        assert client.post("/api/ordres", json={**o, champ: v}).status_code in (200, 422)


class Serveur:
    def __init__(self, port=0):
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", port))
        self.port = self.sock.getsockname()[1]
        self.serveur = uvicorn.Server(uvicorn.Config(creer_terrain(CLE), log_level="error"))
        self.fil = threading.Thread(target=self.serveur.run, kwargs={"sockets": [self.sock]}, daemon=True)
        self.fil.start()
        while not self.serveur.started:
            time.sleep(0.01)

    def etat(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/etat") as r:
            return json.load(r)

    def poster(self, corps):
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}/messages", json.dumps(corps).encode(),
                                   {"Content-Type": "application/json"})
        try:
            return urllib.request.urlopen(r).status
        except urllib.error.HTTPError as exc:
            return exc.code

    def arreter(self):
        self.serveur.should_exit = True
        self.fil.join(5)


def test_terrain_execute_seulement_les_ordres_acceptes():
    t = Serveur()
    try:
        lien = LienTerrain(f"http://127.0.0.1:{t.port}", CLE)
        client = TestClient(create_app(cle_maitre=CLE, lien=lien))
        s = client.app.state.ctx.systeme
        assert client.get("/api/etat").json()["terrain"]["relie"] is True
        o = s.centre.emettre("cpt-0001", Commande.COUPURE).model_dump(mode="json")
        client.post("/api/ordres", json={**o, "etiquette": "0" * 64})
        assert t.etat()["nb_coupes"] == 0
        client.post("/api/ordres", json=o)
        assert t.etat()["coupes"] == ["cpt-0001"]
        # attaque directe : sans clé, puis message copié
        session, charge = lien._session, {"compteur": "cpt-0002", "commande": "coupure"}
        faux = {"session": session, "numero": 99, "action": "commande", "charge": charge, "etiquette": "0" * 64}
        assert t.poster(faux) == 403
        copie = {**faux, "numero": 1, "etiquette": signer_message(CLE, session, 1, "commande", charge)}
        assert t.poster(copie) == 409
        assert t.poster({**copie, "session": "vieille",
                         "etiquette": signer_message(CLE, "vieille", 1, "commande", charge)}) == 409
        assert t.etat()["nb_coupes"] == 1
    finally:
        t.arreter()


def test_panne_puis_retour_du_terrain():
    t = Serveur()
    port = t.port
    lien = LienTerrain(f"http://127.0.0.1:{port}", CLE)
    lien.DELAI_S = lien._cnx.timeout = 0.5
    lien.PAUSE_S = 0.0
    s = systeme()
    lien.coupes = s.reseau.compteurs_coupes
    s.reseau.brancher_terrain(lien)
    assert couper(s, "cpt-0001").decision == Decision.ACCEPTE
    t.arreter()
    e = couper(s, "cpt-0002")
    assert e.decision == Decision.REJETE and e.raison == Raison.TERRAIN_INJOIGNABLE
    assert s.reseau.compteurs_coupes() == ["cpt-0001"]  # rien n'est compté comme exécuté
    assert "cpt-0002" not in s.passerelle.etat_masse.compteurs_coupes
    t = Serveur(port)
    try:
        assert couper(s, "cpt-0003").decision == Decision.ACCEPTE
        assert t.etat()["coupes"] == ["cpt-0001", "cpt-0003"]  # état rétabli puis nouvel ordre
    finally:
        t.arreter()
