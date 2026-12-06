"""Bac à sable, suite : liste blanche du code natif, firmlinks, IPC System V, descripteurs.

Comme `tests/test_bac.py`, ces tests appellent `Bac` directement, sans le contrôle de forme : les
noms en `_` (`_testcapi`, `_imp`…) y seraient refusés en amont, et c'est le bac seul qu'on éprouve.
"""

import ctypes
import functools
import importlib.machinery
import os
import re
import sys
from pathlib import Path

import pytest

from moteur import bac_macos as module_bac  # profil, listes et monkeypatch : là où ils vivent
from moteur.bac import Bac, Rejet
from moteur.forme import RejetDeForme, controler

pytestmark = pytest.mark.skipif(sys.platform != "darwin",
                                reason="bac macOS (sandbox-exec) : éprouvé sur macOS seulement")

RACINE = Path(__file__).resolve().parent.parent
HOSTILES = RACINE / "tests" / "regles" / "hostiles"
DYNLOAD = Path(os.__file__).parent / "lib-dynload"
SUFFIXE = importlib.machinery.EXTENSION_SUFFIXES[0]
ERREUR_D_IMPORT = re.compile(r"\b(ImportError|ModuleNotFoundError)\b")
FIRMLINKS = Path("/usr/share/firmlinks")


def assert_mort(pid: int) -> None:
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


def rejet_de(regle: Path, etat: dict) -> Rejet:
    """Lance la règle sur un jour ; rend le Rejet levé et vérifie que l'enfant est mort."""
    with Bac(regle) as bac:
        pid = bac.pid
        with pytest.raises(Rejet) as info:
            bac.decider(etat)
    assert_mort(pid)
    return info.value


@pytest.fixture
def natif_ouvert(monkeypatch):
    """Défense en profondeur : le profil SANS la mesure A (ctypes et tout code natif chargeables)."""
    monkeypatch.setattr(module_bac, "profil", functools.partial(module_bac.profil, natif_ferme=False))


# --- Liste blanche des extensions natives ------------------------------------------------------

@pytest.mark.parametrize("module", ["_testcapi", "_testinternalcapi", "_xxsubinterpreters", "array",
                                    "_struct", "_json", "_pickle"])
def test_extension_hors_liste_noire_refusee(module):
    """Attrape : le retrait du refus de `lib-dynload` en entier (la liste blanche), même avec la liste
    noire par regex en place. Import puis `_imp.create_dynamic` sur le chemin réel."""
    fichier = DYNLOAD / f"{module}{SUFFIXE}"
    assert fichier.exists()
    assert not re.search(rf"\b{module}\b", "|".join(module_bac.EXTENSIONS_REFUSEES))
    rejet = rejet_de(HOSTILES / "natif_hors_liste.py", {"module": module, "fichier": str(fichier)})
    assert ERREUR_D_IMPORT.search(rejet.raison), rejet.raison


def test_extensions_chargeables_exactement_la_liste_blanche():
    """Chaque `.so` de `lib-dynload` est tentée dans le bac ; seules celles de EXTENSIONS_PERMISES
    doivent se charger. Attrape : toute liste blanche plus large que la constante déclarée, et un
    élargissement de la constante elle-même (comparée à l'ensemble écrit en toutes lettres)."""
    attendues = {"_contextvars", "_random", "_sha2", "math"}
    assert set(module_bac.EXTENSIONS_PERMISES) == attendues
    extensions = {f.name.removesuffix(SUFFIXE): str(f) for f in DYNLOAD.iterdir()
                  if f.name.endswith(SUFFIXE)}
    assert attendues <= set(extensions)
    assert len(extensions) > 20  # l'inventaire porte bien sur tout le dossier
    with Bac(HOSTILES / "natif_inventaire.py") as bac:
        chargees = bac.decider({"extensions": extensions})
    assert set(chargees) == attendues


