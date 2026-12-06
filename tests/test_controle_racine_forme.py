"""Une règle refusée à la forme prend le chemin rapide (I2) : ni image, ni graines, ni durée fixe. Sans cela,
un compte tiendrait la file unique du jugement 25 minutes par pull request, hors quota."""

from __future__ import annotations

import json

import pytest

from controle.__main__ import main
from moteur.__main__ import main as moteur
from tests.test_controle_cli import env, racine_de, reponses, relire

MAL_FORMEES = [b"def decider(etat:\n    return 0\n",          # erreur de syntaxe
               b"import os\n\ndef decider(etat):\n    return 0\n",  # import interdit
               b"x = 1\n"]                                           # pas de decider


def _racine(tmp_path, source: bytes) -> dict:
    r, sorties = reponses(tmp_path / "api", source=source), tmp_path / "env"
    assert relire(tmp_path, r, sorties)["CIRCUIT"] == "oui"
    assert main(["racine", "--donnees", str(tmp_path / "donnees"), "--racine", str(racine_de(tmp_path)),
                 "--soumission", str(tmp_path / "soumission.json"), "--regle", str(tmp_path / "regle.py"),
                 "--sorties", str(sorties)]) == 0
    return env(sorties)


@pytest.mark.parametrize("source", MAL_FORMEES)
def test_regle_mal_formee_ne_lit_pas_les_graines(tmp_path, source):
    assert _racine(tmp_path, source)["GRAINES"] == "non"
    # Le chemin rapide rend « forme » tout de suite, sans graines, et le verdict passe `--refus oui`.
    racine, verdict = racine_de(tmp_path), tmp_path / "rapide" / "verdict.json"
    verdict.parent.mkdir()
    assert moteur(["verifier", "jouet", str(tmp_path / "regle.py"), "--auteur", "ada", "--etage", "complet",
                   "--racine", str(racine), "--sortie", str(verdict), "--silence"]) == 1
    assert json.loads(verdict.read_text())["statut"] == "forme"
    assert main(["verdict-juge", "--verdict", str(verdict), "--refus", "oui"]) == 0


def test_regle_bien_formee_garde_le_chemin_des_graines(tmp_path):
    assert _racine(tmp_path, b"def decider(etat):\n    return 0\n")["GRAINES"] == "oui"
