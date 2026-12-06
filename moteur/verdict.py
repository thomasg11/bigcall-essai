"""Verdict public : assemble ce qui peut être montré d'une vérification.

L'étage public est montré en entier (sa suite est publique) : bilans chiffrés de la référence et du
candidat par scénario et par zone, décision complète, jour et raison précise d'un rejet à l'exécution.
De l'étage caché ne sortent que l'admission, le motif et la liste dédoublonnée des garde-fous cédés par
zone : aucun chiffre, aucun nom ni indice de scénario, aucun jour. La raison d'un rejet à l'exécution s'y
réduit à trois constantes, pour ne pas laisser passer un nom d'exception choisi selon ce que la règle a vu.

La réserve est muette : elle ne publie que « confirmée » ou « non confirmée ». Ni garde-fou, ni zone, ni
motif distinct (objectif, garde-fou, rejet à l'exécution donnent le même bloc) : sinon chaque règle qui
passe l'étage caché recevrait de la réserve le même détail, et la réserve deviendrait une seconde suite
cachée au lieu de rester une confirmation.

Budget épuisé (`--budget`) : un seul verdict, où que le budget ait cédé (suite publique, cachée, de réserve
ou second rejeu). Il prend la forme, déjà connue de tous les lecteurs, d'un rejet à l'exécution de l'étage
public sans scénario ni jour, avec la raison fixe `RAISON_BUDGET`, le bilan public de la référence (le même
dans tous les cas, joué avant l'échéance) et aucun bilan du candidat ; les étages masqués sont nuls. Garder
le bloc d'un étage joué, ou laisser paraître le caché, dirait jusqu'où la règle est allée.

Une décision est une `Decision`, un `RejetDeRejeu` (faute de la règle), une `ErreurDeRejeu` (le simulateur
est tombé sur une action du candidat) ou None (étage non joué).
"""

from dataclasses import asdict

from moteur.admission import Decision
from moteur.rejeu import ErreurDeRejeu, RejetDeRejeu

MOTIF_REJET = "rejet à l'exécution"
RAISON_DELAI = "délai"
RAISON_REGLE = "erreur de la règle"
RAISON_SIMULATEUR = "erreur du simulateur"
RAISON_BUDGET = "la règle a épuisé le temps total accordé à une vérification"
_PREFIXE_DELAI = "délai"
MOTIF_CONFIRMEE = "confirmée"
MOTIF_NON_CONFIRMEE = "non confirmée"


def public(defi, decision_publique, decision_cachee, bilan_public_ref: dict, bilan_public_cand,
           decision_reserve=None) -> dict:
    """Corps du verdict public."""
    return {
        "defi": defi.nom,
        "version_charte": str(defi.charte.get("version", "")),
        "public": _etage_public(decision_publique, bilan_public_ref, bilan_public_cand),
        "cache": _etage_masque(decision_cachee),
        "reserve": _etage_muet(decision_reserve),
    }


def _etage_muet(decision) -> dict | None:
    """Réserve : confirmée ou non, rien d'autre (un seul bloc pour tout refus)."""
    if decision is None:
        return None
    admis = isinstance(decision, Decision) and decision.admis
    return {"admis": admis, "motif": MOTIF_CONFIRMEE if admis else MOTIF_NON_CONFIRMEE}


def _etage_public(decision, bilan_ref: dict, bilan_cand) -> dict:
    bilans = {"reference": bilan_ref, "candidat": bilan_cand}
    if isinstance(decision, ErreurDeRejeu):
        return {**_rejet(RAISON_SIMULATEUR), "bilans": bilans}
    if isinstance(decision, RejetDeRejeu):
        noms = list(bilan_ref)
        scenario = noms[decision.scenario_index] if decision.scenario_index < len(noms) else None
        return {"admis": False, "motif": MOTIF_REJET, "scenario": scenario, "jour": decision.jour,
                "raison": decision.raison, "bilans": bilans}
    return {
        "admis": decision.admis,
        "motif": decision.motif,
        "objectif_reference": decision.objectif_reference,
        "objectif_candidat": decision.objectif_candidat,
        "cedes": [asdict(cede) for cede in decision.cedes],
        "bilans": bilans,
    }


def epuise(defi, bilan_public_ref: dict) -> dict:
    """Corps du verdict d'une règle qui a épuisé le budget : identique quel que soit l'étage où il a cédé."""
    return {
        "defi": defi.nom,
        "version_charte": str(defi.charte.get("version", "")),
        "public": {**_rejet(RAISON_BUDGET), "bilans": {"reference": bilan_public_ref, "candidat": None}},
        "cache": None,
        "reserve": None,
    }


def non_reproductible(corps: dict) -> dict:
    """Le second rejeu du candidat n'a pas rendu les mêmes bilans, sur un étage ou un autre : une clé à part,
    `"reproductible": false`, sans chiffre ni étage ; les blocs des étages restent ce qu'ils étaient."""
    return {**corps, "reproductible": False}


def _rejet(raison: str) -> dict:
    return {"admis": False, "motif": MOTIF_REJET, "raison": raison}


def _raison_masquee(rejet: RejetDeRejeu) -> str:
    return RAISON_DELAI if rejet.raison.startswith(_PREFIXE_DELAI) else RAISON_REGLE


def _etage_masque(decision) -> dict | None:
    if decision is None:
        return None
    if isinstance(decision, ErreurDeRejeu):
        return _rejet(RAISON_SIMULATEUR)
    if isinstance(decision, RejetDeRejeu):
        return _rejet(_raison_masquee(decision))
    if not isinstance(decision, Decision):
        raise TypeError(f"décision attendue, reçu {type(decision).__name__}")
    cedes = sorted({(c.garde_fou, c.zone) for c in decision.cedes})
    return {"admis": decision.admis, "motif": decision.motif,
            "cedes": [{"garde_fou": garde_fou, "zone": zone} for garde_fou, zone in cedes]}
