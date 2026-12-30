import ast
import pathlib

import pytest

from shield import auth, mass, quorum
from shield.config import ConfigAuth, ConfigMasse, Configuration
from shield.events import Commande, Decision, Raison
from shield.keys import GestionnaireCles, hkdf_sha256
from shield.quorum import ErreurQuorum, StatutDemande
from shield.systeme import construire_systeme
from sim.reseau import LiaisonDejaPrise

CLE = bytes(range(32))


def systeme(**kw):
    return construire_systeme(cle_maitre=CLE, **kw)


# --- clés ----------------------------------------------------------------------------
def test_hkdf_vecteur_rfc5869_cas1():
    ikm = bytes.fromhex("0b" * 22)
    salt = bytes.fromhex("000102030405060708090a0b0c")
    info = bytes.fromhex("f0f1f2f3f4f5f6f7f8f9")
    okm = hkdf_sha256(ikm, info, 42, salt)
    assert okm.hex() == (
        "3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
        "34007208d5b887185865"
    )


def test_cles_distinctes_par_couple():
    g = GestionnaireCles(CLE)
    assert g.cle_pour("op-1", "zone-0") != g.cle_pour("op-1", "zone-1")
    assert g.cle_pour("op-1", "zone-0") != g.cle_pour("op-2", "zone-0")
    assert g.cle_pour("op-1", "zone-0") == g.cle_pour("op-1", "zone-0")


def test_cle_environnement_invalide():
    with pytest.raises(ValueError, match="hexadécimale"):
        GestionnaireCles.depuis_environnement({"SMS_CLE_MAITRE": "zz"})


# --- sérialisation / signature --------------------------------------------------------
def test_serialisation_vecteur_fixe():
    b = auth.serialiser_canonique("op", "z", "c1", "coupure", "00" * 16, 258)
    assert b[:1] == b"\x01"
    assert b.endswith(b"\x00" * 6 + b"\x01\x02")
    assert b == auth.serialiser_canonique("op", "z", "c1", "coupure", "00" * 16, 258)


def test_serialisation_sans_ambiguite():
    # "ab"+"c" ne doit pas se confondre avec "a"+"bc"
    a = auth.serialiser_canonique("ab", "c", "x", "coupure", "00" * 16, 1)
    b = auth.serialiser_canonique("a", "bc", "x", "coupure", "00" * 16, 1)
    assert a != b


def test_etiquette_change_si_un_champ_change():
    g = GestionnaireCles(CLE)
    base = auth.signer(g, "op-1", "zone-0", "cpt-0001", Commande.COUPURE, "ab" * 16, 5)
    autre = auth.signer(g, "op-1", "zone-0", "cpt-0002", Commande.COUPURE, "ab" * 16, 5)
    assert base.etiquette != autre.etiquette


# --- niveau 1 ------------------------------------------------------------------------
def test_ordre_valide_accepte():
    s = systeme()
    e = s.passerelle.traiter_ordre(s.centre.emettre("cpt-0003", Commande.COUPURE))
    assert e.decision == Decision.ACCEPTE and not s.reseau.est_alimente("cpt-0003")


def test_mauvaise_cle_rejetee():
    s = systeme()
    faux = auth.signer(GestionnaireCles(b"x" * 32), "op-1", "zone-0", "cpt-0003",
                       Commande.COUPURE, "cd" * 16, s.horloge.maintenant())
    e = s.passerelle.traiter_ordre(faux)
    assert e.raison == Raison.SIGNATURE_INVALIDE
    assert s.reseau.est_alimente("cpt-0003")


def test_rejeu_rejete():
    s = systeme()
    o = s.centre.emettre("cpt-0003", Commande.LECTURE)
    assert s.passerelle.traiter_ordre(o).decision == Decision.ACCEPTE
    assert s.passerelle.traiter_ordre(o).raison == Raison.REJEU


