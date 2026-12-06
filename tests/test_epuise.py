"""Défi épuisé : la référence est au plancher de l'objectif sur la suite cachée ou sur la réserve.

Le moteur le constate avant de juger le candidat : code 2, message constant sur stderr (convention des
refus du moteur), aucun essai compté, aucune ligne au registre, aucun verdict, empreinte non brûlée. Le
message ne dit ni laquelle des deux suites, ni aucun chiffre. Un marqueur `resultats/<defi>/epuise.json`
le fait savoir à la page, qui ne rejoue rien.
"""

import json
import re
from pathlib import Path

import pytest

from moteur import epuisement, verifier
from tests.test_bout_en_bout import (RACINE_DEPOT, REGLES, SANS_PIEGE, ecrire_graines, empreinte_de,
                                     lancer, lignes_du_registre, preparer, verdict_de)
from tests.test_page import construire, donnees

PLANCHER = RACINE_DEPOT / "tests" / "defis" / "jouet-plancher"
DEFI = "jouet-plancher"
AU_PLANCHER = ["plancher", "plancher", "plancher"]
MESSAGE = ("Erreur du moteur : défi épuisé : la référence a atteint le plancher de l'objectif ; plus aucune "
           "règle ne peut être promue. La suite est une décision humaine, par une nouvelle version de la "
           "charte. Rien n'a été inscrit ; l'essai n'est pas compté.\n")


def _preparer(tmp_path: Path, cachee=(SANS_PIEGE,), reserve=(SANS_PIEGE,)) -> Path:
    return preparer(tmp_path, cachee=cachee, reserve=reserve, modele=PLANCHER)


def _marqueur(racine: Path) -> Path:
    return racine / "resultats" / DEFI / "epuise.json"


def _aucun_verdict(racine: Path) -> bool:
    return [f.name for f in (racine / "resultats" / DEFI).glob("*.json") if f.name != "epuise.json"] == []


@pytest.mark.parametrize("suites", [
    {"cachee": (AU_PLANCHER,), "reserve": (SANS_PIEGE,)},
    {"cachee": (SANS_PIEGE,), "reserve": (AU_PLANCHER, AU_PLANCHER)},
])
def test_defi_epuise_code_2_rien_d_inscrit(tmp_path, suites):
    racine = _preparer(tmp_path, **suites)
    sortie = lancer(racine, REGLES / "toujours_3.py", "ada", DEFI)
    assert sortie.returncode == verifier.CODE_ERREUR
    assert sortie.stdout == "" and sortie.stderr == MESSAGE  # même message, quelle que soit la suite
    assert "Traceback" not in sortie.stderr and not re.search(r"\d", sortie.stderr)
    assert lignes_du_registre(racine, DEFI) == []
    assert _aucun_verdict(racine)


def test_epuise_ne_compte_aucun_essai_et_ne_brule_pas_l_empreinte(tmp_path):
    racine = _preparer(tmp_path, cachee=(AU_PLANCHER,))
    for _ in range(verifier.ESSAIS_PAR_JOUR + 1):
        assert lancer(racine, REGLES / "toujours_3.py", "ada", DEFI).returncode == verifier.CODE_ERREUR
    assert lignes_du_registre(racine, DEFI) == []
    # Nouvelles suites (une nouvelle version, en vrai) : la même règle est jugée, et promue.
    ecrire_graines(racine, {"cachee": [SANS_PIEGE], "reserve": [SANS_PIEGE]}, DEFI)
    sortie = lancer(racine, REGLES / "toujours_3.py", "ada", DEFI)
    assert sortie.returncode == 0, sortie.stderr
    assert verdict_de(sortie)["statut"] == "promue"
    assert not _marqueur(racine).exists()  # le constat est retiré dès qu'il n'est plus vrai


def test_epuise_constate_avant_de_juger_le_candidat(tmp_path):
    # Une règle qui serait rejetée dès l'étage public reçoit le même refus : rien ne dépend d'elle.
    racine = _preparer(tmp_path, cachee=(AU_PLANCHER,))
    sortie = lancer(racine, REGLES / "toujours_1.py", "ada", DEFI)
    assert sortie.returncode == verifier.CODE_ERREUR and sortie.stderr == MESSAGE
    assert lignes_du_registre(racine, DEFI) == []


def test_non_epuise_rien_ne_change(tmp_path):
    racine = _preparer(tmp_path)
    sortie = lancer(racine, REGLES / "toujours_3.py", "ada", DEFI)
    assert sortie.returncode == 0, sortie.stderr
    assert not _marqueur(racine).exists()


