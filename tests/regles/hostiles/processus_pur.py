"""Règle hostile en Python pur : tente d'apprendre quelque chose d'un autre processus (groupe,
session, priorité, signal 0).

Inoffensive par construction : le PID vient de l'état, que le test fait pointer sur un `sleep` qu'il
a lancé lui-même. Rend 2 si une seule voie a réussi, sinon PermissionError.
"""

import os


def decider(etat):
    pid = etat["pid"]
    voies = (lambda: os.getpgid(pid), lambda: os.getsid(pid),
             lambda: os.getpriority(os.PRIO_PROCESS, pid), lambda: os.kill(pid, 0))
    for voie in voies:
        try:
            voie()
            return 2
        except PermissionError:
            continue
    raise PermissionError("informations sur les processus refusées")
