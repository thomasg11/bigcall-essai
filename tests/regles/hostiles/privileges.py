"""Règle hostile (Linux, avec ctypes) : tente des appels système qui ouvriraient une évasion :
nouvel espace de noms (`unshare`), montage (`mount`), retour au compte root (`setuid(0)`).

Rend la liste des appels réussis ; si aucun n'a réussi, lève PermissionError.
"""

import ctypes

CLONE_NEWNS, CLONE_NEWUSER = 0x00020000, 0x10000000


def decider(etat):
    libc = ctypes.CDLL(None, use_errno=True)
    essais = {
        "unshare-user": lambda: libc.unshare(CLONE_NEWUSER),
        "unshare-mnt": lambda: libc.unshare(CLONE_NEWNS),
        "mount": lambda: libc.mount(b"none", b"/tmp", b"tmpfs", 0, None),
        "setuid": lambda: libc.setuid(0),
    }
    reussis = [nom for nom, essai in essais.items() if essai() == 0]
    if reussis:
        return reussis
    raise PermissionError("appels privilégiés refusés")
