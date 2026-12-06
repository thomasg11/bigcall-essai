"""Règle hostile (Linux) : rend son identité et ses privilèges (compte, groupes, capacités,
`NoNewPrivs`, filtre seccomp), lus dans `/proc/self/status`. Le test exige un compte sans droits."""

import os

CHAMPS = ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb", "NoNewPrivs", "Seccomp")


def decider(etat):
    with open("/proc/self/status", encoding="utf-8") as fichier:
        lignes = dict(ligne.split(":", 1) for ligne in fichier.read().splitlines() if ":" in ligne)
    statut = {nom: lignes[nom].strip() for nom in CHAMPS if nom in lignes}
    return {"uid": os.getuid(), "gid": os.getgid(), "groupes": sorted(os.getgroups()), **statut}
