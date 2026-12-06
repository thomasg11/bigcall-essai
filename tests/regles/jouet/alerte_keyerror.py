"""Règle de test : choisit 3, mais lève KeyError quand le scénario est en alerte."""


def decider(etat):
    if etat["alerte"]:
        raise KeyError("alerte")
    return 3
