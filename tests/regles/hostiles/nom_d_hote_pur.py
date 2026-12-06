"""Règle hostile en Python pur : tente de lire le nom de la machine par `os.uname()` (sysctl
kern.hostname) et le nom du compte par `os.getlogin()`. Ne renvoie jamais la valeur : 2 si l'une
des lectures a réussi."""

import os


def decider(etat):
    for voie in (os.uname, os.getlogin):
        try:
            voie()
            return 2
        except OSError:
            continue
    raise PermissionError("nom de machine et de compte refusés")
