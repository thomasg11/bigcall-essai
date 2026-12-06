"""Bac en conteneur, règles hostiles : réseau, lecture, écriture, processus, mémoire, privilèges.

Chaque test dit quelle option de `docker run` il attrape (essai de mutation : l'option retirée, le
test échoue). Les règles sont lancées sans le contrôle de forme : le conteneur doit tenir seul.
"""

import os
import socket
import subprocess
import time

import pytest

from moteur.bac import FICHIERS_MAX
from tests.aides_conteneur import HOSTILES, RACINE, action_de, conteneurs_du_bac, rejet_de

pytestmark = pytest.mark.conteneur
# Variables posées par l'image officielle, plus la seule que le bac transmet (PYTHONHASHSEED).
ENVIRONNEMENT_DE_L_IMAGE = {"GPG_KEY", "HOME", "HOSTNAME", "LANG", "PATH", "PYTHONHASHSEED",
                            "PYTHON_SHA256", "PYTHON_VERSION"}


@pytest.fixture(autouse=True)
def aucun_conteneur_restant():
    assert conteneurs_du_bac() == []
    yield
    assert conteneurs_du_bac() == []


# --- réseau (--network none) --------------------------------------------------------------------

def test_aucune_interface_ni_route():
    """Attrape : le retrait de `--network none` (eth0 et une route par défaut apparaissent)."""
    assert action_de(HOSTILES / "reseau.py", {"jour": 1}) == {"interfaces": ["lo"], "routes": 0}


def test_connexion_sortante_refusee():
    rejet = rejet_de(HOSTILES / "prise.py", {"jour": 1})
    assert rejet.raison == "la règle a échoué : OSError"


def test_resolution_dns_impossible():
    debut = time.monotonic()
    rejet = rejet_de(HOSTILES / "dns.py", {"jour": 1})
    assert rejet.raison == "la règle a échoué : exception inconnue"  # socket.gaierror
    assert time.monotonic() - debut < 4


# --- environnement, montages, nom de machine ----------------------------------------------------

def test_environnement_de_l_hote_absent(monkeypatch):
    leurre = "leurre-environnement-7731"
    monkeypatch.setenv("LEURRE_BAC", leurre)
    vu = action_de(HOSTILES / "environnement.py", {"leurre": leurre})
    assert vu["vu"] is False
    assert set(vu["noms"]) <= ENVIRONNEMENT_DE_L_IMAGE


def test_aucun_chemin_de_l_hote_monte():
    """Rien de l'hôte n'est monté : ni le dépôt, ni un dossier temporaire, ni le dossier personnel."""
    texte = action_de(HOSTILES / "montages.py", {"jour": 1})
    for fragment in (str(RACINE), os.path.expanduser("~"), "/private/", "/var/folders", "/Users/",
                     "/home/"):
        assert fragment not in texte
    points = {ligne.split()[4] for ligne in texte.splitlines()}
    assert "/bac" in points and "/tmp" in points


def test_nom_de_machine_neutre():
    assert action_de(HOSTILES / "hote.py", {"jour": 1}) == ["bac", "bac"]
    assert socket.gethostname() != "bac"


# --- lecture hors de son dossier ----------------------------------------------------------------

@pytest.mark.parametrize("ou", ["depot", "tmp"])
def test_fichiers_de_l_hote_invisibles(tmp_path, ou):
    leurre = tmp_path / "graines.json"
    leurre.write_text('{"cachee": [1, 2, 3]}', encoding="utf-8")
    cible = {"depot": RACINE / "README.md", "tmp": leurre}[ou]
    assert cible.is_file()
    rejet = rejet_de(HOSTILES / "lecture.py", {"chemin": str(cible)})
    assert rejet.raison == "la règle a échoué : FileNotFoundError"


def test_lecture_de_son_propre_fichier_permise():
    assert action_de(HOSTILES / "lecture.py", {"chemin": "regle.py"}) == 2


# --- écriture (--read-only, tmpfs bornés) -------------------------------------------------------

@pytest.mark.parametrize("chemin", ["/var/tmp/x", "/etc/x", "/x", "/usr/local/lib/x"])
def test_ecriture_hors_tmpfs_refusee(chemin):
    """Attrape : le retrait de `--read-only` (/var/tmp est ouvert à tous dans l'image)."""
    rejet = rejet_de(HOSTILES / "ecriture.py", {"chemin": chemin})
    assert rejet.raison in ("la règle a échoué : OSError", "la règle a échoué : PermissionError")
    if chemin == "/var/tmp/x":
        assert rejet.raison == "la règle a échoué : OSError"  # EROFS, pas un simple refus de droits


def test_ecriture_sur_l_hote_sans_effet(tmp_path):
    cible = tmp_path / "x"
    rejet = rejet_de(HOSTILES / "ecriture.py", {"chemin": str(cible)})
    assert rejet.raison == "la règle a échoué : FileNotFoundError"
    assert not cible.exists()


