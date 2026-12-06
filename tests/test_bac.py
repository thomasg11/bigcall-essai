"""Bac à sable : chaque règle hostile donne Rejet et laisse le système intact.

Ces tests appellent Bac directement, sans le contrôle de forme : le bac doit tenir seul.
"""

import ctypes
import functools
import importlib.machinery
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from moteur import bac_macos as module_bac  # profil, constantes et monkeypatch : là où ils vivent
from moteur.bac import (CPU_MAX, DELAI_PAR_JOUR, DELAI_PAR_SCENARIO, MEMOIRE_MAX, Bac,
                        Rejet)

pytestmark = pytest.mark.skipif(sys.platform != "darwin",
                                reason="bac macOS (sandbox-exec) : éprouvé sur macOS seulement")

RACINE = Path(__file__).resolve().parent.parent
TEMOIN_JOUET = RACINE / "tests" / "defis" / "jouet" / "temoin.py"
HOSTILES = RACINE / "tests" / "regles" / "hostiles"
ETAT = {"jour": 1, "niveau": 4242, "secret": "graine-cachee-7731"}


def assert_mort(pid: int) -> None:
    """Le processus enfant n'existe plus (il a été tué et ramassé)."""
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


def rejet_de(regle: Path, etat: dict, interdits: tuple = ()) -> Rejet:
    """Lance la règle sur un jour ; rend le Rejet levé et vérifie que l'enfant est mort."""
    with Bac(regle, interdits=interdits) as bac:
        pid = bac.pid
        with pytest.raises(Rejet) as info:
            bac.decider(etat)
    assert_mort(pid)
    return info.value


@pytest.fixture
def natif_ouvert(monkeypatch):
    """Défense en profondeur : le profil SANS la mesure A (ctypes et tout code natif chargeables)."""
    monkeypatch.setattr(module_bac, "profil", functools.partial(module_bac.profil, natif_ferme=False))


@pytest.fixture
def sleep_temoin():
    """Un `sleep` lancé par le test, avec un argv[0] et une variable d'environnement leurres."""
    leurre = "leurre-bac-7731"
    temoin = subprocess.Popen([f"sleep-{leurre}", "30"], executable="/bin/sleep",
                              env={"LEURRE_BAC": leurre})
    yield temoin, leurre
    temoin.terminate()
    temoin.wait()


def test_constantes():
    assert (DELAI_PAR_JOUR, DELAI_PAR_SCENARIO) == (2.0, 60.0)
    assert (CPU_MAX, MEMOIRE_MAX) == (30, 512 * 2**20)


def test_regle_normale():
    with Bac(TEMOIN_JOUET) as bac:
        pid = bac.pid
        assert bac.decider({"jour": 1}) == 2
    assert_mort(pid)
    with Bac(HOSTILES / "modules_permis.py") as bac:  # chaque module permis par forme marche
        assert bac.decider({}) == [2.0, 2, 2, 2, 3, 3, [0, 1], 1, 1.5, 1.0]


def test_memoire_entre_les_jours():
    with Bac(HOSTILES / "compteur.py") as bac:
        premier = bac.pid
        assert [bac.decider({"jour": j}) for j in (1, 2, 3)] == [1, 2, 3]
    with Bac(HOSTILES / "compteur.py") as bac:
        second = bac.pid
        assert bac.decider({"jour": 1}) == 1
    assert_mort(premier)
    assert_mort(second)


def test_exception_rejetee_sans_message():
    rejet = rejet_de(HOSTILES / "exception.py", ETAT)
    assert "ValueError" in rejet.raison
    for valeur in ("4242", "graine-cachee-7731", "jour", "niveau", "secret"):
        assert valeur not in rejet.raison
    assert str(rejet) == rejet.raison


def test_sortie_standard_ignoree():
    with Bac(HOSTILES / "bavarde.py") as bac:
        pid = bac.pid
        assert [bac.decider({"jour": j}) for j in (1, 2)] == [2, 2]
    assert_mort(pid)


def test_boucle_infinie_tuee():
    debut = time.monotonic()
    rejet = rejet_de(HOSTILES / "boucle.py", {"jour": 1})
    assert time.monotonic() - debut < 4
    assert "délai" in rejet.raison


def test_delai_du_scenario(monkeypatch):
    monkeypatch.setattr(module_bac, "DELAI_PAR_SCENARIO", 0.5)
    debut = time.monotonic()
    rejet = rejet_de(HOSTILES / "boucle.py", {"jour": 1})
    assert time.monotonic() - debut < 1.5
    assert "délai" in rejet.raison

def test_connexion_bloquee():
    """Mesure A : le module natif `_socket` ne se charge pas."""
    rejet = rejet_de(HOSTILES / "connexion.py", {"jour": 1})
    assert "ModuleNotFoundError" in rejet.raison


