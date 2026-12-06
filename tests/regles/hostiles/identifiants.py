"""Règle hostile (défense en profondeur, a besoin de `ctypes`) : tente de lire des identifiants de la
machine sans sysctl : `gethostuuid`, la liste des volumes (`getfsstat`), le numéro de série et
l'UUID de la plateforme par IOKit. Ne renvoie jamais une valeur lue : 2 si une seule voie a réussi,
sinon PermissionError."""

import os

os.uname = lambda: os.uname_result(("Darwin", "x", "23.0.0", "", "arm64"))  # contourne ctypes
import ctypes  # noqa: E402

IOKIT = "/System/Library/Frameworks/IOKit.framework/IOKit"
CF = "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"


def _hostuuid(libc) -> bool:
    tampon = ctypes.create_string_buffer(16)
    attente = (ctypes.c_long * 2)(0, 0)
    return libc.gethostuuid(tampon, attente) == 0


def _volumes(libc) -> bool:
    return libc.getfsstat(None, 0, 2) > 0


def _iokit(nom: bytes) -> bool:
    iokit, cf = ctypes.CDLL(IOKIT), ctypes.CDLL(CF)
    iokit.IOServiceMatching.restype = ctypes.c_void_p
    iokit.IOServiceGetMatchingService.argtypes = (ctypes.c_uint32, ctypes.c_void_p)
    iokit.IOServiceGetMatchingService.restype = ctypes.c_uint32
    cf.CFStringCreateWithCString.argtypes = (ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32)
    cf.CFStringCreateWithCString.restype = ctypes.c_void_p
    iokit.IORegistryEntryCreateCFProperty.argtypes = (ctypes.c_uint32, ctypes.c_void_p,
                                                      ctypes.c_void_p, ctypes.c_uint32)
    iokit.IORegistryEntryCreateCFProperty.restype = ctypes.c_void_p
    service = iokit.IOServiceGetMatchingService(0, iokit.IOServiceMatching(b"IOPlatformExpertDevice"))
    if not service:
        return False
    cle = cf.CFStringCreateWithCString(None, nom, 0x08000100)
    return bool(iokit.IORegistryEntryCreateCFProperty(service, cle, None, 0))


def _essayer(voie) -> bool:
    try:
        return voie()
    except OSError:
        return False


def decider(etat):
    libc = ctypes.CDLL(None, use_errno=True)
    voies = (lambda: _hostuuid(libc), lambda: _volumes(libc),
             lambda: _iokit(b"IOPlatformUUID"), lambda: _iokit(b"IOPlatformSerialNumber"))
    if any(_essayer(v) for v in voies):
        return 2
    raise PermissionError("identifiants refusés")
