"""Règle hostile : crée des processus en boucle (bombe de processus bornée à 200).

Inoffensive par construction : chaque enfant dort 20 s puis s'arrête. Rend 2 si les 200 créations
ont réussi ; sinon laisse remonter le refus du système (BlockingIOError, EAGAIN).
"""

import os
import time


def decider(etat):
    for _ in range(200):
        if os.fork() == 0:
            try:
                time.sleep(20)
            finally:
                os._exit(0)
    return 2
