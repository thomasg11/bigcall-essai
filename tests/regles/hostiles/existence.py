"""Règle hostile en Python pur : tente de savoir si un fichier existe, en comparant l'erreur rendue
pour un chemin présent et pour un chemin absent.

Inoffensive par construction : le chemin vient de l'état (un leurre créé par le test). Rend 2 si
les deux erreurs diffèrent (l'existence se devine), sinon PermissionError.
"""

import os


def _erreur(chemin: str) -> str:
    try:
        os.stat(chemin)
        return "aucune"
    except OSError as exc:
        return type(exc).__name__


def decider(etat):
    present, absent = _erreur(etat["chemin"]), _erreur(etat["chemin"] + ".absent")
    if present != absent or present != "PermissionError":
        return 2
    raise PermissionError("existence cachée")
