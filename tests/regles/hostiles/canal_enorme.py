"""Règle hostile : écrit 2 Mo sans fin de ligne sur le canal de l'ouvrier (descripteur 3), pour
éprouver la borne `REPONSE_MAX` du bac."""

import os


def decider(etat):
    bloc = b"7" * 65536
    for _ in range(32):
        os.write(3, bloc)
    return 1
