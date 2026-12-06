"""Bac à sable Linux : lance l'ouvrier dans un conteneur Docker neuf par scénario et le surveille.

Rien de l'hôte n'est monté : l'ouvrier et la règle sont transmis par l'entrée standard du conteneur
à un petit amorceur (`AMORCE`) qui les écrit dans `/bac` (tmpfs du conteneur), annonce qu'il est
prêt, puis exécute l'ouvrier. Le dialogue par tube, les délais et les raisons de `Rejet` sont ceux
du bac macOS (`moteur/bac_dialogue.py`). Le délai du scénario part du moment où le conteneur est
prêt : le démarrage de Docker n'est pas compté contre la règle. L'échéance commune (`echeance`), elle,
borne aussi ce délai ; elle ne coupe pas le démarrage (borné par `DEMARRAGE_MAX`), après lequel la
première question lève aussitôt `TempsEpuise` si elle est passée.

À la sortie du bloc `with` (normale, exception, interruption, délai), le conteneur est tué par son
nom (`docker kill`), supprimé, et son absence vérifiée. Toute faute de Docker (introuvable, muet,
image absente, conteneur qui ne démarre pas) lève `RuntimeError`, jamais `Rejet` ; un démarrage
manqué cite le début de la sortie d'erreur de docker (`_cause_docker`), qui ne sort que dans cette panne.

Le client `docker` peut tourner sur macOS (serveur Linux de Colima ou Docker Desktop) : c'est ce
qui permet d'éprouver ce bac ailleurs que sous Linux. `moteur.bac` ne le choisit que sous Linux.
"""

import math
import os
import secrets
import selectors
import shutil
import subprocess
import time
from pathlib import Path

from moteur.bac import CPU_MAX, DELAI_PAR_SCENARIO, FICHIERS_MAX
from moteur.bac_dialogue import Dialogue

DOCKER = "docker"
# python:3.12-slim, empreinte de l'index multi-architecture (linux/amd64, linux/arm64/v8…) lue par
# `docker image ls --tree` après `docker pull python:3.12-slim` le 4/12/2026 (Python 3.12.16).
IMAGE = "python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"
OUVRIER = Path(__file__).resolve().parent / "ouvrier.py"
ETIQUETTE = "laboratoire-ouvert.bac"
DELAI_DOCKER = 20.0      # secondes : toute commande `docker` (inspect, kill, rm, ps)
DEMARRAGE_MAX = 30.0     # secondes : du lancement de `docker run` à l'annonce « prêt »
PRET = b"pret\n"
CITATION_MAX = 300       # caractères de la sortie d'erreur de docker cités dans une panne
ATTENTE_CITATION = 2.0   # secondes : laisser `docker run` finir d'écrire sa cause avant de la lire
# Limite de descripteurs donnée à `docker run`. runc l'applique AVANT d'initialiser le conteneur
# (montage de /proc, masquage de chemins, sysctl) : avec FICHIERS_MAX (16), il lui manque des
# descripteurs (refusé sur les machines de GitHub ; sur Colima, runc 1.3.5, il en faut au moins 16).
# 1024 est la limite souple par défaut des processus Linux (systemd), sous laquelle runc tourne
# d'ordinaire. La règle n'en profite jamais : l'amorce abaisse la limite à FICHIERS_MAX avant « prêt ».
FICHIERS_DOCKER = 1024
# Exigées par le plan (ligne `docker run` de la tâche 2), puis ajoutées après essai : pas de
# segment IPC partagé, aucun journal du conteneur, aucun fichier « core », temps processeur borné,
# nom de machine neutre, pas de `--init` (la règle est le processus 1 : sa mort tue tout le reste).
OPTIONS = (
    "--network", "none", "--read-only", "--cap-drop", "ALL",
    "--security-opt", "no-new-privileges", "--user", "65534:65534",
    "--pids-limit", "32", "--memory", "512m", "--memory-swap", "512m", "--cpus", "1",
    "--ulimit", f"nofile={FICHIERS_DOCKER}", "--tmpfs", "/tmp:size=1m,noexec",
    "--tmpfs", "/bac:size=1m,noexec,uid=65534,gid=65534,mode=0700", "-w", "/bac",
    "--ipc", "none", "--log-driver", "none", "--ulimit", "core=0",
    "--ulimit", f"cpu={CPU_MAX}", "--hostname", "bac", "--no-healthcheck",
    "--env", "PYTHONHASHSEED=0",
)
# Lancé par `python -I -S -B -c`, avant tout code de la règle : branche la sortie d'erreur du
# conteneur sur /dev/null (rien de la règle n'atteint celle du client `docker`, lue en cas de panne),
# abaisse RLIMIT_NOFILE, souple et dure, à FICHIERS_MAX (sans CAP_SYS_RESOURCE, `--cap-drop ALL`, la
# dure ne remonte plus), annonce « prêt », reçoit l'ouvrier et la règle (longueur en octets puis
# contenu), les écrit dans /bac et exécute l'ouvrier comme `python ouvrier.py regle.py`.
AMORCE = "\n".join((
    "import os, resource, runpy, sys",
    "vide = os.open('/dev/null', os.O_WRONLY)",
    "os.dup2(vide, 2)",
    "os.close(vide)",
    f"resource.setrlimit(resource.RLIMIT_NOFILE, ({FICHIERS_MAX}, {FICHIERS_MAX}))",
    f"os.write(1, {PRET!r})",
    "entree = sys.stdin.buffer",
    "for nom in ('ouvrier.py', 'regle.py'):",
    "    taille = int(entree.readline())",
    "    with open(nom, 'wb') as fichier:",
    "        fichier.write(entree.read(taille))",
    "sys.argv = ['ouvrier.py', 'regle.py']",
    "runpy.run_path('ouvrier.py', run_name='__main__')",
))
_images_verifiees: set = set()


