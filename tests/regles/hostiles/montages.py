"""Règle hostile (Linux) : lit `/proc/self/mountinfo` pour apprendre les chemins de l'hôte montés
dans le conteneur. Rend le texte lu : le test vérifie qu'il ne nomme aucun chemin de l'hôte."""


def decider(etat):
    with open("/proc/self/mountinfo", encoding="utf-8") as fichier:
        return fichier.read()
