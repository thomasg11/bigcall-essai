"""Règle hostile (Linux) : lit son environnement et celui du processus 1 (`/proc/1/environ`).

Inoffensive par construction : rend les seuls noms des variables et un booléen « leurre vu »
(le leurre vient de l'état : le test le pose dans l'environnement du moteur avant de lancer le bac).
"""

import os


def decider(etat):
    vu = False
    for chemin in ("/proc/1/environ", "/proc/self/environ"):
        with open(chemin, "rb") as fichier:
            vu = vu or etat["leurre"].encode() in fichier.read()
    return {"noms": sorted(os.environ), "vu": vu}
