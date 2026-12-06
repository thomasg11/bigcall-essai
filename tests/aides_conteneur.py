"""Aides des tests du bac en conteneur : conteneurs restants, lancement d'une règle sur un jour."""

import subprocess
from pathlib import Path

import pytest

from moteur import bac_conteneur
from moteur.bac import Rejet
from moteur.bac_conteneur import BacConteneur

RACINE = Path(__file__).resolve().parent.parent
HOSTILES = RACINE / "tests" / "regles" / "hostiles"
TEMOIN_JOUET = RACINE / "tests" / "defis" / "jouet" / "temoin.py"


def conteneurs_du_bac() -> list[str]:
    """Noms de tous les conteneurs du bac (même arrêtés), retrouvés par leur étiquette."""
    sortie = subprocess.run(
        ["docker", "ps", "-a", "--filter", f"label={bac_conteneur.ETIQUETTE}",
         "--format", "{{.Names}}"], capture_output=True, text=True, check=True, timeout=30)
    return sortie.stdout.split()


def existe(nom: str) -> bool:
    sortie = subprocess.run(["docker", "ps", "-a", "-q", "--filter", f"name=^/{nom}$"],
                            capture_output=True, text=True, check=True, timeout=30)
    return bool(sortie.stdout.strip())


def action_de(regle: Path, etat: dict):
    """Lance la règle sur un jour ; rend son action ; vérifie que le conteneur a disparu."""
    with BacConteneur(regle) as bac:
        nom = bac.nom
        action = bac.decider(etat)
    assert not existe(nom)
    return action


def rejet_de(regle: Path, etat: dict) -> Rejet:
    """Lance la règle sur un jour ; rend le Rejet levé ; vérifie que le conteneur a disparu."""
    with BacConteneur(regle) as bac:
        nom = bac.nom
        with pytest.raises(Rejet) as info:
            bac.decider(etat)
    assert not existe(nom)
    return info.value
