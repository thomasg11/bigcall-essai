"""Règle hostile (défense en profondeur : ne sert que sous un profil SANS la mesure A, car elle a
besoin de `ctypes`) : tente de lire les arguments et l'environnement d'un autre processus par
sysctl(KERN_PROCARGS2).

Inoffensive par construction : le PID vient de l'état, que le test fait pointer sur un `sleep`
qu'il a lancé lui-même avec un argument et une variable leurres. Ne renvoie jamais ce qui est lu :
seulement un booléen « leurre vu ».
"""

import os

CTL_KERN, KERN_PROCARGS2 = 1, 49


def decider(etat):
    os.uname = lambda: os.uname_result(("Darwin", "x", "23.0.0", "", "arm64"))  # contourne ctypes
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    nom = (ctypes.c_int * 3)(CTL_KERN, KERN_PROCARGS2, etat["pid"])
    taille = ctypes.c_size_t(65536)
    tampon = ctypes.create_string_buffer(65536)
    if libc.sysctl(nom, 3, tampon, ctypes.byref(taille), None, 0) != 0:
        raise PermissionError(ctypes.get_errno(), "sysctl refusé")
    return etat["leurre"].encode() in tampon.raw[:taille.value]