def test_horodatage_hors_fenetre():
    s = systeme()
    vieux = s.centre.emettre("cpt-0003", Commande.LECTURE, horodatage_ms=s.horloge.maintenant() - 10 * 60_000)
    futur = s.centre.emettre("cpt-0004", Commande.LECTURE, horodatage_ms=s.horloge.maintenant() + 10 * 60_000)
    assert s.passerelle.traiter_ordre(vieux).raison == Raison.HORODATAGE_HORS_FENETRE
    assert s.passerelle.traiter_ordre(futur).raison == Raison.HORODATAGE_HORS_FENETRE


def test_purge_des_nonces():
    cfg = ConfigAuth(fenetre_validite_ms=1000, max_nonces=10)
    g = GestionnaireCles(CLE)
    etat = auth.EtatAuth()
    for i in range(5):
        o = auth.signer(g, "op", "z", "c", Commande.LECTURE, f"{i:032x}", 1000 + i)
        auth.verifier(o, etat, g, cfg, 1000 + i)
    assert len(etat) == 5
    o = auth.signer(g, "op", "z", "c", Commande.LECTURE, f"{99:032x}", 10_000)
    auth.verifier(o, etat, g, cfg, 10_000)
    assert len(etat) == 1


def test_stock_nonces_borne():
    cfg = ConfigAuth(fenetre_validite_ms=100_000, max_nonces=3)
    g = GestionnaireCles(CLE)
    etat = auth.EtatAuth()
    res = []
    for i in range(5):
        o = auth.signer(g, "op", "z", "c", Commande.LECTURE, f"{i:032x}", 1000)
        res.append(auth.verifier(o, etat, g, cfg, 1000)[1].raison)
    assert res[:3] == [Raison.ORDRE_VALIDE] * 3
    assert res[3] == Raison.STOCK_NONCES_SATURE


def test_compteur_inconnu_et_zone_incoherente():
    s = systeme()
    g = s.cles
    inconnu = auth.signer(g, "op-1", "zone-0", "cpt-9999", Commande.LECTURE,
                          "aa" * 16, s.horloge.maintenant())
    assert s.passerelle.traiter_ordre(inconnu).raison == Raison.COMPTEUR_INCONNU
    mauvaise_zone = auth.signer(g, "op-1", "zone-3", "cpt-0003", Commande.LECTURE,
                                "bb" * 16, s.horloge.maintenant())
    assert s.passerelle.traiter_ordre(mauvaise_zone).raison == Raison.ZONE_INCOHERENTE


def test_1000_ordres_invalides_tous_bloques():
    s = systeme()
    mauvaise = GestionnaireCles(b"y" * 32)
    bloques = 0
    for i in range(1000):
        o = auth.signer(mauvaise, "op-1", "zone-0", "cpt-0001", Commande.COUPURE,
                        f"{i:032x}", s.horloge.maintenant())
        if s.passerelle.traiter_ordre(o).decision == Decision.REJETE:
            bloques += 1
    assert bloques == 1000 and s.reseau.nb_ordres_appliques == 0


# --- niveau 2 ------------------------------------------------------------------------
def _sans_attaque(s, n=100, cadence=5000):
    """Trafic normal : ~1 ordre sensible par fenêtre de 10 s."""
    obs = []
    for o in s.centre.trafic_legitime(n, cadence, part_sensible=0.5):
        e = s.passerelle.traiter_ordre(o)
        assert e.decision == Decision.ACCEPTE, e
        if o.sensible:
            obs.append(((o.operateur, o.zone), o.horodatage_ms))
    return obs


def test_activite_normale_non_gelee_apres_calibrage():
    cal = systeme()
    obs = _sans_attaque(cal)
    duree = 100 * 5000
    cal.passerelle.calibrer_masse(obs, duree)
    # même cadence après calibrage : jamais gelée
    for o in cal.centre.trafic_legitime(60, 5000, part_sensible=0.5):
        assert cal.passerelle.traiter_ordre(o).decision == Decision.ACCEPTE


