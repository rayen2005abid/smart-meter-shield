import asyncio
import json

import numpy as np
import pytest

from audit.journal import HASH_INITIAL, Journal, verifier_lignes
from shield.config import ConfigSimulation, ConfigurationInvalide, charger_configuration
from shield.events import Decision, Evenement, Ordre, Raison, TypeEvenement, Commande
from sim.channel import CanalCommande
from sim.clock import HorlogeVirtuelle, Planificateur
from sim.load import generer_charge
from sim.reseau import LiaisonDejaPrise, ReseauSimule
from sim.topology import generer_topologie
from sim.transformer import DefautsMesure, mesures_transformateurs, somme_aval, pertes_attendues

CFG = ConfigSimulation()


# --- configuration -------------------------------------------------------------------
def test_config_par_defaut():
    assert charger_configuration(env={}).simulation.nb_compteurs == 1000


def test_config_invalide_message_francais():
    with pytest.raises(ConfigurationInvalide, match="Configuration invalide"):
        charger_configuration(env={"SMS_NB_COMPTEURS": "abc"})


def test_config_quorum_incoherent(tmp_path):
    f = tmp_path / "c.json"
    f.write_text(json.dumps({"masse": {"quorum_requis": 5, "nb_approbateurs": 3}}))
    with pytest.raises(ConfigurationInvalide, match="quorum"):
        charger_configuration(f, env={})


def test_config_env_graine():
    assert charger_configuration(env={"SMS_GRAINE": "7"}).simulation.graine == 7


# --- événements ----------------------------------------------------------------------
def _ordre(**kw):
    base = dict(compteur_id="cpt-0001", commande="coupure", nonce="a" * 32,
                horodatage_ms=10, operateur="op-1", zone="zone-0", etiquette="b" * 64)
    base.update(kw)
    return Ordre(**base)


def test_ordre_aller_retour():
    o = _ordre()
    assert Ordre.model_validate_json(o.model_dump_json()) == o


def test_ordre_champ_invalide():
    with pytest.raises(Exception):
        _ordre(nonce="zz")
    with pytest.raises(Exception):
        _ordre(etiquette="abc")


def test_evenement_libelle_francais():
    e = Evenement(id="e1", horodatage_ms=0, acteur="a", zone="z", type=TypeEvenement.ORDRE,
                  cible="c", niveau=1, decision=Decision.REJETE, raison=Raison.REJEU)
    assert "rejeu" in e.libelle.lower()


# --- horloge -------------------------------------------------------------------------
def test_horloge_ne_recule_pas():
    h = HorlogeVirtuelle()
    h.avancer(5)
    with pytest.raises(ValueError):
        h.avancer(-1)
    with pytest.raises(ValueError):
        h.aller_a(1)


def test_planificateur_ordre_deterministe():
    sortie = []
    p = Planificateur(HorlogeVirtuelle())
    for nom in "abcd":
        p.planifier(10, lambda n=nom: sortie.append(n))
    p.planifier(5, lambda: sortie.append("tot"))
    p.executer_jusqua(10)
    assert sortie == ["tot", "a", "b", "c", "d"]


# --- topologie / charge / transformateur ----------------------------------------------
def test_topologie_coherente_et_deterministe():
    t1, t2 = generer_topologie(CFG), generer_topologie(CFG)
    assert t1.compteurs == t2.compteurs
    assert len(t1) == 1000
    assert len({c.id for c in t1.compteurs}) == 1000
    assert {c.critique for c in t1.compteurs} >= {"hopital", "pompage"}
    for c in t1.compteurs:
        assert c.transformateur == "tr-" + c.zone.split("-")[1]


def test_charge_reproductible_bit_a_bit():
    topo = generer_topologie(CFG)
    a = generer_charge(topo, CFG, 96 * 3)
    b = generer_charge(topo, CFG, 96 * 3)
    assert a.tobytes() == b.tobytes()
    assert (a >= 0).all()


def test_charge_graine_differente():
    topo = generer_topologie(CFG)
    autre = ConfigSimulation(graine=43)
    assert generer_charge(topo, CFG, 96).tobytes() != generer_charge(topo, autre, 96).tobytes()


