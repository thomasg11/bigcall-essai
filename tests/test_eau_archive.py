import json

import pytest

from moteur.defi import charger
from tests.aides import ARCHIVE, RACINE, rejouer_direct, somme, suite_gelee

VERIFICATION = RACINE / "tests" / "donnees" / "verification-eau005.json"
REGLES = {
    "temoin": "defis/eau-archive/temoin.py",
    "regle": "tests/regles/eau005_reserve16_urgence6.py",
}


def test_temoin_identique_au_prototype():
    b = rejouer_direct("defis/eau-archive/temoin.py")
    assert max(s["jours_critiques"]["*"] for s in b.values()) == 27
    assert somme(b, "foyers_manque") == {"A": 138, "B": 172}
    assert somme(b, "fluvial_manque") == {"A": 239, "B": 254}
    assert somme(b, "agricole_manque")["*"] == 18571 and somme(b, "transfert")["*"] == 1764


def test_regle_eau005_identique_au_prototype():
    b = rejouer_direct("tests/regles/eau005_reserve16_urgence6.py")
    assert max(s["jours_critiques"]["*"] for s in b.values()) == 26
    assert somme(b, "foyers_manque") == {"A": 138, "B": 174}
    assert b["ea005-gele-6"]["foyers_manque"] == {"A": 83, "B": 79}
    assert b["ea005-gele-7"]["foyers_manque"]["A"] == 55
    assert somme(b, "transfert")["*"] == 1698


@pytest.mark.parametrize("cle", sorted(REGLES))
def test_chaque_scenario_egale_verification_json(cle):
    attendu = json.loads(VERIFICATION.read_text(encoding="utf-8"))["detail"][cle]
    bilan = rejouer_direct(REGLES[cle])
    assert sorted(bilan) == sorted(attendu)
    for nom, proto in attendu.items():
        obtenu = bilan[nom]
        assert obtenu["jours_critiques"] == {"*": proto["critiques"]}, nom
        assert obtenu["foyers_manque"] == dict(zip("AB", proto["foyers"])), nom
        assert obtenu["fluvial_manque"] == dict(zip("AB", proto["fluvial"])), nom
        assert obtenu["agricole_manque"] == {"*": proto["agricole"]}, nom
        assert obtenu["transfert"] == {"*": proto["A_vers_B"] + proto["B_vers_A"]}, nom


def test_la_charte_dit_l_ordre_du_simulateur():
    assert charger(ARCHIVE).charte["priorites"] == list(charger(ARCHIVE).sim.ORDRE_DE_SERVICE)


def test_charte_fermee():
    charte = charger(ARCHIVE).charte
    assert charte["ouvert"] is False and charte["signee_par"] is None


def test_transfert_hors_limites_rejete():
    sim = charger(ARCHIVE).sim
    scenario = suite_gelee()[0]
    with pytest.raises(ValueError, match="hors limites"):
        sim.avancer(sim.initial(scenario), 11)


@pytest.mark.parametrize("action", [True, 2.0, "3", None])
def test_action_non_entiere_rejetee(action):
    sim = charger(ARCHIVE).sim
    with pytest.raises(ValueError, match="hors limites"):
        sim.avancer(sim.initial(suite_gelee()[0]), action)


def test_avancer_rend_un_nouvel_etat_sans_toucher_l_ancien():
    sim = charger(ARCHIVE).sim
    depart = sim.initial(suite_gelee()[0])
    avant = sim.observer(depart)
    suivant = sim.avancer(depart, avant["transfert_propose"])
    assert sim.observer(depart) == avant
    assert sim.observer(suivant)["jour"] == 2


def test_observer_montre_le_jour_apres_apport():
    sim = charger(ARCHIVE).sim
    vue = sim.observer(sim.initial(suite_gelee()[0]))
    # Départ (480, 300) + apport du premier jour (42, 28) ; la grille propose 0 (B au-dessus de 30 %).
    assert vue == {"jour": 1, "stocks": [522, 328], "transfert_propose": 0, "budget_restant": 360}


def test_generer_retrouve_la_validation_gelee():
    defi = charger(ARCHIVE)
    donnees = json.loads((RACINE / "tests" / "donnees" / "validation-eau005-gelee.json").read_text("utf-8"))
    assert defi.scenarios.generer(donnees["specs"], "ea005-gele") == donnees["scenarios"]


def test_publics_reprend_l_entrainement_eau004():
    noms = [s["nom"] for s in charger(ARCHIVE).scenarios.publics()]
    assert noms == ["train-1", "train-2", "train-3", "ea004-train-1", "ea004-train-2", "ea004-train-3"]
