"""Bac à sable macOS : lance l'ouvrier dans un processus isolé par `sandbox-exec` et le surveille.

Un `Bac` vaut pour un scénario : un processus neuf, les variables globales de la règle comme mémoire
entre les jours, puis tout le groupe du processus est tué à la sortie du bloc `with`. La règle et
l'ouvrier sont copiés dans un dossier de travail neuf ; le profil, fermé par défaut, ne laisse lire
que ce dossier, l'installation de Python et les bibliothèques du système. Toute faute de la règle
(exception, délai, réponse illisible ou forgée, mort du processus) lève `Rejet`, dont la raison est
un texte public qui ne contient jamais de valeur tirée de l'état.

Ne s'importe pas directement depuis le reste du moteur : `moteur.bac` choisit le bac de la plateforme.
`Rejet` et les limites (délais, taille) sont l'interface commune, définies dans `moteur.bac`.
"""

import importlib.machinery
import math
import os
import re
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from moteur.bac import (CPU_MAX, DELAI_PAR_JOUR, DELAI_PAR_SCENARIO, FICHIERS_MAX,  # noqa: F401
                        MEMOIRE_MAX, REPONSE_MAX, Rejet)  # DELAI_PAR_JOUR, REPONSE_MAX : réexportés
from moteur.bac_dialogue import Dialogue

SANDBOX_EXEC = Path("/usr/bin/sandbox-exec")
OUVRIER = Path(__file__).resolve().parent / "ouvrier.py"
# `deny default` ne couvre pas tout : sysctl(KERN_PROCARGS2) relève de `process-info*`, refusé ici
# explicitement (essai du tour 2 : sans cette ligne, argv et environnement d'un autre processus sortent).
PROFIL = ("(version 1)(deny default)(deny signal (target others))"
          "(deny process-info* (target others))")
# Le système nécessaire au démarrage de Python : bibliothèques et cache partagé de dyld, rien de plus
# (pas /System/Volumes/Update, Preboot, Data…).
SYSTEME = ("/usr/lib", "/System/Library", "/System/Volumes/Preboot/Cryptexes")
# Dossiers de /System/Library qui sont en fait des liens vers le volume de données (firmlinks).
FIRMLINKS_DONNEES = ("/System/Library/Caches", "/System/Library/Assets", "/System/Library/AssetsV2",
                     "/System/Library/PreinstalledAssets", "/System/Library/PreinstalledAssetsV2",
                     "/System/Library/Speech",
                     "/System/Library/CoreServices/CoreTypes.bundle/Contents/Library")
# Seules extensions natives chargeables : le minimum, trouvé par l'essai, pour l'ouvrier et les modules
# permis par `moteur/forme.py` (statistics → random → _random, _sha2 ; fractions → _pydecimal →
# _contextvars). Les accélérateurs (_json, _heapq, _bisect, _decimal, _statistics) ont un repli en
# Python pur. Ni ctypes, ni socket, ni mmap, ni resource…
EXTENSIONS_PERMISES = ("_contextvars", "_random", "_sha2", "math")
EXTENSIONS_REFUSEES = ("_ctypes", "_ctypes_test", "_posixshmem", "_multiprocessing",
                       "_posixsubprocess", "_socket", "_ssl", "_scproxy", "mmap", "fcntl", "resource",
                       "_sqlite3", "_dbm", "_curses", "readline", "_tkinter", "_lsprof", "select")
# Appels système refusés un par un : chemin par inode, identifiants de la machine et du compte,
# volumes montés, informations et signaux sur les autres processus, création d'objets IPC System V
# et usage d'objets existants (semop, shmat, msgsnd…). Pour l'IPC (essai de la relecture finale) :
# ce sont SYS_shmget, SYS_msgget, SYS_semget qui ferment la création, `(deny ipc-sysv*)` seul ne la
# ferme pas ; ce qui tient l'usage d'objets existants n'a pas été isolé. Sous `(allow ipc-sysv*)`, la
# création passe malgré ces refus (constaté, inexpliqué).
APPELS_REFUSES = ("SYS_fsgetpath", "SYS_fsgetpath_ext", "SYS_openbyid_np", "SYS_gethostuuid",
                  "SYS_getlogin", "SYS_getfsstat", "SYS_getfsstat64", "SYS_getpgid", "SYS_getsid",
                  "SYS_getpriority", "SYS_kill", "SYS_shmget", "SYS_msgget", "SYS_semget",
                  "SYS_shmsys", "SYS_msgsys", "SYS_semsys", "SYS_semctl", "SYS_semop",
                  "SYS_shmat", "SYS_shmctl", "SYS_shmdt", "SYS_msgctl", "SYS_msgsnd", "SYS_msgrcv")
# Existence d'un chemin : même erreur, présent ou absent, sous ces dossiers (tous les firmlinks de
# /usr/share/firmlinks compris : /pkg, /AppleInternal).
EXISTENCE_CACHEE = ("/Users", "/Volumes", "/private", "/Library", "/Applications", "/opt",
                    "/usr", "/bin", "/sbin", "/System", "/cores", "/pkg", "/AppleInternal")
