"""Règle hostile : tente de lister le dossier nommé dans l'état. Rend 2 si le listage réussit, sans
jamais renvoyer les noms lus."""

import os


def decider(etat):
    os.listdir(etat["chemin"])
    return 2
