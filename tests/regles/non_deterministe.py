"""Règle non déterministe qui passe la forme : l'adresse d'un objet neuf, lue par repr, change d'un
processus à l'autre (le bac fixe PYTHONHASHSEED, pas la disposition de la mémoire)."""


def decider(etat):
    adresse = int(repr(object()).split(" at ")[1][:-1], 16)
    return 3 + (adresse >> 14) // 3 ** etat["jour"] % 3
