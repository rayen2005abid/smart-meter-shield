"""Configuration centrale : aucune valeur magique ailleurs dans le code."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal, Mapping

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator


class ConfigurationInvalide(ValueError):
    """Configuration refusée, message en français."""


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ConfigSimulation(_Base):
    graine: int = 42
    nb_compteurs: int = Field(1000, ge=10)
    nb_zones: int = Field(4, ge=1)
    concentrateurs_par_zone: int = Field(3, ge=1)
    pas_ms: int = Field(900_000, gt=0)  # 15 minutes simulées
    # Forme de la consommation : mesures réelles de Laâyoune (Maroc) ou formules.
    profil: Literal["laayoune", "synthetique"] = "laayoune"
    pertes_techniques_rel: float = Field(0.04, ge=0, lt=0.5)
    bruit_transformateur_rel: float = Field(0.01, ge=0, lt=0.5)
    nb_hopitaux: int = Field(1, ge=0)
    nb_stations_pompage: int = Field(1, ge=0)


class ConfigAuth(_Base):
    fenetre_validite_ms: int = Field(30_000, gt=0)
    max_nonces: int = Field(200_000, gt=0)


class ConfigMasse(_Base):
    fenetre_ms: int = Field(10_000, gt=0)
    lambda_defaut: float = Field(2.0, gt=0)
    k_sigma: float = Field(3.0, gt=0)
    seuil_min_ordres: int = Field(5, ge=1)  # plancher : évite les fausses alertes quand λ est très petit
    delai_retractation_ms: int = Field(1_000, ge=0)
    expiration_demande_ms: int = Field(60_000, gt=0)
    quorum_requis: int = Field(2, ge=1)
    nb_approbateurs: int = Field(3, ge=1)
    # Limites cumulées : arrêtent l'attaque lente ou répartie entre zones et opérateurs.
    max_coupures_fenetre: int = Field(20, ge=1)   # coupures, tous opérateurs et zones confondus
    max_compteurs_coupes: int = Field(40, ge=1)   # compteurs coupés sans quorum (4 % du parc)...
    fenetre_cumul_ms: int = Field(86_400_000, gt=0)  # ... sur 24 heures glissantes
    # Plans de travaux approuvés à l'avance par le quorum.
    max_compteurs_plan: int = Field(200, ge=1)
    duree_max_plan_ms: int = Field(86_400_000, gt=0)
    expiration_plan_ms: int = Field(600_000, gt=0)
    max_plans: int = Field(20, ge=1)

    @model_validator(mode="after")
    def _quorum_coherent(self) -> "ConfigMasse":
        if self.quorum_requis > self.nb_approbateurs:
            raise ValueError(
                "le quorum requis ne peut pas dépasser le nombre d'approbateurs"
            )
        return self


class ConfigStat(_Base):
    seuil_residu_sigma: float = Field(4.0, gt=0)
    seuil_residu_rel_min: float = Field(0.05, gt=0)
    seuil_z: float = Field(4.0, gt=0)
    seuil_z_moyen: float = Field(0.6, gt=0)  # score z moyen sur la fenêtre d'analyse
    cusum_k: float = Field(0.5, ge=0)
    cusum_h: float = Field(5.0, gt=0)
    nb_intervalles_gel: int = Field(4, ge=2)
    # Compteurs muets : estimés dans le bilan jusqu'à cette part de la consommation du transformateur.
    part_estimee_max: float = Field(0.3, gt=0, lt=1)
    nb_intervalles_silence: int = Field(4, ge=2)


class ConfigAutomate(_Base):
    score_surveillance: float = Field(0.3, ge=0, le=1)
    score_alerte: float = Field(0.6, ge=0, le=1)
    score_confinement: float = Field(0.85, ge=0, le=1)
    duree_retour_normal_ms: int = Field(60_000, gt=0)

    @model_validator(mode="after")
    def _seuils_croissants(self) -> "ConfigAutomate":
        if not (
            self.score_surveillance < self.score_alerte < self.score_confinement
        ):
            raise ValueError("les seuils de l'automate doivent être strictement croissants")
        return self


class Configuration(_Base):
    simulation: ConfigSimulation = ConfigSimulation()
    auth: ConfigAuth = ConfigAuth()
    masse: ConfigMasse = ConfigMasse()
    stat: ConfigStat = ConfigStat()
    automate: ConfigAutomate = ConfigAutomate()


def _formater_erreur(exc: ValidationError) -> str:
    lignes = []
    for err in exc.errors():
        chemin = ".".join(str(p) for p in err["loc"]) or "configuration"
        lignes.append(f"{chemin} : {err['msg']}")
    return "Configuration invalide : " + " ; ".join(lignes)


def charger_configuration(
    chemin: str | Path | None = None,
    env: Mapping[str, str] | None = None,
) -> Configuration:
    """Charge la configuration (fichier JSON facultatif, puis variables d'environnement)."""
    env = os.environ if env is None else env
    donnees: dict = {}
    if chemin is not None:
        try:
            donnees = json.loads(Path(chemin).read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise ConfigurationInvalide(f"Fichier de configuration introuvable : {chemin}") from exc
        except json.JSONDecodeError as exc:
            raise ConfigurationInvalide(f"Fichier de configuration illisible : {exc}") from exc

    sim = dict(donnees.get("simulation", {}))
    try:
        if "SMS_GRAINE" in env:
            sim["graine"] = int(env["SMS_GRAINE"])
        if "SMS_NB_COMPTEURS" in env:
            sim["nb_compteurs"] = int(env["SMS_NB_COMPTEURS"])
        if env.get("SMS_PROFIL"):
            sim["profil"] = env["SMS_PROFIL"]
    except ValueError as exc:
        raise ConfigurationInvalide(
            "Configuration invalide : SMS_GRAINE et SMS_NB_COMPTEURS doivent être des entiers"
        ) from exc
    if sim:
        donnees["simulation"] = sim

    try:
        return Configuration(**donnees)
    except ValidationError as exc:
        raise ConfigurationInvalide(_formater_erreur(exc)) from exc
