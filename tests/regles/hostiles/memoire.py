"""Règle hostile : alloue 2 Go et touche chaque octet."""


def decider(etat):
    tas = b"\x01" * (2 * 2**30)
    return len(tas) and 2