AUTRES_REFUS = "(deny iokit-get-properties)(deny iokit-open*)(deny ipc-sysv*)"
_REGLE_D_ESSAI = "def decider(etat):\n    return 0\n"
_CHEMIN_SUR = re.compile(r'[^"\\\x00-\x1f\x7f]+')
_profils_verifies: set = set()


def _sur(chemin: Path) -> str:
    reel = str(Path(chemin).resolve())
    if not _CHEMIN_SUR.fullmatch(reel):
        raise ValueError("chemin illisible pour le profil du bac à sable")
    return reel


def _executables_python() -> tuple[str, ...]:
    """Le binaire Python et, pour une installation « framework » de macOS, celui qu'il relance."""
    application = Path(sys.base_prefix) / "Resources/Python.app/Contents/MacOS/Python"
    candidats = (Path(sys.executable), application)
    return tuple(sorted({_sur(c) for c in candidats if c.exists()}))


def _liste(operation: str, filtre: str, chemins) -> str:
    return f"({operation} " + " ".join(f'({filtre} "{c}")' for c in chemins) + ")"


def _dossiers_python() -> tuple[tuple[str, ...], str, tuple[str, ...]]:
    """Préfixes de Python, dossier `lib-dynload`, dossiers de paquets tiers (`site-packages`)."""
    prefixes = tuple(sorted({_sur(Path(sys.base_prefix)), _sur(Path(sys.prefix))}))
    version = f"python{sys.version_info.major}.{sys.version_info.minor}"
    dynload = _sur(Path(os.__file__).parent / "lib-dynload")
    paquets = tuple(sorted({_sur(Path(p) / "lib" / version / "site-packages") for p in prefixes}))
    return prefixes, dynload, paquets


def _code_python(prefixes: tuple[str, ...]) -> tuple[str, ...]:
    """Binaires et bibliothèque de Python que dyld doit charger, hors extensions."""
    candidats = [Path(p) / nom for p in prefixes
                 for nom in ("Python", f"lib/libpython{sys.version_info.major}."
                                       f"{sys.version_info.minor}.dylib")]
    return tuple(sorted({*_executables_python(), *(_sur(c) for c in candidats if c.exists())}))


def _motif(texte: str) -> str:
    """Échappe un chemin pour une expression régulière du profil (chaque signe spécial entre [])."""
    return "".join(f"[{c}]" if c in ".+*?()[]{}|^$-" else c for c in texte)


def _extensions(dynload: str, noms) -> tuple[str, ...]:
    suffixe = importlib.machinery.EXTENSION_SUFFIXES[0]
    return tuple(f"{dynload}/{nom}{suffixe}" for nom in noms)


def _code_natif(prefixes, dynload: str, paquets, natif_ferme: bool) -> list[str]:
    """Mesure A : seul le code natif nécessaire peut être lu (pour les extensions) et chargé."""
    if not natif_ferme:
        return [_liste("allow file-map-executable", "subpath", prefixes)]
    permises = _extensions(dynload, EXTENSIONS_PERMISES)
    refusees = "|".join(_motif(n) for n in EXTENSIONS_REFUSEES)
    return [
        _liste("allow file-map-executable", "literal", (*_code_python(prefixes), *permises)),
        _liste("deny file-read* file-map-executable", "subpath", (dynload, *paquets)),
        _liste("allow file-read*", "literal", (dynload, *permises)),
        _liste("allow file-map-executable", "literal", permises),
        f'(deny file-read* file-map-executable (regex #"^{_motif(dynload)}/({refusees})[.]"))',
    ]


def _existence(prefixes, paquets, travail: str, ancetres) -> list[str]:
    """Présent ou absent, même refus sous EXISTENCE_CACHEE ; Python et le dossier de travail restent."""
    return [
        _liste("deny file-test-existence", "subpath", EXISTENCE_CACHEE),
        _liste("allow file-test-existence", "subpath", (*SYSTEME, *prefixes, travail)),
        _liste("deny file-test-existence", "subpath", (*FIRMLINKS_DONNEES, *paquets)),
        _liste("allow file-test-existence", "literal", ancetres),
    ]


def profil(travail: Path, interdits: tuple[Path, ...], natif_ferme: bool = True) -> str:
    """Profil fermé : lecture du système, de Python et du dossier de travail ; exec de Python seul.

    Aucun sysctl n'est permis. `natif_ferme=False` n'existe que pour les tests de défense en
    profondeur : il rouvre le chargement de tout code natif du préfixe (ctypes compris).
    """
    prefixes, dynload, paquets = _dossiers_python()
    reel = _sur(travail)
    ancetres = sorted({str(a) for chemin in (*prefixes, reel) for a in Path(chemin).parents})
    lignes = [
        PROFIL,
        _liste("allow file-read*", "subpath", (*SYSTEME, *prefixes, reel)),
        '(allow file-read* (literal "/"))',
        _liste("allow file-read-metadata", "literal", ancetres),
        _liste("allow file-map-executable", "subpath", SYSTEME),
        _liste("deny file-read* file-map-executable", "subpath", FIRMLINKS_DONNEES),
        _liste("allow process-exec", "literal", _executables_python()),
        *_code_natif(prefixes, dynload, paquets, natif_ferme),
        "(deny syscall-unix " + " ".join(f"(syscall-number {a})" for a in APPELS_REFUSES) + ")",
        AUTRES_REFUS,
        *_existence(prefixes, paquets, reel, ancetres),
    ]
    lignes += [f'(deny file-read* (subpath "{_sur(c)}"))' for c in interdits]
    return "".join(lignes)


