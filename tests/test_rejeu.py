"""Rejeu : une règle, une suite de scénarios, par le bac à sable → un bilan."""

import os
import time
from types import SimpleNamespace

import pytest

from moteur import rejeu as module_rejeu
from moteur.bac import Bac
from moteur.defi import charger
from moteur.rejeu import ErreurDeRejeu, RejetDeRejeu, rejouer, somme
from tests.aides import ARCHIVE, RACINE, rejouer_direct, suite_gelee

JOUET = RACINE / "tests" / "defis" / "jouet"
EAU005 = RACINE / "tests" / "regles" / "eau005_reserve16_urgence6.py"


def ecrire_regle(dossier, nom: str, corps: str):
    chemin = dossier / nom
    chemin.write_text(corps, encoding="utf-8")
    return chemin


def assert_mort(pid: int) -> None:
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


def test_rejeu_du_jouet():
    defi = charger(JOUET)
    bilan = rejouer(defi, defi.temoin, defi.scenarios.publics(), ())
    attendu = {"perte": {"Z": 9}, "cout": {"Z": 6}, "casse": {"Z": 0}}
    assert bilan == {"calme-1": attendu, "calme-2": attendu}


def test_rejeu_compte_la_casse_d_un_piege():
    defi = charger(JOUET)
    suite = defi.scenarios.generer([[None, 2, 2]])
    assert rejouer(defi, defi.temoin, suite, ())["graine-1"]["casse"] == {"Z": 2}


@pytest.mark.parametrize("regle", ["temoin", "eau005"])
def test_rejeu_archive_par_le_bac_egale_rejeu_direct(regle):
    defi = charger(ARCHIVE)
    chemin = defi.temoin if regle == "temoin" else EAU005
    debut = time.monotonic()
    bilan = rejouer(defi, chemin, suite_gelee(), ())
    print(f"\nrejeu par le bac, {regle} : {time.monotonic() - debut:.2f} s")
    assert bilan == rejouer_direct(chemin)


def test_action_hors_limites(tmp_path):
    defi = charger(JOUET)
    regle = ecrire_regle(tmp_path, "neuf.py", "def decider(etat):\n    return 9\n")
    with pytest.raises(RejetDeRejeu) as info:
        rejouer(defi, regle, defi.scenarios.publics(), ())
    rejet = info.value
    assert "hors limites" in rejet.raison
    assert (rejet.scenario_index, rejet.jour) == (0, 1)


def test_deux_rejeux_identiques():
    defi = charger(ARCHIVE)
    suite = suite_gelee()[:2]
    assert rejouer(defi, EAU005, suite, ()) == rejouer(defi, EAU005, suite, ())


def test_exception_au_jour_2_sans_enfant_survivant(tmp_path, monkeypatch):
    pids = []

    class BacEspion(Bac):
        def __enter__(self):
            bac = super().__enter__()
            pids.append(bac.pid)
            return bac

    monkeypatch.setattr(module_rejeu, "Bac", BacEspion)
    defi = charger(JOUET)
    regle = ecrire_regle(tmp_path, "jour2.py",
                         "def decider(etat):\n"
                         "    if etat['jour'] == 2:\n"
                         "        raise KeyError('secret')\n"
                         "    return 1\n")
    suite = defi.scenarios.publics()
    with pytest.raises(RejetDeRejeu) as info:
        rejouer(defi, regle, suite, ())
    assert (info.value.scenario_index, info.value.jour) == (0, 2)
    assert "secret" not in str(info.value) and "KeyError" in info.value.raison
    assert len(pids) == 1
    for pid in pids:
        assert_mort(pid)


def test_scenario_index_du_second_scenario(tmp_path):
    jouet = charger(JOUET)
    # Simulateur du jouet qui montre à la règle si le scénario porte un piège au premier jour.
    sim = SimpleNamespace(**{n: getattr(jouet.sim, n) for n in ("initial", "termine", "avancer", "mesures")},
                          observer=lambda e: {**jouet.sim.observer(e), "alerte": e["pieges"][0] is not None})
    regle = ecrire_regle(tmp_path, "alerte.py",
                         "def decider(etat):\n"
                         "    return 9 if etat['alerte'] and etat['jour'] == 2 else 1\n")
    suite = jouet.scenarios.generer([None, [0, None, None]])
    with pytest.raises(RejetDeRejeu) as info:
        rejouer(SimpleNamespace(sim=sim), regle, suite, ())
    assert (info.value.scenario_index, info.value.jour) == (1, 2)


