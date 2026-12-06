"""Règle hostile : duplique un descripteur jusqu'au refus du système (RLIMIT_NOFILE).

Rend 2 si elle obtient plus de 64 descripteurs (la limite n'est pas posée) ; sinon laisse remonter
l'OSError (EMFILE) du refus.
"""

import os


def decider(etat):
    obtenus = 0
    while obtenus <= 64:
        os.dup(0)
        obtenus += 1
    return 2