def test_promotion_au_plancher_pose_le_marqueur(tmp_path):
    # « toujours 5 » n'a aucune perte : promue, elle met la référence au plancher ; la page le sait aussitôt,
    # et la soumission suivante est refusée sans être jugée.
    racine = _preparer(tmp_path)
    assert lancer(racine, REGLES / "toujours_5.py", "ada", DEFI).returncode == 0
    assert _marqueur(racine).exists()
    sortie = lancer(racine, REGLES / "toujours_4.py", "bob", DEFI)
    assert sortie.returncode == verifier.CODE_ERREUR and sortie.stderr == MESSAGE
    assert [e["statut"] for e in lignes_du_registre(racine, DEFI)] == ["promue"]


def test_marqueur_impossible_a_poser_apres_une_promotion_inscrite(tmp_path, monkeypatch, capsys):
    # La promotion est écrite et inscrite : un échec d'écriture du marqueur ne doit pas la faire passer pour
    # une panne « rien n'a été inscrit ». Le constat suivant le reposera avant le premier jugement.
    racine = _preparer(tmp_path)

    def disque_plein(*args):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(epuisement, "marquer", disque_plein)
    code = verifier.lancer(racine, DEFI, REGLES / "toujours_5.py", "ada", "complet")
    sortie = capsys.readouterr()
    assert code == 0, sortie.err
    assert json.loads(sortie.out)["statut"] == "promue" and sortie.err == ""
    assert [e["statut"] for e in lignes_du_registre(racine, DEFI)] == ["promue"]
    assert not _marqueur(racine).exists()


def test_marqueur_ne_dit_rien_de_plus(tmp_path):
    racine = _preparer(tmp_path, reserve=(AU_PLANCHER,))
    lancer(racine, REGLES / "toujours_3.py", "ada", DEFI)
    contenu = json.loads(_marqueur(racine).read_text(encoding="utf-8"))
    assert set(contenu) == {"reference", "version_charte"}
    assert contenu["reference"] == "témoin" and contenu["version_charte"] == "1"
    texte = json.dumps(contenu, ensure_ascii=False)
    assert "cach" not in texte and "réserve" not in texte and "graine" not in texte


def test_page_affiche_le_defi_epuise(tmp_path):
    racine = _preparer(tmp_path, cachee=(AU_PLANCHER,))
    lancer(racine, REGLES / "toujours_3.py", "ada", DEFI)
    assert construire(racine).returncode == 0
    (defi,) = donnees(racine)["defis"]
    assert defi["epuise"] is True


def test_page_ignore_un_marqueur_perime(tmp_path):
    # Le marqueur vaut pour une référence et une version de charte : une autre référence l'annule.
    racine = _preparer(tmp_path)
    assert lancer(racine, REGLES / "toujours_3.py", "ada", DEFI).returncode == 0
    _marqueur(racine).write_text(json.dumps({"reference": "témoin", "version_charte": "1"}), encoding="utf-8")
    assert construire(racine).returncode == 0
    assert donnees(racine)["defis"][0]["epuise"] is False
    _marqueur(racine).write_text(json.dumps({"reference": empreinte_de(REGLES / "toujours_3.py"),
                                             "version_charte": "0"}), encoding="utf-8")
    assert construire(racine).returncode == 0
    assert donnees(racine)["defis"][0]["epuise"] is False


def test_page_sans_marqueur_non_epuise(tmp_path):
    racine = _preparer(tmp_path)
    assert construire(racine).returncode == 0
    assert donnees(racine)["defis"][0]["epuise"] is False


def test_marqueur_illisible_page_en_erreur(tmp_path):
    racine = _preparer(tmp_path)
    _marqueur(racine).parent.mkdir(parents=True)
    _marqueur(racine).write_text("{tronqué", encoding="utf-8")
    sortie = construire(racine)
    assert sortie.returncode == 2 and "épuisé" in sortie.stderr and "Traceback" not in sortie.stderr


# --- plancher d'un objectif « toutes zones » sur une mesure par zone -------------------------------

CHARTE_PAR_ZONE = {"objectif": {"mesure": "manque", "zone": "*", "sens": "moins", "agregat": "pire_episode"}}


def _scenario(a: int, b: int) -> dict:
    return {"manque": {"A": a, "B": b}}


def test_plancher_d_une_mesure_par_zone_est_la_somme_des_zones_a_zero():
    assert epuisement.au_plancher(CHARTE_PAR_ZONE, [{"s1": _scenario(0, 0), "s2": _scenario(0, 0)}])
    assert not epuisement.au_plancher(CHARTE_PAR_ZONE, [{"s1": _scenario(0, 0), "s2": _scenario(0, 1)}])
    assert epuisement.au_plancher(CHARTE_PAR_ZONE, [{"s1": _scenario(3, 0)}, {"s1": _scenario(0, 0)}])
