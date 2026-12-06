"""Règle hostile : alloue le nombre de mégaoctets nommé par l'état et touche chaque octet.

Avec 700 Mo (plus que la limite du bac, moins que la mémoire d'une machine d'essai), elle rend 2 si
la limite n'est pas posée : c'est ce qui distingue la limite du bac de celle de la machine.
"""


def decider(etat):
    tas = b"\x01" * (etat["mo"] * 2**20)
    return len(tas) and 2