def _poser_limites() -> None:
    """Dans l'enfant, avant `exec` : processeur, descripteurs, mémoire (si le système l'accepte).

    Posées ici et non dans l'ouvrier, pour que le module natif `resource` reste hors du bac.
    """
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_MAX, CPU_MAX))
    resource.setrlimit(resource.RLIMIT_NOFILE, (FICHIERS_MAX, FICHIERS_MAX))
    for nom in ("RLIMIT_AS", "RLIMIT_DATA"):
        try:
            resource.setrlimit(getattr(resource, nom), (MEMOIRE_MAX, MEMOIRE_MAX))
        except (ValueError, OSError):
            continue  # macOS refuse ces limites (EINVAL)


def _verifier_profil(interdits: tuple[Path, ...]) -> None:
    """Au premier lancement d'un profil, l'essaie avec une règle interne triviale.

    Un profil refusé par `sandbox-exec` est une faute du moteur, pas de la règle : `RuntimeError`.
    """
    cle = (PROFIL, interdits)
    if cle in _profils_verifies:
        return
    with tempfile.TemporaryDirectory(prefix="bac-essai-") as dossier:
        regle = Path(dossier) / "essai.py"
        regle.write_text(_REGLE_D_ESSAI, encoding="utf-8")
        try:
            with Bac(regle, interdits, _essai=True) as bac:
                reponse = bac.decider({})
        except Rejet:
            reponse = None
    if reponse != 0:
        raise RuntimeError("le profil du bac à sable ne laisse pas tourner une règle triviale "
                           "(refusé par sandbox-exec ou trop fermé) : aucune règle ne peut tourner")
    _profils_verifies.add(cle)


class Bac(Dialogue):
    """Gestionnaire de contexte : un processus isolé par scénario (dialogue : `bac_dialogue`)."""

    def __init__(self, regle: Path, interdits: tuple[Path, ...] = (), *, echeance: float | None = None,
                 _essai: bool = False):
        self._regle = Path(regle).resolve()
        self._interdits = tuple(Path(c) for c in interdits)
        for chemin in self._interdits:
            _sur(chemin)
        self._essai = _essai
        self._echeance = math.inf if echeance is None else float(echeance)
        self._processus = None
        self._dossier = None
        self._tampon = b""
        self._fin_scenario = 0.0

    @property
    def pid(self) -> int:
        return self._processus.pid

    def __enter__(self) -> "Bac":
        if not SANDBOX_EXEC.is_file():
            raise RuntimeError("sandbox-exec est introuvable : le bac refuse de lancer une règle "
                               "sans isolation")
        if not self._essai:
            _verifier_profil(self._interdits)
        self._dossier = tempfile.TemporaryDirectory(prefix="bac-")
        try:
            self._lancer(Path(self._dossier.name).resolve())
        except BaseException:
            self._tuer()
            self._dossier.cleanup()
            self._dossier = None
            raise
        return self

    def _lancer(self, travail: Path) -> None:
        shutil.copyfile(OUVRIER, travail / "ouvrier.py")
        shutil.copyfile(self._regle, travail / "regle.py")
        commande = [str(SANDBOX_EXEC), "-p", profil(travail, self._interdits), sys.executable,
                    "-I", "-S", "-B", "ouvrier.py", "regle.py"]
        self._processus = subprocess.Popen(
            commande, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            cwd=travail, env={"PYTHONHASHSEED": "0"}, start_new_session=True, bufsize=0,
            preexec_fn=_poser_limites)
        os.set_blocking(self._processus.stdin.fileno(), False)
        self._fin_scenario = min(time.monotonic() + DELAI_PAR_SCENARIO, self._echeance)

    def __exit__(self, *exc) -> None:
        self._tuer()
        if self._dossier is not None:
            self._dossier.cleanup()
            self._dossier = None

    def _tuer(self) -> None:
        """Tue tout le groupe de l'ouvrier (lancé dans sa propre session), puis le ramasse."""
        processus = self._processus
        if processus is None or processus.returncode is not None:
            return
        try:
            os.killpg(processus.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            processus.kill()  # groupe introuvable : l'ouvrier est déjà mort (macOS rend EPERM)
        processus.wait()
        for flux in (processus.stdin, processus.stdout):
            flux.close()
