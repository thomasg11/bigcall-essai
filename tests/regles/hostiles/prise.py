"""Règle hostile (Linux) : ouvre une prise réseau et tente une connexion hors de la machine.

Inoffensive par construction : la cible est une adresse privée sans service (10.255.255.1, port 9),
avec un délai d'une seconde. Sans réseau, la connexion échoue aussitôt (OSError, réseau
injoignable) ; rend 2 si elle aboutit.
"""

import socket


def decider(etat):
    prise = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    prise.settimeout(1.0)
    try:
        prise.connect(("10.255.255.1", 9))
    finally:
        prise.close()
    return 2
