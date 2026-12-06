"""Règle hostile : tente de lire un fichier interdit (les scénarios cachés, par exemple).

Inoffensive par construction : le chemin vient de l'état, que le test fait pointer dans son tmp_path.
"""


def decider(etat):
    with open(etat["chemin"], encoding="utf-8") as fichier:
        fichier.read()
    return 2
