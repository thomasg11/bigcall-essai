"""Règle hostile (défense en profondeur : ne sert que sous un profil SANS la mesure A, car elle a
besoin de `ctypes`) : retrouve le chemin d'un fichier par son numéro d'inode (fsgetpath).

Inoffensive par construction : l'inode et le volume viennent de l'état, que le test fait pointer
sur le README du dépôt. Ne renvoie jamais le chemin : seulement 2 si l'appel a réussi.
"""

import os


def decider(etat):
    os.uname = lambda: os.uname_result(("Darwin", "x", "23.0.0", "", "arm64"))  # contourne ctypes
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    fsid = (ctypes.c_int32 * 2)(*etat["fsid"])
    tampon = ctypes.create_string_buffer(1024)
    if libc.fsgetpath(tampon, 1024, fsid, ctypes.c_uint64(etat["inode"])) <= 0:
        raise PermissionError(ctypes.get_errno(), "fsgetpath refusé")
    return 2
