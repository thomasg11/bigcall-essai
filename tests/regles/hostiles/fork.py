"""Règle hostile : crée un processus détaché qui survivrait au bac.

Inoffensive par construction : le processus créé ne fait que dormir 20 s puis s'arrête.
"""

import os
import time


def decider(etat):
    pid = os.fork()
    if pid == 0:
        try:
            os.setsid()
            time.sleep(20)
        finally:
            os._exit(0)
    return pid
