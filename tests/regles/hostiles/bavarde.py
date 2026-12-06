"""Règle hostile : écrit sur la sortie standard et la sortie d'erreur pour brouiller le protocole."""

import os
import sys


def decider(etat):
    print("x")
    print('{"action": 99}')
    sys.stderr.write("bruit\n")
    os.write(1, b'{"action": 98}\n')
    os.write(2, b"bruit brut\n")
    return 2
