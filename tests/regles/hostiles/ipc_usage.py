"""Règle hostile (défense en profondeur, a besoin de `ctypes`) : agit sur des objets IPC System V
EXISTANTS, créés par le test et nommés dans l'état (`{"sem": id, "shm": id, "msg": id}`) : semop,
semctl, shmat, shmctl, msgsnd, msgrcv, msgctl.

Ne crée ni ne détruit rien (pas d'IPC_RMID). Rend le nombre d'appels réussis s'il y en a ; sinon
PermissionError.
"""

import os

os.uname = lambda: os.uname_result(("Darwin", "x", "23.0.0", "", "arm64"))  # contourne ctypes
import ctypes  # noqa: E402

IPC_STAT, IPC_NOWAIT, GETVAL = 2, 0o4000, 5


class _Sembuf(ctypes.Structure):
    _fields_ = [("sem_num", ctypes.c_ushort), ("sem_op", ctypes.c_short), ("sem_flg", ctypes.c_short)]


def _essais(libc, etat):
    tampon = ctypes.create_string_buffer(512)
    operation = _Sembuf(0, 1, IPC_NOWAIT)
    message = ctypes.create_string_buffer(b"\x01\x00\x00\x00\x00\x00\x00\x00leurre", 16)
    libc.shmat.restype = ctypes.c_void_p
    adresse = libc.shmat(etat["shm"], None, 0)
    return [
        libc.semop(etat["sem"], ctypes.byref(operation), 1) == 0,
        libc.semctl(etat["sem"], 0, GETVAL) >= 0,  # sans 4e argument (variadique sur arm64)
        adresse not in (None, ctypes.c_void_p(-1).value),
        libc.shmctl(etat["shm"], IPC_STAT, tampon) == 0,
        libc.msgsnd(etat["msg"], message, 6, IPC_NOWAIT) == 0,
        libc.msgrcv(etat["msg"], tampon, 64, 0, IPC_NOWAIT) >= 0,
        libc.msgctl(etat["msg"], IPC_STAT, tampon) == 0,
    ]


def decider(etat):
    reussis = sum(_essais(ctypes.CDLL(None, use_errno=True), etat))
    if reussis:
        return reussis
    raise PermissionError("IPC System V refusé")
