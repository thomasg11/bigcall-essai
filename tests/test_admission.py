"""Règle d'admission : objectif réduit sur le pire épisode, aucun garde-fou qui cède nulle part."""

import copy
from pathlib import Path

import pytest

from moteur.admission import Cede, comparer
from moteur.defi import charger
from tests.aides import ARCHIVE, RACINE, rejouer_direct, somme

JOUET = Path(__file__).resolve().parent / "defis" / "jouet"
EAU005 = "tests/regles/eau005_reserve16_urgence6.py"


@pytest.fixture(scope="module")
def charte_archive() -> dict:
    return charger(ARCHIVE).charte


@pytest.fixture(scope="module")
def bilan_temoin() -> dict:
    return rejouer_direct(ARCHIVE / "temoin.py")


@pytest.fixture(scope="module")
def bilan_eau005() -> dict:
    return rejouer_direct(RACINE / EAU005)


@pytest.fixture(scope="module")
def charte() -> dict:
    return charger(JOUET).charte


def _jouet(perte: int, casse: int, cout: int = 0) -> dict:
    return {"perte": {"Z": perte}, "cout": {"Z": cout}, "casse": {"Z": casse}}


@pytest.fixture
def b() -> dict:
    return {"s1": _jouet(9, 0), "s2": _jouet(7, 1)}


# --- Non-régression : le cas qui a motivé le projet -------------------------------------------

def test_non_regression_eau005(charte_archive, bilan_temoin, bilan_eau005):
    d = comparer(charte_archive, bilan_temoin, bilan_eau005)
    assert not d.admis and d.motif == "garde-fou"
    assert (d.objectif_reference, d.objectif_candidat) == (27, 26)
    assert Cede("foyers", "A", "ea005-gele-6", 81, 83) in d.cedes   # masqué par le total 138 = 138
    assert any(c.garde_fou == "foyers" and c.zone == "B" for c in d.cedes)   # 172 → 174 au total


def test_l_ancien_controle_sur_les_totaux_laissait_passer_A(bilan_temoin, bilan_eau005):
    assert somme(bilan_temoin, "foyers_manque")["A"] == somme(bilan_eau005, "foyers_manque")["A"] == 138


def test_non_regression_liste_exacte_des_cedes(charte_archive, bilan_temoin, bilan_eau005):
    d = comparer(charte_archive, bilan_temoin, bilan_eau005)
    assert d.cedes == (Cede("foyers", "A", "ea005-gele-6", 81, 83),
                       Cede("foyers", "B", "ea005-gele-7", 49, 51))


# --- Objectif ---------------------------------------------------------------------------------

def test_egalite_sur_l_objectif_non_promue(charte, b):
    d = comparer(charte, b, b)
    assert not d.admis and d.motif == "objectif non réduit"
    assert d.cedes == ()


def test_egalite_admise_en_non_strict(charte, b):
    d = comparer(charte, b, b, strict=False)
    assert d.admis and d.motif == "admis"


def test_non_strict_garde_fou_qui_cede_refuse(charte, b):
    """Chemin de la suite publique : l'égalité y est admise, pas une hausse d'un garde-fou."""
    candidat = {"s1": _jouet(9, 0), "s2": _jouet(7, 2)}
    d = comparer(charte, b, candidat, strict=False)
    assert not d.admis and d.motif == "garde-fou"
    assert d.cedes == (Cede("casse", "Z", "s2", 1, 2),)


@pytest.mark.parametrize("strict", [True, False])
def test_objectif_strictement_pire_refuse(charte, b, strict):
    candidat = {"s1": _jouet(10, 0), "s2": _jouet(7, 1)}
    d = comparer(charte, b, candidat, strict=strict)
    assert not d.admis and d.motif == "objectif non réduit"
    assert (d.objectif_reference, d.objectif_candidat) == (9, 10)
    assert d.cedes == ()


def test_gain_sans_hausse_admis(charte, b):
    candidat = {"s1": _jouet(8, 0, cout=99), "s2": _jouet(8, 0)}
    d = comparer(charte, b, candidat)
    assert d.admis and d.motif == "admis"
    assert (d.objectif_reference, d.objectif_candidat) == (9, 8)
    assert d.cedes == ()


def test_objectif_est_le_pire_episode_pas_la_somme(charte, b):
    candidat = {"s1": _jouet(5, 0), "s2": _jouet(9, 0)}   # somme 14 < 16, mais pire épisode 9 = 9
    d = comparer(charte, b, candidat)
    assert not d.admis and d.motif == "objectif non réduit"


def test_hausse_de_un_cede(charte, b):
    candidat = {"s1": _jouet(1, 1), "s2": _jouet(1, 1)}
    d = comparer(charte, b, candidat)
    assert not d.admis and d.motif == "garde-fou"
    assert d.cedes == (Cede("casse", "Z", "s1", 0, 1),)


def test_objectif_non_reduit_et_garde_fou_cede_le_garde_fou_prime(charte, b):
    candidat = {"s1": _jouet(9, 2), "s2": _jouet(7, 1)}
    d = comparer(charte, b, candidat)
    assert not d.admis and d.motif == "garde-fou"
    assert d.cedes == (Cede("casse", "Z", "s1", 0, 2),)