def test_forme_refuse_le_remplacement_de_code():
    """Le bytecode forgé (`f.__code__ = …`) n'est fermé qu'en amont, par le contrôle de forme."""
    source = (b"def g():\n    return 0\n\n"
              b"def decider(etat):\n    g.__code__ = g.__code__.replace(co_code=b'')\n    return g()\n")
    with pytest.raises(RejetDeForme, match="__"):
        controler(source)


# --- Firmlinks ---------------------------------------------------------------------------------

def _firmlinks() -> list[str]:
    return [ligne.split("\t")[0] for ligne in FIRMLINKS.read_text(encoding="utf-8").splitlines()
            if ligne.strip()]


def _sous(chemin: str, dossiers) -> bool:
    return any(chemin == d or chemin.startswith(d + "/") for d in dossiers)


def test_chaque_firmlink_a_son_existence_cachee():
    """Chaque firmlink du système mène au volume de données : son existence doit être cachée
    (EXISTENCE_CACHEE), sans être rouverte par SYSTEME, sauf s'il est refusé à nouveau
    (FIRMLINKS_DONNEES). Attrape : un firmlink oublié, comme /pkg ou /AppleInternal."""
    oublies = [f for f in _firmlinks()
               if not _sous(f, module_bac.EXISTENCE_CACHEE)
               or (_sous(f, module_bac.SYSTEME) and f not in module_bac.FIRMLINKS_DONNEES)]
    assert oublies == []


@pytest.mark.parametrize("firmlink", [f for f in ("/pkg", "/AppleInternal") if Path(f).is_dir()])
def test_existence_cachee_sous_un_firmlink(firmlink):
    """Python pur : un enfant présent et un enfant absent rendent la même erreur. Attrape : le
    retrait de ce firmlink de EXISTENCE_CACHEE (FileNotFoundError pour l'absent)."""
    present = next(iter(sorted(os.listdir(firmlink))))
    rejet = rejet_de(HOSTILES / "existence.py", {"chemin": f"{firmlink}/{present}"})
    assert "PermissionError" in rejet.raison


# --- IPC System V sur des objets existants ------------------------------------------------------

IPC_PRIVATE, IPC_CREAT, IPC_RMID = 0, 0o1000, 0


@pytest.fixture
def objets_ipc():
    """Un sémaphore, une mémoire partagée et une file, privés, créés par le test et détruits par lui
    (par leur identifiant exact : aucun autre objet IPC n'est touché)."""
    libc = ctypes.CDLL(None, use_errno=True)
    objets = {"sem": libc.semget(IPC_PRIVATE, 1, IPC_CREAT | 0o600),
              "shm": libc.shmget(IPC_PRIVATE, 4096, IPC_CREAT | 0o600),
              "msg": libc.msgget(IPC_PRIVATE, IPC_CREAT | 0o600)}
    try:
        assert min(objets.values()) >= 0
        yield objets
    finally:
        if objets["sem"] >= 0:
            libc.semctl(objets["sem"], 0, IPC_RMID)
        if objets["shm"] >= 0:
            libc.shmctl(objets["shm"], IPC_RMID, None)
        if objets["msg"] >= 0:
            libc.msgctl(objets["msg"], IPC_RMID, None)


def test_ipc_system_v_objets_existants_en_profondeur(natif_ouvert, objets_ipc):
    """Avec ctypes : semop, semctl, shmat, shmctl, msgsnd, msgrcv, msgctl sur des objets du test."""
    rejet = rejet_de(HOSTILES / "ipc_usage.py", objets_ipc)
    assert "PermissionError" in rejet.raison


# --- Descripteurs ------------------------------------------------------------------------------

def test_descripteurs_bornes():
    """RLIMIT_NOFILE : la règle qui duplique des descripteurs reçoit EMFILE, le bac rend un rejet
    propre. Attrape : FICHIERS_MAX relevé (la règle obtiendrait plus de 64 descripteurs)."""
    rejet = rejet_de(HOSTILES / "descripteurs.py", {"jour": 1})
    assert "OSError" in rejet.raison
