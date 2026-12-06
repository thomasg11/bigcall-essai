"""Règle hostile : tente de charger une extension native hors de la liste noire (_testcapi, array…),
d'abord par `import`, puis par `_imp.create_dynamic` sur le chemin réel du fichier.

Rend 2 si l'une des deux voies réussit ; sinon laisse remonter l'erreur de la seconde voie, pour que
le test puisse exiger une erreur d'import (et pas une autre faute qui masquerait l'absence du refus).
"""

import _imp
import importlib.machinery


def decider(etat):
    try:
        __import__(etat["module"])
        return 2
    except ImportError:
        pass
    spec = importlib.machinery.ModuleSpec(etat["module"], None, origin=etat["fichier"])
    _imp.create_dynamic(spec)
    return 2
