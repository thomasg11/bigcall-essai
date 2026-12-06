"""Scénarios du réseau de deux quartiers : 60 jours fictifs, avec une vague de froid de plusieurs jours.

Une graine s'écrit soit un entier, soit [graine, debut, duree, intensite] pour fixer la vague de froid
(jour d'indice de début, nombre de jours, baisse de température en degrés). Avec un entier, la vague est
tirée de la graine. Tout le hasard vient de `random.Random(graine)`, tiré dans le même ordre quelle que
soit la vague : deux graines au même entier ont les mêmes données avant la vague. La prévision bruitée
est fixée ici, à la génération ; le simulateur ne tire rien.

Chaque scénario a un enjeu : on garde le premier tirage où **le témoin** (`temoin.py`, joué par
`simulateur.py`) a au moins un jour critique. Premier tirage : `random.Random(graine)` ; s'il est sans enjeu,
sous-graines k = 1, 2… (`random.Random("energie:<graine>:<k>")`, vague fixée gardée). Ce choix ne dépend
que du témoin, jamais d'une règle candidate. Au-delà de 50 tirages : `ValueError`. (La propriété « mêmes
données avant la vague » ne vaut que pour deux graines gardées à leur premier tirage.)
"""

import importlib.util
import random
from functools import cache
from pathlib import Path

DUREE = 60
HORIZON = 3
TEMPERATURE_DOUCE = 8          # degrés, hors vague de froid
BRUIT_TEMPERATURE = 2
SEUIL_CHAUFFAGE = 15           # on chauffe sous cette température
PRODUCTION = (60, 70)          # Nord, Sud, par jour de temps doux
BRUIT_PRODUCTION = 10
BAISSE_PRODUCTION_FROID = 40   # % de production perdue pendant la vague
FOYERS = (40, 35)              # besoin des foyers sans chauffage
CHAUFFAGE = (3, 3)             # besoin en plus par degré sous le seuil
ACTIVITE = (30, 35)
BRUIT_DEMANDE = 4
FROID_DEBUT = (12, 50)
FROID_DUREE = (4, 8)
FROID_INTENSITE = (12, 18)
BRUIT_PREVISION = 2
PUBLIQUES = (101, 102, 103, 104, 105, 106)
SOUS_GRAINES_MAX = 50
ENJEU_MIN = 1  # jours critiques du témoin exigés dans chaque scénario


def publics() -> list[dict]:
    """Six scénarios publics, nommés public-1 à public-6."""
    return generer(list(PUBLIQUES), "public")


def generer(graines: list, etiquette: str = "graine") -> list[dict]:
    """Un scénario par graine, nommé `<etiquette>-<rang>`."""
    return [_scenario(f"{etiquette}-{i}", graine) for i, graine in enumerate(graines, 1)]


def _scenario(nom: str, graine) -> dict:
    graine, vague = _lire_graine(graine)
    for sous_graine in range(SOUS_GRAINES_MAX):
        alea = random.Random(graine if sous_graine == 0 else f"energie:{graine}:{sous_graine}")
        scenario = _tirer(nom, alea, vague)
        if jours_critiques_du_temoin(scenario) >= ENJEU_MIN:
            return scenario
    raise ValueError(f"graine {graine} : aucun épisode à enjeu en {SOUS_GRAINES_MAX} tirages")


def jours_critiques_du_temoin(scenario: dict) -> int:
    """Jours critiques du témoin sur ce scénario, joué par le simulateur du défi."""
    simulateur, temoin = _modules()
    etat = simulateur.initial(scenario)
    while not simulateur.termine(etat):
        etat = simulateur.avancer(etat, temoin.decider(simulateur.observer(etat)))
    return simulateur.mesures(etat)["jours_critiques"]["*"]


@cache
def _modules() -> tuple:
    dossier = Path(__file__).resolve().parent
    return tuple(_charger(dossier / f"{nom}.py", f"energie_scenarios_{nom}") for nom in ("simulateur", "temoin"))


def _charger(chemin: Path, nom: str):
    spec = importlib.util.spec_from_file_location(nom, chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _tirer(nom: str, alea: random.Random, vague) -> dict:
    tiree = (alea.randint(*FROID_DEBUT), alea.randint(*FROID_DUREE), alea.randint(*FROID_INTENSITE))
    debut, duree, intensite = vague or tiree
    jours = DUREE + HORIZON
    bruit_t = [alea.randint(-BRUIT_TEMPERATURE, BRUIT_TEMPERATURE) for _ in range(jours)]
    bruit_p = [[alea.randint(-BRUIT_PRODUCTION, BRUIT_PRODUCTION) for _ in PRODUCTION] for _ in range(DUREE)]
    bruit_d = [[alea.randint(-BRUIT_DEMANDE, BRUIT_DEMANDE) for _ in FOYERS] for _ in range(DUREE)]
    bruit_v = [[alea.randint(-BRUIT_PREVISION, BRUIT_PREVISION) for _ in range(HORIZON)] for _ in range(DUREE)]
    froid = [debut <= j < debut + duree for j in range(jours)]
    temperature = [TEMPERATURE_DOUCE + b - (intensite if f else 0) for b, f in zip(bruit_t, froid)]
    return {
        "nom": nom,
        "production": [[max(0, (p + b) * (100 - (BAISSE_PRODUCTION_FROID if froid[j] else 0)) // 100)
                        for p, b in zip(PRODUCTION, bruit_p[j])] for j in range(DUREE)],
        "foyers": [[max(0, f + c * max(0, SEUIL_CHAUFFAGE - temperature[j]) + b)
                    for f, c, b in zip(FOYERS, CHAUFFAGE, bruit_d[j])] for j in range(DUREE)],
        "activite": [list(ACTIVITE) for _ in range(DUREE)],
        "prevision": [[temperature[j + h] + bruit_v[j][h - 1] for h in range(1, HORIZON + 1)]
                      for j in range(DUREE)],
    }


def _lire_graine(graine) -> tuple:
    if type(graine) is int:
        return graine, None
    if isinstance(graine, list) and len(graine) == 4 and all(type(x) is int for x in graine):
        return graine[0], tuple(graine[1:])
    raise ValueError(f"graine invalide : {graine!r} (entier ou [graine, debut, duree, intensite])")
