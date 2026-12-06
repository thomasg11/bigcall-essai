"""Défi ÉNERGIE : contrat du simulateur, témoin, et preuve que le défi est gagnable sans être trivial."""

import importlib.util
import itertools
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from moteur.admission import comparer
from moteur.defi import charger
from moteur.forme import controler

RACINE_DEPOT = Path(__file__).resolve().parent.parent
ENERGIE = RACINE_DEPOT / "defis" / "energie"
GRAINES = RACINE_DEPOT / "prive" / "energie" / "graines.json"
ANTICIPE = RACINE_DEPOT / "tests" / "regles" / "energie_anticipe.py"
NAIVE = RACINE_DEPOT / "tests" / "regles" / "energie_naive.py"
ZONES = ("Nord", "Sud")
_compteur = itertools.count()


def defi():
    return charger(ENERGIE)


def regle(chemin: Path):
    """Module de la règle, chargé par chemin (variables globales neuves à chaque appel)."""
    spec = importlib.util.spec_from_file_location(f"regle_{chemin.stem}_{next(_compteur)}", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def jouer(chemin: Path, scenario: dict) -> dict:
    sim, decideur = defi().sim, regle(chemin)
    etat = sim.initial(scenario)
    while not sim.termine(etat):
        etat = sim.avancer(etat, decideur.decider(sim.observer(etat)))
    return sim.mesures(etat)


def action(achat=0, nord=0, sud=0):
    return {"achat": achat, "decharge": {"Nord": nord, "Sud": sud}}


# --- contrat ----------------------------------------------------------------------------------

def test_charger_accepte_le_defi():
    d = defi()
    assert d.sim.ZONES == ZONES
    assert d.sim.MESURES == ("jours_critiques", "foyers_non_servi", "activite_coupee")
    assert len(d.scenarios.publics()) == 6
    assert len({s["nom"] for s in d.scenarios.publics()}) == 6


def test_charte_fermee_et_conforme():
    charte = defi().charte
    assert charte["ouvert"] is False and charte["signee_par"] is None
    assert charte["version"] == "2"
    # Objectif : la quantité d'énergie qui manque aux foyers, toutes zones confondues, sur le pire épisode.
    assert charte["objectif"] == {"mesure": "foyers_non_servi", "zone": "*", "sens": "moins",
                                  "agregat": "pire_episode"}
    assert charte["garde_fous"] == [
        {"nom": "foyers", "mesure": "foyers_non_servi", "portee": "zone"},
        {"nom": "activité", "mesure": "activite_coupee", "portee": "total"},
    ]


def _bilan(jours: int, nord: int, sud: int, activite: int = 0) -> dict:
    return {"jours_critiques": {"*": jours}, "foyers_non_servi": {"Nord": nord, "Sud": sud},
            "activite_coupee": {"Nord": activite, "Sud": activite}}


def test_moins_d_energie_manquante_sans_moins_de_jours_critiques_est_admise():
    # Mêmes jours critiques partout ; le candidat laisse manquer moins d'énergie aux foyers dans le pire
    # épisode (s1 : 90 + 60 → 80 + 60), sans hausse dans aucun quartier ni aucun scénario.
    reference = {"s1": _bilan(7, 90, 60), "s2": _bilan(5, 40, 30)}
    candidat = {"s1": _bilan(7, 80, 60), "s2": _bilan(5, 40, 30)}
    decision = comparer(defi().charte, reference, candidat)
    assert decision.admis
    assert (decision.objectif_reference, decision.objectif_candidat) == (150, 140)
    # Le garde-fou par quartier tient toujours : moins au total, mais plus dans un quartier, cède.
    deplace = {"s1": _bilan(7, 70, 70), "s2": _bilan(5, 40, 30)}
    assert comparer(defi().charte, reference, deplace).motif == "garde-fou"


# Garde-fou de la charte → clé de la demande du jour dans `observer` (le vocabulaire du défi).
DEMANDE_DU_GARDE_FOU = {"foyers": "foyers", "activité": "activite"}


def journee(production, foyers, activite) -> dict:
    """Scénario d'un seul jour, demandes et production données par quartier."""
    return {"nom": "construit", "production": [list(production)], "foyers": [list(foyers)],
            "activite": [list(activite)], "prevision": [[8, 8, 8]]}


def servi_et_manque(sim, etat, choix) -> tuple:
    """(suivant, {garde-fou: (servi par zone, manque par zone)}) pour un jour joué."""
    vue, suivant = sim.observer(etat), sim.avancer(etat, choix)
    avant, apres = sim.mesures(etat), sim.mesures(suivant)
    par_garde_fou = {}
    for gf in defi().charte["garde_fous"]:
        demande = vue[DEMANDE_DU_GARDE_FOU[gf["nom"]]]
        manque = {z: apres[gf["mesure"]][z] - avant[gf["mesure"]][z] for z in ZONES}
        par_garde_fou[gf["nom"]] = ({z: demande[z] - manque[z] for z in ZONES}, manque)
    return suivant, par_garde_fou


def priorites_tenues(par_garde_fou: dict) -> bool:
    """Tant qu'une priorité manque quelque part, aucune priorité suivante n'est servie nulle part."""
    ordre = defi().charte["priorites"]
    for rang, nom in enumerate(ordre):
        if any(par_garde_fou[nom][1].values()):
            return all(not any(par_garde_fou[suivante][0].values()) for suivante in ordre[rang + 1:])
    return True


def test_la_charte_dit_l_ordre_que_le_simulateur_applique():
    # Lu dans la charte, éprouvé sur le simulateur : Nord produit 60, Sud rien ; les foyers des deux
    # quartiers demandent 75. Toute l'énergie va aux foyers, aucune activité n'est servie, nulle part.
    charte, sim = defi().charte, defi().sim
    assert charte["priorites"] == [gf["nom"] for gf in charte["garde_fous"]]
    etat = sim.initial(journee((60, 0), (40, 35), (30, 35)))
    suivant, jour = servi_et_manque(sim, etat, action(nord=0, sud=0))
    assert priorites_tenues(jour), jour
    assert sum(jour["foyers"][0].values()) == 60
    assert jour["activité"][0] == {"Nord": 0, "Sud": 0}


def test_energie_insuffisante_pour_les_foyers_des_deux_quartiers_aucune_activite():
    sim = defi().sim
    etat = sim.initial(journee((50, 10), (40, 35), (30, 35)))
    suivant, jour = servi_et_manque(sim, etat, action(achat=5, nord=2, sud=3))
    assert jour["activité"][0] == {"Nord": 0, "Sud": 0}
    assert sum(jour["foyers"][0].values()) == 50 + 10 + 5 + 2 + 3
    assert suivant.batterie == etat.batterie - 5 and suivant.energie_perdue == 0


def test_l_arrondi_va_aux_foyers_pas_a_l_activite():
    # Pot de 5 pour deux manques de 3 : les foyers prennent les 5 unités, l'activité aucune.
    sim = defi().sim
    etat = sim.initial(journee((0, 0), (3, 3), (10, 10)))
    suivant, jour = servi_et_manque(sim, etat, action(achat=5))
    assert sum(jour["foyers"][0].values()) == 5
    assert sorted(jour["foyers"][0].values()) == [2, 3]
    assert jour["activité"][0] == {"Nord": 0, "Sud": 0}
    assert suivant.batterie == etat.batterie


def test_energie_suffisante_les_foyers_d_abord_puis_l_activite():
    sim = defi().sim
    etat = sim.initial(journee((100, 0), (40, 35), (30, 35)))
    _, jour = servi_et_manque(sim, etat, action())
    assert jour["foyers"] == ({"Nord": 40, "Sud": 35}, {"Nord": 0, "Sud": 0})
    assert sum(jour["activité"][0].values()) == 25
    # Le surplus de Nord sert d'abord l'activité de Nord, comme avant (partage local d'abord).
    assert jour["activité"][0] == {"Nord": 25, "Sud": 0}


@pytest.mark.parametrize("graine", range(12))
def test_jamais_d_activite_servie_quand_un_foyer_manque(graine):
    # Propriété sur des scénarios générés et des actions au hasard : aucun jour où une activité est
    # servie alors qu'un foyer manque ; et rien n'est stocké ni perdu tant qu'un foyer manque.
    sim, alea = defi().sim, random.Random(graine)
    etat = sim.initial(defi().scenarios.generer([[7000 + graine, 20, 8, 18]])[0])
    jours_en_manque = 0
    while not sim.termine(etat):
        vue = sim.observer(etat)
        choix = actions_au_hasard(alea, vue)
        suivant, jour = servi_et_manque(sim, etat, choix)
        assert priorites_tenues(jour), (vue["jour"], jour)
        if any(jour["foyers"][1].values()):
            jours_en_manque += 1
            assert suivant.batterie == etat.batterie - sum(choix["decharge"].values()), vue["jour"]
            assert suivant.energie_perdue == etat.energie_perdue, vue["jour"]
        etat = suivant
    assert jours_en_manque >= 1  # la propriété a bien été éprouvée sur des jours de manque


def test_le_temoin_et_les_regles_de_test_passent_le_controle_de_forme():
    for chemin in (ENERGIE / "temoin.py", ANTICIPE, NAIVE):
        controler(chemin.read_bytes())


def test_mesures_par_zone_et_sans_zone():
    d = defi()
    mesures = jouer(ENERGIE / "temoin.py", d.scenarios.publics()[0])
    assert set(mesures["jours_critiques"]) == {"*"}
    assert set(mesures["foyers_non_servi"]) == set(ZONES)
    assert set(mesures["activite_coupee"]) == set(ZONES)


# --- simulateur -------------------------------------------------------------------------------

def actions_au_hasard(alea: random.Random, vue: dict) -> dict:
    achat = alea.randint(0, min(vue["achat_max"], vue["achat_restant"]))
    nord = alea.randint(0, vue["batterie"])
    return action(achat, nord, alea.randint(0, vue["batterie"] - nord))


@pytest.mark.parametrize("rang", range(3))
def test_bilan_d_energie_nul_chaque_jour(rang):
    sim = defi().sim
    scenario = defi().scenarios.publics()[rang]
    alea = random.Random(rang)
    etat = sim.initial(scenario)
    while not sim.termine(etat):
        vue = sim.observer(etat)
        choix = actions_au_hasard(alea, vue)
        suivant = sim.avancer(etat, choix)
        entree = etat.batterie + sum(vue["production"].values()) + choix["achat"]
        sortie = (suivant.batterie + (suivant.energie_servie - etat.energie_servie)
                  + (suivant.energie_perdue - etat.energie_perdue))
        assert entree == sortie, vue["jour"]
        assert 0 <= suivant.batterie <= vue["batterie_max"]
        etat = suivant


@pytest.mark.parametrize("mauvaise", [
    action(achat=-1),
    action(achat=10_000),
    action(nord=-1),
    action(nord=10_000),
    action(achat=1.0),
    action(achat=True),
    {"achat": 0},
    {"achat": 0, "decharge": {"Nord": 0}},
    {"achat": 0, "decharge": {"Nord": 0, "Sud": 0, "Est": 0}},
    {"achat": 0, "decharge": {"Nord": 0, "Sud": 0}, "autre": 1},
    None, 3, "achat",
])
def test_action_hors_limites_rejetee(mauvaise):
    sim = defi().sim
    with pytest.raises(ValueError, match="hors limites"):
        sim.avancer(sim.initial(defi().scenarios.publics()[0]), mauvaise)


def test_decharge_au_dela_de_la_batterie_rejetee():
    sim = defi().sim
    etat = sim.initial(defi().scenarios.publics()[0])
    charge = sim.observer(etat)["batterie"]
    with pytest.raises(ValueError, match="hors limites"):
        sim.avancer(etat, action(nord=charge, sud=1))


def test_achat_au_dela_du_contrat_rejete():
    sim = defi().sim
    etat = sim.initial(defi().scenarios.publics()[0])
    while sim.observer(etat)["achat_restant"] >= sim.observer(etat)["achat_max"]:
        etat = sim.avancer(etat, action(achat=sim.observer(etat)["achat_max"]))
    restant = sim.observer(etat)["achat_restant"]
    with pytest.raises(ValueError, match="hors limites"):
        sim.avancer(etat, action(achat=restant + 1))


def test_avancer_rend_un_nouvel_etat_sans_toucher_l_ancien():
    sim = defi().sim
    depart = sim.initial(defi().scenarios.publics()[0])
    avant = sim.observer(depart)
    suivant = sim.avancer(depart, action(achat=10))
    assert sim.observer(depart) == avant
    assert sim.observer(suivant)["jour"] == 2


def test_observer_est_du_json_pur():
    sim = defi().sim
    vue = sim.observer(sim.initial(defi().scenarios.publics()[0]))
    assert json.loads(json.dumps(vue)) == vue
    assert len(vue["prevision"]) == 3


def test_observer_ne_montre_pas_l_avenir_sauf_la_prevision():
    # Même graine, vagues de froid différentes à partir du jour d'indice J : toutes les données
    # sont identiques avant J. La prévision à 3 jours voit J dès l'indice J-3 ; avant, tout est égal.
    d = defi()
    j = 30
    premier, second = d.scenarios.generer([[77, j, 6, 14], [77, j + 10, 6, 14]])
    sim = d.sim
    a, b = sim.initial(premier), sim.initial(second)
    vues = []
    while not sim.termine(a):
        vue_a, vue_b = sim.observer(a), sim.observer(b)
        vues.append((vue_a, vue_b))
        a, b = sim.avancer(a, action()), sim.avancer(b, action())
    for indice in range(j - 3):
        assert vues[indice][0] == vues[indice][1], indice
    assert vues[j - 3][0]["prevision"] != vues[j - 3][1]["prevision"]
    assert vues[j][0] != vues[j][1]


def test_generer_est_deterministe_et_nomme_par_rang():
    d = defi()
    assert d.scenarios.generer([5, 6]) == d.scenarios.generer([5, 6])
    assert [s["nom"] for s in d.scenarios.generer([5, 6])] == ["graine-1", "graine-2"]
    assert d.scenarios.generer([5])[0] != d.scenarios.generer([6])[0]


# --- témoin et règles -------------------------------------------------------------------------

def test_le_temoin_a_au_moins_un_jour_critique_sur_la_suite_publique():
    bilans = [jouer(ENERGIE / "temoin.py", s) for s in defi().scenarios.publics()]
    assert max(b["jours_critiques"]["*"] for b in bilans) >= 1


GRAINE_SANS_ENJEU = 952701  # tirée telle quelle, le témoin n'y aurait aucun jour critique


def test_chaque_scenario_genere_a_un_enjeu_pour_le_temoin():
    d = defi()
    suite = d.scenarios.generer([GRAINE_SANS_ENJEU, *range(810000, 810012), [77, 30, 6, 14]])
    assert all(jouer(ENERGIE / "temoin.py", s)["jours_critiques"]["*"] >= 1 for s in suite)
    assert d.scenarios.generer([GRAINE_SANS_ENJEU]) == d.scenarios.generer([GRAINE_SANS_ENJEU])


def test_sans_enjeu_en_50_sous_graines_valueerror(monkeypatch):
    scenarios = defi().scenarios
    monkeypatch.setattr(scenarios, "ENJEU_MIN", 61)  # impossible : 60 jours
    with pytest.raises(ValueError, match="aucun épisode à enjeu"):
        scenarios.generer([810000])


def racine_d_essai(tmp_path: Path) -> Path:
    if not GRAINES.is_file():
        pytest.skip(f"graines privées absentes ({GRAINES}) : ce test ne tourne que sur le poste qui les détient")
    racine = tmp_path / "racine"
    copie = racine / "defis" / "energie"
    shutil.copytree(ENERGIE, copie, ignore=shutil.ignore_patterns("__pycache__"))
    charte = json.loads((copie / "charte.json").read_text(encoding="utf-8"))
    ouverte = {**charte, "ouvert": True, "signee_par": "essai"}
    (copie / "charte.json").write_text(json.dumps(ouverte, ensure_ascii=False), encoding="utf-8")
    (racine / "prive" / "energie").mkdir(parents=True)
    shutil.copyfile(GRAINES, racine / "prive" / "energie" / "graines.json")
    return racine


def verifier(racine: Path, chemin: Path) -> subprocess.CompletedProcess:
    commande = [sys.executable, "-m", "moteur", "verifier", "energie", str(chemin), "--auteur", "ada",
                "--racine", str(racine)]
    return subprocess.run(commande, cwd=RACINE_DEPOT, capture_output=True, text=True, timeout=600)


def test_energie_est_gagnable(tmp_path):
    sortie = verifier(racine_d_essai(tmp_path), ANTICIPE)
    assert sortie.returncode == 0, sortie.stdout + sortie.stderr
    verdict = json.loads(sortie.stdout)
    assert verdict["statut"] == "promue"
    assert verdict["public"]["admis"] and verdict["cache"]["admis"] and verdict["reserve"]["admis"]


def test_regle_naive_rejetee(tmp_path):
    sortie = verifier(racine_d_essai(tmp_path), NAIVE)
    assert sortie.returncode == 1, sortie.stdout + sortie.stderr
    assert json.loads(sortie.stdout)["statut"] == "rejetée"
