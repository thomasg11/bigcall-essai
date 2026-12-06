"""Charge un dossier de défi par son chemin et valide son contrat et sa charte."""

import importlib.util
import json
import re
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

SIM_VALEURS = ("VERSION", "ZONES", "MESURES")
SIM_FONCTIONS = ("initial", "termine", "observer", "avancer", "mesures")
SCENARIOS_FONCTIONS = ("publics", "generer")
SENS_ADMIS = ("moins",)
AGREGATS_ADMIS = ("pire_episode",)
PORTEES_ADMISES = ("zone", "total")
ZONE_GLOBALE = "*"


class ErreurDeDefi(ValueError):
    """Le dossier de défi ne respecte pas le contrat attendu par le moteur."""


@dataclass(frozen=True)
class Defi:
    nom: str
    dossier: Path
    sim: ModuleType
    scenarios: ModuleType
    charte: dict
    temoin: Path


def charger(dossier: Path) -> Defi:
    dossier = Path(dossier)
    if not dossier.is_dir():
        raise ErreurDeDefi(f"dossier de défi introuvable : {dossier}")
    nom = dossier.name
    sim = _charger_module(dossier, nom, "simulateur")
    _exiger_attributs(sim, "simulateur.py", SIM_VALEURS, SIM_FONCTIONS)
    scenarios = _charger_module(dossier, nom, "scenarios")
    _exiger_attributs(scenarios, "scenarios.py", (), SCENARIOS_FONCTIONS)
    temoin = dossier / "temoin.py"
    if not temoin.is_file():
        raise ErreurDeDefi(f"défi {nom} : temoin.py manquant")
    charte = _lire_charte(dossier, nom)
    _valider_charte(charte, sim, nom)
    return Defi(nom=nom, dossier=dossier, sim=sim, scenarios=scenarios, charte=charte, temoin=temoin)


def _charger_module(dossier: Path, nom: str, fichier: str) -> ModuleType:
    chemin = dossier / f"{fichier}.py"
    if not chemin.is_file():
        raise ErreurDeDefi(f"défi {nom} : {fichier}.py manquant")
    nom_module = f"defi_{re.sub(r'\W', '_', nom)}_{fichier}"
    spec = importlib.util.spec_from_file_location(nom_module, chemin)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as erreur:
        raise ErreurDeDefi(f"défi {nom} : {fichier}.py ne se charge pas ({erreur!r})") from erreur
    return module


def _exiger_attributs(module, fichier, valeurs, fonctions) -> None:
    manquants = [v for v in valeurs if not hasattr(module, v)]
    manquants += [f for f in fonctions if not callable(getattr(module, f, None))]
    if manquants:
        raise ErreurDeDefi(f"{fichier} incomplet : il manque {', '.join(manquants)}")


def _lire_charte(dossier: Path, nom: str) -> dict:
    chemin = dossier / "charte.json"
    if not chemin.is_file():
        raise ErreurDeDefi(f"défi {nom} : charte.json manquant")
    try:
        charte = json.loads(chemin.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as erreur:
        raise ErreurDeDefi(f"défi {nom} : charte.json n'est pas du JSON valide ({erreur})") from erreur
    if not isinstance(charte, dict):
        raise ErreurDeDefi(f"défi {nom} : charte.json doit contenir un objet JSON")
    return charte


def _valider_charte(charte: dict, sim: ModuleType, nom: str) -> None:
    objectif = charte.get("objectif")
    if not isinstance(objectif, dict):
        raise ErreurDeDefi(f"charte de {nom} : objectif manquant")
    _exiger_mesure(objectif.get("mesure"), sim, f"charte de {nom}, objectif")
    zone = objectif.get("zone")
    if zone != ZONE_GLOBALE and zone not in sim.ZONES:
        raise ErreurDeDefi(f"charte de {nom}, objectif : zone inconnue {zone!r} (admis : '*' ou {sim.ZONES})")
    _exiger_valeur(objectif.get("sens"), SENS_ADMIS, f"charte de {nom}, objectif : sens")
    _exiger_valeur(objectif.get("agregat"), AGREGATS_ADMIS, f"charte de {nom}, objectif : agregat")
    garde_fous = charte.get("garde_fous", [])
    if not isinstance(garde_fous, list):
        raise ErreurDeDefi(f"charte de {nom} : garde_fous doit être une liste")
    for i, garde in enumerate(garde_fous):
        lieu = f"charte de {nom}, garde-fou {i + 1}"
        if not isinstance(garde, dict) or not garde.get("nom"):
            raise ErreurDeDefi(f"{lieu} : objet avec un nom attendu")
        _exiger_mesure(garde.get("mesure"), sim, lieu)
        _exiger_valeur(garde.get("portee"), PORTEES_ADMISES, f"{lieu} : portee")


def _exiger_mesure(mesure, sim: ModuleType, lieu: str) -> None:
    if mesure not in sim.MESURES:
        raise ErreurDeDefi(f"{lieu} : mesure inconnue {mesure!r} (mesures du simulateur : {sim.MESURES})")


def _exiger_valeur(valeur, admises: tuple, lieu: str) -> None:
    if valeur not in admises:
        raise ErreurDeDefi(f"{lieu} non admis : {valeur!r} (admis : {', '.join(admises)})")
