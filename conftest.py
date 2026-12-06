"""Présent à la racine pour que pytest trouve le paquet `moteur`.

Déclare aussi la marque `conteneur` : les tests du bac en conteneur (`moteur/bac_conteneur.py`) sont
sautés, avec une raison lisible, quand `docker info` ne répond pas.
"""

import functools
import shutil
import subprocess

import pytest

DELAI_DOCKER_INFO = 20  # secondes


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "conteneur: éprouve le bac en conteneur ; exige Docker (sauté si `docker info` échoue)")


@functools.cache
def _docker_absent() -> str:
    """Raison du saut si Docker ne répond pas, chaîne vide sinon."""
    if shutil.which("docker") is None:
        return "docker est introuvable : tests du bac en conteneur sautés"
    try:
        subprocess.run(["docker", "info"], capture_output=True, check=True,
                       timeout=DELAI_DOCKER_INFO)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
        return "`docker info` échoue (serveur Docker arrêté ?) : tests du bac en conteneur sautés"
    return ""


def pytest_collection_modifyitems(config, items):
    marques = [item for item in items if item.get_closest_marker("conteneur")]
    if not marques or not _docker_absent():
        return
    saut = pytest.mark.skip(reason=_docker_absent())
    for item in marques:
        item.add_marker(saut)