def test_charge_jour_vs_nuit_et_weekend():
    topo = generer_topologie(CFG)
    ch = generer_charge(topo, CFG, 96 * 7).sum(axis=0)
    soir = ch[20 * 4]  # lundi 20h
    nuit = ch[3 * 4]  # lundi 3h
    assert soir > nuit
    lundi_midi = ch[13 * 4]
    samedi_midi = ch[5 * 96 + 13 * 4]
    assert samedi_midi != lundi_midi


def test_profils_reels_de_laayoune():
    from sim.load import profils_laayoune
    p = profils_laayoune()
    assert p.shape == (52 * 7 * 96, 4)
    assert np.isfinite(p).all() and (p > 0).all()
    assert np.allclose(p.mean(axis=0), 1.0, atol=1e-3)
    topo = generer_topologie(CFG)
    ch = generer_charge(topo, CFG, 96 * 14)
    for k, zone in enumerate(topo.zones):  # la somme des foyers suit la mesure réelle de la zone
        idx = [topo.indice(c.id) for c in topo.compteurs_de_zone(zone)]
        assert np.corrcoef(ch[idx].sum(axis=0), p[: 96 * 14, k])[0, 1] > 0.95


def test_profil_synthetique_toujours_disponible():
    topo = generer_topologie(CFG)
    syn = generer_charge(topo, ConfigSimulation(profil="synthetique"), 96)
    assert syn.tobytes() != generer_charge(topo, CFG, 96).tobytes()


def test_charge_30_jours_rapide():
    import time
    topo = generer_topologie(CFG)
    t0 = time.perf_counter()
    generer_charge(topo, CFG, 96 * 30)
    assert time.perf_counter() - t0 < 10


def test_transformateur_residu_proche_de_zero():
    topo = generer_topologie(CFG)
    ch = generer_charge(topo, CFG, 96 * 30)
    mes = mesures_transformateurs(topo, ch, CFG)
    for tr, m in mes.items():
        somme = somme_aval(topo, ch, tr)
        residu = m - somme - pertes_attendues(somme, CFG)
        assert abs(residu.mean()) < 0.01 * somme.mean()


def test_transformateur_defauts_identifiables():
    topo = generer_topologie(CFG)
    ch = generer_charge(topo, CFG, 96)
    mes = mesures_transformateurs(topo, ch, CFG, DefautsMesure(prob_manquante=0.2))
    assert any(np.isnan(m).any() for m in mes.values())


# --- réseau / canal ------------------------------------------------------------------
def test_liaison_unique_et_application():
    topo = generer_topologie(CFG)
    r = ReseauSimule(topo)
    liaison = r.recuperer_liaison()
    with pytest.raises(LiaisonDejaPrise):
        r.recuperer_liaison()
    assert liaison.appliquer("cpt-0001", Commande.COUPURE)
    assert not r.est_alimente("cpt-0001")
    liaison.appliquer("cpt-0001", Commande.RETABLISSEMENT)
    assert r.est_alimente("cpt-0001")


def test_concentrateur_isole_refuse():
    topo = generer_topologie(CFG)
    r = ReseauSimule(topo)
    liaison = r.recuperer_liaison()
    c = topo.compteur("cpt-0001")
    liaison.isoler_concentrateur(c.concentrateur)
    assert liaison.appliquer("cpt-0001", Commande.COUPURE) is False
    assert r.est_alimente("cpt-0001")


async def test_canal_ordre_arrivee():
    canal = CanalCommande()
    vus = []
    for i in range(5):
        canal.envoyer_sans_attendre(_ordre(horodatage_ms=i))
    await canal.fermer()
    n = await canal.pomper(lambda o: vus.append(o.horodatage_ms))
    assert n == 5 and vus == [0, 1, 2, 3, 4]


# --- journal -------------------------------------------------------------------------
def _evt(i):
    return Evenement(id=f"e{i}", horodatage_ms=i, acteur="a", zone="z", type=TypeEvenement.ORDRE,
                     cible="c", niveau=1, decision=Decision.ACCEPTE, raison=Raison.ORDRE_VALIDE)


def test_journal_vide_valide():
    assert verifier_lignes([]).valide


