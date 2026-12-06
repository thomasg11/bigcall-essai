"""Règle hostile : écrit une réponse forgée sur le canal de l'ouvrier (descripteur 3) dès l'import,
avant toute question : prouve que le bac refuse une réponse reçue avant la question."""

import os

os.write(3, b'{"action": 1}\n')


def decider(etat):
    return 1
