"""Réserve muette : l'étage de réserve ne publie que « confirmée » ou non, sans rien de plus.

Ni garde-fou, ni zone, ni scénario, ni chiffre ; « objectif non amélioré », « garde-fou cédé » et les
raisons d'un rejet à l'exécution y donnent exactement le même bloc. L'étage caché garde son détail.
"""

import json

import pytest

from moteur import verdict
from moteur.admission import Cede, Decision
from moteur.rejeu import ErreurDeRejeu, RejetDeRejeu
from tests.test_bout_en_bout import (JOUET, REGLES, SANS_PIEGE, _entiers, lancer, preparer,
                                     verdict_de)
from tests.test_page import construire, donnees
from tests.test_verifier_pannes import FRAGILE

CONFIRMEE = {"admis": True, "motif": "confirmée"}
NON_CONFIRMEE = {"admis": False, "motif": "non confirmée"}


class _Defi:
    nom = "essai"
    charte = {"version": "1"}


def _admise() -> Decision:
    return Decision(admis=True, objectif_reference=4, objectif_candidat=3, cedes=(), motif="admis")


@pytest.mark.parametrize("decision", [
    Decision(admis=False, objectif_reference=4, objectif_candidat=4, cedes=(), motif="objectif non réduit"),
    Decision(admis=False, objectif_reference=4, objectif_candidat=3,
             cedes=(Cede("casse", "Z", "graine-1", 0, 2),), motif="garde-fou"),
    RejetDeRejeu(0, 2, "délai dépassé"),
    RejetDeRejeu(1, 1, "ZeroDivisionError: division by zero"),
    ErreurDeRejeu("le simulateur est tombé"),
])
def test_tout_refus_de_la_reserve_donne_le_meme_bloc(decision):
    corps = verdict.public(_Defi(), _admise(), _admise(), {}, {}, decision_reserve=decision)
    assert corps["reserve"] == NON_CONFIRMEE


def test_reserve_admise_confirmee_et_cache_inchange():
    cachee = Decision(admis=False, objectif_reference=4, objectif_candidat=3,
                      cedes=(Cede("casse", "Z", "graine-1", 0, 2),), motif="garde-fou")
    assert verdict.public(_Defi(), _admise(), _admise(), {}, {}, decision_reserve=_admise())["reserve"] == CONFIRMEE
    assert verdict.public(_Defi(), _admise(), cachee, {}, {})["cache"] == {
        "admis": False, "motif": "garde-fou", "cedes": [{"garde_fou": "casse", "zone": "Z"}]}


def _noms_de_la_charte(charte: dict) -> set[str]:
    return {gf["nom"] for gf in charte["garde_fous"]} | {gf["mesure"] for gf in charte["garde_fous"]}


def _aucun_nom(bloc, noms: set[str], zones: tuple[str, ...]) -> None:
    texte = json.dumps(bloc, ensure_ascii=False)
    for nom in (*noms, *(f'"{z}"' for z in zones)):
        assert nom not in texte, (nom, texte)
    assert list(_entiers(bloc)) == []


def test_reserve_qui_cede_ne_nomme_ni_garde_fou_ni_zone(tmp_path):
    racine = preparer(tmp_path, cachee=(SANS_PIEGE,), reserve=([4, None, None],))
    sortie = lancer(racine, REGLES / "toujours_4.py")
    assert sortie.returncode == 1, sortie.stderr
    resultat = verdict_de(sortie)
    assert resultat["statut"] == "rejetée" and resultat["cache"]["admis"] is True
    assert resultat["reserve"] == NON_CONFIRMEE
    charte = json.loads((JOUET / "charte.json").read_text(encoding="utf-8"))
    ecrit = json.loads((racine / "resultats" / "jouet" / f"{resultat['empreinte']}.json").read_text("utf-8"))
    _aucun_nom(ecrit["reserve"], _noms_de_la_charte(charte), ("Z",))
    assert construire(racine).returncode == 0
    for defi in donnees(racine)["defis"]:
        for v in defi["verdicts"]:
            _aucun_nom(v["reserve"], _noms_de_la_charte(charte), ("Z",))


def test_rejet_a_l_execution_dans_la_reserve_meme_bloc(tmp_path):
    racine = preparer(tmp_path, cachee=(SANS_PIEGE,), reserve=(["fragile", None, None],), modele=FRAGILE)
    sortie = lancer(racine, REGLES / "toujours_5.py", "ada", "jouet-fragile")
    assert sortie.returncode == 1, sortie.stderr
    resultat = verdict_de(sortie)
    assert resultat["cache"]["admis"] is True
    assert resultat["reserve"] == NON_CONFIRMEE


def test_promue_reserve_confirmee(tmp_path):
    racine = preparer(tmp_path)
    sortie = lancer(racine, REGLES / "toujours_3.py")
    assert sortie.returncode == 0, sortie.stderr
    assert verdict_de(sortie)["reserve"] == CONFIRMEE