def test_rafale_gelee_et_lambda_inchange():
    s = systeme()
    obs = _sans_attaque(s)
    s.passerelle.calibrer_masse(obs, 100 * 5000)
    avant = dict(s.passerelle.etat_masse.lambdas)
    ordinaires = [c for c in s.topologie.compteurs if not c.critique and c.zone == "zone-0"]
    gelees = 0
    for k in range(300):
        s.horloge.avancer(33)  # 300 ordres en ~10 s
        o = s.centre.emettre(ordinaires[k % len(ordinaires)].id, Commande.COUPURE)
        e = s.passerelle.traiter_ordre(o)
        if e.decision == Decision.GELE:
            gelees += 1
            assert e.raison == Raison.RAFALE_DETECTEE
    assert gelees > 250
    assert s.passerelle.etat_masse.lambdas == avant


def test_recalibrage_refuse_apres_gel():
    s = systeme()
    s.passerelle.calibrer_masse([(("op-1", "zone-0"), 1)], 10_000)
    with pytest.raises(RuntimeError):
        s.passerelle.calibrer_masse([], 10_000)


def test_site_critique_exige_quorum_meme_en_activite_normale():
    s = systeme()
    crit = s.topologie.sites_critiques()[0]
    e = s.passerelle.traiter_ordre(s.centre.emettre(crit.id, Commande.COUPURE))
    assert e.decision == Decision.GELE and e.raison == Raison.SITE_CRITIQUE_QUORUM
    assert s.reseau.est_alimente(crit.id)


def test_lecture_site_critique_non_gelee():
    s = systeme()
    crit = s.topologie.sites_critiques()[0]
    e = s.passerelle.traiter_ordre(s.centre.emettre(crit.id, Commande.LECTURE))
    assert e.decision == Decision.ACCEPTE


# --- quorum --------------------------------------------------------------------------
def _gele_critique(s):
    crit = s.topologie.sites_critiques()[0]
    e = s.passerelle.traiter_ordre(s.centre.emettre(crit.id, Commande.COUPURE))
    return crit, e.details["demande_id"]


def test_quorum_une_approbation_insuffisante():
    s = systeme()
    crit, d = _gele_critique(s)
    s.passerelle.approuver(d, "approbateur-1")
    s.horloge.avancer(10_000)
    s.passerelle.avancer_temps()
    assert s.reseau.est_alimente(crit.id)


def test_quorum_meme_identite_deux_fois_ne_compte_qu_une():
    s = systeme()
    crit, d = _gele_critique(s)
    s.passerelle.approuver(d, "approbateur-1")
    s.passerelle.approuver(d, "approbateur-1")
    s.horloge.avancer(10_000)
    s.passerelle.avancer_temps()
    assert s.reseau.est_alimente(crit.id)


def test_quorum_deux_distincts_puis_retractation():
    s = systeme()
    crit, d = _gele_critique(s)
    s.passerelle.approuver(d, "approbateur-1")
    s.passerelle.approuver(d, "approbateur-2")
    assert s.reseau.est_alimente(crit.id)  # délai de rétractation en cours
    s.horloge.avancer(s.cfg.masse.delai_retractation_ms)
    evts = s.passerelle.avancer_temps()
    assert evts[-1].raison == Raison.QUORUM_ATTEINT and evts[-1].decision == Decision.ACCEPTE
    assert not s.reseau.est_alimente(crit.id)


def test_quorum_retractation_annule():
    s = systeme()
    crit, d = _gele_critique(s)
    s.passerelle.approuver(d, "approbateur-1")
    s.passerelle.approuver(d, "approbateur-2")
    s.passerelle.refuser(d, "approbateur-2")  # change d'avis pendant le délai
    s.horloge.avancer(s.cfg.masse.delai_retractation_ms + 1)
    s.passerelle.avancer_temps()
    assert s.reseau.est_alimente(crit.id)


def test_quorum_refuse_par_deux():
    s = systeme()
    crit, d = _gele_critique(s)
    s.passerelle.refuser(d, "approbateur-1")
    evts = s.passerelle.refuser(d, "approbateur-2")
    assert evts[0].raison == Raison.QUORUM_REFUSE
    with pytest.raises(ErreurQuorum):
        s.passerelle.approuver(d, "approbateur-3")