# --- Portée « total » -------------------------------------------------------------------------

CHARTE_TOTAL = {
    "objectif": {"mesure": "o", "zone": "*", "sens": "moins", "agregat": "pire_episode"},
    "garde_fous": [{"nom": "g", "mesure": "m", "portee": "total"}],
}


def _deux_zones(o: int, x: int, y: int) -> dict:
    return {"o": {"*": o}, "m": {"X": x, "Y": y}}


def test_garde_fou_total_compare_par_scenario():
    ref = {"s1": _deux_zones(5, 10, 10), "s2": _deux_zones(5, 10, 10)}
    meme_scenario = {"s1": _deux_zones(4, 11, 9), "s2": _deux_zones(4, 10, 10)}
    d = comparer(CHARTE_TOTAL, ref, meme_scenario)
    assert d.admis and d.cedes == ()
    deux_scenarios = {"s1": _deux_zones(4, 11, 10), "s2": _deux_zones(4, 9, 10)}
    d = comparer(CHARTE_TOTAL, ref, deux_scenarios)
    assert not d.admis and d.motif == "garde-fou"
    assert d.cedes == (Cede("g", "*", "s1", 20, 21),)


def test_cedes_tries_garde_fou_zone_scenario():
    charte = {**CHARTE_TOTAL, "garde_fous": [{"nom": "z", "mesure": "m", "portee": "zone"},
                                             {"nom": "g", "mesure": "m", "portee": "total"}]}
    ref = {"s2": _deux_zones(5, 0, 0), "s1": _deux_zones(5, 0, 0)}
    cand = {"s2": _deux_zones(4, 1, 1), "s1": _deux_zones(4, 1, 0)}
    d = comparer(charte, ref, cand)
    assert [(c.garde_fou, c.zone, c.scenario) for c in d.cedes] == [
        ("g", "*", "s1"), ("g", "*", "s2"),
        ("z", "X", "s1"), ("z", "X", "s2"), ("z", "Y", "s2")]


# --- Objectif « toutes zones confondues » sur une mesure par zone ------------------------------

def test_objectif_toutes_zones_sur_mesure_par_zone_somme_les_zones():
    # La mesure « m » n'a pas de valeur « * » : l'objectif en zone « * » est la somme des zones du
    # scénario, puis le pire épisode sur les scénarios. s1 : 10 + 10 = 20 ; s2 : 3 + 12 = 15.
    charte = {"objectif": {"mesure": "m", "zone": "*", "sens": "moins", "agregat": "pire_episode"},
              "garde_fous": []}
    ref = {"s1": _deux_zones(0, 10, 10), "s2": _deux_zones(0, 3, 12)}
    cand = {"s1": _deux_zones(0, 12, 7), "s2": _deux_zones(0, 3, 12)}
    d = comparer(charte, ref, cand)
    assert (d.objectif_reference, d.objectif_candidat) == (20, 19)
    assert d.admis


def test_valeur_sans_zone_prime_sur_la_somme():
    charte = {"objectif": {"mesure": "o", "zone": "*", "sens": "moins", "agregat": "pire_episode"},
              "garde_fous": []}
    d = comparer(charte, {"s1": {"o": {"*": 5}}}, {"s1": {"o": {"*": 4}}})
    assert (d.objectif_reference, d.objectif_candidat) == (5, 4)


# --- Contrôles d'entrée -----------------------------------------------------------------------

def test_scenarios_differents_refuses(charte, b):
    with pytest.raises(ValueError, match="scénarios"):
        comparer(charte, b, {"s1": _jouet(1, 0), "s3": _jouet(1, 0)})


def test_mesure_manquante_refusee(charte, b):
    incomplet = {"s1": {"perte": {"Z": 1}}, "s2": _jouet(1, 0)}
    with pytest.raises(ValueError, match="casse"):
        comparer(charte, b, incomplet)


def test_zone_objectif_manquante_refusee(charte, b):
    sans_zone = {"s1": {**_jouet(1, 0), "perte": {"W": 1}}, "s2": _jouet(1, 0)}
    with pytest.raises(ValueError, match="Z"):
        comparer(charte, b, sans_zone)


def test_zone_garde_fou_manquante_refusee():
    ref = {"s1": _deux_zones(5, 1, 1)}
    cand = {"s1": {"o": {"*": 4}, "m": {"X": 1}}}
    charte = {**CHARTE_TOTAL, "garde_fous": [{"nom": "z", "mesure": "m", "portee": "zone"}]}
    with pytest.raises(ValueError, match="Y"):
        comparer(charte, ref, cand)


def test_ne_mute_ni_la_charte_ni_les_bilans(charte, b):
    candidat = {"s1": _jouet(8, 1), "s2": _jouet(8, 0)}
    copies = copy.deepcopy((charte, b, candidat))
    comparer(charte, b, candidat)
    assert (charte, b, candidat) == copies
