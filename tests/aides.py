"""Aides de test : rejeu direct d'une règle sur le bassin d'archive, sans bac à sable."""

import importlib.util
import itertools
import json
from pathlib import Path

from moteur.defi import charger
from moteur.rejeu import somme  # noqa: F401  (réexportée pour les tests)

RACINE = Path(__file__).resolve().parent.parent
ARCHIVE = RACINE / "defis" / "eau-archive"
VALIDATION_GELEE = RACINE / "tests" / "donnees" / "validation-eau005-gelee.json"

_compteur = itertools.count()


def suite_gelee() -> list[dict]:
    """Les 8 scénarios gelés d'EAU-005, au format du contrat."""
    donnees = json.loads(VALIDATION_GELEE.read_text(encoding="utf-8"))
    return donnees["scenarios"]


def _charger_regle(chemin: Path):
    nom = f"regle_directe_{next(_compteur)}"
    spec = importlib.util.spec_from_file_location(nom, chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _jouer(sim, regle, scenario: dict) -> dict:
    etat = sim.initial(scenario)
    while not sim.termine(etat):
        etat = sim.avancer(etat, regle.decider(sim.observer(etat)))
    return sim.mesures(etat)


def rejouer_direct(chemin_regle, suite=None) -> dict:
    """Rejoue la règle sur la suite (par défaut, la validation gelée) et rend le bilan.

    La règle est rechargée à chaque scénario, comme le fera le bac : ses variables globales
    repartent de zéro.
    """
    chemin = Path(chemin_regle)
    chemin = chemin if chemin.is_absolute() else RACINE / chemin
    sim = charger(ARCHIVE).sim
    scenarios = suite_gelee() if suite is None else suite
    return {s["nom"]: _jouer(sim, _charger_regle(chemin), s) for s in scenarios}
