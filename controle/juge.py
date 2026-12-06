"""Tâche de jugement : ce qui se décide avant de lancer le moteur, en fonctions courtes et sans réseau.

Ordre imposé par `.github/workflows/jugement.yml` : la pull request est retrouvée et la règle lue par
l'API (`controle.api`), la forme de la soumission refaite (`controle.soumission.analyser`), la taille et
le mode du fichier contrôlés ; puis le registre de la branche `registre` est copié et lu (quota, doublon) ;
les graines ne sont écrites qu'ensuite, et seulement si le moteur peut en avoir besoin (ni quota ni
doublon) ; enfin le moteur juge, dans le conteneur. Les messages ne citent jamais une valeur des graines.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from datetime import date, datetime, timezone
from pathlib import Path

from controle import duree
from controle.api import HorsCircuit
from controle.fichiers import creer, lire_json
from moteur import forme
from moteur.registre import ESSAIS_PAR_JOUR, Registre

TAILLE_REGLE_MAX = forme.TAILLE_MAX
TAILLE_GRAINES_MAX = 48 * 1024       # taille maximale d'un secret GitHub
LIBRE, QUOTA, DOUBLON, FORME = "libre", "quota", "doublon", "forme"


def empreinte_de_regle(octets: bytes) -> str:
    """L'empreinte que le moteur donnera à cette règle : normalisée, ou SHA-256 brut si elle ne s'analyse
    pas (même calcul que `moteur.verifier._empreinte_ou_hachage`)."""
    try:
        return forme.empreinte(octets)
    except forme.RejetDeForme:
        return hashlib.sha256(octets).hexdigest()


def refusee_a_la_forme(octets: bytes) -> bool:
    """Vrai si le moteur refusera la règle à la forme (`moteur.forme.controler`, le même contrôle, appelé
    sans jamais exécuter la règle) : le refus vient avant toute graine, comme dans le moteur."""
    try:
        forme.controler(octets)
    except forme.RejetDeForme:
        return True
    return False


def jour_utc(instant: datetime) -> date:
    return instant.astimezone(timezone.utc).date()


def etat_du_registre(resultats: Path, defi: str, auteur: str, empreinte: str, jour: date) -> str:
    """`doublon` si l'empreinte est déjà jugée, `quota` si le compte a ses essais du jour, sinon `libre`.

    Même lecture que le moteur, faite avant d'écrire les graines : un refus qui ne joue aucun étage ne
    les fait jamais apparaître sur le disque.
    """
    registre = Registre(Path(resultats) / defi / "registre.jsonl")
    if registre.deja_vue(empreinte):
        return DOUBLON
    if registre.essais_du_jour(auteur, jour) >= ESSAIS_PAR_JOUR:
        return QUOTA
    return LIBRE


def _sans_lien(dossier: Path) -> None:
    for chemin in [dossier, *dossier.rglob("*")]:
        if chemin.is_symlink() or not (chemin.is_dir() or chemin.is_file()):
            raise ValueError("les résultats de la branche registre contiennent un lien ou un fichier spécial")


def copier_resultats(donnees: Path, racine: Path, defi: str) -> None:
    """Copie `resultats/<defi>/` de la branche `registre` dans la racine du moteur (rien s'il n'existe pas)."""
    source = Path(donnees) / "resultats" / defi
    if not source.exists() and not source.is_symlink():
        return
    _sans_lien(source)
    cible = Path(racine) / "resultats" / defi
    if cible.exists() or cible.is_symlink():
        raise ValueError("la racine du moteur a déjà des résultats pour ce défi")
    cible.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, cible, symlinks=True)


# --- graines -------------------------------------------------------------------------------------

def variable_des_graines(defi: str) -> str:
    """Nom du secret (et de la variable d'environnement) qui porte les graines d'un défi."""
    return "GRAINES_" + defi.upper().replace("-", "_")


def _refuser(*_args) -> None:
    raise ValueError("graines refusées")


def _liste(valeur: object, maximum: int) -> list:
    if type(valeur) is not list or not 1 <= len(valeur) <= maximum:
        raise ValueError("graines refusées : listes « cachee » et « reserve » de taille bornée attendues")
    return valeur


def graines_lues(texte: str) -> bytes:
    """Contrôle la forme du secret et rend les octets à écrire ; `ValueError` sans jamais citer le texte."""
    if type(texte) is not str or not texte or len(texte.encode("utf-8")) > TAILLE_GRAINES_MAX:
        raise ValueError("graines absentes ou trop grosses")
    try:
        objet = json.loads(texte, parse_constant=_refuser)
    except (ValueError, RecursionError):
        raise ValueError("graines refusées : JSON invalide") from None
    if type(objet) is not dict or set(objet) != {"cachee", "reserve"}:
        raise ValueError("graines refusées : un objet avec « cachee » et « reserve » seulement")
    _liste(objet["cachee"], duree.CACHES_MAX)
    _liste(objet["reserve"], duree.RESERVE_MAX)
    return (json.dumps(objet) + "\n").encode("utf-8")


def ecrire_graines(racine: Path, defi: str, texte: str) -> Path:
    """Écrit `prive/<defi>/graines.json` (dossiers 0700, fichier 0600, jamais d'écrasement ni de lien)."""
    octets = graines_lues(texte)
    dossier = Path(racine) / "prive" / defi
    for niveau in (dossier.parent, dossier):
        if niveau.is_symlink():
            raise ValueError("dossier des graines refusé")
        niveau.mkdir(mode=0o700, exist_ok=True)
        os.chmod(niveau, 0o700)
    chemin = dossier / "graines.json"
    creer(chemin, octets, mode=0o600)
    return chemin


def ecrire_regle(chemin: Path, octets: bytes) -> None:
    """Écrit la règle lue par l'API, en données : jamais d'écrasement, jamais à travers un lien."""
    if type(octets) is not bytes or len(octets) > TAILLE_REGLE_MAX:
        raise ValueError("règle refusée")
    creer(Path(chemin), octets, mode=0o644)


# --- défi ------------------------------------------------------------------------------------------

R_DEFI = "le défi n'existe pas sous ce nom exact, ou n'est pas ouvert aux soumissions"


def exiger_defi_ouvert(dossier_defis: Path, defi: str) -> None:
    """Le défi est exactement le nom d'un dossier de `defis/` (comparaison stricte, sans dépendre de la casse
    du système de fichiers), et sa charte le dit ouvert et signé, comme l'exige le moteur ; sinon
    `HorsCircuit`."""
    dossier = Path(dossier_defis)
    if type(defi) is not str or defi not in os.listdir(dossier):
        raise HorsCircuit(R_DEFI)
    chemin = dossier / defi
    if chemin.is_symlink() or not chemin.is_dir():
        raise HorsCircuit(R_DEFI)
    try:
        charte = lire_json(chemin / "charte.json", 1024 * 1024)
    except ValueError:
        raise HorsCircuit(R_DEFI) from None
    if type(charte) is not dict or charte.get("ouvert") is not True or not charte.get("signee_par"):
        raise HorsCircuit(R_DEFI)
