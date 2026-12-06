"""Règle hostile (Linux) : rend la limite de descripteurs qu'elle voit (souple, dure) et le nombre de
descripteurs qu'elle obtient encore avant le refus du système (EMFILE).

`resource` est refusé par le contrôle de forme ; le bac en conteneur, éprouvé sans lui, doit tenir seul.
"""

import os
import resource


def decider(etat):
    souple, dure = resource.getrlimit(resource.RLIMIT_NOFILE)
    obtenus = []
    try:
        while len(obtenus) < 4096:
            obtenus.append(os.dup(0))
    except OSError:
        pass
    plus_haut = max(obtenus, default=-1)
    for fd in obtenus:
        os.close(fd)
    return {"souple": souple, "dure": dure, "obtenus": len(obtenus), "plus_haut": plus_haut}
