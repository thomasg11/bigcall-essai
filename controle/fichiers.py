"""Fichiers d'échange entre les étapes d'un contrôle GitHub : réponses de l'API lues bornées et en JSON
strict, fichiers créés sans jamais écraser ni suivre un lien, valeurs transmises aux étapes suivantes.

`ecrire_sorties` ajoute des lignes `CLE=valeur` à un fichier d'environnement de GitHub (`$GITHUB_ENV` ou
`$GITHUB_OUTPUT`). Une valeur qui contiendrait un saut de ligne y injecterait une autre variable (par
exemple `LD_PRELOAD` ou `BASH_ENV` pour les étapes suivantes) : clés tirées d'une liste fermée, valeurs
d'un alphabet sans espace, sans saut de ligne ni caractère de commande.
"""

from __future__ import annotations

import json
import math
import os
import re
import stat
from pathlib import Path

CLES = frozenset({"CIRCUIT", "NUMERO", "AUTEUR", "DEFI", "CHEMIN", "ARBRE", "BLOB", "EMPREINTE", "GRAINES",
                  "ACTION", "AJOUT", "SOUMISSION", "RECU", "RATTACHE", "PLAN", "FUSION",
                  "NUMERO_COMMENTAIRE", "ARTEFACT", "FRAIS", "DEFI_VERDICT", "AUTEUR_VERDICT"})
_VALEUR = re.compile(r"[A-Za-z0-9._/-]{0,200}")


def _refuser_constante(nom: str):
    raise ValueError("JSON non standard")


def _sans_doublon(paires: list) -> dict:
    cles = [cle for cle, _ in paires]
    if len(cles) != len(set(cles)):
        raise ValueError("clé répétée")
    return dict(paires)


def _flottant(texte: str) -> float:
    valeur = float(texte)
    if not math.isfinite(valeur):
        raise ValueError("nombre non fini")
    return valeur


def lire_octets(chemin: Path, taille_max: int) -> bytes:
    """Octets d'un fichier ordinaire (jamais par un lien), `ValueError` au-delà de `taille_max`."""
    try:
        descripteur = os.open(chemin, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        raise ValueError("fichier illisible") from None
    try:
        if not stat.S_ISREG(os.fstat(descripteur).st_mode):
            raise ValueError("fichier ordinaire attendu")
        octets = b""
        while len(octets) <= taille_max and (morceau := os.read(descripteur, taille_max + 1 - len(octets))):
            octets += morceau
    finally:
        os.close(descripteur)
    if len(octets) > taille_max:
        raise ValueError("fichier trop gros")
    return octets


def lire_json(chemin: Path, taille_max: int) -> object:
    """JSON strict : ni clé répétée, ni NaN ni infini ; `ValueError` sans citer le contenu."""
    octets = lire_octets(Path(chemin), taille_max)
    try:
        return json.loads(octets.decode("utf-8"), object_pairs_hook=_sans_doublon,
                          parse_constant=_refuser_constante, parse_float=_flottant)
    except (ValueError, RecursionError):
        raise ValueError("JSON invalide") from None


def creer(chemin: Path, octets: bytes, mode: int = 0o644) -> None:
    """Crée le fichier (jamais d'écrasement, jamais à travers un lien) ; `ValueError` s'il existe."""
    try:
        descripteur = os.open(chemin, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    except OSError:
        raise ValueError("fichier impossible à créer (il existe peut-être déjà)") from None
    try:
        os.fchmod(descripteur, mode)
        vue = memoryview(octets)
        while vue:
            vue = vue[os.write(descripteur, vue):]
        os.fsync(descripteur)
    finally:
        os.close(descripteur)


def ecrire_json(chemin: Path, objet: object) -> None:
    creer(Path(chemin), (json.dumps(objet, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def ecrire_sorties(fichier: Path, valeurs: dict) -> None:
    """Ajoute `CLE=valeur` pour chaque valeur, après les avoir toutes validées (rien d'écrit sinon)."""
    for cle, valeur in valeurs.items():
        if cle not in CLES:
            raise ValueError("clé de sortie inconnue")
        if type(valeur) is not str or not _VALEUR.fullmatch(valeur):
            raise ValueError("valeur de sortie refusée")
    lignes = "".join(f"{cle}={valeur}\n" for cle, valeur in valeurs.items())
    with open(fichier, "a", encoding="ascii") as flux:
        flux.write(lignes)
