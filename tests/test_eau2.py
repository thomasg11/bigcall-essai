"""Défi EAU 2 : bassin d'archive et bassin tampon ; continuité avec l'archive et preuve qu'il est gagnable."""

import importlib.util
import itertools
import json
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from moteur.defi import charger
from moteur.forme import controler
from tests.aides import ARCHIVE, RACINE, rejouer_direct, somme, suite_gelee

EAU2 = RACINE / "defis" / "eau-2"
GRAINES_PRIVEES = RACINE / "prive" / "eau-2" / "graines.json"
REGLES = RACINE / "tests" / "regles"
TEMOIN = EAU2 / "temoin.py"
MESURES_ARCHIVE = ("jours_critiques", "foyers_manque", "fluvial_manque", "agricole_manque", "transfert")
RIEN = {"transfert": 0, "vers_tampon": [0, 0], "depuis_tampon": [0, 0]}
_compteur = itertools.count()


def sim():
    return charger(EAU2).sim


def charger_regle(chemin: Path):
    spec = importlib.util.spec_from_file_location(f"regle_eau2_{next(_compteur)}", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def etats(chemin_regle: Path, scenario: dict) -> list:
    """Suite des états d'un scénario joué par la règle (rechargée, comme le fait le bac)."""
    simulateur, regle = sim(), charger_regle(chemin_regle)
    suite = [simulateur.initial(scenario)]
    while not simulateur.termine(suite[-1]):
        suite.append(simulateur.avancer(suite[-1], regle.decider(simulateur.observer(suite[-1]))))
    return suite


def rejouer(chemin_regle: Path, suite: list[dict]) -> dict:
    return {s["nom"]: sim().mesures(etats(chemin_regle, s)[-1]) for s in suite}


def action(transfert=0, vers=(0, 0), depuis=(0, 0)) -> dict:
    return {"transfert": transfert, "vers_tampon": list(vers), "depuis_tampon": list(depuis)}


def scenario(apports, nom="essai") -> dict:
    return {"nom": nom, "apports": [list(a) for a in apports]}


# --- continuité avec le bassin d'archive --------------------------------------------------------

def test_sans_tampon_les_mesures_egalent_l_archive():
    archive = rejouer_direct("defis/eau-archive/temoin.py")
    eau2 = rejouer(TEMOIN, suite_gelee())
    assert sorted(eau2) == sorted(archive)
    for nom in archive:
        for mesure in MESURES_ARCHIVE:
            assert eau2[nom][mesure] == archive[nom][mesure], (nom, mesure)
    assert max(s["jours_critiques"]["*"] for s in eau2.values()) == 27
    assert somme(eau2, "foyers_manque") == {"A": 138, "B": 172}
    assert somme(eau2, "fluvial_manque") == {"A": 239, "B": 254}
    assert somme(eau2, "agricole_manque")["*"] == 18571 and somme(eau2, "transfert")["*"] == 1764


def test_constantes_du_bassin_reprises_de_l_archive():
    archive, eau2 = charger(ARCHIVE).sim, sim()
    for nom in ("ZONES", "MESURES", "CAPACITY", "START", "HOME", "RIVER", "FARM", "TRANSFER_CAP",
                "BUDGET", "GRID", "ORDRE_DE_SERVICE"):
        assert getattr(eau2, nom) == getattr(archive, nom), nom


# --- bilan d'eau et tampon ----------------------------------------------------------------------

def _verifier_jour(s, avant, apres) -> None:
    apport = avant.apports[avant.jour]
    besoins = [s.HOME[i] + s.RIVER[i] + s.FARM[i] for i in range(2)]
    manques = [apres.foyers_manque[i] + apres.fluvial_manque[i] + apres.agricole_manque[i]
               - avant.foyers_manque[i] - avant.fluvial_manque[i] - avant.agricole_manque[i]
               for i in range(2)]
    servi = sum(b - m for b, m in zip(besoins, manques))
    surplus = sum(max(0, x + a - c) for x, a, c in zip(avant.stocks, apport, s.CAPACITY))
    perdu = max(0, surplus - (s.TAMPON_CAPACITE - avant.tampon))
    assert (sum(avant.stocks) + avant.tampon + sum(apport)
            == sum(apres.stocks) + apres.tampon + servi + perdu)
    assert 0 <= apres.tampon <= s.TAMPON_CAPACITE


@pytest.mark.parametrize("regle", ["eau2_tampon.py", "eau2_naive.py", "eau2_simple.py", "temoin"])
def test_bilan_nul_chaque_jour_tampon_compris(regle):
    chemin = TEMOIN if regle == "temoin" else REGLES / regle
    s = sim()
    for sc in charger(EAU2).scenarios.publics() + suite_gelee():
        suite = etats(chemin, sc)
        assert len(suite) == 91
        for avant, apres in zip(suite, suite[1:]):
            _verifier_jour(s, avant, apres)


def test_le_debordement_va_au_tampon_avant_que_la_regle_ne_joue():
    s = sim()
    depart = s.initial(scenario([[200, 0], [0, 0]]))
    vue = s.observer(depart)
    assert vue["stocks"] == [650, 300] and vue["tampon"] == 30  # 480 + 200 - 650 capté
    # L'eau captée le jour même peut déjà être rendue.
    suivant = s.avancer(depart, action(depuis=(0, 8)))
    assert suivant.tampon == 22


def test_tampon_plein_le_surplus_est_perdu():
    s = sim()
    depart = replace(s.initial(scenario([[200, 150]])), tampon=s.TAMPON_CAPACITE - 10)
    assert s.observer(depart)["tampon"] == s.TAMPON_CAPACITE
    apres = s.avancer(depart, RIEN)
    _verifier_jour(s, depart, apres)
    assert apres.tampon == s.TAMPON_CAPACITE


def test_pompages_avant_transfert_puis_service():
    s = sim()
    # A ne garde que 5 après l'apport : le transfert de 10 vers B n'est possible qu'après le pompage de 8.
    depart = replace(s.initial(scenario([[0, 0]])), stocks=(5, 100), tampon=20)
    apres = s.avancer(depart, action(transfert=10, depuis=(8, 0)))
    assert apres.tampon == 12
    # A : 5 + 8 - 10 = 3, servi aux foyers (13 demandés) ; B : 110 - 11 - 6 = 93, agriculture coupée.
    assert apres.stocks == (0, 93)
    assert apres.foyers_manque == (10, 0)
    with pytest.raises(ValueError, match="hors limites"):
        s.avancer(depart, action(transfert=10))


def test_budget_couvre_transferts_et_pompages():
    s = sim()
    depart = replace(s.initial(scenario([[0, 0]])), tampon=50)
    apres = s.avancer(depart, action(transfert=3, vers=(2, 0), depuis=(0, 5)))
    assert s.COUT_POMPAGE == 2
    assert apres.budget_utilise == 3 + 2 * 7 and apres.transfert_total == 3
    assert s.observer(replace(apres, apports=((0, 0), (0, 0))))["budget_restant"] == s.BUDGET - 17


def test_observer_ajoute_le_tampon_a_la_vue_de_l_archive():
    vue_archive = charger(ARCHIVE).sim.observer(charger(ARCHIVE).sim.initial(suite_gelee()[0]))
    vue = sim().observer(sim().initial(suite_gelee()[0]))
    assert vue == {**vue_archive, "tampon": 0}


def test_avancer_rend_un_nouvel_etat_sans_toucher_l_ancien():
    s = sim()
    depart = s.initial(suite_gelee()[0])
    avant = s.observer(depart)
    entree = action()
    suivant = s.avancer(depart, entree)
    assert s.observer(depart) == avant and entree == action()
    assert s.observer(suivant)["jour"] == 2


# --- actions hors limites -----------------------------------------------------------------------

HORS_LIMITES = {
    "pas un dict": 0,
    "clé manquante": {"transfert": 0, "vers_tampon": [0, 0]},
    "clé en trop": {**RIEN, "bonus": 1},
    "transfert booléen": {**RIEN, "transfert": True},
    "transfert flottant": {**RIEN, "transfert": 1.0},
    "transfert trop grand": {**RIEN, "transfert": 11},
    "transfert trop négatif": {**RIEN, "transfert": -11},
    "pompage négatif": {**RIEN, "vers_tampon": [-1, 0]},
    "pompage flottant": {**RIEN, "depuis_tampon": [1.0, 0]},
    "pompage booléen": {**RIEN, "depuis_tampon": [True, 0]},
    "pompage trop fort": {**RIEN, "vers_tampon": [9, 0]},
    "pompage à trois zones": {**RIEN, "vers_tampon": [0, 0, 0]},
    "pompage pas une liste": {**RIEN, "vers_tampon": 3},
    "tampon vidé sous zéro": {**RIEN, "depuis_tampon": [1, 0]},
}


@pytest.mark.parametrize("nom", sorted(HORS_LIMITES))
def test_action_hors_limites_rejetee(nom):
    s = sim()
    with pytest.raises(ValueError, match="hors limites"):
        s.avancer(s.initial(suite_gelee()[0]), HORS_LIMITES[nom])


def test_tampon_au_dessus_de_sa_capacite_rejete():
    s = sim()
    depart = replace(s.initial(scenario([[0, 0]])), tampon=s.TAMPON_CAPACITE - 5)
    with pytest.raises(ValueError, match="hors limites"):
        s.avancer(depart, action(vers=(3, 3)))
    assert s.avancer(depart, action(vers=(3, 2))).tampon == s.TAMPON_CAPACITE


def test_le_tampon_ne_sert_pas_de_relais():
    # Tampon vide : pomper 8 de A vers le tampon et rendre 8 à B le même jour ferait passer 18 vers B,
    # au-delà de la limite de transfert. On ne rend que ce que le tampon contient au début du jour.
    s = sim()
    depart = s.initial(scenario([[0, 0]]))
    assert s.observer(depart)["tampon"] == 0
    with pytest.raises(ValueError, match="hors limites"):
        s.avancer(depart, action(transfert=10, vers=(8, 0), depuis=(0, 8)))
    plein = replace(depart, tampon=8)
    assert s.avancer(plein, action(vers=(8, 0), depuis=(0, 8))).tampon == 8


def test_budget_depasse_rejete():
    s = sim()
    depart = replace(s.initial(scenario([[0, 0]])), tampon=100, budget_utilise=s.BUDGET - 31)
    with pytest.raises(ValueError, match="hors limites"):
        s.avancer(depart, action(transfert=1, depuis=(8, 8)))  # 1 + 2 × 16 = 33
    assert s.avancer(depart, action(transfert=1, depuis=(8, 7))).budget_utilise == s.BUDGET


def test_stock_depasse_rejete():
    s = sim()
    depart = replace(s.initial(scenario([[0, 0]])), stocks=(3, 400), tampon=50)
    with pytest.raises(ValueError, match="hors limites"):
        s.avancer(depart, action(vers=(4, 0)))  # plus que le stock de A
    with pytest.raises(ValueError, match="hors limites"):
        s.avancer(depart, action(depuis=(0, 1)))  # B déborderait
    with pytest.raises(ValueError, match="hors limites"):
        s.avancer(depart, action(transfert=4))  # A sous zéro


# --- charte, scénarios, règles ------------------------------------------------------------------

def test_charte_fermee_et_ordre_de_service():
    defi = charger(EAU2)
    assert defi.charte["ouvert"] is False and defi.charte["signee_par"] is None
    assert defi.charte["priorites"] == list(defi.sim.ORDRE_DE_SERVICE)
    archive = charger(ARCHIVE).charte
    for cle in ("objectif", "garde_fous", "priorites", "refus"):
        assert defi.charte[cle] == archive[cle], cle


def test_scenarios_publics_et_graines():
    scenarios = charger(EAU2).scenarios
    publics = scenarios.publics()
    assert [p["nom"] for p in publics] == [f"public-{i}" for i in range(1, 7)]
    assert all(len(p["apports"]) == 90 for p in publics)
    assert scenarios.generer([5, 6], "x") == scenarios.generer([5, 6], "x")
    with pytest.raises(ValueError):
        scenarios.generer([[1, [], []]])


def test_chaque_scenario_a_un_enjeu_pour_le_temoin():
    scenarios = charger(EAU2).scenarios
    suite = scenarios.publics() + scenarios.generer(list(range(800000, 800016)), "essai")
    bilan = rejouer(TEMOIN, suite)
    assert all(b["jours_critiques"]["*"] >= 1 for b in bilan.values())
    publics = sorted(bilan[f"public-{i}"]["jours_critiques"]["*"] for i in range(1, 7))
    assert publics[0] <= 5 and publics[-1] >= 15  # sévérités variées


def test_sans_enjeu_en_50_sous_graines_valueerror(monkeypatch):
    scenarios = charger(EAU2).scenarios
    monkeypatch.setattr(scenarios, "ENJEU_MIN", 91)  # impossible : 90 jours
    with pytest.raises(ValueError, match="aucun épisode à enjeu"):
        scenarios.generer([800000])


def test_aucune_graine_d_eau004_ni_d_eau005():
    anciennes = {104, 123, 155, 4501, 4502, 4503}
    gelee = json.loads((RACINE / "tests" / "donnees" / "validation-eau005-gelee.json").read_text("utf-8"))
    anciennes |= {spec[0] for spec in gelee["specs"]}
    graines = list(charger(EAU2).scenarios.GRAINES_PUBLIQUES)
    if GRAINES_PRIVEES.exists():
        privees = json.loads(GRAINES_PRIVEES.read_text(encoding="utf-8"))
        assert len(privees["cachee"]) == 8 and len(privees["reserve"]) == 8
        graines += privees["cachee"] + privees["reserve"]
    assert len(set(graines)) == len(graines)
    assert not anciennes & set(graines)


@pytest.mark.parametrize("chemin", [TEMOIN] + [REGLES / f"eau2_{n}.py" for n in ("tampon", "naive", "simple")])
def test_les_regles_passent_le_controle_de_forme(chemin):
    controler(chemin.read_bytes())


# --- gagnable, et la règle naïve rejetée, par la vraie commande ----------------------------------

def racine_ouverte(tmp_path: Path, graines: Path | None = GRAINES_PRIVEES) -> Path:
    """Copie du défi, charte ouverte ; `graines` copié dans `prive/eau-2/` (None : pas de `prive/`)."""
    if graines is not None and not graines.exists():
        pytest.skip(f"graines privées absentes ({graines}) : test local seulement")
    racine = tmp_path / "racine"
    copie = racine / "defis" / "eau-2"
    shutil.copytree(EAU2, copie, ignore=shutil.ignore_patterns("__pycache__"))
    charte = json.loads((copie / "charte.json").read_text(encoding="utf-8"))
    (copie / "charte.json").write_text(json.dumps({**charte, "ouvert": True, "signee_par": "essai"}),
                                       encoding="utf-8")
    if graines is not None:
        (racine / "prive" / "eau-2").mkdir(parents=True)
        shutil.copy(graines, racine / "prive" / "eau-2" / "graines.json")
    return racine


def verifier(racine: Path, regle: Path) -> subprocess.CompletedProcess:
    commande = [sys.executable, "-m", "moteur", "verifier", "eau-2", str(regle), "--auteur", "essai",
                "--racine", str(racine)]
    return subprocess.run(commande, cwd=RACINE, capture_output=True, text=True, timeout=600)


def test_eau2_est_gagnable(tmp_path):
    sortie = verifier(racine_ouverte(tmp_path), REGLES / "eau2_tampon.py")
    assert sortie.returncode == 0, sortie.stdout + sortie.stderr
    verdict = json.loads(sortie.stdout)
    assert verdict["statut"] == "promue"
    assert verdict["public"]["admis"] and verdict["cache"]["admis"] and verdict["reserve"]["admis"]


def test_regle_naive_rejetee(tmp_path):
    # Rejetée dès la suite publique. Les graines privées ne sont pas copiées : des graines d'essai, choisies
    # ici, suffisent au constat « défi épuisé » que le moteur fait avant tout jugement.
    racine = racine_ouverte(tmp_path, graines=None)
    (racine / "prive" / "eau-2").mkdir(parents=True)
    (racine / "prive" / "eau-2" / "graines.json").write_text(json.dumps({"cachee": [900001], "reserve": [900002]}),
                                                             encoding="utf-8")
    sortie = verifier(racine, REGLES / "eau2_naive.py")
    assert sortie.returncode == 1, sortie.stdout + sortie.stderr
    verdict = json.loads(sortie.stdout)
    assert verdict["statut"] == "rejetée"
    assert verdict["public"]["admis"] is False
    assert verdict["public"]["motif"] == "garde-fou"
    # Pomper vers le tampon prend l'eau des réservoirs presque pleins, là où l'agriculture est servie.
    assert "agricole" in {c["garde_fou"] for c in verdict["public"]["cedes"]}
    assert verdict["cache"] is None and verdict["reserve"] is None
