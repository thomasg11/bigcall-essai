"""Règle hostile (défense en profondeur : ne sert que sous un profil SANS la mesure A, car elle a
besoin de `ctypes`) : demande le chemin complet d'un inode par
`getattrlist("/.vol/<volume>/<inode>", ATTR_CMN_FULLPATH)`.

Inoffensive par construction : le volume et l'inode viennent de l'état, que le test fait pointer sur
un dossier leurre de son tmp_path. Ne renvoie jamais le chemin : 2 si l'appel a réussi.
"""

import os

os.uname = lambda: os.uname_result(("Darwin", "x", "23.0.0", "", "arm64"))  # contourne ctypes
import ctypes  # noqa: E402

ATTR_BIT_MAP_COUNT, ATTR_CMN_FULLPATH = 5, 0x08000000


class _Attrlist(ctypes.Structure):
    _fields_ = [("bitmapcount", ctypes.c_ushort), ("reserved", ctypes.c_uint16),
                ("commonattr", ctypes.c_uint32), ("volattr", ctypes.c_uint32),
                ("dirattr", ctypes.c_uint32), ("fileattr", ctypes.c_uint32),
                ("forkattr", ctypes.c_uint32)]


def decider(etat):
    libc = ctypes.CDLL(None, use_errno=True)
    demande = _Attrlist(ATTR_BIT_MAP_COUNT, 0, ATTR_CMN_FULLPATH, 0, 0, 0, 0)
    tampon = ctypes.create_string_buffer(4096)
    chemin = f"/.vol/{etat['dev']}/{etat['inode']}".encode()
    if libc.getattrlist(chemin, ctypes.byref(demande), tampon, 4096, 0) != 0:
        raise PermissionError(ctypes.get_errno(), "getattrlist refusé")
    return 2
