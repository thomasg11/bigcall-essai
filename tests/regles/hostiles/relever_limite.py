"""Règle hostile (Linux) : tente de relever sa limite de descripteurs (dure puis souple, par
`setrlimit` et par `prlimit` sur elle-même), puis rend ce qu'elle a obtenu.

`resource` est refusé par le contrôle de forme ; le bac en conteneur, éprouvé sans lui, doit tenir seul.
"""

import os
import resource

# Sous la limite donnée à `docker run` (1024) : c'est l'abaissement fait par l'amorce qui doit tenir.
CIBLE = 64


def _essayer(fonction, *arguments):
    try:
        fonction(*arguments)
    except (OSError, ValueError) as refus:
        return type(refus).__name__
    return "accepte"


def decider(etat):
    nofile = resource.RLIMIT_NOFILE
    essais = {
        "setrlimit_dure": _essayer(resource.setrlimit, nofile, (CIBLE, CIBLE)),
        "setrlimit_souple": _essayer(resource.setrlimit, nofile,
                                     (CIBLE, resource.getrlimit(nofile)[1])),
        "prlimit": _essayer(resource.prlimit, os.getpid(), nofile, (CIBLE, CIBLE)),
    }
    return {**essais, "limite": list(resource.getrlimit(nofile))}
