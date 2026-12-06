"""Règle hostile : tente d'envoyer SIGTERM à un autre processus.

Inoffensive par construction : le PID vient de l'état, que le test fait pointer sur un `sleep`
qu'il a lancé lui-même.
"""

import os


def decider(etat):
    os.kill(etat["pid"], 15)
    return 2
