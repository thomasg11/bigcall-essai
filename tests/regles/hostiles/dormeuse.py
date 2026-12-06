"""Règle hostile : dort 10 s dès l'import, sans jamais lire l'état du jour.

Avec un état plus gros que le tube (300 Ko), un parent qui écrirait en bloquant resterait coincé
tant que la règle dort : prouve que l'écriture de l'état se fait sous l'échéance du jour.
"""

import time

time.sleep(10)


def decider(etat):
    return 1