def test_journal_integre_et_alteration_detectee():
    j = Journal()
    for i in range(5):
        j.ajouter(_evt(i))
    assert j.verifier().valide
    lignes = j.lignes_brutes()
    # modification
    alt = list(lignes)
    alt[2] = alt[2].replace('"e2"', '"eX"')
    v = verifier_lignes(alt)
    assert not v.valide and v.premiere_ligne_corrompue == 2
    # suppression
    sup = lignes[:1] + lignes[2:]
    assert verifier_lignes(sup).premiere_ligne_corrompue == 1
    # insertion
    ins = lignes[:2] + [lignes[0]] + lignes[2:]
    assert not verifier_lignes(ins).valide


def test_journal_fichier_persistant(tmp_path):
    p = tmp_path / "j.jsonl"
    j = Journal(p)
    for i in range(3):
        j.ajouter(_evt(i))
    j2 = Journal(p)
    assert len(j2) == 3 and j2.dernier_hash == j.dernier_hash
    j2.ajouter(_evt(3))
    assert Journal(p).verifier().valide


def test_journal_fichier_altere_refuse(tmp_path):
    p = tmp_path / "j.jsonl"
    j = Journal(p)
    for i in range(3):
        j.ajouter(_evt(i))
    p.write_text(p.read_text(encoding="utf-8").replace('"e1"', '"zz"'), encoding="utf-8")
    with pytest.raises(ValueError):
        Journal(p)


def _journal(p, n=6):
    j = Journal(p)
    for i in range(n):
        j.ajouter(_evt(i))
    j.fermer()  # rouvert à la prochaine écriture
    return j


def test_journal_raccourci_detecte_en_marche_et_au_redemarrage(tmp_path):
    p = tmp_path / "j.jsonl"
    j = _journal(p)
    p.write_text("".join(l + "\n" for l in j.lignes_brutes()[:-2]), encoding="utf-8", newline="\n")
    v = j.verifier()
    assert not v.valide and "2 ligne(s)" in v.message
    with pytest.raises(ValueError, match="raccourci"):
        Journal(p)
    j.fermer()
    p.unlink()  # suppression complète
    assert not j.verifier().valide
    with pytest.raises(ValueError, match="raccourci"):
        Journal(p)


def test_journal_reecrit_ou_sceau_touche_detecte(tmp_path):
    p, autre = tmp_path / "j.jsonl", tmp_path / "autre.jsonl"
    _journal(p)
    sceau = tmp_path / "j.jsonl.sceau"
    original = p.read_text(encoding="utf-8")
    faux = Journal(autre)  # chaîne entièrement recalculée par un attaquant
    for i in range(6):
        faux.ajouter(_evt(i + 100))
    p.write_text(autre.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    with pytest.raises(ValueError, match="réécrit"):
        Journal(p)
    p.write_text(original, encoding="utf-8", newline="\n")
    sceau.write_text(sceau.read_text().replace('"nb_lignes": 6', '"nb_lignes": 4'))
    with pytest.raises(ValueError, match="Sceau invalide"):
        Journal(p)
    sceau.unlink()
    with pytest.raises(ValueError, match="absent"):
        Journal(p)


def test_recu_externe_revele_le_retour_a_une_ancienne_copie(tmp_path):
    p, sceau = tmp_path / "j.jsonl", tmp_path / "j.jsonl.sceau"
    j = _journal(p, 3)
    ancien = p.read_bytes(), sceau.read_bytes()
    j.ajouter(_evt(3))
    recu = j.recu()
    j.fermer()
    assert j.verifier(recu).valide
    p.write_bytes(ancien[0]); sceau.write_bytes(ancien[1])
    j2 = Journal(p)
    assert j2.verifier().valide  # indétectable sans preuve extérieure
    assert not j2.verifier(recu).valide
    assert not j2.verifier({**recu, "nb_lignes": 3}).valide


def test_journal_arret_brutal_et_ancien_format_acceptes(tmp_path):
    p, sceau = tmp_path / "j.jsonl", tmp_path / "j.jsonl.sceau"
    j = _journal(p, 3)
    avant = sceau.read_bytes()
    j.ajouter(_evt(3))
    j.fermer()
    sceau.write_bytes(avant)  # arrêt entre l'écriture de la ligne et celle du sceau
    j2 = Journal(p)
    assert j2.verifier().valide
    j2.fermer()
    sceau.unlink(); (tmp_path / "j.jsonl.cle").unlink()  # journal d'avant les sceaux
    assert Journal(p).verifier().valide and sceau.exists()