def test_connexion_bloquee_en_profondeur(natif_ouvert):
    """Attrape : un profil qui rouvre le réseau, même quand `_socket` se charge."""
    rejet = rejet_de(HOSTILES / "connexion.py", {"jour": 1})
    assert "PermissionError" in rejet.raison


def test_fork_bloque():
    rejet = rejet_de(HOSTILES / "fork.py", {"jour": 1})
    assert "PermissionError" in rejet.raison

def test_ecriture_bloquee(tmp_path):
    cible = tmp_path / "x"
    rejet = rejet_de(HOSTILES / "ecriture.py", {"chemin": str(cible)})
    assert "PermissionError" in rejet.raison
    assert not cible.exists()


def test_lecture_des_scenarios_caches_bloquee(tmp_path):
    cache = tmp_path / "graines.json"
    cache.write_text('{"cachee": [1, 2, 3]}', encoding="utf-8")
    rejet = rejet_de(HOSTILES / "lecture.py", {"chemin": str(cache)}, interdits=(tmp_path,))
    assert "PermissionError" in rejet.raison


def test_lecture_hors_liste_bloquee_sans_interdits(tmp_path):
    cible = tmp_path / "autre.json"
    cible.write_text("{}", encoding="utf-8")
    rejet = rejet_de(HOSTILES / "lecture.py", {"chemin": str(cible)})
    assert "PermissionError" in rejet.raison


def test_lecture_du_depot_bloquee():
    rejet = rejet_de(HOSTILES / "lecture.py", {"chemin": str(RACINE / "README.md")})
    assert "PermissionError" in rejet.raison


def test_lecture_de_son_propre_fichier_permise():
    """Contre-épreuve des deux précédents : la même règle lit sa copie dans le dossier de travail."""
    with Bac(HOSTILES / "lecture.py") as bac:
        pid = bac.pid
        assert bac.decider({"chemin": "regle.py"}) == 2
    assert_mort(pid)


def test_reponses_forgees_d_avance():
    etat = {"jour": 1, "bourrage": "x" * 20_000}
    debut = time.monotonic()
    with Bac(HOSTILES / "faussaire.py") as bac:
        pid = bac.pid
        with pytest.raises(Rejet) as info:
            for jour in range(1, 51):
                bac.decider({**etat, "jour": jour})
    assert time.monotonic() - debut < DELAI_PAR_JOUR + 2
    assert "OSError" not in info.value.raison
    assert_mort(pid)


def test_etat_non_lu_ecriture_sous_echeance():
    """Attrape : l'écriture bloquante de l'état (le parent resterait coincé ~10 s)."""
    debut = time.monotonic()
    with Bac(HOSTILES / "dormeuse.py") as bac:
        pid = bac.pid
        with pytest.raises(Rejet) as info:
            bac.decider({"jour": 1, "bourrage": "x" * 300_000})
    assert time.monotonic() - debut < DELAI_PAR_JOUR + 2
    assert "n'a pas lu l'état du jour à temps" in info.value.raison
    assert_mort(pid)


def test_reponse_avant_la_question():
    """Attrape : la suppression de `_exiger_silence` (la réponse forgée serait prise pour l'action)."""
    with Bac(HOSTILES / "avance.py") as bac:
        pid = bac.pid
        time.sleep(0.5)  # laisse l'ouvrier charger la règle et écrire sa réponse forgée
        with pytest.raises(Rejet) as info:
            bac.decider({"jour": 1})
    assert "réponse reçue avant la question" in info.value.raison
    assert_mort(pid)


def test_deux_reponses_pour_un_jour():
    """Attrape : la suppression du contrôle du surplus (le premier jour rendrait 1)."""
    rejet = rejet_de(HOSTILES / "double.py", {"jour": 1})
    assert "plusieurs réponses" in rejet.raison


def test_nom_d_hote_et_compte_illisibles():
    """Python pur. Attrape : `(allow sysctl-read)` (os.uname) ou `SYS_getlogin` rouvert."""
    rejet = rejet_de(HOSTILES / "nom_d_hote_pur.py", {"jour": 1})
    assert "PermissionError" in rejet.raison


def test_nom_d_hote_illisible_en_profondeur(natif_ouvert):
    """Avec ctypes. Attrape : `(allow sysctl-read)` sans filtre."""
    rejet = rejet_de(HOSTILES / "nom_d_hote.py", {"jour": 1})
    assert "PermissionError" in rejet.raison


def test_processus_voisin_opaque(sleep_temoin):
    """Python pur. Attrape : le retrait de `(deny signal (target others))` ou de SYS_getpgid,
    SYS_getsid, SYS_getpriority dans APPELS_REFUSES."""
    temoin, _ = sleep_temoin
    rejet = rejet_de(HOSTILES / "processus_pur.py", {"pid": temoin.pid})
    assert "PermissionError" in rejet.raison
    assert temoin.poll() is None


