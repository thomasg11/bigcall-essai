"""Scénarios d'EAU 2 : apports quotidiens fictifs sur 90 jours, une saison des pluies puis une sécheresse.

Un scénario s'écrit {"nom": str, "apports": [[a, b], …]}. Une graine est un entier. Pour la graine g, on
tire des épisodes candidats, sous-graine k = 0, 1, 2… (`random.Random("eau-2:g:k")`) : la crue commune aux
deux zones, la sécheresse de chaque zone et le bruit du jour. On garde le premier épisode où **le témoin**
(`temoin.py`, joué par `simulateur.py`) a au moins un jour critique : chaque scénario a un enjeu. Ce choix ne
dépend que du témoin, jamais d'une règle candidate. Au-delà de 50 sous-graines : `ValueError`.
Débits moyens et bruit sont ceux du bassin d'archive.
"""

import importlib.util
import random
from functools import cache
from pathlib import Path

DUREE = 90
DEBITS_MOYENS = (37, 31)
BRUIT = 6
# Forme d'un épisode (bornes incluses des tirages) : réglable, voir le README.
CRUE_DEBUT = (0, 8)
CRUE_DUREE = (10, 20)
CRUE_HAUSSE = (40, 80)  # % ajouté au débit moyen
ECART_AVANT_SECHERESSE = (3, 15)  # jours entre la fin de la crue et la sécheresse de la zone
SECHERESSE_DUREE = (35, 60)
SECHERESSE_BAISSE = (55, 80)  # % retiré au débit moyen
# Suite publique : graines fixées une fois pour toutes (aucune n'est une graine d'EAU-004 ou d'EAU-005).
GRAINES_PUBLIQUES = (2101, 2102, 2103, 2104, 2105, 2106)
SOUS_GRAINES_MAX = 50
ENJEU_MIN = 1  # jours critiques du témoin exigés dans chaque scénario


def publics() -> list[dict]:
    """Les six scénarios publics d'EAU 2."""
    return generer(list(GRAINES_PUBLIQUES), "public")


def generer(graines: list, etiquette: str = "graine") -> list[dict]:
    """Un scénario par graine entière, nommé `<etiquette>-<rang>`."""
    for graine in graines:
        if type(graine) is not int:
            raise ValueError(f"graine invalide : {graine!r} (entier attendu)")
    return [{"nom": f"{etiquette}-{i}", "apports": _avec_enjeu(graine)} for i, graine in enumerate(graines, 1)]


def jours_critiques_du_temoin(apports: list[list[int]]) -> int:
    """Jours critiques du témoin sur ces apports, joué par le simulateur du défi."""
    simulateur, temoin = _modules()
    etat = simulateur.initial({"nom": "enjeu", "apports": apports})
    while not simulateur.termine(etat):
        etat = simulateur.avancer(etat, temoin.decider(simulateur.observer(etat)))
    return simulateur.mesures(etat)["jours_critiques"]["*"]


def _avec_enjeu(graine: int) -> list[list[int]]:
    for sous_graine in range(SOUS_GRAINES_MAX):
        apports = _apports(random.Random(f"eau-2:{graine}:{sous_graine}"))
        if jours_critiques_du_temoin(apports) >= ENJEU_MIN:
            return apports
    raise ValueError(f"graine {graine} : aucun épisode à enjeu en {SOUS_GRAINES_MAX} sous-graines")


@cache
def _modules() -> tuple:
    dossier = Path(__file__).resolve().parent
    return tuple(_charger(dossier / f"{nom}.py", f"eau2_scenarios_{nom}") for nom in ("simulateur", "temoin"))


def _charger(chemin: Path, nom: str):
    spec = importlib.util.spec_from_file_location(nom, chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _apports(alea: random.Random) -> list[list[int]]:
    crue = _fenetre(alea, CRUE_DEBUT, CRUE_DUREE, CRUE_HAUSSE)
    secheresses = tuple(_secheresse(alea, crue[1]) for _ in DEBITS_MOYENS)
    apports = []
    for jour in range(DUREE):
        apports.append([
            max(0, moyen * (100 + _variation(crue, secheresse, jour)) // 100 + alea.randint(-BRUIT, BRUIT))
            for moyen, secheresse in zip(DEBITS_MOYENS, secheresses)
        ])
    return apports


def _fenetre(alea: random.Random, debut: tuple, duree: tuple, ampleur: tuple) -> tuple:
    """(début, fin exclue, ampleur en %) tirés dans les bornes données."""
    premier = alea.randint(*debut)
    return premier, premier + alea.randint(*duree), alea.randint(*ampleur)


def _secheresse(alea: random.Random, fin_crue: int) -> tuple:
    ecart = alea.randint(*ECART_AVANT_SECHERESSE)
    return _fenetre(alea, (fin_crue + ecart, fin_crue + ecart), SECHERESSE_DUREE, SECHERESSE_BAISSE)


def _variation(crue: tuple, secheresse: tuple, jour: int) -> int:
    if crue[0] <= jour < crue[1]:
        return crue[2]
    if secheresse[0] <= jour < secheresse[1]:
        return -secheresse[2]
    return 0
