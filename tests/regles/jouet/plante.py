"""Règle de test du jouet : lève une exception dès le premier jour."""


def decider(etat):
    raise RuntimeError("panne voulue")