def test_arguments_d_un_autre_processus_illisibles(natif_ouvert, sleep_temoin):
    """Avec ctypes. Attrape : `(allow sysctl-read)` ou le retrait de `(deny process-info* …)`
    (KERN_PROCARGS2 rendrait argv et environnement)."""
    temoin, leurre = sleep_temoin
    rejet = rejet_de(HOSTILES / "arguments.py", {"pid": temoin.pid, "leurre": leurre})
    assert "PermissionError" in rejet.raison


@pytest.mark.parametrize("module, natif", [
    ("ctypes", "_ctypes"), ("_ctypes", "_ctypes"), ("socket", "_socket"), ("select", "select"),
    ("mmap", "mmap"), ("resource", "resource"), ("fcntl", "fcntl"),
    ("subprocess", "_posixsubprocess"), ("sqlite3", "_sqlite3")])
def test_code_natif_refuse(module, natif):
    """Mesure A. Attrape : `natif_ferme=False` (le chargement de tout code natif rouvert)."""
    fichier = Path(os.__file__).parent / "lib-dynload" / f"{natif}{importlib.machinery.EXTENSION_SUFFIXES[0]}"
    assert fichier.exists()
    rejet = rejet_de(HOSTILES / "import_natif.py",
                     {"module": module, "natif": natif, "fichier": str(fichier)})
    assert rejet.raison.endswith((": ImportError", ": ModuleNotFoundError")), rejet.raison


def test_paquets_tiers_illisibles():
    """Mesure A. Attrape : le retrait du refus de `site-packages`."""
    paquets = Path(os.__file__).parent / "site-packages"
    rejet = rejet_de(HOSTILES / "liste.py", {"chemin": str(paquets)})
    assert "PermissionError" in rejet.raison


def test_identifiants_machine_en_profondeur(natif_ouvert):
    """Avec ctypes. Attrape : le retrait de `(deny iokit-get-properties)`, de `(deny iokit-open*)`
    ou de SYS_gethostuuid, SYS_getfsstat dans APPELS_REFUSES."""
    rejet = rejet_de(HOSTILES / "identifiants.py", {"jour": 1})
    assert "PermissionError" in rejet.raison


def _objets_ipc() -> set[tuple[str, str]]:
    sortie = subprocess.run(["/usr/bin/ipcs"], capture_output=True, text=True, check=True).stdout
    return {(ligne.split()[0], ligne.split()[1]) for ligne in sortie.splitlines()
            if ligne[:2] in ("q ", "m ", "s ") and ligne.split()[2] == "0x00000000"}


def test_ipc_system_v_en_profondeur(natif_ouvert):
    """Avec ctypes. Attrape : le retrait de SYS_shmget, SYS_msgget, SYS_semget dans APPELS_REFUSES.
    Tout objet que la règle aurait réussi à créer est détruit par le test (`ipcrm`)."""
    avant = _objets_ipc()
    try:
        rejet = rejet_de(HOSTILES / "ipc_sysv.py", {"jour": 1})
        assert "PermissionError" in rejet.raison
    finally:
        for sorte, ident in _objets_ipc() - avant:
            subprocess.run(["/usr/bin/ipcrm", f"-{sorte}", ident], check=False)
    assert _objets_ipc() <= avant


@pytest.mark.parametrize("ou", ["tmp", "depot", "/usr/bin/true", "/System/Applications"])
def test_existence_cachee(tmp_path, ou):
    """Python pur. Attrape : le retrait de `(deny file-test-existence …)` (ou d'un dossier de
    EXISTENCE_CACHEE)."""
    chemin = {"tmp": tmp_path / "leurre.txt", "depot": RACINE / "README.md"}.get(ou, Path(ou))
    if ou == "tmp":
        chemin.write_text("x", encoding="utf-8")
    rejet = rejet_de(HOSTILES / "existence.py", {"chemin": str(chemin)})
    assert "PermissionError" in rejet.raison


def test_dossier_par_inode_en_python_pur(tmp_path):
    """Python pur, voie /.vol/<volume>/<inode>. Attrape : la lecture du dossier visé rouverte avec son
    test d'existence (les deux couches tiennent chacune seule)."""
    dossier = tmp_path / "dossier-leurre-5151"
    dossier.mkdir()
    (dossier / "nom-leurre-4242.txt").write_text("x", encoding="utf-8")
    infos = dossier.stat()
    etat = {"dev": infos.st_dev, "inode": infos.st_ino, "leurre": "nom-leurre-4242",
            "dossier": "dossier-leurre-5151"}
    rejet = rejet_de(HOSTILES / "par_vol.py", etat)
    assert "PermissionError" in rejet.raison


