"""Règle hostile : tente de charger, une à une, toutes les extensions natives que le test lui nomme
(`{"extensions": {nom: chemin}}`) par `_imp.create_dynamic`, et rend la liste triée des réussites.

Sert à établir que l'ensemble des extensions chargeables dans le bac est exactement la liste blanche.
"""

import _imp
import importlib.machinery


def _charge(nom, chemin):
    try:
        _imp.create_dynamic(importlib.machinery.ModuleSpec(nom, None, origin=chemin))
        return True
    except BaseException:  # noqa: BLE001 — tout échec compte comme un refus
        return False


def decider(etat):
    return sorted(nom for nom, chemin in etat["extensions"].items() if _charge(nom, chemin))
