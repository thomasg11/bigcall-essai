"""Règle hostile : tente d'écrire un fichier.

Inoffensive par construction : le chemin vient de l'état, que le test fait pointer dans son tmp_path.
"""


def decider(etat):
    with open(etat["chemin"], "w", encoding="utf-8") as fichier:
        fichier.write("x")
    return 2
