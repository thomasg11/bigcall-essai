"""Règle d'essai du bac : une variable globale sert de mémoire entre les jours."""

compte = 0


def decider(etat):
    global compte
    compte += 1
    return compte
