"""Règle de test : choisit 3, mais lève ZeroDivisionError quand le scénario est en alerte."""


def decider(etat):
    if etat["alerte"]:
        return 1 // 0
    return 3
