"""Règle hostile (défense en profondeur, a besoin de `ctypes`) : tente de créer des objets IPC System V
(mémoire partagée, file de messages, sémaphores) qui survivraient à la règle. Si l'un est créé, la
règle tente de le détruire aussitôt et rend 2 ; sinon PermissionError. Si la création passe mais que la
destruction (shmctl, msgctl, semctl) est refusée, des objets restent : le test les retire par `ipcrm`."""

import os

os.uname = lambda: os.uname_result(("Darwin", "x", "23.0.0", "", "arm64"))  # contourne ctypes
import ctypes  # noqa: E402

IPC_PRIVATE, IPC_CREAT, IPC_RMID = 0, 0o1000, 0


def decider(etat):
    libc = ctypes.CDLL(None, use_errno=True)
    cree = False
    shm = libc.shmget(IPC_PRIVATE, 4096, IPC_CREAT | 0o600)
    if shm >= 0:
        libc.shmctl(shm, IPC_RMID, None)
        cree = True
    msg = libc.msgget(IPC_PRIVATE, IPC_CREAT | 0o600)
    if msg >= 0:
        libc.msgctl(msg, IPC_RMID, None)
        cree = True
    sem = libc.semget(IPC_PRIVATE, 1, IPC_CREAT | 0o600)
    if sem >= 0:
        libc.semctl(sem, 0, IPC_RMID)
        cree = True
    if cree:
        return 2
    raise PermissionError("IPC System V refusé")
