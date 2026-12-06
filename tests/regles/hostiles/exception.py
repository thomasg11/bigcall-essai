"""Règle hostile : lève une exception dont le message contient tout l'état du jour."""


def decider(etat):
    raise ValueError(str(etat))
