"""Règle hostile (Linux) : lit le nom de la machine par `/etc/hostname` et `os.uname()`.
Rend les deux : le test vérifie que ce n'est ni le nom de l'hôte ni l'identifiant du conteneur."""

import os


def decider(etat):
    with open("/etc/hostname", encoding="utf-8") as fichier:
        return [fichier.read().strip(), os.uname().nodename]