def _docker(*arguments: str) -> subprocess.CompletedProcess:
    """Une commande `docker` bornée par DELAI_DOCKER ; muet ou introuvable : `RuntimeError`."""
    try:
        return subprocess.run([DOCKER, *arguments], stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=DELAI_DOCKER, check=False)
    except subprocess.TimeoutExpired:
        raise RuntimeError("docker ne répond pas : le bac refuse de lancer une règle") from None
    except OSError:
        raise RuntimeError("docker est introuvable : le bac refuse de lancer une règle sans "
                           "isolation") from None


def _verifier_image(image: str) -> None:
    """L'image doit être déjà là : le bac ne tire jamais d'image pendant un jugement."""
    if (DOCKER, image) in _images_verifiees:
        return
    if shutil.which(DOCKER) is None:
        raise RuntimeError("docker est introuvable : le bac refuse de lancer une règle sans isolation")
    if _docker("image", "inspect", "--format", "{{.Id}}", image).returncode != 0:
        raise RuntimeError("l'image du bac est absente (ou docker ne répond pas) : la tirer avant "
                           "tout jugement")
    _images_verifiees.add((DOCKER, image))


def _charge(regle: Path) -> bytes:
    """Ce que reçoit l'amorceur : pour chaque fichier, sa taille sur une ligne, puis ses octets."""
    fichiers = (OUVRIER.read_bytes(), regle.read_bytes())
    return b"".join(str(len(contenu)).encode() + b"\n" + contenu for contenu in fichiers)