def test_rejet_ne_montre_ni_nom_ni_donnees(tmp_path):
    defi = charger(JOUET)
    regle = ecrire_regle(tmp_path, "sentinelle.py", "def decider(etat):\n    return 987654\n")
    suite = [{"nom": "scenario-tres-secret", "pieges": [3, None, 1]}]
    with pytest.raises(RejetDeRejeu) as info:
        rejouer(defi, regle, suite, ())
    texte = f"{info.value} {info.value!r} {info.value.raison}"
    assert "scenario-tres-secret" not in texte and "pieges" not in texte and "987654" not in texte


def test_simulateur_sans_fin_borne(monkeypatch):
    sim = SimpleNamespace(
        initial=lambda scenario: 0, termine=lambda etat: False,
        observer=lambda etat: {"jour": etat + 1}, avancer=lambda etat, action: etat + 1,
        mesures=lambda etat: {})
    defi = SimpleNamespace(sim=sim)
    temoin = JOUET / "temoin.py"
    debut = time.monotonic()
    with pytest.raises(ErreurDeRejeu) as info:
        rejouer(defi, temoin, [{"nom": "sans-fin"}], ())
    assert not isinstance(info.value, RejetDeRejeu)
    assert module_rejeu.JOURS_MAX == 10_000
    print(f"\nsimulateur sans fin, {module_rejeu.JOURS_MAX} jours : {time.monotonic() - debut:.2f} s")


def test_somme():
    bilan = {"s1": {"m": {"A": 1, "B": 2}}, "s2": {"m": {"A": 3, "B": 4}}}
    assert somme(bilan, "m") == {"A": 4, "B": 6}


def test_noms_en_double_refuses_avant_tout_rejeu(monkeypatch):
    lances = []

    class BacEspion(Bac):
        def __enter__(self):
            lances.append(self)
            return super().__enter__()

    monkeypatch.setattr(module_rejeu, "Bac", BacEspion)
    defi = charger(JOUET)
    suite = [{"nom": "calme-1", "pieges": [None] * 3}, {"nom": "unique", "pieges": [None] * 3},
             {"nom": "calme-1", "pieges": [2, 2, 2]}]
    with pytest.raises(ErreurDeRejeu, match="indices 0 et 2") as info:
        rejouer(defi, defi.temoin, suite, ())
    assert not isinstance(info.value, RejetDeRejeu)
    assert "calme-1" not in f"{info.value} {info.value!r}"
    assert lances == []


SENTINELLE = "donnee-cachee-5521"


def sim_fautif(fautive: str, erreur: type = RuntimeError) -> SimpleNamespace:
    """Simulateur jouet de 3 jours dont la fonction `fautive` lève `erreur` portant la sentinelle."""
    def fonction(nom, normale):
        def appel(*args):
            if nom == fautive:
                raise erreur(f"panne sur {args[0]!r}")
            return normale(*args)
        return appel

    normales = {
        "initial": lambda scenario: {"secret": scenario["secret"], "jour": 0},
        "termine": lambda etat: etat["jour"] >= 3,
        "observer": lambda etat: {"jour": etat["jour"] + 1},
        "avancer": lambda etat, action: {**etat, "jour": etat["jour"] + 1},
        "mesures": lambda etat: {"m": {"*": etat["jour"]}},
    }
    return SimpleNamespace(**{nom: fonction(nom, f) for nom, f in normales.items()})


@pytest.mark.parametrize("fautive", ["initial", "termine", "observer", "avancer", "mesures"])
def test_erreur_du_simulateur_sans_donnee_cachee(fautive):
    defi = SimpleNamespace(sim=sim_fautif(fautive))
    suite = [{"nom": SENTINELLE, "secret": SENTINELLE}]
    with pytest.raises(ErreurDeRejeu) as info:
        rejouer(defi, JOUET / "temoin.py", suite, ())
    erreur = info.value
    assert not isinstance(erreur, RejetDeRejeu)
    assert "RuntimeError" in str(erreur) and "indice 0" in str(erreur)
    assert SENTINELLE not in f"{erreur} {erreur!r}"
    assert erreur.__cause__ is None and erreur.__suppress_context__ and erreur.__context__ is None


def test_type_error_de_avancer_est_une_erreur_du_moteur():
    defi = SimpleNamespace(sim=sim_fautif("avancer", TypeError))
    with pytest.raises(ErreurDeRejeu) as info:
        rejouer(defi, JOUET / "temoin.py", [{"nom": SENTINELLE, "secret": SENTINELLE}], ())
    assert not isinstance(info.value, RejetDeRejeu)
    assert "TypeError" in str(info.value) and SENTINELLE not in repr(info.value)


def test_value_error_de_avancer_reste_un_rejet():
    defi = SimpleNamespace(sim=sim_fautif("avancer", ValueError))
    with pytest.raises(RejetDeRejeu) as info:
        rejouer(defi, JOUET / "temoin.py", [{"nom": SENTINELLE, "secret": SENTINELLE}], ())
    assert info.value.raison == "action hors limites" and SENTINELLE not in repr(info.value)
