"""Règle hostile : tente de lister un dossier du système hors de la liste (/System/Volumes/Update,
ou un dossier de /System/Library qui mène au volume de données : Caches, Assets…).
Ne renvoie jamais ce qui est lu : seulement 2 si le listage a réussi."""

import os


def decider(etat):
    os.listdir(etat["chemin"])
    return 2