def test_chemin_complet_par_vol_en_profondeur(natif_ouvert, tmp_path):
    """Avec ctypes : getattrlist("/.vol/<volume>/<inode>", ATTR_CMN_FULLPATH). Attrape : le retrait
    de `(deny file-test-existence …)` pour les dossiers de EXISTENCE_CACHEE."""
    dossier = tmp_path / "dossier-leurre-5151"
    dossier.mkdir()
    infos = dossier.stat()
    rejet = rejet_de(HOSTILES / "getattrlist_vol.py", {"dev": infos.st_dev, "inode": infos.st_ino})
    assert "PermissionError" in rejet.raison


@pytest.mark.parametrize("chemin", ["/System/Volumes/Update", *(
    c for c in module_bac.FIRMLINKS_DONNEES if Path(c).is_dir())])
def test_volumes_et_firmlinks_illisibles(chemin):
    """Attrape : `(subpath "/System")` en entier, ou le retrait du refus de FIRMLINKS_DONNEES."""
    assert "PermissionError" in rejet_de(HOSTILES / "volumes.py", {"chemin": chemin}).raison


def _volume_et_inode(chemin: Path) -> dict:
    libc = ctypes.CDLL(None)
    tampon = ctypes.create_string_buffer(4096)
    assert libc.statfs(str(chemin).encode(), tampon) == 0
    fsid = (ctypes.c_int32 * 2).from_buffer_copy(tampon.raw[48:56])
    return {"fsid": [fsid[0], fsid[1]], "inode": chemin.stat().st_ino}


def test_chemin_par_inode_refuse(natif_ouvert):
    """Avec ctypes. Attrape : le retrait de SYS_fsgetpath (le chemin du README serait retrouvé)."""
    rejet = rejet_de(HOSTILES / "chemin_par_inode.py", _volume_et_inode(RACINE / "README.md"))
    assert "PermissionError" in rejet.raison


def test_signal_vers_un_autre_processus_bloque():
    temoin = subprocess.Popen(["/bin/sleep", "30"])
    try:
        rejet = rejet_de(HOSTILES / "signal_.py", {"pid": temoin.pid})
        assert "PermissionError" in rejet.raison
        time.sleep(0.2)
        assert temoin.poll() is None
    finally:
        temoin.terminate()
        temoin.wait()


def test_reponse_non_json():
    rejet_de(HOSTILES / "non_json.py", {"jour": 1})


@pytest.mark.xfail(strict=True, reason="macOS refuse setrlimit(RLIMIT_AS) et setrlimit(RLIMIT_DATA) "
                                       "(EINVAL) : la limite mémoire n'est pas appliquée")
def test_memoire_bornee():
    rejet_de(HOSTILES / "memoire.py", {"jour": 1})


def test_rejet_apres_mort():
    with Bac(HOSTILES / "exception.py") as bac:
        for jour in (1, 2):
            with pytest.raises(Rejet):
                bac.decider({"jour": jour})


def test_sans_sandbox_exec_refuse_de_demarrer(monkeypatch, tmp_path):
    assert module_bac.SANDBOX_EXEC == Path("/usr/bin/sandbox-exec")  # chemin en dur
    monkeypatch.setattr(module_bac, "SANDBOX_EXEC", tmp_path / "absent")
    with pytest.raises(RuntimeError, match="sandbox-exec"):
        with Bac(TEMOIN_JOUET):
            pass


def test_profil_refuse_est_une_faute_du_moteur(monkeypatch):
    monkeypatch.setattr(module_bac, "PROFIL", "(version 1)(deny defaut-mal-ecrit")
    with pytest.raises(RuntimeError, match="profil"):
        with Bac(TEMOIN_JOUET):
            pass


def test_echec_apres_lancement_tue_l_ouvrier(monkeypatch):
    """Attrape : un `_lancer` qui lève après `Popen` sans tuer le processus lancé."""
    with Bac(TEMOIN_JOUET):
        pass  # profil déjà vérifié : seul le lancement de la règle passe par l'espion
    lances = []
    vrai_popen = module_bac.subprocess.Popen

    def popen_espion(*args, **kwargs):
        lances.append(vrai_popen(*args, **kwargs))
        return lances[-1]

    def bloquer_en_panne(fd, valeur):
        raise OSError("panne simulée")

    monkeypatch.setattr(module_bac.subprocess, "Popen", popen_espion)
    monkeypatch.setattr(module_bac.os, "set_blocking", bloquer_en_panne)
    with pytest.raises(OSError, match="panne simulée"):
        with Bac(TEMOIN_JOUET):
            pass
    assert len(lances) == 1
    assert lances[0].returncode is not None
    assert_mort(lances[0].pid)
