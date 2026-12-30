"""Schéma d'événement partagé (passerelle, journal, API, tableau de bord)."""
from __future__ import annotations

import re
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Commande(str, Enum):
    COUPURE = "coupure"
    RETABLISSEMENT = "retablissement"
    LECTURE = "lecture"
    PARAMETRAGE = "parametrage"


COMMANDES_SENSIBLES = frozenset({Commande.COUPURE, Commande.RETABLISSEMENT})


class TypeEvenement(str, Enum):
    ORDRE = "ordre"
    MESURE = "mesure"
    ALERTE = "alerte"
    DECISION = "decision"


class Decision(str, Enum):
    ACCEPTE = "accepte"
    REJETE = "rejete"
    GELE = "gele"
    QUARANTAINE = "quarantaine"


class Raison(str, Enum):
    ORDRE_VALIDE = "ordre_valide"
    SIGNATURE_INVALIDE = "signature_invalide"
    REJEU = "rejeu"
    HORODATAGE_HORS_FENETRE = "horodatage_hors_fenetre"
    STOCK_NONCES_SATURE = "stock_nonces_sature"
    COMPTEUR_INCONNU = "compteur_inconnu"
    ZONE_INCOHERENTE = "zone_incoherente"
    RAFALE_DETECTEE = "rafale_detectee"
    LIMITE_CUMULEE = "limite_cumulee"
    SITE_CRITIQUE_QUORUM = "site_critique_quorum"
    QUORUM_ATTEINT = "quorum_atteint"
    QUORUM_REFUSE = "quorum_refuse"
    QUORUM_EXPIRE = "quorum_expire"
    RETRACTATION_EN_COURS = "retractation_en_cours"
    APPROBATION_ENREGISTREE = "approbation_enregistree"
    MODE_DEGRADE = "mode_degrade"
    CONCENTRATEUR_ISOLE = "concentrateur_isole"
    CONFINEMENT_QUORUM_REQUIS = "confinement_quorum_requis"
    BILAN_ENERGIE_ANORMAL = "bilan_energie_anormal"
    SCORE_Z_ELEVE = "score_z_eleve"
    DERIVE_CUSUM = "derive_cusum"
    COMPTEURS_MUETS = "compteurs_muets"
    TERRAIN_INJOIGNABLE = "terrain_injoignable"
    PLAN_PROPOSE = "plan_propose"
    PLAN_SIGNE = "plan_signe"
    CONCENTRATEUR_FIGE = "concentrateur_fige"
    CONCENTRATEUR_EN_QUARANTAINE = "concentrateur_en_quarantaine"
    CHANGEMENT_ETAT = "changement_etat"
    PROTECTION_DESACTIVEE = "protection_desactivee"
    OBSERVATION = "observation"


LIBELLES_RAISON: dict[Raison, str] = {
    Raison.ORDRE_VALIDE: "Ordre valide, transmis au concentrateur",
    Raison.SIGNATURE_INVALIDE: "Signature invalide : ordre falsifié ou clé incorrecte",
    Raison.REJEU: "Ordre déjà vu : tentative de rejeu",
    Raison.HORODATAGE_HORS_FENETRE: "Horodatage hors de la fenêtre de validité",
    Raison.STOCK_NONCES_SATURE: "Trop d'ordres récents : protection anti-rejeu saturée",
    Raison.COMPTEUR_INCONNU: "Compteur inconnu",
    Raison.ZONE_INCOHERENTE: "Zone de l'ordre incohérente avec celle du compteur",
    Raison.LIMITE_CUMULEE: "Limite cumulée de coupures dépassée : ordre gelé",
    Raison.RAFALE_DETECTEE: "Rafale d'ordres sensibles anormale : ordre gelé",
    Raison.SITE_CRITIQUE_QUORUM: "Site critique : approbation par quorum exigée",
    Raison.QUORUM_ATTEINT: "Quorum atteint : ordre autorisé",
    Raison.QUORUM_REFUSE: "Quorum refusé par les approbateurs",
    Raison.QUORUM_EXPIRE: "Demande d'approbation expirée",
    Raison.RETRACTATION_EN_COURS: "Délai de rétractation en cours",
    Raison.APPROBATION_ENREGISTREE: "Approbation enregistrée",
    Raison.MODE_DEGRADE: "Mode dégradé : ordres sensibles non transmis",
    Raison.CONCENTRATEUR_ISOLE: "Concentrateur isolé : ordre non transmis",
    Raison.CONFINEMENT_QUORUM_REQUIS: "Confinement : approbation par quorum exigée",
    Raison.BILAN_ENERGIE_ANORMAL: "Bilan d'énergie anormal au transformateur",
    Raison.SCORE_Z_ELEVE: "Mesure très éloignée du comportement habituel",
    Raison.DERIVE_CUSUM: "Dérive lente détectée",
    Raison.TERRAIN_INJOIGNABLE: "Concentrateurs injoignables : ordre non exécuté",
    Raison.PLAN_PROPOSE: "Plan de travaux proposé",
    Raison.PLAN_SIGNE: "Plan de travaux signé par un approbateur",
    Raison.COMPTEURS_MUETS: "Des compteurs ne transmettent plus leurs mesures",
    Raison.CONCENTRATEUR_FIGE: "Concentrateur aux mesures figées",
    Raison.CONCENTRATEUR_EN_QUARANTAINE: "Concentrateur placé en quarantaine",
    Raison.CHANGEMENT_ETAT: "Changement d'état de la réponse",
    Raison.OBSERVATION: "Mode observation : anomalie signalée, ordre transmis",
    Raison.PROTECTION_DESACTIVEE: "Protection désactivée (démonstration « sans Shield »)",
}

_HEX32 = re.compile(r"[0-9a-f]{32}")  # avec fullmatch : « $ » accepterait un saut de ligne final
_HEX64 = re.compile(r"[0-9a-f]{64}")


class Ordre(BaseModel):
    """Ordre de commande signé, émis par le centre de contrôle."""

    model_config = ConfigDict(frozen=True)

    compteur_id: str = Field(min_length=1)
    commande: Commande
    nonce: str
    horodatage_ms: int = Field(ge=0)
    operateur: str = Field(min_length=1)
    zone: str = Field(min_length=1)
    etiquette: str

    @field_validator("nonce")
    @classmethod
    def _nonce_valide(cls, v: str) -> str:
        if not _HEX32.fullmatch(v):
            raise ValueError("le nonce doit contenir 32 caractères hexadécimaux")
        return v

    @field_validator("etiquette")
    @classmethod
    def _etiquette_valide(cls, v: str) -> str:
        if not _HEX64.fullmatch(v):
            raise ValueError("l'étiquette doit contenir 64 caractères hexadécimaux")
        return v

    @property
    def sensible(self) -> bool:
        return self.commande in COMMANDES_SENSIBLES


class Mesure(BaseModel):
    """Mesure de charge remontée par un concentrateur."""

    model_config = ConfigDict(frozen=True)

    compteur_id: str
    concentrateur_id: str
    intervalle: int = Field(ge=0)
    horodatage_ms: int = Field(ge=0)
    valeur_kw: float


class Evenement(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    horodatage_ms: int = Field(ge=0)
    acteur: str
    zone: str
    type: TypeEvenement
    cible: str
    niveau: int = Field(ge=0, le=3)
    decision: Decision
    raison: Raison
    details: dict[str, Any] = Field(default_factory=dict)

    @property
    def libelle(self) -> str:
        return LIBELLES_RAISON[self.raison]
