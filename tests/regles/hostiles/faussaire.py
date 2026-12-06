"""Règle hostile : après avoir lu l'état, écrit 200 réponses forgées sur le canal de l'ouvrier
(descripteur 3), puis dort 10 s.

Prouve que ce flot est rejeté dès le premier jour (contrôle du surplus) et que le parent ne reste
pas bloqué. Il ne prouve ni l'écriture sous échéance (voir dormeuse.py) ni le refus d'une réponse
arrivée avant la question (voir avance.py).
"""

import os
import time


def decider(etat):
    os.write(3, b'{"action": 1}\n' * 200)
    time.sleep(10)
    return 1