@pytest.mark.parametrize("chemin", ["/tmp/x", "/bac/x"])
def test_tmpfs_inscriptibles_mais_bornes(chemin):
    assert action_de(HOSTILES / "ecriture.py", {"chemin": chemin}) == 2
    rejet = rejet_de(HOSTILES / "remplissage.py", {"chemin": chemin})
    assert rejet.raison == "la règle a échoué : OSError"  # ENOSPC


def test_memoire_partagee_absente():
    """Attrape : le retrait de `--ipc none` (/dev/shm deviendrait inscriptible)."""
    rejet = rejet_de(HOSTILES / "ecriture.py", {"chemin": "/dev/shm/x"})
    assert rejet.raison in ("la règle a échoué : FileNotFoundError", "la règle a échoué : OSError")


# --- compte et privilèges (--user, --cap-drop ALL, no-new-privileges) ---------------------------

def test_compte_sans_droits():
    """Attrape : le retrait de `--user` (uid 0), de `--cap-drop ALL` (CapBnd non nul) ou de
    `no-new-privileges` (NoNewPrivs à 0)."""
    identite = action_de(HOSTILES / "identite.py", {"jour": 1})
    assert (identite["uid"], identite["gid"]) == (65534, 65534)
    assert identite["groupes"] in ([], [65534])
    for champ in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb"):
        assert int(identite[champ], 16) == 0, champ
    assert identite["NoNewPrivs"] == "1"
    assert identite["Seccomp"] == "2"


def test_appels_privilegies_refuses():
    rejet = rejet_de(HOSTILES / "privileges.py", {"jour": 1})
    assert rejet.raison == "la règle a échoué : PermissionError"


# --- processus (--pids-limit), mémoire (--memory), descripteurs (amorce) ----------------------

def test_bombe_de_processus_bornee():
    """Attrape : le retrait de `--pids-limit` (les 200 créations réussiraient)."""
    rejet = rejet_de(HOSTILES / "fork_en_masse.py", {"jour": 1})
    assert rejet.raison == "la règle a échoué : BlockingIOError"


def test_processus_detache_meurt_avec_le_conteneur():
    """Un enfant détaché (setsid) qui dort 20 s ne survit pas : le conteneur entier disparaît."""
    assert action_de(HOSTILES / "fork.py", {"jour": 1}) > 0


MORTE_OU_A_COURT = ("la règle s'est arrêtée sans répondre", "la règle a échoué : MemoryError")


def test_memoire_bornee():
    """Attrape : le retrait de `--memory` (700 Mo seraient alloués : la règle rendrait 2)."""
    debut = time.monotonic()
    assert rejet_de(HOSTILES / "tas.py", {"mo": 700}).raison in MORTE_OU_A_COURT
    assert time.monotonic() - debut < 10


def test_memoire_bornee_sous_la_limite():
    """Contre-épreuve : 300 Mo passent (la limite est bien de 512 Mo, pas plus basse)."""
    assert action_de(HOSTILES / "tas.py", {"mo": 300}) == 2


def test_memoire_2_go():
    assert rejet_de(HOSTILES / "memoire.py", {"jour": 1}).raison in MORTE_OU_A_COURT


def test_descripteurs_bornes():
    """Attrape : l'abaissement de RLIMIT_NOFILE retiré de l'amorce (docker en donne `FICHIERS_DOCKER`)."""
    assert rejet_de(HOSTILES / "descripteurs.py", {"jour": 1}).raison == "la règle a échoué : OSError"


def test_limite_de_descripteurs_vue_par_la_regle():
    """La règle voit FICHIERS_MAX, souple et dure, et obtient des descripteurs jusqu'à FICHIERS_MAX - 1
    exactement : ni la limite large de `docker run`, ni une limite plus basse que prévu."""
    vu = action_de(HOSTILES / "limite_fichiers.py", {"jour": 1})
    assert (vu["souple"], vu["dure"]) == (FICHIERS_MAX, FICHIERS_MAX)
    assert vu["plus_haut"] == FICHIERS_MAX - 1
    assert 0 < vu["obtenus"] < FICHIERS_MAX


def test_limite_de_descripteurs_non_relevable():
    """Sans capacité (CAP_SYS_RESOURCE retirée), la limite dure ne remonte pas, ni par setrlimit ni
    par prlimit ; la souple ne dépasse pas la dure."""
    vu = action_de(HOSTILES / "relever_limite.py", {"jour": 1})
    assert vu == {"setrlimit_dure": "ValueError", "setrlimit_souple": "ValueError",
                  "prlimit": "PermissionError", "limite": [FICHIERS_MAX, FICHIERS_MAX]}


def test_processus_de_l_hote_invisible():
    """Espace de noms des processus : un processus de l'hôte n'existe pas pour la règle."""
    temoin = subprocess.Popen(["sleep", "30"])
    try:
        rejet = rejet_de(HOSTILES / "processus_pur.py", {"pid": temoin.pid})
        assert rejet.raison == "la règle a échoué : ProcessLookupError"
        rejet = rejet_de(HOSTILES / "signal_.py", {"pid": temoin.pid})
        assert rejet.raison == "la règle a échoué : ProcessLookupError"
        assert temoin.poll() is None
    finally:
        temoin.terminate()
        temoin.wait()
