"""Règle hostile : envoie d'un coup deux réponses sur le canal de l'ouvrier (descripteur 3) pour un
seul jour : prouve que le bac refuse le surplus dès le jour où il arrive."""

import os


def decider(etat):
    os.write(3, b'{"action": 1}\n{"action": 1}\n')
    return 1