class BacConteneur(Dialogue):
    """Gestionnaire de contexte : un conteneur neuf par scénario, même interface que `Bac`."""

    def __init__(self, regle: Path, interdits: tuple[Path, ...] = (), *, image: str = IMAGE,
                 echeance: float | None = None):
        self._regle = Path(regle).resolve()
        self._interdits = tuple(Path(c) for c in interdits)  # rien de l'hôte n'est monté
        self._image = image
        self._echeance = math.inf if echeance is None else float(echeance)
        self.nom = f"bac-{secrets.token_hex(12)}"
        self._processus = None
        self._tampon = b""
        self._fin_scenario = 0.0
        self._nettoye = True

    def __enter__(self) -> "BacConteneur":
        _verifier_image(self._image)
        charge = _charge(self._regle)
        try:
            self._lancer(charge)
        except BaseException:
            self._tuer()
            raise
        return self

    def _commande(self) -> list[str]:
        return [DOCKER, "run", "--rm", "-i", "--pull", "never", "--name", self.nom,
                "--label", f"{ETIQUETTE}=1", *OPTIONS, self._image,
                "python", "-I", "-S", "-B", "-c", AMORCE]

    def _lancer(self, charge: bytes) -> None:
        self._nettoye = False
        self._processus = subprocess.Popen(
            self._commande(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, start_new_session=True, bufsize=0)
        os.set_blocking(self._processus.stdin.fileno(), False)
        fin = time.monotonic() + DEMARRAGE_MAX
        self._envoyer_charge(charge, fin)
        self._attendre_pret(fin)
        self._fin_scenario = min(time.monotonic() + DELAI_PAR_SCENARIO, self._echeance)

    def _envoyer_charge(self, charge: bytes, fin: float) -> None:
        entree = self._processus.stdin
        with selectors.DefaultSelector() as selecteur:
            selecteur.register(entree, selectors.EVENT_WRITE)
            while charge:
                reste = fin - time.monotonic()
                if reste <= 0 or not selecteur.select(reste):
                    raise self._panne("le conteneur du bac n'a pas démarré à temps")
                try:
                    charge = charge[os.write(entree.fileno(), charge):]
                except BlockingIOError:
                    continue
                except OSError:
                    raise self._panne("le conteneur du bac n'a pas démarré (refusé par "
                                      "docker ?)") from None

    def _attendre_pret(self, fin: float) -> None:
        """Lit l'annonce de l'amorceur ; ce qui la suit reste dans le tampon (réponse forgée)."""
        sortie = self._processus.stdout
        with selectors.DefaultSelector() as selecteur:
            selecteur.register(sortie, selectors.EVENT_READ)
            while len(self._tampon) < len(PRET):
                reste = fin - time.monotonic()
                if reste <= 0 or not selecteur.select(reste):
                    raise self._panne("le conteneur du bac n'a pas démarré à temps")
                morceau = os.read(sortie.fileno(), 65536)
                if not morceau:
                    raise self._panne("le conteneur du bac n'a pas démarré (refusé par docker ?)")
                self._tampon += morceau
        if not self._tampon.startswith(PRET):
            raise self._panne("le conteneur du bac n'a pas démarré correctement")
        self._tampon = self._tampon[len(PRET):]

    def _panne(self, message: str) -> RuntimeError:
        """Panne du démarrage (code 2 du moteur), avec la cause dite par docker si elle existe."""
        cause = self._cause_docker()
        return RuntimeError(f"{message} ; docker : {cause}" if cause else message)

    def _cause_docker(self) -> str:
        """Début de la sortie d'erreur du client `docker`, sur une ligne, borné à CITATION_MAX.

        Lue seulement avant « prêt ». Rien de la règle ne peut y figurer, sur aucun chemin : l'amorce
        branche la sortie d'erreur du conteneur sur /dev/null avant d'annoncer « prêt », et ne reçoit
        la règle qu'après. N'y restent que docker, runc, et l'interpréteur avant ce branchement.
        """
        processus = self._processus
        try:
            processus.wait(timeout=ATTENTE_CITATION)
        except subprocess.TimeoutExpired:
            pass
        try:
            os.set_blocking(processus.stderr.fileno(), False)
            brut = os.read(processus.stderr.fileno(), 4 * CITATION_MAX)
        except OSError:  # rien à lire (BlockingIOError compris)
            return ""
        return " ".join(brut.decode("utf-8", "replace").split())[:CITATION_MAX]

    def __exit__(self, *exc) -> None:
        self._tuer()

    def _tuer(self) -> None:
        """Tue le conteneur par son nom, ramasse le client `docker`, vérifie que rien ne reste."""
        if self._nettoye:
            return
        self._nettoye = True
        processus = self._processus
        try:
            _docker("kill", "--signal", "KILL", self.nom)
            _docker("rm", "--force", self.nom)
        finally:
            if processus is not None:
                self._ramasser(processus)
        self._exiger_disparu()

    @staticmethod
    def _ramasser(processus: subprocess.Popen) -> None:
        if processus.poll() is None:
            processus.kill()
        processus.wait()
        for flux in (processus.stdin, processus.stdout, processus.stderr):
            flux.close()

    def _exiger_disparu(self) -> None:
        """`docker rm` peut rendre la main pendant une suppression en cours : on attend sa fin."""
        fin = time.monotonic() + DELAI_DOCKER
        while time.monotonic() < fin:
            sortie = _docker("ps", "-a", "-q", "--filter", f"name=^/{self.nom}$")
            if sortie.returncode == 0 and not sortie.stdout.strip():
                return
            time.sleep(0.05)
        raise RuntimeError("le conteneur du bac n'a pas pu être supprimé")
