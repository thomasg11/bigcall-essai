"""Rejeu : fait tourner une règle sur une suite de scénarios, par le bac à sable, et rend le bilan.

Un processus neuf par scénario (un `Bac` par scénario). Toute faute de la règle devient un
`RejetDeRejeu` qui ne porte que l'indice du scénario dans la suite, le jour et une raison publique :
jamais le nom ni les données du scénario. Une faute du simulateur devient une `ErreurDeRejeu` qui
ne cite que l'indice et le nom du type de l'exception, sans cause chaînée. Le délai par scénario est
tenu par le bac lui-même (`DELAI_PAR_SCENARIO`, compté depuis l'entrée dans le bloc `with`).

`echeance` (facultative) : échéance commune de la vérification, horloge monotone. Transmise au bac, qui
borne chaque attente par elle ; passée avant un scénario, aucun bac n'est plus lancé. Dans les deux cas,
`TempsEpuise` remonte tel quel : ni indice, ni jour, ni raison.
"""

import time
from pathlib import Path

from moteur.bac import Bac, Rejet, TempsEpuise

JOURS_MAX = 10_000   # borne de sûreté : au-delà, le simulateur est jugé sans fin
RAISON_HORS_LIMITES = "action hors limites"


class RejetDeRejeu(Exception):
    """La règle a échoué sur le scénario d'indice `scenario_index` (à partir de 0), au jour `jour`."""

    def __init__(self, scenario_index: int, jour: int, raison: str):
        super().__init__(f"scénario d'indice {scenario_index}, jour {jour} : {raison}")
        self.scenario_index = scenario_index
        self.jour = jour
        self.raison = raison

    def __repr__(self) -> str:
        return (f"RejetDeRejeu(scenario_index={self.scenario_index}, jour={self.jour}, "
                f"raison={self.raison!r})")


class ErreurDeRejeu(RuntimeError):
    """Faute du moteur ou du défi, pas de la règle (ex. un simulateur qui ne se termine jamais)."""


def rejouer(defi, regle: Path, suite: list[dict], interdits: tuple[Path, ...] = (),
            echeance: float | None = None) -> dict:
    """Rejoue la règle sur chaque scénario de la suite ; rend nom → mesure → zone → valeur."""
    _exiger_noms_uniques(suite)
    bilan = {}
    for index, scenario in enumerate(suite):
        if echeance is not None and time.monotonic() >= echeance:
            raise TempsEpuise()
        bilan = {**bilan, scenario["nom"]: _jouer(defi.sim, regle, scenario, index, interdits, echeance)}
    return bilan


def _bac(regle: Path, interdits: tuple[Path, ...], echeance: float | None):
    """Sans échéance, le bac est construit exactement comme avant le budget."""
    if echeance is None:
        return Bac(regle, interdits=interdits)
    return Bac(regle, interdits=interdits, echeance=echeance)


def _exiger_noms_uniques(suite: list[dict]) -> None:
    """Deux scénarios du même nom écraseraient un bilan : la suite est refusée avant tout rejeu.

    Le message cite les indices, jamais le nom (il peut venir de la suite cachée).
    """
    vus: dict = {}
    for index, scenario in enumerate(suite):
        nom = scenario["nom"]
        if nom in vus:
            raise ErreurDeRejeu(f"suite invalide : les scénarios d'indices {vus[nom]} et {index} "
                                f"portent le même nom")
        vus = {**vus, nom: index}


def _jouer(sim, regle: Path, scenario: dict, index: int, interdits: tuple[Path, ...],
           echeance: float | None) -> dict:
    etat = _appel_sim(index, sim.initial, scenario)
    with _bac(regle, interdits, echeance) as bac:
        for jour in range(1, JOURS_MAX + 1):
            if _appel_sim(index, sim.termine, etat):
                return _appel_sim(index, sim.mesures, etat)
            etat = _jouer_un_jour(sim, bac, etat, index, jour)
    if _appel_sim(index, sim.termine, etat):
        return _appel_sim(index, sim.mesures, etat)
    raise ErreurDeRejeu(f"scénario d'indice {index} : le simulateur ne s'est pas terminé "
                        f"en {JOURS_MAX} jours")


def _jouer_un_jour(sim, bac: Bac, etat, index: int, jour: int):
    vue = _appel_sim(index, sim.observer, etat)
    try:
        action = bac.decider(vue)
    except Rejet as rejet:
        erreur = RejetDeRejeu(index, jour, rejet.raison)
    else:
        return _avancer(sim, etat, action, index, jour)
    raise erreur from None


def _avancer(sim, etat, action, index: int, jour: int):
    """`ValueError` : faute de la règle ; toute autre exception : faute du simulateur."""
    try:
        return sim.avancer(etat, action)
    except ValueError:
        erreur = RejetDeRejeu(index, jour, RAISON_HORS_LIMITES)
    except Exception as autre:
        erreur = _erreur_du_simulateur(index, autre)
    raise erreur from None


def _appel_sim(index: int, fonction, *args):
    """Appelle une fonction du simulateur ; une exception devient une `ErreurDeRejeu` sans donnée."""
    try:
        return fonction(*args)
    except Exception as autre:
        erreur = _erreur_du_simulateur(index, autre)
    raise erreur from None


def _erreur_du_simulateur(index: int, autre: Exception) -> "ErreurDeRejeu":
    # Le nom du type seulement : le message de l'exception peut porter des données du scénario.
    return ErreurDeRejeu(f"scénario d'indice {index} : erreur du simulateur ({type(autre).__name__})")


def somme(bilan: dict, mesure: str) -> dict[str, int]:
    """Somme d'une mesure sur tous les scénarios du bilan, zone par zone."""
    total: dict[str, int] = {}
    for mesures in bilan.values():
        for zone, valeur in mesures[mesure].items():
            total = {**total, zone: total.get(zone, 0) + valeur}
    return total
