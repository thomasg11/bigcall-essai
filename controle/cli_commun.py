"""Outils partagés des sous-commandes de `python3 -m controle` : lecture bornée des réponses de l'API,
sortie « hors circuit », soumission passée d'une étape à l'autre, noms validés avant d'aller au shell."""

from __future__ import annotations

import re
from pathlib import Path

from controle import api, fichiers
from controle.soumission import Refus, Soumission, analyser

TAILLE_API = 32 * 1024 * 1024
TAILLE_SOUMISSION = 64 * 1024
_NOM_SUR = re.compile(r"[A-Za-z0-9._-]{1,100}")


class Erreur(Exception):
    """Erreur du contrôle ; le message est une phrase fixe."""


def _api(chemin: Path) -> object:
    return fichiers.lire_json(chemin, TAILLE_API)


def _hors_circuit(sorties: Path, raison: str, drapeau: str = "CIRCUIT") -> int:
    fichiers.ecrire_sorties(sorties, {drapeau: "non"})
    print(f"Hors du circuit automatique : {raison}.")
    return 0


def _ecrire_soumission(chemin: Path, soumission: Soumission, numero: int, sha: str) -> None:
    fichiers.ecrire_json(chemin, {"defi": soumission.defi, "compte": soumission.compte, "nom": soumission.nom,
                                  "chemin": soumission.chemin, "numero": numero, "sha": sha})


def _lire_soumission(chemin: Path) -> tuple[Soumission, int, str]:
    objet = fichiers.lire_json(chemin, TAILLE_SOUMISSION)
    if type(objet) is not dict or set(objet) != {"defi", "compte", "nom", "chemin", "numero", "sha"}:
        raise _Erreur("soumission illisible")
    try:
        soumission = analyser([{"filename": objet["chemin"], "status": "added"}], objet["compte"])
        sha = api.sha_git(objet["sha"])
    except (Refus, ValueError):
        raise _Erreur("soumission illisible") from None
    if (soumission.defi, soumission.nom) != (objet["defi"], objet["nom"]) or type(objet["numero"]) is not int:
        raise _Erreur("soumission illisible")
    return soumission, objet["numero"], sha


def _nom_de_dossier(texte: str) -> str:
    if not _NOM_SUR.fullmatch(texte) or texte in (".", ".."):
        raise _Erreur("nom de dossier refusé")
    return texte
