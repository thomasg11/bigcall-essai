"""Casse du dossier différente de celle du compte (I1) : `soumissions/README.md` dit que la casse du dossier
ne compte pas. L'essai est établi par la tâche d'écriture à partir du commit de l'événement ; il est inscrit
sous le compte canonique (celui du verdict, comparé au dossier sans tenir compte de la casse), jamais sous
le nom d'un autre, sur le chemin nominal, la promotion et l'écart."""

from __future__ import annotations

import copy
import json

import pytest

from controle import api
from controle.api import HorsCircuit, entree_du_fichier, hachage_git
from moteur.registre import Registre
from tests.test_bout_en_bout import REGLES
from tests.test_controle_cli import ecriture, inscrire, reponses
from tests.test_verdict_fichier import reels  # noqa: F401


def _reponses_en_casse_mixte(tmp_path, compte: str, dossier: str, **options) -> dict:
    """Pull request ouverte par `compte`, fichier rangé sous `soumissions/jouet/<dossier>/`."""
    chemin = f"soumissions/jouet/{dossier}/regle.py"
    r = reponses(tmp_path / "api", compte=compte, fichiers=[{"filename": chemin, "status": "added"}], **options)
    return {**r, "compte": dossier}   # le dossier du commit jugé porte la casse de l'auteur de la copie


def _entrees(tmp_path) -> list[dict]:
    return Registre(tmp_path / "donnees" / "resultats" / "jouet" / "registre.jsonl").entrees()


def test_ecart_en_casse_mixte_inscrit_sous_le_compte_canonique(tmp_path, reels):
    r = _reponses_en_casse_mixte(tmp_path, "carol", "CaRoL", source=(REGLES / "toujours_1.py").read_bytes(),
                                 tete="c" * 40)
    code, valeurs = ecriture(tmp_path, reels["public_objectif"], r)
    assert code == 0 and valeurs["RATTACHE"] == "oui" and valeurs["CIRCUIT"] == "non"
    assert valeurs["PLAN"] == "oui" and inscrire(tmp_path) == 0
    assert [(e["auteur"], e["statut"]) for e in _entrees(tmp_path)] == [("carol", "rejetée")]


def test_promotion_ecartee_en_casse_mixte(tmp_path, reels):
    r = _reponses_en_casse_mixte(tmp_path, "ada", "ADA", tete="c" * 40)
    code, valeurs = ecriture(tmp_path, reels["promue"], r)
    assert code == 0 and valeurs["PLAN"] == "oui" and inscrire(tmp_path) == 0
    assert [(e["auteur"], e["statut"]) for e in _entrees(tmp_path)] == [("ada", "écartée")]
    plan = json.loads((tmp_path / "plan.json").read_text(encoding="utf-8"))
    assert "ADA" not in json.dumps(plan)


def test_chemin_nominal_et_promotion_en_casse_mixte(tmp_path, reels):
    code, valeurs = ecriture(tmp_path, reels["promue"], _reponses_en_casse_mixte(tmp_path, "ada", "Ada"))
    assert code == 0 and valeurs["CIRCUIT"] == "oui" and valeurs["ACTION"] == "fusionner"
    assert inscrire(tmp_path) == 0
    assert [(e["auteur"], e["statut"]) for e in _entrees(tmp_path)] == [("ada", "promue")]


def test_refus_doublon_en_casse_mixte_ne_bloque_pas(tmp_path, reels):
    r = _reponses_en_casse_mixte(tmp_path, "bob", "BOB", source=(REGLES / "toujours_3.py").read_bytes()
                                 + b"\n# commentaire\n", tete="c" * 40)
    code, valeurs = ecriture(tmp_path, reels["doublon"], r)
    assert code == 0 and valeurs["PLAN"] == "oui" and inscrire(tmp_path) == 0


def test_verdict_d_un_autre_compte_jamais_inscrit_meme_en_casse_mixte(tmp_path, reels):
    """Le dossier `CaRoL` appartient à carol : un verdict au nom d'ada ne s'y rattache pas."""
    autre = copy.deepcopy(reels["public_objectif"])
    autre["auteur"] = "ada"
    r = _reponses_en_casse_mixte(tmp_path, "carol", "CaRoL", source=(REGLES / "toujours_1.py").read_bytes(),
                                 tete="c" * 40)
    code, valeurs = ecriture(tmp_path, autre, r)
    assert valeurs["RATTACHE"] == "non" and not (tmp_path / "plan.json").exists()


def test_deux_dossiers_du_meme_compte_en_casses_differentes_hors_circuit_au_jugement():
    """`alice/` déjà fusionné, `Alice/` dans la copie : la tâche d'écriture trouverait le dossier ambigu et
    arrêterait le circuit ; le jugement le refuse avant (hors circuit, sans verdict)."""
    sha = "b" * 40
    blob = hachage_git(b"x")
    entree = {"mode": "100644", "type": "blob", "sha": blob, "size": 1}
    arbre = {"sha": sha, "truncated": False, "tree": [
        {**entree, "path": "soumissions/jouet/Alice/regle.py"},
        {**entree, "path": "soumissions/jouet/alice/ancienne.py"},
        {**entree, "path": "soumissions/jouet/alicea/autre.py"}]}
    with pytest.raises(HorsCircuit) as refus:
        entree_du_fichier(arbre, sha, "soumissions/jouet/Alice/regle.py", 100)
    assert refus.value.raison == api.R_CASSE
    seul = {**arbre, "tree": [arbre["tree"][0], arbre["tree"][2]]}
    assert entree_du_fichier(seul, sha, "soumissions/jouet/Alice/regle.py", 100) == blob