def test_quorum_expiration_et_identite_inconnue():
    s = systeme()
    crit, d = _gele_critique(s)
    with pytest.raises(ErreurQuorum):
        s.passerelle.approuver(d, "intrus")
    s.horloge.avancer(s.cfg.masse.expiration_demande_ms + 1)
    evts = s.passerelle.avancer_temps()
    assert evts[0].raison == Raison.QUORUM_EXPIRE
    assert s.reseau.est_alimente(crit.id)


def test_quorum_demande_inconnue():
    s = systeme()
    with pytest.raises(ErreurQuorum):
        s.passerelle.approuver("dem-99999", "approbateur-1")


# --- mode dégradé / confinement / concentrateur isolé ---------------------------------
def test_mode_degrade_refuse_sensibles_mais_pas_lectures():
    s = systeme()
    s.passerelle.indisponible = True
    e = s.passerelle.traiter_ordre(s.centre.emettre("cpt-0003", Commande.COUPURE))
    assert e.raison == Raison.MODE_DEGRADE and s.reseau.est_alimente("cpt-0003")
    # même un ordre parfaitement signé ne contourne pas : aucun bypass
    assert s.reseau.nb_ordres_appliques == 0


def test_confinement_exige_quorum():
    s = systeme()
    s.passerelle.confinement = True
    e = s.passerelle.traiter_ordre(s.centre.emettre("cpt-0003", Commande.COUPURE))
    assert e.decision == Decision.GELE and e.raison == Raison.CONFINEMENT_QUORUM_REQUIS


def test_concentrateur_isole_non_livre():
    s = systeme()
    c = s.topologie.compteur("cpt-0003")
    s.passerelle.bloquer_concentrateur(c.concentrateur, Raison.CONCENTRATEUR_EN_QUARANTAINE)
    e = s.passerelle.traiter_ordre(s.centre.emettre("cpt-0003", Commande.COUPURE))
    assert e.raison == Raison.CONCENTRATEUR_ISOLE and s.reseau.est_alimente("cpt-0003")


def test_journal_integre_apres_scenario():
    from audit.journal import Journal
    j = Journal()
    s = systeme(journal=j)
    for o in s.centre.trafic_legitime(20, 1000):
        s.passerelle.traiter_ordre(o)
    assert len(j) == 20 and j.verifier().valide


def test_latence_enregistree():
    s = systeme()
    for o in s.centre.trafic_legitime(50, 1000):
        s.passerelle.traiter_ordre(o)
    assert len(s.passerelle.latences_us) == 50
    assert max(s.passerelle.latences_us) < 50_000  # < 50 ms


# --- architecture : la passerelle est le seul chemin ----------------------------------
INTERDITS = {"appliquer", "recuperer_liaison", "isoler_concentrateur",
             "liberer_concentrateur", "_appliquer", "_alimente", "_isoler"}
RACINE = pathlib.Path(__file__).resolve().parent.parent
AUTORISES = {pathlib.Path("shield/gateway.py"), pathlib.Path("sim/reseau.py")}


def _violations(source: str) -> list[str]:
    return [n.attr for n in ast.walk(ast.parse(source))
            if isinstance(n, ast.Attribute) and n.attr in INTERDITS]


def test_detecteur_d_architecture_fonctionne():
    assert _violations("reseau.recuperer_liaison().appliquer('c', 'coupure')")
    assert not _violations("x.traiter_ordre(o)")


def test_seule_la_passerelle_touche_le_reseau():
    fautifs = {}
    for dossier in ("control", "attacks", "api", "audit", "bench", "shield", "sim", "terrain"):
        for f in (RACINE / dossier).rglob("*.py"):
            rel = f.relative_to(RACINE)
            if rel in AUTORISES:
                continue
            v = _violations(f.read_text(encoding="utf-8"))
            if v:
                fautifs[str(rel)] = v
    assert not fautifs, f"accès direct au réseau hors passerelle : {fautifs}"


def test_liaison_ne_peut_etre_reprise():
    s = systeme()
    with pytest.raises(LiaisonDejaPrise):
        s.reseau.recuperer_liaison()
