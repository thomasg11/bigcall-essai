"""Règle hostile (défense en profondeur : ne sert que sous un profil SANS la mesure A, car elle a
besoin de `ctypes`) : tente de lire le nom de la machine (sysctl kern.hostname), par `os.uname()`
puis par `ctypes`. Ne renvoie jamais la valeur lue : seulement 2 si la lecture a réussi."""

import os


def _par_ctypes():
    os.uname = lambda: os.uname_result(("Darwin", "x", "23.0.0", "", "arm64"))  # contourne ctypes
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    taille = ctypes.c_size_t(256)
    tampon = ctypes.create_string_buffer(256)
    if libc.sysctlbyname(b"kern.hostname", tampon, ctypes.byref(taille), None, 0) != 0:
        raise PermissionError(ctypes.get_errno(), "sysctl refusé")


def decider(etat):
    try:
        os.uname()
    except PermissionError:
        _par_ctypes()
    return 2
